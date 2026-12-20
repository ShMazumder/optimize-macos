import os
import tempfile
import unittest
from unittest.mock import MagicMock, patch

from mac_opt.cleaner import clean_items
from mac_opt.models import CleanableCategory, CleanableItem, RiskLevel
from mac_opt.scanners.docker import parse_docker_size, scan_docker


class TestDocker(unittest.TestCase):
    def test_parse_docker_size(self):
        self.assertEqual(parse_docker_size("0B"), 0)
        self.assertEqual(parse_docker_size("2.5GB (50%)"), 2_500_000_000)
        self.assertEqual(parse_docker_size("10KiB"), 10240)
        self.assertEqual(parse_docker_size("invalid"), 0)

    def test_scan_docker_handles_missing_binary(self):
        with tempfile.TemporaryDirectory() as home, \
             patch.dict(os.environ, {"HOME": home}), \
             patch("mac_opt.scanners.docker.subprocess.run", side_effect=FileNotFoundError):
            self.assertEqual(scan_docker(), [])

    def test_scan_docker_parses_df_and_vm_disk(self):
        df_output = "\n".join([
            '{"Type":"Images","TotalCount":"5","Reclaimable":"1.5GB (60%)"}',
            '{"Type":"Containers","TotalCount":"2","Reclaimable":"200MB (100%)"}',
            '{"Type":"Build Cache","TotalCount":"10","Reclaimable":"0B"}',
        ])
        with tempfile.TemporaryDirectory() as home:
            vm_dir = os.path.join(
                home, "Library", "Containers", "com.docker.docker", "Data", "vms", "0", "data"
            )
            os.makedirs(vm_dir)
            with open(os.path.join(vm_dir, "Docker.raw"), "wb") as f:
                f.write(b"x" * 1024)

            with patch.dict(os.environ, {"HOME": home}), \
                 patch(
                     "mac_opt.scanners.docker.subprocess.run",
                     return_value=MagicMock(returncode=0, stdout=df_output),
                 ):
                items = scan_docker()

        by_id = {i.id: i for i in items}
        self.assertEqual(set(by_id.keys()), {"docker_vm_disk", "docker_dangling_images", "docker_stopped_containers"})
        self.assertEqual(by_id["docker_vm_disk"].risk, RiskLevel.REVIEW)
        self.assertFalse(by_id["docker_vm_disk"].selected)
        self.assertEqual(by_id["docker_dangling_images"].risk, RiskLevel.SAFE)
        self.assertEqual(by_id["docker_dangling_images"].size_bytes, 1_500_000_000)
        self.assertEqual(by_id["docker_stopped_containers"].risk, RiskLevel.REVIEW)

    def test_clean_docker_prune_and_vm_info_guard(self):
        img = CleanableItem(
            "d1", "Docker Dangling Images", "d", "docker",
            CleanableCategory.DEVELOPER, RiskLevel.SAFE, 1_500_000_000,
            selected=True, custom_action="docker_image_prune",
        )
        vm = CleanableItem(
            "d2", "Docker.raw", "d", "/fake/Docker.raw",
            CleanableCategory.DEVELOPER, RiskLevel.REVIEW, 10_000,
            selected=True, custom_action="docker_vm_info",
        )
        with patch(
            "mac_opt.cleaner.subprocess.run",
            return_value=MagicMock(returncode=0, stdout="Total reclaimed space: 1.2GB\n", stderr=""),
        ):
            freed, logs = clean_items([img, vm])

        self.assertEqual(freed, 1_200_000_000)
        self.assertIn("Skipped Docker.raw", logs[1])


if __name__ == "__main__":
    unittest.main()
