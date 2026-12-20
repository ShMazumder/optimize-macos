import os
import tempfile
import unittest

from mac_opt.utils import get_path_size


class TestUtils(unittest.TestCase):
    def test_missing_and_symlink_return_zero(self):
        with tempfile.TemporaryDirectory() as tmp:
            self.assertEqual(get_path_size(os.path.join(tmp, "missing")), 0)
            target = os.path.join(tmp, "real.bin")
            with open(target, "wb") as f:
                f.write(b"x" * 4096)
            link = os.path.join(tmp, "link.bin")
            os.symlink(target, link)
            self.assertEqual(get_path_size(link), 0)

    def test_sparse_file_uses_allocated_blocks(self):
        with tempfile.TemporaryDirectory() as tmp:
            sparse = os.path.join(tmp, "sparse.raw")
            with open(sparse, "wb") as f:
                f.truncate(10 * 1024 * 1024)
            actual = get_path_size(sparse)
            self.assertLess(actual, 10 * 1024 * 1024)

    def test_directory_sums_allocated_bytes(self):
        with tempfile.TemporaryDirectory() as tmp:
            sub = os.path.join(tmp, "sub")
            os.makedirs(sub)
            for p in (os.path.join(tmp, "a"), os.path.join(sub, "b")):
                with open(p, "wb") as f:
                    f.write(b"data")
            self.assertGreater(get_path_size(tmp), 0)


if __name__ == "__main__":
    unittest.main()
