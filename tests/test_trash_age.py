import os
import tempfile
import time
import unittest
from unittest.mock import patch

from mac_opt.cleaner import clean_items
from mac_opt.models import CleanableCategory, CleanableItem, RiskLevel
from mac_opt.scanners.caches import scan_quick_caches


class TestTrashAge(unittest.TestCase):
    def test_trash_splits_old_and_recent_items(self):
        old_time = time.time() - (45 * 86400)
        with tempfile.TemporaryDirectory() as home:
            trash = os.path.join(home, ".Trash")
            os.makedirs(trash)
            old_file = os.path.join(trash, "old.zip")
            new_file = os.path.join(trash, "new.zip")
            with open(old_file, "wb") as f:
                f.write(b"a" * 4096)
            with open(new_file, "wb") as f:
                f.write(b"b" * 4096)
            os.utime(old_file, (old_time, old_time))

            with patch.dict(os.environ, {"HOME": home}):
                by_id = {i.id: i for i in scan_quick_caches()}

            self.assertIn("trash_older_30d", by_id)
            self.assertIn("trash_bin", by_id)
            self.assertEqual(by_id["trash_older_30d"].custom_action, "trash_older_than")
            self.assertEqual(by_id["trash_bin"].custom_action, "trash_newer_than")
            self.assertGreater(by_id["trash_older_30d"].size_bytes, 0)
            self.assertGreater(by_id["trash_bin"].size_bytes, 0)

    def test_cleaner_trash_older_than_preserves_recent_and_symlinks(self):
        old_time = time.time() - (45 * 86400)
        with tempfile.TemporaryDirectory() as tmp:
            trash = os.path.join(tmp, ".Trash")
            os.makedirs(trash)
            old_file = os.path.join(trash, "old.log")
            new_file = os.path.join(trash, "new.log")
            outside = os.path.join(tmp, "keep.txt")
            link = os.path.join(trash, "old_link")
            for p in (old_file, new_file, outside):
                with open(p, "wb") as f:
                    f.write(b"x" * 1024)
            os.symlink(outside, link)
            os.utime(old_file, (old_time, old_time))

            item = CleanableItem(
                "trash_older_30d", "Old Trash", "d", trash,
                CleanableCategory.QUICK_CLEAN, RiskLevel.SAFE, 1024,
                selected=True, custom_action="trash_older_than", details={"days": 30},
            )
            freed, logs = clean_items([item])
            self.assertGreater(freed, 0)
            self.assertFalse(os.path.exists(old_file))
            self.assertTrue(os.path.exists(new_file))
            self.assertTrue(os.path.islink(link))
            self.assertTrue(os.path.exists(outside))
            self.assertIn("Cleaned 1 item(s)", logs[0])


if __name__ == "__main__":
    unittest.main()
