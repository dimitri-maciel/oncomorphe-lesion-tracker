from pathlib import Path
from types import SimpleNamespace
import tempfile
import unittest
from unittest.mock import patch

import numpy as np

from hcclab.mammography import benchmark
from hcclab.mammography.server import analyze


def mark(box=(.1, .1, .3, .3), color="red"):
    return {"box": list(box), "score": .9, "color": color}


class BenchmarkTests(unittest.TestCase):
    def test_one_to_one_matching_does_not_count_a_reference_twice(self):
        self.assertEqual(benchmark.detect_counts([mark(), mark()], [mark()], .5), (1, 1))
        self.assertEqual(benchmark.detect_counts([mark()], [], .5), (0, 1))

    def test_duplicate_green_box_is_removed_but_other_references_remain(self):
        regions = [mark(), mark(color="green"), mark((.6, .6, .8, .8), "blue")]
        with patch.object(benchmark, "annotations", return_value={"status": "available", "regions": regions}):
            status, boxes = benchmark.reference_targets({"reference": Path("a.jpg")}, np.zeros((2, 2)))
        self.assertEqual(status, "available")
        self.assertEqual(len(boxes), 2)

    def test_missing_model_is_an_error_and_not_a_classical_fallback(self):
        with patch.object(benchmark.digital_eye, "detector", return_value=None):
            with self.assertRaisesRegex(ValueError, "unavailable"):
                benchmark.compare(SimpleNamespace(root=Path("missing"), cases={}, issues=[]), ["classical", "digital_eye"])

    def test_same_decoded_images_and_references_are_shared_across_detectors(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            path = root / "image.dcm"
            path.write_bytes(b"synthetic input only")
            frame = {"path": path, "reference": root / "image.jpg", "uid": "1.2.3"}
            catalog = SimpleNamespace(root=root, issues=[], cases={"a": {
                "id": "a", "source": benchmark.CYPRUS, "views": {"L-CC": {"current": frame}}}})
            def infer(frames, decoded_pixels, **kwargs):
                self.assertFalse(decoded_pixels[path].flags.writeable)
                return {"current": [mark()] if kwargs else [], "comparison": {"status": "no_prior", "pairs": []}}
            with patch.object(benchmark.digital_eye, "detector", return_value=(object(), {"method": "test"})), \
                    patch.object(benchmark, "display_pixels", return_value=np.zeros((20, 20), dtype=np.uint8)) as decode, \
                    patch.object(benchmark, "annotations", return_value={"status": "available", "regions": [mark()]}) as refs, \
                    patch.object(benchmark, "analyze", side_effect=infer):
                report = benchmark.compare(catalog, ["classical", "digital_eye"])
        self.assertEqual(decode.call_count, 1)
        self.assertEqual(refs.call_count, 1)
        self.assertEqual(report["detectors"]["classical"]["summary"]["reference_regions"], 1)
        self.assertEqual(report["detectors"]["digital_eye"]["summary"]["reference_regions"], 1)
        change = report["comparisons"]["digital_eye"]
        self.assertTrue(change["valid"])
        self.assertEqual(change["iou_050"]["gained"], 1)
        self.assertEqual(change["iou_050"]["lost"], 0)
        self.assertEqual(change["iou_050"]["patient_bootstrap_95_interval"], [1., 1.])

    def test_analysis_failures_invalidate_the_paired_comparison(self):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "image"
            path.write_bytes(b"synthetic")
            frame = {"path": path, "reference": None, "uid": "1.2.3"}
            catalog = SimpleNamespace(root=Path(directory), issues=[], cases={"a": {
                "id": "a", "source": benchmark.CYPRUS, "views": {"L-CC": {"current": frame}}}})
            def infer(frames, **kwargs):
                if "digital" in kwargs:
                    raise RuntimeError("test model failure")
                return {"current": [], "comparison": {"status": "no_prior", "pairs": []}}
            with patch.object(benchmark.digital_eye, "detector", return_value=(object(), {})), \
                    patch.object(benchmark, "display_pixels", return_value=np.zeros((20, 20), np.uint8)), \
                    patch.object(benchmark, "analyze", side_effect=infer):
                result = benchmark.compare(catalog, ["classical", "digital_eye"])
        self.assertFalse(result["comparisons"]["digital_eye"]["valid"])
        self.assertEqual(result["detectors"]["digital_eye"]["summary"]["analysis_errors"], 1)

    def test_decoded_classical_path_matches_the_cached_application_path(self):
        yy, xx = np.mgrid[:257, :215]
        tissue = ((xx - 68) / 117) ** 2 + ((yy - 125) / 111) ** 2 < 1
        pixels = np.where(tissue, 52 + 140 * np.exp(-((xx - 125) ** 2 + (yy - 117) ** 2) / 128), 0).astype("uint8")
        frame = {"path": Path("test-pixels"), "rows": 257, "columns": 215, "spacing": (.1, .1)}
        with patch("hcclab.mammography.server.findings") as cached:
            from hcclab.mammography.analysis import prepare, propose
            work = prepare(pixels)
            cached.return_value = work, list(propose(work, frame))
            with patch("hcclab.mammography.server.frame_key", return_value=("key",)):
                original = analyze({"current": frame, "prior": frame})
            shared = analyze({"current": frame, "prior": frame}, decoded_pixels={frame["path"]: pixels})
        self.assertEqual(original, shared)
