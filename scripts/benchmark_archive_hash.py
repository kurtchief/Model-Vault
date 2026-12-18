#!/usr/bin/env python3
"""Measure streaming SHA-256 throughput for local or network archive files."""

from __future__ import annotations

import argparse
import hashlib
import json
import statistics
import sys
import time
from pathlib import Path


def positive_int(value: str) -> int:
    number = int(value)
    if number <= 0:
        raise argparse.ArgumentTypeError("must be greater than zero")
    return number


def file_identity(path: Path) -> tuple[int, int]:
    metadata = path.stat()
    return metadata.st_size, metadata.st_mtime_ns


def hash_file(path: Path, chunk_size: int) -> tuple[str, int, float]:
    if chunk_size <= 0:
        raise ValueError("chunk size must be greater than zero")

    before = file_identity(path)
    digest = hashlib.sha256()
    byte_count = 0
    started = time.perf_counter()
    with path.open("rb", buffering=0) as archive:
        while chunk := archive.read(chunk_size):
            digest.update(chunk)
            byte_count += len(chunk)
    elapsed = time.perf_counter() - started

    if file_identity(path) != before or byte_count != before[0]:
        raise RuntimeError("file metadata changed during hashing")
    return digest.hexdigest(), byte_count, elapsed


def benchmark_path(
    path: Path, chunk_sizes: list[int], repeats: int
) -> list[dict[str, object]]:
    results: list[dict[str, object]] = []
    expected_digest: str | None = None
    expected_size: int | None = None

    for chunk_size in chunk_sizes:
        run_times: list[float] = []
        for _ in range(repeats):
            digest, byte_count, elapsed = hash_file(path, chunk_size)
            if expected_digest is None:
                expected_digest = digest
                expected_size = byte_count
            elif digest != expected_digest or byte_count != expected_size:
                raise RuntimeError("content changed or digest mismatch between runs")
            run_times.append(elapsed)

        median_seconds = statistics.median(run_times)
        results.append(
            {
                "file": path.name,
                "size_bytes": expected_size,
                "sha256": expected_digest,
                "chunk_size_bytes": chunk_size,
                "repeats": repeats,
                "median_seconds": round(median_seconds, 6),
                "mib_per_second": round(
                    (expected_size or 0) / 1048576 / median_seconds, 2
                ),
                "runs_seconds": [round(seconds, 6) for seconds in run_times],
            }
        )
    return results


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "paths",
        nargs="+",
        type=Path,
        help="archive files to read without modifying",
    )
    parser.add_argument(
        "--chunk-sizes",
        type=positive_int,
        nargs="+",
        default=[65536, 1048576, 4194304],
        help="read-buffer sizes in bytes (default: 65536 1048576 4194304)",
    )
    parser.add_argument(
        "--repeats",
        type=positive_int,
        default=3,
        help="hash repetitions per chunk size (default: 3)",
    )
    return parser.parse_args()


def main() -> int:
    args = parse_args()
    for path in args.paths:
        try:
            for result in benchmark_path(path, args.chunk_sizes, args.repeats):
                print(json.dumps(result, ensure_ascii=True))
        except (OSError, RuntimeError, ValueError) as error:
            print(f"{path.name}: {error}", file=sys.stderr)
            return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
