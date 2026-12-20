import io
import json
import os
import tempfile
import unittest
from contextlib import redirect_stdout
from unittest.mock import patch

from mac_opt.app import main, run_audit_cli
from mac_opt.models import CleanableCategory, CleanableItem, DiskStats, RiskLevel
from mac_opt.report import render_audit_json, render_audit_markdown


class TestReport(unittest.TestCase):
    def setUp(self):
        self.stats = DiskStats(total_bytes=1000, free_bytes=400, used_bytes=600)
        self.items = [
            CleanableItem("a", "Safe | Cache", "desc", "/tmp/a", CleanableCategory.QUICK_CLEAN, RiskLevel.SAFE, 200),
            CleanableItem("b", "Profile", "desc", "/tmp/b", CleanableCategory.CHROME_PROFILES, RiskLevel.REVIEW, 500),
        ]

    def test_render_json(self):
        data = json.loads(render_audit_json(self.stats, self.items))
        self.assertEqual(data["disk"]["percent_used"], 60.0)
        self.assertEqual(data["summary"]["item_count"], 2)
        self.assertEqual(data["summary"]["total_reclaimable_bytes"], 700)
        self.assertEqual(data["summary"]["safe_reclaimable_bytes"], 200)

    def test_render_markdown_escapes_pipes(self):
        md = render_audit_markdown(self.stats, self.items)
        self.assertIn("# mac-opt Storage Audit Report", md)
        self.assertIn("Safe \\| Cache", md)
        self.assertLess(md.index("Profile"), md.index("Safe \\| Cache"))

    def test_run_audit_cli_writes_file(self):
        with tempfile.TemporaryDirectory() as tmp:
            out = os.path.join(tmp, "nested", "report.json")
            buf = io.StringIO()
            with patch("mac_opt.app.load_ignore_paths", return_value=[]), \
                 patch("mac_opt.app.get_disk_stats", return_value=self.stats), \
                 patch("mac_opt.app.scan_quick_caches", return_value=[self.items[0]]), \
                 patch("mac_opt.app.scan_developer_tools", return_value=[]), \
                 patch("mac_opt.app.scan_docker", return_value=[]), \
                 patch("mac_opt.app.scan_orphaned_node_modules", return_value=[]), \
                 patch("mac_opt.app.scan_chrome_profiles", return_value=[]), \
                 patch("mac_opt.app.scan_ai_and_ides", return_value=[]), \
                 patch("mac_opt.app.scan_large_files", return_value=[]), \
                 redirect_stdout(buf):
                code = run_audit_cli(as_json=True, output_path=out)
            self.assertEqual(code, 0)
            self.assertTrue(os.path.exists(out))
            with open(out, "r", encoding="utf-8") as f:
                data = json.load(f)
            self.assertEqual(data["summary"]["item_count"], 1)

    def test_main_rejects_invalid_flag_combos(self):
        with patch("sys.argv", ["mac-opt", "--json"]):
            with self.assertRaises(SystemExit) as ctx:
                main()
            self.assertEqual(ctx.exception.code, 2)
        with patch("sys.argv", ["mac-opt", "--audit", "--clean-safe"]):
            with self.assertRaises(SystemExit) as ctx:
                main()
            self.assertEqual(ctx.exception.code, 2)


if __name__ == "__main__":
    unittest.main()
