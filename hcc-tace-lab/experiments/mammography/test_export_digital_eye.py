from pathlib import Path
import tempfile
import unittest


class ModelPreparationTests(unittest.TestCase):
    def test_unknown_checkpoint_is_rejected_before_deserialization(self):
        from experiments.mammography.export_digital_eye import verify_checkpoint
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "untrusted.pt"
            path.write_bytes(b"not a PyTorch checkpoint")
            with self.assertRaisesRegex(ValueError, "not the pinned official"):
                verify_checkpoint(path)
