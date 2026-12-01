from hashlib import sha256
import json
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch
from types import SimpleNamespace

import numpy as np

from hcclab.mammography import digital_eye
from hcclab.mammography.catalog import CYPRUS, MEXICO
from hcclab.mammography.server import analyze, handler, default_detector


class DigitalEyeTests(unittest.TestCase):
    def test_research_default_is_limited_to_verified_model_and_cyprus(self):
        catalog = SimpleNamespace(root=Path("example"), cases={
            "cyprus": {"source": CYPRUS}, "mexico": {"source": MEXICO}})
        with patch.object(digital_eye, "detector", return_value=(object(), {})):
            self.assertEqual(default_detector(catalog, "cyprus"), "digital_eye")
            self.assertEqual(default_detector(catalog, "mexico"), "classical")
        with patch.object(digital_eye, "detector", return_value=None):
            self.assertEqual(default_detector(catalog, "cyprus"), "classical")

    def test_api_default_and_explicit_classical_selection_are_consistent(self):
        case = "a" * 16
        catalog = SimpleNamespace(root=Path("example"), cases={case: {"source": CYPRUS, "views": {"L-CC": {}}}})
        request = handler(catalog).__new__(handler(catalog))
        loaded = (object(), {"method": digital_eye.METHOD})
        with patch.object(request, "send_json"), \
                patch.object(digital_eye, "detector", return_value=loaded), \
                patch("hcclab.mammography.server.analyze", return_value={}) as inference:
            request.route("/api/cases/" + case + "/L-CC/analyze", {})
            self.assertIs(inference.call_args.args[0], catalog.cases[case]["views"]["L-CC"])
            self.assertIs(inference.call_args.args[2], loaded)
            request.route("/api/cases/" + case + "/L-CC/analyze", {"detector": ["classical"]})
            self.assertIsNone(inference.call_args.args[2])

    def test_extended_pool_preserves_default_five(self):
        raw=np.zeros((1,6,8400),dtype=np.float32)
        for j in range(7):
            raw[0,:,j]=[30+j*80,300,20,20,.9-j*.05,.01]
        default=digital_eye.decode(raw,(0,0,640,640))
        extended=digital_eye.decode(raw,(0,0,640,640),limit=20)
        self.assertEqual(len(default),5)
        self.assertEqual(len(extended),7)
        self.assertEqual(default,extended[:5])

    def test_letterbox_native_coordinates_and_class_agnostic_suppression(self):
        pixels = np.zeros((800, 400), dtype=np.uint8)
        image, transform = digital_eye.letterbox(pixels)
        self.assertEqual(image.shape, (1, 3, 640, 640))
        self.assertEqual(transform, (160, 0, 320, 640))
        raw = np.zeros((1, 6, 8400), dtype=np.float32)
        raw[0, :, 0] = [320, 320, 160, 320, .8, .1]
        raw[0, :, 1] = [320, 320, 160, 320, .1, .9]
        raw[0, :, 2] = [180, 40, 20, 20, .1, .1]
        found = digital_eye.decode(raw, transform)
        self.assertEqual(len(found), 1)
        np.testing.assert_allclose(found[0]["box"], [.25, .25, .75, .75])
        self.assertAlmostEqual(found[0]["score"], .9)

    def test_nonfinite_output_and_invalid_geometry_are_not_candidates(self):
        raw = np.zeros((1, 6, 8400), dtype=np.float32)
        raw[0, :, 0] = [320, 320, 40, 40, float("nan"), .9]
        self.assertEqual(digital_eye.decode(raw, (0, 0, 640, 640)), [])
        with self.assertRaises(ValueError):
            digital_eye.decode(raw[:, :5], (0, 0, 640, 640))

    def test_missing_or_changed_model_is_unavailable(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            self.assertIsNone(digital_eye.detector(root))
            folder = root / "models"
            folder.mkdir()
            model = folder / (digital_eye.METHOD + ".onnx")
            model.write_bytes(b"not the registered model")
            config = {"method": digital_eye.METHOD, "checkpoint_sha256": digital_eye.CHECKPOINT_SHA256,
                      "threshold": digital_eye.THRESHOLD + .1, "image_size": 640,
                      "nms_iou": .5, "max_proposals": 5, "onnx_sha256": sha256(model.read_bytes()).hexdigest()}
            model.with_suffix(".json").write_text(json.dumps(config))
            self.assertIsNone(digital_eye.detector(root))

    def test_digital_eye_runs_each_date_and_retains_frozen_provenance(self):
        yy, xx = np.mgrid[:200, :200]
        pixels = np.where((xx > 15) & (xx < 185) & (yy > 15) & (yy < 185),
                          60 + 100 * np.exp(-((xx - 60) ** 2 + (yy - 60) ** 2) / 180), 0).astype("uint8")
        frame = {"path": Path("example"), "spacing": (.1, .1), "rows": 200, "columns": 200}
        artifact = {"method": digital_eye.METHOD, "threshold": digital_eye.THRESHOLD}
        boxes = [{"box": [.2, .2, .4, .4], "score": .9, "size_mm": [4., 4.]}]
        with patch("hcclab.mammography.server.display_pixels", return_value=pixels), \
                patch.object(digital_eye, "proposals", return_value=boxes) as inferred:
            result = analyze({"prior": frame, "current": frame}, digital=(object(), artifact))
        self.assertEqual(inferred.call_count, 2)
        self.assertEqual(result["method"], digital_eye.METHOD)
        self.assertEqual(result["detector_artifact"], artifact)
        self.assertEqual(result["comparison"]["status"], "candidate_match")
        self.assertEqual(result["comparison"]["pairs"][0]["projected_change_mm"], [0., 0.])

    def test_unavailable_digital_eye_request_does_not_fall_back_to_another_detector(self):
        request_class = handler(SimpleNamespace(root=Path("missing")))
        request = request_class.__new__(request_class)
        with patch.object(request, "send_json") as send, \
                patch.object(digital_eye, "detector", return_value=None), \
                patch("hcclab.mammography.server.analyze") as inference:
            request.route("/api/cases/" + "a" * 16 + "/L-MLO/analyze", {"detector": ["digital_eye"]})
        self.assertEqual(send.call_args.args[0], 422)
        inference.assert_not_called()
