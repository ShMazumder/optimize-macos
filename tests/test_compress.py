import gzip
import os
import tempfile
import unittest
from unittest.mock import patch

from mac_opt.cleaner import compress_items
from mac_opt.models import CleanableCategory, CleanableItem, RiskLevel


class TestCompress(unittest.TestCase):
    def test_compresses_atomically_and_saves_space(self):
        with tempfile.TemporaryDirectory() as tmp:
            src = os.path.join(tmp, "dump.sql")
            payload = (b"INSERT INTO t VALUES (1, 'repeated text');\n") * 5000
            with open(src, "wb") as f:
                f.write(payload)

            item = CleanableItem(
                "f1", "dump.sql", "d", src,
                CleanableCategory.LARGE_FILES, RiskLevel.REVIEW, len(payload),
                selected=True, details={"compressible": True},
            )
            saved, logs = compress_items([item])
            gz_path = f"{src}.gz"
            self.assertFalse(os.path.exists(src))
            self.assertTrue(os.path.isfile(gz_path))
            self.assertGreater(saved, 0)
            self.assertIn("Compressed dump.sql", logs[0])
            with gzip.open(gz_path, "rb") as f:
                self.assertEqual(f.read(), payload)

    def test_refuses_overwrite_and_non_compressible(self):
        with tempfile.TemporaryDirectory() as tmp:
            src = os.path.join(tmp, "data.csv")
            with open(src, "wb") as f:
                f.write(b"a,b\n1,2\n")
            with open(f"{src}.gz", "wb") as f:
                f.write(b"existing")

            existing = CleanableItem(
                "f1", "data.csv", "d", src,
                CleanableCategory.LARGE_FILES, RiskLevel.REVIEW, 8,
                selected=True, details={"compressible": True},
            )
            mp4 = CleanableItem(
                "f2", "video.mp4", "d", os.path.join(tmp, "video.mp4"),
                CleanableCategory.LARGE_FILES, RiskLevel.REVIEW, 100,
                selected=True, details={"compressible": False},
            )
            saved, logs = compress_items([existing, mp4])
            self.assertEqual(saved, 0)
            self.assertTrue(os.path.exists(src))
            self.assertIn("already exists", logs[0])
            self.assertIn("non-compressible", logs[1])

    def test_skips_ignored_file(self):
        with tempfile.TemporaryDirectory() as tmp:
            src = os.path.join(tmp, "keep.log")
            with open(src, "wb") as f:
                f.write(b"log" * 100)
            item = CleanableItem(
                "f1", "keep.log", "d", src,
                CleanableCategory.LARGE_FILES, RiskLevel.REVIEW, 300,
                selected=True, details={"compressible": True},
            )
            with patch("mac_opt.cleaner.load_ignore_paths", return_value=[src]):
                saved, logs = compress_items([item])
            self.assertEqual(saved, 0)
            self.assertTrue(os.path.exists(src))
            self.assertIn("Skipped ignored path", logs[0])


if __name__ == "__main__":
    unittest.main()
