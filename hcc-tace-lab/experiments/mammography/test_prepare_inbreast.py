from pathlib import Path
import tempfile
import unittest

from .prepare_inbreast import extract, safe_target


class ArchivePathTests(unittest.TestCase):
    def test_changed_archive_is_rejected_before_extraction(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            archive = root / "changed.zip"
            archive.write_bytes(b"explicitly synthetic untrusted archive")
            destination = root / "destination"
            with self.assertRaisesRegex(ValueError, "SHA256"):
                extract(archive, destination)
            self.assertFalse(destination.exists())

    def test_unsafe_paths_cannot_leave_the_data_directory(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            for name in ["../outside.dcm", "/outside.dcm", "C:/outside.dcm", "nested\\outside.dcm"]:
                with self.assertRaises(ValueError):
                    safe_target(root, name)
            self.assertEqual(safe_target(root, "AllDICOMs/test.dcm"), root.resolve()/"AllDICOMs"/"test.dcm")
