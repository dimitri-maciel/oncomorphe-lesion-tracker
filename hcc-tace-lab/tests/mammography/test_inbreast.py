from pathlib import Path
import plistlib
import tempfile
import unittest

import numpy as np
from pydicom.dataset import Dataset, FileDataset, FileMetaDataset
from pydicom.uid import ExplicitVRLittleEndian, SecondaryCaptureImageStorage, PYDICOM_IMPLEMENTATION_UID

from hcclab.mammography import inbreast
from hcclab.mammography.pixels import display_dataset, source_header


def write_xml(path, regions):
    path.write_bytes(plistlib.dumps({"Images": [{"ImageIndex": 0, "NumberOfROIs": len(regions), "ROIs": regions}]}))


def mass(points):
    return {"Name": "Mass", "Type": 15, "NumberOfPoints": len(points), "Point_px": points}


class INbreastSourceTests(unittest.TestCase):
    def test_published_patient_key_keeps_projections_and_rounds_together(self):
        row = {"File Name": "12345678", "Laterality": "R", "View": "CC"}
        a = inbreast.identity("12345678_0123456789abcdef_MG_R_CC_ANON.dcm", row)
        b = inbreast.identity("12345679_0123456789abcdef_MG_L_ML_ANON.dcm",
                              {"File Name": "12345679", "Laterality": "L", "View": "MLO"})
        self.assertEqual(a[1], b[1])
        self.assertEqual(b[3], "MLO")
        special = inbreast.identity("12345679_0123456789abcdef_MG_R_FB_ANON.dcm",
                                   {"File Name": "12345679", "Laterality": "R", "View": "FB"})
        self.assertEqual(special[3], "FB")
        with self.assertRaises(ValueError):
            inbreast.identity("12345678_0123456789abcdef_MG_L_CC_ANON.dcm", row)

    def test_polygon_bbox_preserves_native_xy_on_a_non_square_image(self):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "test.xml"
            write_xml(path, [mass(["(10, 5)", "(50, 5)", "(50, 20)", "(10, 20)"])])
            targets, status = inbreast.mass_contours(path, rows=80, columns=120)
        self.assertEqual(status["status"], "available")
        np.testing.assert_allclose(targets[0]["box"], [10/120, 5/80, 50/120, 20/80])

    def test_missing_xml_is_distinct_from_a_verified_empty_mass_reference(self):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "test.xml"
            targets, status = inbreast.mass_contours(path, 80, 120)
            self.assertIsNone(targets)
            self.assertEqual(status["status"], "missing_xml")
            write_xml(path, [{"Name": "Calcification", "NumberOfPoints": 1, "Point_px": ["(20, 30)"]}])
            targets, status = inbreast.mass_contours(path, 80, 120)
            self.assertEqual(targets, [])
            self.assertEqual(status["status"], "available")

    def test_bad_contours_are_rejected_instead_of_clipped_or_flipped(self):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "test.xml"
            for points in [["(10, 5)", "(121, 5)", "(50, 20)"],
                           ["(-1, 5)", "(50, 5)", "(50, 20)"],
                           ["(10, 5)", "(50, 5)"]]:
                write_xml(path, [mass(points)])
                with self.assertRaises(ValueError):
                    inbreast.mass_contours(path, 80, 120)

    def test_source_specific_ot_adapter_does_not_relax_the_application_index(self):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "test.dcm"
            meta = FileMetaDataset()
            meta.TransferSyntaxUID = ExplicitVRLittleEndian
            meta.MediaStorageSOPClassUID = SecondaryCaptureImageStorage
            meta.MediaStorageSOPInstanceUID = "1.2.3.4.5"
            meta.ImplementationClassUID = PYDICOM_IMPLEMENTATION_UID
            ds = FileDataset(str(path), {}, file_meta=meta, preamble=b"\0"*128)
            ds.SOPClassUID = meta.MediaStorageSOPClassUID
            ds.SOPInstanceUID = meta.MediaStorageSOPInstanceUID
            ds.Modality = "OT"
            ds.Rows = ds.Columns = 32
            ds.SamplesPerPixel = 1
            ds.PhotometricInterpretation = "MONOCHROME2"
            ds.BitsAllocated = ds.BitsStored = 16
            ds.HighBit = 15
            ds.PixelRepresentation = 0
            ds.PixelData = np.arange(1024, dtype="<u2").reshape(32, 32).tobytes()
            ds.save_as(path, enforce_file_format=True)
            inbreast.validate_header(ds)
            with self.assertRaises(ValueError):
                source_header(path)
            self.assertEqual(inbreast.decode(path).shape, (32, 32))

    def test_shared_display_transform_preserves_padding_and_photometric_direction(self):
        raw = np.zeros((32, 32), np.uint16)
        raw[4:16, 4:16], raw[4:16, 16:28] = 10, 20
        raw[16:28, 4:16], raw[16:28, 16:28] = 30, 40
        ds = Dataset()
        ds.file_meta = FileMetaDataset()
        ds.file_meta.TransferSyntaxUID = ExplicitVRLittleEndian
        ds.Rows = ds.Columns = 32
        ds.SamplesPerPixel = 1
        ds.BitsAllocated = ds.BitsStored = 16
        ds.HighBit = 15
        ds.PixelRepresentation = 0
        ds.PixelData = raw.astype("<u2").tobytes()
        ds.PixelPaddingValue = 0
        ds.PhotometricInterpretation = "MONOCHROME2"
        a = display_dataset(ds)
        ds.PhotometricInterpretation = "MONOCHROME1"
        b = display_dataset(ds)
        self.assertEqual((int(a[5, 5]), int(a[20, 20])), (0, 255))
        self.assertEqual((int(b[5, 5]), int(b[20, 20])), (255, 0))
        self.assertTrue((a[raw == 0] == 0).all())
        self.assertTrue((b[raw == 0] == 0).all())
