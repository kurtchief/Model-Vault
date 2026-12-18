import sqlite3

import pytest

from meshory.maintenance import CompactionError, compact_database
from meshory.queue import Queue, ServiceLock


def _make_database(data_dir, rows=1200):
    database = data_dir / "jobs.sqlite3"
    connection = sqlite3.connect(database)
    connection.execute("CREATE TABLE sample (id INTEGER PRIMARY KEY, payload BLOB NOT NULL)")
    connection.executemany(
        "INSERT INTO sample(payload) VALUES(?)",
        [(bytes([index % 251]) * 4096,) for index in range(rows)],
    )
    connection.commit()
    connection.execute("DELETE FROM sample WHERE id % 3 != 0")
    connection.commit()
    connection.close()
    return database


def test_compaction_shrinks_database_and_preserves_artifacts(tmp_path):
    data_dir = tmp_path / "service-data"
    data_dir.mkdir()
    database = _make_database(data_dir)
    artifact_dir = data_dir / "artifacts"
    artifact_dir.mkdir()
    artifact = artifact_dir / "retained.bin"
    artifact.write_bytes(b"derived artifact remains")
    before = database.stat().st_size

    result = compact_database(data_dir)

    assert result["integrity"] == "ok"
    assert result["database_bytes_before"] == before
    assert result["database_bytes_after"] < before
    assert artifact.read_bytes() == b"derived artifact remains"
    with sqlite3.connect(database) as connection:
        assert connection.execute("SELECT COUNT(*) FROM sample").fetchone()[0] == 400
        assert connection.execute("PRAGMA integrity_check").fetchone()[0] == "ok"


def test_compaction_refuses_active_service(tmp_path):
    data_dir = tmp_path / "service-data"
    data_dir.mkdir()
    _make_database(data_dir, rows=3)
    queue = Queue(data_dir)
    queue.start()
    try:
        with pytest.raises(RuntimeError, match="Another Studio service"):
            compact_database(data_dir)
    finally:
        queue.close()

    assert compact_database(data_dir)["integrity"] == "ok"


def test_compaction_failure_releases_service_lock(tmp_path, monkeypatch):
    data_dir = tmp_path / "service-data"
    data_dir.mkdir()
    database = _make_database(data_dir, rows=20)
    original_connect = sqlite3.connect

    class VacuumFailure:
        def __init__(self, connection):
            self.connection = connection

        def execute(self, statement, *args):
            if statement.strip().upper() == "VACUUM":
                raise sqlite3.OperationalError("injected vacuum failure")
            return self.connection.execute(statement, *args)

        def close(self):
            self.connection.close()

    monkeypatch.setattr(
        "meshory.maintenance.sqlite3.connect",
        lambda *args, **kwargs: VacuumFailure(original_connect(*args, **kwargs)),
    )
    with pytest.raises(sqlite3.OperationalError, match="injected"):
        compact_database(data_dir)

    monkeypatch.setattr("meshory.maintenance.sqlite3.connect", original_connect)
    lock = ServiceLock(data_dir / "service.lock")
    lock.close()
    with sqlite3.connect(database) as connection:
        assert connection.execute("PRAGMA integrity_check").fetchone()[0] == "ok"


def test_compaction_requires_existing_database(tmp_path):
    data_dir = tmp_path / "empty"
    data_dir.mkdir()
    with pytest.raises(CompactionError, match="unavailable"):
        compact_database(data_dir)
