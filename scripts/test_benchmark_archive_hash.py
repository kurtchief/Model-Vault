import hashlib
import tempfile
import unittest
from pathlib import Path

from benchmark_archive_hash import benchmark_path, hash_file


class ArchiveHashBenchmarkTests(unittest.TestCase):
    def test_hash_is_stable_across_read_buffer_sizes(self):
        content = bytes(range(256)) * 4096
        with tempfile.TemporaryDirectory() as directory:
            archive = Path(directory) / "sample.zip"
            archive.write_bytes(content)

            results = benchmark_path(archive, [1024, 65536], 2)

        self.assertEqual([result["sha256"] for result in results], [
            hashlib.sha256(content).hexdigest(),
            hashlib.sha256(content).hexdigest(),
        ])
        self.assertEqual([result["size_bytes"] for result in results], [
            len(content),
            len(content),
        ])
        self.assertEqual([result["repeats"] for result in results], [2, 2])

    def test_hash_file_rejects_nonpositive_chunk_size(self):
        with tempfile.TemporaryDirectory() as directory:
            archive = Path(directory) / "sample.zip"
            archive.write_bytes(b"archive")
            with self.assertRaisesRegex(ValueError, "chunk size"):
                hash_file(archive, 0)


if __name__ == "__main__":
    unittest.main()
