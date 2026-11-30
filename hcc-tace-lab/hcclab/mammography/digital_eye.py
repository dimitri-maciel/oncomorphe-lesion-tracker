"""Frozen Digital Eye YOLO11s inference on native mammogram coordinates."""
from functools import lru_cache
from hashlib import file_digest
import json

import cv2
import numpy as np

from .pixels import fingerprint
from .references import projected_size

METHOD = "digital-eye-yolo11s-v2"
CHECKPOINT_SHA256 = "4d4ff958accc0c165a51cd6a5fd39962cefb05dca15c7302e81d790d60cfe758"
THRESHOLD = 0.23208586871623993
IMAGE_SIZE = 640
NMS_IOU = .50
MAX_PROPOSALS = 5


def letterbox(pixels):
    """Use the same OpenCV resize and padding as the frozen transfer experiment."""
    height, width = pixels.shape
    ratio = IMAGE_SIZE / max(height, width)
    width, height = round(width * ratio), round(height * ratio)
    resized = cv2.resize(pixels, (width, height), interpolation=cv2.INTER_LINEAR)
    left, top = (IMAGE_SIZE - width) // 2, (IMAGE_SIZE - height) // 2
    canvas = np.full((IMAGE_SIZE, IMAGE_SIZE), 114, dtype=np.uint8)
    canvas[top:top + height, left:left + width] = resized
    rgb = np.repeat(canvas[None, None], 3, axis=1).astype(np.float32) / 255
    return rgb, (left, top, width, height)


def decode(output, transform, threshold=THRESHOLD, limit=MAX_PROPOSALS):
    """Class-agnostic NMS; BI-RADS classes are used only as candidate scores."""
    if output.shape != (1, 6, 8400):
        raise ValueError("Unexpected Digital Eye output geometry.")
    candidates = output[0].T
    scores = candidates[:, 4:].max(axis=1)
    radius = candidates[:, 2:4] * .5
    boxes = np.concatenate((candidates[:, :2] - radius, candidates[:, :2] + radius), axis=1)
    left, top, width, height = transform
    boxes = np.clip((boxes - np.array([left, top, left, top], dtype=np.float32)) /
                    np.array([width, height, width, height], dtype=np.float32), 0, 1)
    valid = (np.isfinite(boxes).all(axis=1) & np.isfinite(scores) & (scores >= threshold)
             & (boxes[:, 2:] > boxes[:, :2]).all(axis=1))
    boxes, scores = boxes[valid], scores[valid]
    order = np.argsort(-scores, kind="stable")
    chosen = []
    while order.size and len(chosen) < limit:
        index = int(order[0])
        chosen.append({"box": boxes[index].tolist(), "score": float(scores[index])})
        rest = order[1:]
        intersection = np.maximum(0, np.minimum(boxes[index, 2:], boxes[rest, 2:]) -
                                  np.maximum(boxes[index, :2], boxes[rest, :2])).prod(axis=1)
        areas = (boxes[:, 2:] - boxes[:, :2]).prod(axis=1)
        overlaps = intersection / (areas[index] + areas[rest] - intersection)
        order = rest[overlaps <= NMS_IOU]
    return chosen


@lru_cache(maxsize=2)
def verified_detector(model, manifest, model_version, manifest_version):
    import onnxruntime as ort

    config = json.loads(manifest.read_text())
    with model.open("rb") as source:
        checksum = file_digest(source, "sha256").hexdigest()
    expected = {"method": METHOD, "checkpoint_sha256": CHECKPOINT_SHA256,
                "threshold": THRESHOLD, "image_size": IMAGE_SIZE,
                "nms_iou": NMS_IOU, "max_proposals": MAX_PROPOSALS}
    if any(config.get(k) != v for k, v in expected.items()) or checksum != config.get("onnx_sha256"):
        raise ValueError("Digital Eye provenance or frozen operating point changed.")
    options = ort.SessionOptions()
    options.intra_op_num_threads = 3
    options.inter_op_num_threads = 1
    runtime = ort.InferenceSession(str(model), sess_options=options, providers=["CPUExecutionProvider"])
    if runtime.get_inputs()[0].shape != [1, 3, IMAGE_SIZE, IMAGE_SIZE]:
        raise ValueError("Unexpected Digital Eye input geometry.")
    return runtime, config


def detector(root):
    model = root / "models" / (METHOD + ".onnx")
    manifest = model.with_suffix(".json")
    if not model.is_file() or not manifest.is_file():
        return None
    try:
        return verified_detector(model, manifest, fingerprint(model), fingerprint(manifest))
    except (ImportError, ValueError, OSError, TypeError, KeyError, RuntimeError):
        return None


def proposals(pixels, frame, loaded, threshold=None):
    runtime, config = loaded
    image, transform = letterbox(pixels)
    output, = runtime.run(None, {"mammogram": image})
    return [{**p, "size_mm": projected_size(p["box"], frame)}
            for p in decode(output, transform, config["threshold"] if threshold is None else threshold)]
