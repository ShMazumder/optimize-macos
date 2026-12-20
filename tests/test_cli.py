import io
import unittest
from contextlib import redirect_stdout
from unittest.mock import patch

from mac_opt.app import main, run_clean_safe_cli
from mac_opt.models import CleanableCategory, CleanableItem, RiskLevel


def _sample_items():
    return (
        [
            CleanableItem("s1", "Safe Cache", "d", "/tmp/s1", CleanableCategory.QUICK_CLEAN, RiskLevel.SAFE, 1024),
            CleanableItem("s0", "Empty Cache", "d", "/tmp/s0", CleanableCategory.QUICK_CLEAN, RiskLevel.SAFE, 0),
        ],
        [CleanableItem("r1", "Sim Runtime", "d", "/tmp/r1", CleanableCategory.DEVELOPER, RiskLevel.REVIEW, 5000)],
        [CleanableItem("c1", "Chrome Profile", "d", "/tmp/c1", CleanableCategory.CHROME_PROFILES, RiskLevel.REVIEW, 2000)],
        [],
        [CleanableItem("x1", "Caution Item", "d", "/tmp/x1", CleanableCategory.LARGE_FILES, RiskLevel.CAUTION, 9000)],
    )


class TestCLI(unittest.TestCase):
    def _patch_scanners(self):
        quick, dev, chrome, ai, large = _sample_items()
        return (
            patch("mac_opt.app.scan_quick_caches", return_value=quick),
            patch("mac_opt.app.scan_developer_tools", return_value=dev),
            patch("mac_opt.app.scan_docker", return_value=[]),
            patch("mac_opt.app.scan_orphaned_node_modules", return_value=[]),
            patch("mac_opt.app.scan_chrome_profiles", return_value=chrome),
            patch("mac_opt.app.scan_ai_and_ides", return_value=ai),
            patch("mac_opt.app.scan_large_files", return_value=large),
        )

    def test_clean_safe_dry_run_filters_only_safe_nonzero(self):
        patches = self._patch_scanners()
        buf = io.StringIO()
        with patches[0], patches[1], patches[2], patches[3], patches[4], patches[5], patches[6], \
             patch("mac_opt.app.clean_items", return_value=(1024, ["[DRY-RUN] Would clean 'Safe Cache' (1.0 KB)"])) as mock_clean, \
             redirect_stdout(buf):
            code = run_clean_safe_cli(dry_run=True)

        self.assertEqual(code, 0)
        passed_items = mock_clean.call_args.args[0]
        self.assertEqual([i.id for i in passed_items], ["s1"])
        self.assertTrue(mock_clean.call_args.kwargs["dry_run"])
        self.assertIn("would reclaim 1.0 KB", buf.getvalue())

    def test_clean_safe_yes_returns_nonzero_on_error(self):
        patches = self._patch_scanners()
        buf = io.StringIO()
        with patches[0], patches[1], patches[2], patches[3], patches[4], patches[5], patches[6], \
             patch("mac_opt.app.clean_items", return_value=(0, ["Error cleaning Safe Cache: permission denied"])), \
             redirect_stdout(buf):
            code = run_clean_safe_cli(dry_run=False, assume_yes=True)

        self.assertEqual(code, 1)
        self.assertIn("permission denied", buf.getvalue())

    def test_clean_safe_non_interactive_requires_yes(self):
        patches = self._patch_scanners()
        buf = io.StringIO()
        with patches[0], patches[1], patches[2], patches[3], patches[4], patches[5], patches[6], \
             patch("mac_opt.app.sys.stdin.isatty", return_value=False), \
             patch("mac_opt.app.clean_items") as mock_clean, \
             redirect_stdout(buf):
            code = run_clean_safe_cli(dry_run=False, assume_yes=False)

        self.assertEqual(code, 1)
        mock_clean.assert_not_called()
        self.assertIn("non-interactive", buf.getvalue())

    def test_main_rejects_dry_run_without_clean_safe(self):
        with patch("sys.argv", ["mac-opt", "--dry-run"]):
            with self.assertRaises(SystemExit) as ctx:
                main()
            self.assertEqual(ctx.exception.code, 2)


if __name__ == "__main__":
    unittest.main()
