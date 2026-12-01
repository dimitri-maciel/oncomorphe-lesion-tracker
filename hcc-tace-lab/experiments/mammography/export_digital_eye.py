"""Export the pinned public checkpoint; publish only after PyTorch/ONNX parity."""
import argparse
from hashlib import file_digest, sha256
import importlib.metadata
import json
import os
from pathlib import Path

import numpy as np

from hcclab.mammography import digital_eye
from hcclab.mammography.pixels import display_pixels

SOURCE_URL = "https://github.com/cbddobvyz/digitaleye-mammography/releases/download/shared-models.v2/yolo11_s.pt"
PACKAGES = ("torch", "torchvision", "ultralytics", "onnx", "onnxruntime", "opencv-python",
            "numpy", "pydicom", "Pillow", "scipy", "pylibjpeg", "pylibjpeg-libjpeg")


def checksum(path):
    with path.open("rb") as stream:
        return file_digest(stream, "sha256").hexdigest()


def verify_checkpoint(path):
    if checksum(path) != digital_eye.CHECKPOINT_SHA256:
        raise ValueError("The checkpoint is not the pinned official Digital Eye YOLO11s model.")


def export(checkpoint, data, output):
    # Verify before loading a serialized PyTorch object.
    verify_checkpoint(checkpoint)
    os.environ.setdefault("YOLO_CONFIG_DIR", str(output / "export-settings"))
    os.environ["YOLO_OFFLINE"] = "true"
    import cv2
    import onnx
    import onnxruntime as ort
    import torch
    from ultralytics import YOLO

    torch.set_num_threads(3)
    cv2.setNumThreads(1)
    output.mkdir(parents=True, exist_ok=True)
    yolo = YOLO(str(checkpoint))
    exported = Path(yolo.export(format="onnx", imgsz=640, batch=1, device="cpu",
                               opset=17, dynamic=False, simplify=False, half=False, nms=False))
    graph = onnx.load(str(exported))
    old_name = graph.graph.input[0].name
    graph.graph.input[0].name = "mammogram"
    for node in graph.graph.node:
        for index, value in enumerate(node.input):
            if value == old_name:
                node.input[index] = "mammogram"
    onnx.checker.check_model(graph)
    pending = output / (digital_eye.METHOD + ".onnx.pending")
    onnx.save(graph, str(pending))
    options = ort.SessionOptions()
    options.intra_op_num_threads = 3
    options.inter_op_num_threads = 1
    runtime = ort.InferenceSession(str(pending), sess_options=options, providers=["CPUExecutionProvider"])
    original = YOLO(str(checkpoint)).model.float().eval()

    # Predeclared smoke/parity inputs; no annotations or threshold fitting.
    paths = []
    for group in ("Normal_cases", "Benign_cases", "Malignant_cases"):
        found = sorted((data / "cyprus" / "raw" / group / "1").glob("*.dcm"))
        if len(found) != 4:
            raise ValueError("Parity requires all four public images of case 1 in each Cyprus group.")
        paths.extend(found)
    inputs = [("synthetic-zero", np.zeros((801, 401), np.uint8), None),
              ("synthetic-texture", np.random.default_rng(721406).integers(0, 256, (401, 803), dtype=np.uint8), None)]
    checks = []
    for name, pixels, source_hash in inputs + [(str(p.relative_to(data)), None, checksum(p)) for p in paths]:
        if pixels is None:
            pixels = display_pixels(data / name)
        image, transform = digital_eye.letterbox(pixels)
        with torch.inference_mode():
            raw = original(torch.from_numpy(image))
        if isinstance(raw, tuple):
            raw = raw[0]
        raw = raw.detach().cpu().numpy()
        converted, = runtime.run(None, {"mammogram": image})
        if raw.shape != (1, 6, 8400) or converted.shape != raw.shape:
            raise ValueError("Unexpected model output geometry.")
        np.testing.assert_allclose(converted, raw, rtol=1e-3, atol=2e-3)
        a, b = digital_eye.decode(raw, transform), digital_eye.decode(converted, transform)
        if len(a) != len(b):
            raise ValueError("ONNX conversion changed threshold/NMS decisions.")
        for original_box, converted_box in zip(a, b, strict=True):
            np.testing.assert_allclose(original_box["box"], converted_box["box"], atol=1e-4, rtol=0)
            np.testing.assert_allclose(original_box["score"], converted_box["score"], atol=1e-4, rtol=0)
        checks.append({"source": name, "source_sha256": source_hash, "proposals": len(a),
                       "max_raw_box_difference_pixels": float(np.abs(converted[:, :4] - raw[:, :4]).max()),
                       "max_raw_score_difference": float(np.abs(converted[:, 4:] - raw[:, 4:]).max()),
                       "threshold_and_nms_decisions_equal": True})
    config = {"method": digital_eye.METHOD, "checkpoint_sha256": digital_eye.CHECKPOINT_SHA256,
              "source_url": SOURCE_URL, "onnx_sha256": checksum(pending),
              "threshold": digital_eye.THRESHOLD, "image_size": digital_eye.IMAGE_SIZE,
              "nms_iou": digital_eye.NMS_IOU, "max_proposals": digital_eye.MAX_PROPOSALS,
              "export": {"opset": 17, "dynamic": False, "simplify": False, "batch": 1,
                         "input": "mammogram", "output_shape": [1, 6, 8400]},
              "versions": {p: importlib.metadata.version(p) for p in PACKAGES},
              "exporter_sha256": checksum(Path(__file__)),
              "scope": "Local re-export; not the historical ONNX artifact. Parity is not detection validation.",
              "parity": checks}
    # A failed export never replaces a previously usable model/manifest pair.
    pending.replace(output / (digital_eye.METHOD + ".onnx"))
    manifest = output / (digital_eye.METHOD + ".json")
    temp_manifest = manifest.with_suffix(".json.pending")
    temp_manifest.write_text(json.dumps(config, indent=2, allow_nan=False) + "\n", encoding="utf-8")
    temp_manifest.replace(manifest)
    return config


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--checkpoint", type=Path, required=True)
    parser.add_argument("--data", type=Path, default=Path("data/mammography"))
    parser.add_argument("--output", type=Path, default=Path("data/mammography/models"))
    args = parser.parse_args()
    config = export(args.checkpoint, args.data, args.output)
    print(json.dumps({"onnx_sha256": config["onnx_sha256"], "parity_images": len(config["parity"])}, indent=2))


if __name__ == "__main__":
    main()
