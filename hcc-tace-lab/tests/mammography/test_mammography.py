from pathlib import Path
import tempfile
import unittest

import numpy as np
from PIL import Image

from hcclab.mammography.analysis import match, prepare, propose
from hcclab.mammography.catalog import Catalog, CYPRUS
from hcclab.mammography.neural_input import detector_input
from hcclab.mammography.references import annotations, projected_size
from hcclab.mammography.server import analyze


def phantom(x=125, y=117):
    yy, xx = np.mgrid[:257, :215]
    tissue = ((xx - 68) / 117) ** 2 + ((yy - 125) / 111) ** 2 < 1
    mass = 140 * np.exp(-((xx - x) ** 2 + (yy - y) ** 2) / 128)
    return np.where(tissue, 52 + mass, 0).astype("uint8")


def frame(pixels):
    return {"rows": pixels.shape[0], "columns": pixels.shape[1], "spacing": (.1, .2)}


class MammographyTest(unittest.TestCase):
    def test_propose_and_pair_detected_regions(self):
        a, b = phantom(), phantom(x=127, y=119)
        current, prior = prepare(a), prepare(b)
        current_boxes, prior_boxes = list(propose(current, frame(a))), list(propose(prior, frame(b)))
        x1, y1, x2, y2 = current_boxes[0]["box"]
        self.assertLess(x1, 125 / a.shape[1])
        self.assertGreater(x2, 125 / a.shape[1])
        self.assertLess(y1, 117 / a.shape[0])
        self.assertGreater(y2, 117 / a.shape[0])
        result = match(current, prior, current_boxes, prior_boxes)
        self.assertEqual(result["status"], "candidate_match")
        self.assertEqual(result["pairs"][0]["current"], 0)
        self.assertEqual(result["pairs"][0]["prior"], 0)

    def test_missing_and_ambiguous_candidates_have_no_change(self):
        a = phantom()
        work = prepare(a)
        boxes = list(propose(work, frame(a)))
        self.assertEqual(match(work, work, boxes, [])["status"], "no_prior_match")
        self.assertEqual(match(work, work, boxes, [boxes[0], boxes[0]])["pairs"], [])
        self.assertEqual(analyze({})["comparison"]["status"], "no_current_image")

    def test_reference_box_coordinates_and_reject_flip(self):
        a = phantom()
        rgb = np.repeat(a[:, :, None], 3, axis=2)
        rgb[105:128, 112] = [240, 10, 10]
        rgb[105:128, 139] = [240, 10, 10]
        rgb[105, 112:140] = [240, 10, 10]
        rgb[127, 112:140] = [240, 10, 10]
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "reference.jpg"
            Image.fromarray(rgb).save(path, quality=95)
            info = {**frame(a), "reference": path}
            result = annotations(info, a)
            self.assertEqual(result["status"], "available")
            self.assertEqual(len(result["regions"]), 1)
            self.assertEqual(result["regions"][0]["color"], "red")
            self.assertEqual(annotations(info, np.fliplr(a))["status"], "incompatible")

    def test_neural_crop_round_trip_preserves_native_box(self):
        pixels = phantom()
        box = [.32, .39, .52, .61]
        for side in ("L", "R"):
            canvas, transform = detector_input(pixels, side)
            self.assertEqual(canvas.shape, (512, 512))
            np.testing.assert_allclose(transform.map(transform.map(box), inverse=True), box, atol=1e-10)
        with self.assertRaises(ValueError):
            detector_input(np.zeros_like(pixels), "L")

    def test_pixel_spacing_requires_both_axes(self):
        self.assertEqual(projected_size([0, 0, 1, 1], {"spacing": (0.1, 0.3), "rows": 200, "columns": 100}), [30, 20])
        self.assertIsNone(projected_size([0, 0, 1, 1], {"spacing": None}))

    def test_catalog_lists_only_paired_views_as_pairs(self):
        catalog = Catalog(Path("."))
        catalog.cases["a"] = {"id": "a", "source": CYPRUS, "views": {"R-CC": {"prior": {}}, "R-MLO": {"current": {}}}}
        self.assertFalse(catalog.overview()[0]["paired"])


if __name__ == "__main__":
    unittest.main()
