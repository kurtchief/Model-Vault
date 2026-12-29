"""Offline maintenance commands for a local Meshory service data directory."""

import argparse
import json
import sqlite3
from pathlib import Path

from .queue import ServiceLock


class CompactionError(RuntimeError):
    """Raised when the service database cannot be safely compacted."""


def compact_database(data_dir: Path) -> dict[str, int | str]:
    """Compact the service database while holding its exclusive process lock."""
    root = Path(data_dir)
    database = root / "jobs.sqlite3"
    if not root.is_dir() or not database.is_file():
        raise CompactionError("service data directory or database is unavailable")

    lock = ServiceLock(root / "service.lock")
    try:
        before_bytes = database.stat().st_size
        connection = sqlite3.connect(database, timeout=10)
        try:
            connection.execute("PRAGMA busy_timeout=10000")
            initial_integrity = connection.execute("PRAGMA integrity_check").fetchone()
            if not initial_integrity or initial_integrity[0] != "ok":
                raise CompactionError("database integrity check failed before compaction")

            checkpoint = connection.execute("PRAGMA wal_checkpoint(TRUNCATE)").fetchone()
            if (not checkpoint or checkpoint[0] != 0
                    or (checkpoint[1] >= 0 and checkpoint[2] != checkpoint[1])):
                raise CompactionError("database WAL checkpoint was busy")

            connection.execute("VACUUM")
            final_integrity = connection.execute("PRAGMA integrity_check").fetchone()
            if not final_integrity or final_integrity[0] != "ok":
                raise CompactionError("database integrity check failed after compaction")
        finally:
            connection.close()

        return {
            "database_bytes_before": before_bytes,
            "database_bytes_after": database.stat().st_size,
            "integrity": "ok",
        }
    finally:
        lock.close()


def main() -> int:
    parser = argparse.ArgumentParser(description="Offline Meshory service data maintenance")
    subparsers = parser.add_subparsers(dest="command", required=True)
    compact = subparsers.add_parser("compact", help="checkpoint and compact the SQLite job database")
    compact.add_argument("--data-dir", type=Path, required=True, help="service data directory")
    args = parser.parse_args()

    if args.command == "compact":
        try:
            print(json.dumps(compact_database(args.data_dir), sort_keys=True))
        except (CompactionError, OSError, sqlite3.Error, RuntimeError):
            print(json.dumps({"error": "compaction failed; confirm the service is stopped and the database is healthy"}))
            return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
