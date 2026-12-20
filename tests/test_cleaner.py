import os
import subprocess
import tempfile
import unittest
from unittest.mock import MagicMock, patch

from mac_opt.cleaner import clean_items
from mac_opt.models import CleanableCategory, CleanableItem, RiskLevel
from mac_opt.utils import get_path_size


class TestCleaner(unittest.TestCase):
    def _make_item(self, path, size=0, selected=True, custom_action=None, empty_contents=False, details=None):
        return CleanableItem(
            id="test_item",
            title="Test Item",
            description="desc",
            path=path,
            category=CleanableCategory.QUICK_CLEAN,
            risk=RiskLevel.SAFE,
            size_bytes=size,
            selected=selected,
            custom_action=custom_action,
            empty_contents=empty_contents,
            details=details or {},
        )

    def test_unselected_item_skipped(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = os.path.join(tmp, "keep.bin")
            with open(path, "wb") as f:
                f.write(b"x" * 100)
            freed, logs = clean_items([self._make_item(path, size=100, selected=False)])
            self.assertEqual(freed, 0)
            self.assertEqual(logs, [])
            self.assertTrue(os.path.exists(path))

    def test_dry_run_does_not_delete(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = os.path.join(tmp, "file.bin")
            with open(path, "wb") as f:
                f.write(b"x" * 1024)
            freed, logs = clean_items([self._make_item(path, size=2048)], dry_run=True)
            self.assertEqual(freed, 2048)
            self.assertTrue(os.path.exists(path))
            self.assertIn("[DRY-RUN]", logs[0])

    def test_real_delete_reports_actual_bytes(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = os.path.join(tmp, "file.bin")
            with open(path, "wb") as f:
                f.write(b"x" * 1024)
            expected = get_path_size(path)
            freed, logs = clean_items([self._make_item(path, size=999999)], dry_run=False)
            self.assertEqual(freed, expected)
            self.assertGreater(freed, 0)
            self.assertFalse(os.path.exists(path))
            self.assertIn("Cleaned Test Item", logs[0])

    def test_empty_contents_preserves_root_and_skips_symlinks(self):
        with tempfile.TemporaryDirectory() as tmp:
            target = os.path.join(tmp, "arbitrary_name")
            os.makedirs(os.path.join(target, "sub"))
            with open(os.path.join(target, "a.txt"), "wb") as f:
                f.write(b"hello")
            with open(os.path.join(target, "sub", "b.txt"), "wb") as f:
                f.write(b"world")
            outside = os.path.join(tmp, "outside.txt")
            with open(outside, "wb") as f:
                f.write(b"keep")
            link = os.path.join(target, "link")
            os.symlink(outside, link)

            expected = get_path_size(target)
            item = self._make_item(target, size=10, empty_contents=True)
            freed, _ = clean_items([item])
            self.assertEqual(freed, expected)
            self.assertGreater(freed, 0)
            self.assertTrue(os.path.isdir(target))
            self.assertTrue(os.path.islink(link))
            self.assertTrue(os.path.exists(outside))
            self.assertFalse(os.path.exists(os.path.join(target, "a.txt")))
            self.assertFalse(os.path.exists(os.path.join(target, "sub")))

    def test_basename_does_not_prevent_root_delete(self):
        with tempfile.TemporaryDirectory() as tmp:
            logs_dir = os.path.join(tmp, "Logs")
            os.makedirs(logs_dir)
            item = self._make_item(logs_dir, empty_contents=False)
            clean_items([item])
            self.assertFalse(os.path.exists(logs_dir))

    def test_failing_subprocess_reports_zero_freed(self):
        with tempfile.TemporaryDirectory() as tmp:
            brew_dir = os.path.join(tmp, "brew")
            os.makedirs(brew_dir)
            with open(os.path.join(brew_dir, "bottle"), "wb") as f:
                f.write(b"y" * 512)
            item = self._make_item(brew_dir, size=50000, custom_action="brew")
            with patch(
                "mac_opt.cleaner.subprocess.run",
                return_value=MagicMock(returncode=1, stderr="brew failed", stdout=""),
            ):
                freed, logs = clean_items([item])
                self.assertEqual(freed, 0)
                self.assertIn("Error cleaning Homebrew cache: brew failed", logs[0])

    def test_missing_binary_and_timeout_handled(self):
        with tempfile.TemporaryDirectory() as tmp:
            with patch(
                "mac_opt.cleaner.subprocess.run",
                side_effect=FileNotFoundError(2, "No such file", "uv"),
            ):
                freed, logs = clean_items([self._make_item(tmp, size=512, custom_action="uv")])
                self.assertEqual(freed, 0)
                self.assertIn("command not found", logs[0])

            with patch(
                "mac_opt.cleaner.subprocess.run",
                side_effect=subprocess.TimeoutExpired(["npm"], 30),
            ):
                freed, logs = clean_items([self._make_item(tmp, size=512, custom_action="npm")])
                self.assertEqual(freed, 0)
                self.assertIn("timed out", logs[0])

    def test_simctl_runtime_missing_id(self):
        item = self._make_item("/nonexistent", size=1024, custom_action="simctl_runtime", details={})
        freed, logs = clean_items([item])
        self.assertEqual(freed, 0)
        self.assertIn("missing runtime_id", logs[0])


if __name__ == "__main__":
    unittest.main()
