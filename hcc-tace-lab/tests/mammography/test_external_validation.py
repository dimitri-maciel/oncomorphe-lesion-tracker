from hashlib import sha256
import io
import json
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

import numpy as np

from hcclab.mammography import external_validation as external


class ExternalValidationTests(unittest.TestCase):
    def test_detector_source_accepts_only_line_ending_equivalents(self):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "detector.py"
            lf = b"def predict():\n    return 1\n"
            crlf = lf.replace(b"\n", b"\r\n")
            path.write_bytes(lf)
            self.assertTrue(external.source_matches_checksum(path, sha256(crlf).hexdigest()))
            path.write_bytes(crlf)
            self.assertTrue(external.source_matches_checksum(path, sha256(lf).hexdigest()))
            path.write_bytes(lf.replace(b"return 1", b"return 2"))
            self.assertFalse(external.source_matches_checksum(path, sha256(lf).hexdigest()))
            self.assertFalse(external.source_matches_checksum(path, sha256(crlf).hexdigest()))

    def test_pixel_identity_includes_shape_and_content(self):
        a = np.arange(12, dtype=np.uint8).reshape(3, 4)
        self.assertNotEqual(external.pixel_checksum(a), external.pixel_checksum(a.reshape(4, 3)))
        self.assertNotEqual(external.pixel_checksum(a), external.pixel_checksum(np.fliplr(a)))
        with self.assertRaises(ValueError):
            external.signature(np.zeros((12, 12), np.uint8))

    def test_modified_audit_cannot_be_used_to_evaluate(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            (root/"audit.json").write_text("{}")
            (root/"audit.sha256").write_text("changed")
            with self.assertRaisesRegex(ValueError, "audit lock changed"):
                external.run(root, root, root)

    def test_overlap_candidates_block_inference(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            audit = root/"audit.json"
            audit.write_text(json.dumps({"independent_source_audit_passed": False}))
            (root/"audit.sha256").write_text(external.checksum(audit))
            with patch.object(external, "load_detector") as model:
                with self.assertRaisesRegex(ValueError, "overlap"):
                    external.run(root, root, root)
                model.assert_not_called()

    def test_changed_code_blocks_inference_after_the_source_lock(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            audit = root/"audit.json"
            audit.write_text(json.dumps({"independent_source_audit_passed": True, "code_sha256": {}}))
            (root/"audit.sha256").write_text(external.checksum(audit))
            with patch.object(external, "code_hashes", return_value={"analysis.py": "changed"}), \
                    patch.object(external, "load_detector") as model:
                with self.assertRaisesRegex(ValueError, "Code changed"):
                    external.run(root, root, root)
                model.assert_not_called()

    def run_fixture(self, error=False):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            (root/"AllDICOMs").mkdir()
            (root/"AllXML").mkdir()
            (root/"display-cache").mkdir()
            original = root/"AllDICOMs"/"synthetic.dcm"
            original.write_bytes(b"explicitly synthetic unit fixture")
            xml = root/"AllXML"/"1.xml"
            xml.write_bytes(b"explicitly synthetic annotation fixture")
            csv = root/"INbreast.csv"
            csv.write_bytes(b"synthetic metadata")
            pixels = np.arange(16, dtype=np.uint8).reshape(4, 4)
            np.save(root/"display-cache"/"1.npy", pixels, allow_pickle=False)
            target = {"box": [.1, .1, .4, .4]}
            record = {"image": "1", "patient": "synthetic-patient", "filename": original.name,
                      "eligible_projection": True, "annotation": {"status": "available"},
                      "targets": [target], "source_sha256": external.checksum(original),
                      "xml_sha256": external.checksum(xml), "display_sha256": external.pixel_checksum(pixels),
                      "rows": 4, "columns": 4, "side": "R", "view": "CC", "spacing": None,
                      "acquisition_semester": "200901"}
            audit = root/"audit.json"
            audit.write_text(json.dumps({"images": [record], "independent_source_audit_passed": True,
                                        "code_sha256": {}, "source_csv_sha256": external.checksum(csv),
                                        "protocol": {}, "source_archive_sha256": "synthetic", "issues": [], "patients": 1}))
            (root/"audit.sha256").write_text(external.checksum(audit))
            def infer(frames, decoded_pixels, **kwargs):
                self.assertIsNone(frames["current"]["reference"])
                self.assertNotIn("targets", frames["current"])
                self.assertNotIn("birads", frames["current"])
                self.assertFalse(decoded_pixels[original].flags.writeable)
                if error and kwargs:
                    raise RuntimeError("synthetic failure")
                return {"current": [target] if kwargs else []}
            def load(root, name):
                return ({"digital": object()} if name == "digital_eye" else {}), {"method": "synthetic"}
            with patch.object(external, "verify_model"), patch.object(external, "code_hashes", return_value={}), \
                    patch.object(external, "load_detector", side_effect=load), \
                    patch.object(external, "analyze", side_effect=infer), patch("sys.stdout", new_callable=io.StringIO):
                return external.run(root, root, root)

    def test_same_input_is_used_without_labels_and_hits_are_paired_by_patient(self):
        report = self.run_fixture()
        self.assertTrue(report["valid_comparison"])
        self.assertEqual(report["paired_changes"]["iou_050"]["gained"], 1)
        self.assertEqual(report["evaluated_patients"], 1)
        self.assertEqual(report["paired_changes"]["iou_050"]["patient_bootstrap_95_interval"], [1., 1.])

    def test_failed_analysis_does_not_disappear_from_the_denominator(self):
        report = self.run_fixture(error=True)
        self.assertFalse(report["valid_comparison"])
        digital = report["detectors"]["digital_eye"]
        self.assertEqual(digital["summary"]["targets"], 1)
        self.assertEqual(digital["summary"]["hits_iou_050"], 0)
        self.assertEqual(digital["images"][0]["status"], "analysis_error")
        self.assertEqual(len(digital["errors"]), 1)
