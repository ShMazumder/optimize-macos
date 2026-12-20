import unittest
from mac_opt.models import DiskStats, RiskLevel, format_bytes


class TestModels(unittest.TestCase):
    def test_format_bytes(self):
        self.assertEqual(format_bytes(0), "0 B")
        self.assertEqual(format_bytes(-10), "0 B")
        self.assertEqual(format_bytes(512), "512.0 B")
        self.assertEqual(format_bytes(1024), "1.0 KB")
        self.assertEqual(format_bytes(1024 ** 2), "1.0 MB")
        self.assertEqual(format_bytes(1024 ** 3), "1.0 GB")

    def test_disk_stats_percent(self):
        stats = DiskStats(total_bytes=1000, free_bytes=250, used_bytes=750)
        self.assertAlmostEqual(stats.percent_used, 75.0)
        empty = DiskStats(total_bytes=0, free_bytes=0, used_bytes=0)
        self.assertEqual(empty.percent_used, 0.0)

    def test_risk_badges(self):
        self.assertIn("SAFE", RiskLevel.SAFE.badge)
        self.assertIn("REVIEW", RiskLevel.REVIEW.badge)
        self.assertIn("CAUTION", RiskLevel.CAUTION.badge)


if __name__ == "__main__":
    unittest.main()
