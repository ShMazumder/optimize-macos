import io
import json
import unittest
from contextlib import redirect_stdout
from unittest.mock import patch

from mac_opt.cli import run_bridge_audit, run_clean_ids, run_compress_ids
from mac_opt.models import CleanableCategory, CleanableItem, DiskStats, RiskLevel


class TestCLIBridge(unittest.TestCase):
    def test_audit_json(self):
        stats = DiskStats(total_bytes=1000, free_bytes=600, used_bytes=400)
        items = [
            CleanableItem("c1", "Cache", "d", "/tmp/c1", CleanableCategory.QUICK_CLEAN, RiskLevel.SAFE, 200),
        ]
        buf = io.StringIO()
        with patch("mac_opt.cli.get_disk_stats", return_value=stats), \
             patch("mac_opt.cli.scan_all_items", return_value=items), \
             redirect_stdout(buf):
            code = run_bridge_audit(as_json=True)
        self.assertEqual(code, 0)
        data = json.loads(buf.getvalue())
        self.assertEqual(data["summary"]["item_count"], 1)
        self.assertEqual(data["items"][0]["id"], "c1")

    def test_clean_ids_dry_run_and_missing(self):
        items = [
            CleanableItem("c1", "Cache", "d", "/tmp/c1", CleanableCategory.QUICK_CLEAN, RiskLevel.SAFE, 256),
        ]
        buf = io.StringIO()
        with patch("mac_opt.cli.scan_all_items", return_value=items), \
             patch("mac_opt.cli.clean_items", return_value=(256, ["[DRY-RUN] Would clean 'Cache' (256.0 B)"])) as mock_clean, \
             redirect_stdout(buf):
            code = run_clean_ids("c1,missing", dry_run=True, as_json=True)
        self.assertEqual(code, 1)
        mock_clean.assert_called_once()
        data = json.loads(buf.getvalue())
        self.assertEqual(data["freed_bytes"], 256)
        self.assertTrue(data["has_errors"])
        self.assertTrue(any("missing" in line for line in data["logs"]))

    def test_compress_ids_filters_compressible(self):
        items = [
            CleanableItem(
                "f1", "dump.sql", "d", "/tmp/dump.sql",
                CleanableCategory.LARGE_FILES, RiskLevel.REVIEW, 1000, details={"compressible": True},
            ),
            CleanableItem(
                "f2", "video.mp4", "d", "/tmp/video.mp4",
                CleanableCategory.LARGE_FILES, RiskLevel.REVIEW, 5000, details={"compressible": False},
            ),
        ]
        buf = io.StringIO()
        with patch("mac_opt.cli.scan_all_items", return_value=items), \
             patch("mac_opt.cli.compress_items", return_value=(700, ["Compressed dump.sql"])) as mock_comp, \
             redirect_stdout(buf):
            code = run_compress_ids("f1,f2", as_json=True)
        self.assertEqual(code, 0)
        self.assertEqual([i.id for i in mock_comp.call_args.args[0]], ["f1"])
        data = json.loads(buf.getvalue())
        self.assertEqual(data["freed_bytes"], 700)
        self.assertFalse(data["has_errors"])
        self.assertTrue(any("non-compressible" in line for line in data["logs"]))


if __name__ == "__main__":
    unittest.main()
