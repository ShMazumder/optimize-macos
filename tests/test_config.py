import json
import os
import tempfile
import unittest
from unittest.mock import patch

from mac_opt.cleaner import clean_items
from mac_opt.config import filter_ignored_items, is_path_ignored, load_ignore_paths
from mac_opt.models import CleanableCategory, CleanableItem, RiskLevel


class TestConfig(unittest.TestCase):
    def test_load_missing_and_malformed(self):
        with tempfile.TemporaryDirectory() as tmp:
            self.assertEqual(load_ignore_paths(os.path.join(tmp, "missing.json")), [])
            bad = os.path.join(tmp, "bad.json")
            with open(bad, "w", encoding="utf-8") as f:
                f.write("{invalid json")
            self.assertEqual(load_ignore_paths(bad), [])

    def test_filter_and_descendant_matching(self):
        with tempfile.TemporaryDirectory() as tmp:
            cfg = os.path.join(tmp, "ignore.json")
            protected = os.path.join(tmp, "keep_dir")
            with open(cfg, "w", encoding="utf-8") as f:
                json.dump({"paths": [protected, "", 123]}, f)

            ignored = load_ignore_paths(cfg)
            self.assertTrue(is_path_ignored(protected, ignored))
            self.assertTrue(is_path_ignored(os.path.join(protected, "sub", "file.bin"), ignored))
            self.assertFalse(is_path_ignored(os.path.join(tmp, "keep_dir_other"), ignored))
            self.assertFalse(is_path_ignored("docker", ignored))

            items = [
                CleanableItem("1", "Protected", "d", os.path.join(protected, "a"), CleanableCategory.LARGE_FILES, RiskLevel.REVIEW, 100),
                CleanableItem("2", "Allowed", "d", os.path.join(tmp, "ok"), CleanableCategory.QUICK_CLEAN, RiskLevel.SAFE, 100),
            ]
            self.assertEqual([i.id for i in filter_ignored_items(items, ignored)], ["2"])

    def test_cleaner_refuses_ignored_path(self):
        with tempfile.TemporaryDirectory() as tmp:
            protected = os.path.join(tmp, "important.txt")
            with open(protected, "wb") as f:
                f.write(b"never delete")
            item = CleanableItem(
                "p1", "Important", "d", protected,
                CleanableCategory.LARGE_FILES, RiskLevel.SAFE, 12, selected=True,
            )
            with patch("mac_opt.cleaner.load_ignore_paths", return_value=[protected]):
                freed, logs = clean_items([item], dry_run=False)
            self.assertEqual(freed, 0)
            self.assertTrue(os.path.exists(protected))
            self.assertIn("Skipped ignored path", logs[0])


if __name__ == "__main__":
    unittest.main()
