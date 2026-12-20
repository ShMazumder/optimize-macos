import json
import os
import subprocess
import sys
import tempfile
import unittest
from unittest.mock import MagicMock, patch

from mac_opt.models import RiskLevel
from mac_opt.scanners.caches import scan_quick_caches
from mac_opt.scanners.chrome import scan_chrome_profiles
from mac_opt.scanners.developer import scan_developer_tools
from mac_opt.scanners.large_files import scan_large_files


class TestScanners(unittest.TestCase):
    def test_caches_empty_contents_flags(self):
        with patch("mac_opt.scanners.caches.get_path_size", return_value=1024), \
             patch("mac_opt.scanners.caches._trash_old_stats", return_value=(0, 0)):
            by_id = {item.id: item for item in scan_quick_caches()}
        self.assertTrue(by_id["cache_chrome_web"].empty_contents)
        self.assertTrue(by_id["trash_bin"].empty_contents)
        self.assertTrue(by_id["logs_user"].empty_contents)
        self.assertFalse(by_id["cache_pip"].empty_contents)
        self.assertTrue(all(item.risk == RiskLevel.SAFE for item in by_id.values()))

    def test_developer_no_shared_coresimulator_fallback(self):
        sample = (
            "== Runtimes ==\n"
            "-- iOS --\n"
            "iOS 18.6 (22G86) - 11111111-1111-1111-1111-111111111111 (Ready)\n"
            "iOS 17.5 (21F79) - 22222222-2222-2222-2222-222222222222 (Ready)\n"
        )
        called = []

        def fake_size(path):
            called.append(path)
            return 0

        with patch(
            "mac_opt.scanners.developer.subprocess.run",
            return_value=MagicMock(returncode=0, stdout=sample),
        ), patch("mac_opt.scanners.developer.get_path_size", side_effect=fake_size):
            items = scan_developer_tools()
            runtimes = [i for i in items if i.custom_action == "simctl_runtime"]
            self.assertEqual(len(runtimes), 2)
            self.assertTrue(all(r.size_bytes == 0 for r in runtimes))
            self.assertTrue(all(r.risk == RiskLevel.REVIEW for r in runtimes))
            self.assertTrue(all(not r.selected for r in runtimes))
            self.assertTrue(all("Size unavailable" in r.description for r in runtimes))
            self.assertNotIn("/Library/Developer/CoreSimulator", called)

    def test_large_files_deterministic_id_and_skips_symlinks(self):
        id1 = subprocess.check_output(
            [
                sys.executable,
                "-c",
                "from mac_opt.scanners.large_files import _stable_file_id; print(_stable_file_id('/a/b.zip'))",
            ],
            env={**os.environ, "PYTHONHASHSEED": "1"},
        ).decode().strip()
        id2 = subprocess.check_output(
            [
                sys.executable,
                "-c",
                "from mac_opt.scanners.large_files import _stable_file_id; print(_stable_file_id('/a/b.zip'))",
            ],
            env={**os.environ, "PYTHONHASHSEED": "99"},
        ).decode().strip()
        self.assertEqual(id1, id2)

        with tempfile.TemporaryDirectory() as home:
            dl = os.path.join(home, "Downloads")
            os.makedirs(dl)
            real = os.path.join(dl, "real.bin")
            with open(real, "wb") as f:
                f.write(b"a" * (2 * 1024 * 1024))
            os.symlink(real, os.path.join(dl, "link.bin"))
            with patch.dict(os.environ, {"HOME": home}):
                found = scan_large_files(min_size_mb=1)
                self.assertEqual([i.title for i in found], ["real.bin"])
                self.assertEqual(found[0].risk, RiskLevel.REVIEW)
                self.assertFalse(found[0].selected)

    def test_chrome_profiles_marked_review(self):
        with tempfile.TemporaryDirectory() as home:
            chrome_root = os.path.join(home, "Library", "Application Support", "Google", "Chrome")
            prof = os.path.join(chrome_root, "Default")
            os.makedirs(prof)
            with open(os.path.join(prof, "Cookies"), "wb") as f:
                f.write(b"c" * 256)
            with open(os.path.join(chrome_root, "Local State"), "w", encoding="utf-8") as f:
                json.dump(
                    {
                        "profile": {
                            "info_cache": {
                                "Default": {"name": "Work", "user_name": "dev@example.com"}
                            }
                        }
                    },
                    f,
                )
            with patch.dict(os.environ, {"HOME": home}):
                items = scan_chrome_profiles()
                self.assertEqual(len(items), 1)
                self.assertIn("Work (dev@example.com)", items[0].title)
                self.assertEqual(items[0].risk, RiskLevel.REVIEW)
                self.assertFalse(items[0].selected)


if __name__ == "__main__":
    unittest.main()
