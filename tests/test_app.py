import threading
import unittest
from unittest.mock import patch

from mac_opt.app import MacStorageOptimizerApp
from mac_opt.models import CleanableCategory, CleanableItem, DiskStats, RiskLevel
from mac_opt.widgets.confirm_modal import CleanResultModal, ConfirmCleanModal


class TestApp(unittest.IsolatedAsyncioTestCase):
    async def test_select_safe_only_selects_safe_nonzero_items(self):
        quick = [
            CleanableItem("q_safe", "Safe", "d", "/tmp/a", CleanableCategory.QUICK_CLEAN, RiskLevel.SAFE, 100),
            CleanableItem("q_zero", "Zero", "d", "/tmp/b", CleanableCategory.QUICK_CLEAN, RiskLevel.SAFE, 0),
        ]
        dev = [
            CleanableItem("d_rev", "Runtime", "d", "/tmp/c", CleanableCategory.DEVELOPER, RiskLevel.REVIEW, 5000),
            CleanableItem("d_caut", "Danger", "d", "/tmp/d", CleanableCategory.DEVELOPER, RiskLevel.CAUTION, 9000),
        ]
        chrome = [
            CleanableItem("c_rev", "Profile", "d", "/tmp/e", CleanableCategory.CHROME_PROFILES, RiskLevel.REVIEW, 2000),
        ]
        with patch("mac_opt.app.get_disk_stats", return_value=DiskStats(1000, 500, 500)), \
             patch("mac_opt.app.scan_quick_caches", return_value=quick), \
             patch("mac_opt.app.scan_developer_tools", return_value=dev), \
             patch("mac_opt.app.scan_docker", return_value=[]), \
             patch("mac_opt.app.scan_orphaned_node_modules", return_value=[]), \
             patch("mac_opt.app.scan_chrome_profiles", return_value=chrome), \
             patch("mac_opt.app.scan_ai_and_ides", return_value=[]), \
             patch("mac_opt.app.scan_large_files", return_value=[]):
            app = MacStorageOptimizerApp()
            async with app.run_test() as pilot:
                await app.workers.wait_for_complete()
                await pilot.pause()
                app.query_one("#list_chrome").select("c_rev")
                await pilot.pause()
                self.assertTrue(app.items_by_id["c_rev"].selected)

                app.action_select_all_safe()
                await pilot.pause()

                self.assertTrue(app.items_by_id["q_safe"].selected)
                self.assertFalse(app.items_by_id["q_zero"].selected)
                self.assertFalse(app.items_by_id["d_rev"].selected)
                self.assertFalse(app.items_by_id["d_caut"].selected)
                self.assertFalse(app.items_by_id["c_rev"].selected)

    async def test_workers_run_off_main_thread_and_show_result_modal(self):
        main_tid = threading.get_ident()
        tids = {}

        def fake_scan():
            tids["scan"] = threading.get_ident()
            return [
                CleanableItem(f"q_{i}", f"Cache [{i}]", "d", f"/tmp/{i}", CleanableCategory.QUICK_CLEAN, RiskLevel.SAFE, 100)
                for i in range(12)
            ]

        def fake_clean(items, dry_run=False):
            tids["clean"] = threading.get_ident()
            return (1200, ["Cleaned Cache [0]", "Error cleaning [1]: boom"])

        with patch("mac_opt.app.get_disk_stats", return_value=DiskStats(1000, 500, 500)), \
             patch("mac_opt.app.scan_quick_caches", side_effect=fake_scan), \
             patch("mac_opt.app.scan_developer_tools", return_value=[]), \
             patch("mac_opt.app.scan_docker", return_value=[]), \
             patch("mac_opt.app.scan_orphaned_node_modules", return_value=[]), \
             patch("mac_opt.app.scan_chrome_profiles", return_value=[]), \
             patch("mac_opt.app.scan_ai_and_ides", return_value=[]), \
             patch("mac_opt.app.scan_large_files", return_value=[]), \
             patch("mac_opt.app.clean_items", side_effect=fake_clean):
            app = MacStorageOptimizerApp()
            async with app.run_test(size=(80, 24)) as pilot:
                await app.workers.wait_for_complete()
                await pilot.pause()
                self.assertNotEqual(tids["scan"], main_tid)
                app.action_dry_run()
                await pilot.pause()
                self.assertIsInstance(app.screen, ConfirmCleanModal)
                self.assertIn("Cache [11]", str(app.screen.query_one("#modal_list").content))
                await pilot.click("#btn_confirm")
                await app.workers.wait_for_complete()
                await pilot.pause()
                self.assertNotEqual(tids["clean"], main_tid)
                self.assertIsInstance(app.screen, CleanResultModal)
                self.assertIn("boom", str(app.screen.query_one("#modal_list").content))
                await pilot.click("#btn_close")
                await pilot.pause()
                self.assertFalse(app._is_busy)


if __name__ == "__main__":
    unittest.main()
