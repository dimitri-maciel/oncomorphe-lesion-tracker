"""Optional, locally verified ONNX inference without training dependencies."""
from functools import lru_cache
from hashlib import file_digest
import json
import math

import numpy as np

from .neural_input import METHOD, decode, detector_input
from .pixels import fingerprint
from .references import projected_size


@lru_cache(maxsize=2)
def verified_detector(model, manifest, model_version, manifest_version):
    import onnxruntime as ort

    config = json.loads(manifest.read_text())
    with model.open("rb") as source:
        digest = file_digest(source, "sha256").hexdigest()
    threshold = config["threshold"]
    if config["method"] != METHOD or digest != config["onnx_sha256"] or not math.isfinite(threshold):
        raise ValueError("Neural model provenance check failed.")
    options = ort.SessionOptions()
    options.intra_op_num_threads = 3
    options.inter_op_num_threads = 1
    runtime = ort.InferenceSession(str(model), sess_options=options, providers=["CPUExecutionProvider"])
    return runtime, threshold


def detector(root):
    model = root / "models" / (METHOD + ".onnx")
    manifest = root / "models" / (METHOD + ".json")
    if not model.is_file() or not manifest.is_file():
        return None
    try:
        return verified_detector(model, manifest, fingerprint(model), fingerprint(manifest))
    except (ImportError, ValueError, OSError, TypeError, KeyError, RuntimeError):
        return None


def neural_proposals(pixels, frame, loaded, threshold=None):
    runtime, frozen_threshold = loaded
    threshold = frozen_threshold if threshold is None else threshold
    image, transform = detector_input(pixels, frame["side"])
    model_input = image[None, None].astype(np.float32) / 255
    output, = runtime.run(None, {"mammogram": model_input})
    candidates = decode(output[0], image, transform)
    return [{**p, "size_mm": projected_size(p["box"], frame)} for p in candidates if p["score"] >= threshold]
