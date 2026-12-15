import hashlib
import struct
import threading
import time

import pytest
from fastapi.testclient import TestClient

from meshory.api import create_app
from meshory.mesh import Cancelled, process_stl
from meshory.queue import Queue

TOKEN = "test-token-" + "x" * 32
AUTH = {"Authorization": "Bearer " + TOKEN}


def stl(triangles=1):
    record = struct.pack("<12fH", 0, 0, 1, 0, 0, 0, 1, 0, 0, 0, 1, 0, 0)
    return b"test".ljust(80, b"\0") + struct.pack("<I", triangles) + record * triangles


def wait_for(client, job_id, statuses=("completed", "failed", "cancelled", "interrupted")):
    deadline = time.monotonic() + 15
    while time.monotonic() < deadline:
        job = client.get("/v1/jobs/" + job_id, headers=AUTH).json()
        if job["status"] in statuses:
            return job
        time.sleep(0.02)
    raise AssertionError("Job did not finish")


def upload(client, data):
    digest = hashlib.sha256(data).hexdigest()
    response = client.put("/v1/artifacts/" + digest, content=data, headers=AUTH)
    assert response.status_code == 201
    return digest


def test_authentication_and_validation(tmp_path):
    with pytest.raises(RuntimeError):
        create_app(tmp_path, "short")
    with TestClient(create_app(tmp_path, TOKEN)) as client:
        assert client.get("/v1/health").status_code == 401
        health = client.get("/v1/health", headers=AUTH).json()
        assert health["worker_ready"] and not health["generation_available"]
        assert client.put("/v1/artifacts/" + "0" * 64, content=b"wrong", headers=AUTH).status_code == 422
        assert client.get("/v1/artifacts/invalid", headers=AUTH).status_code == 422
        assert client.post("/v1/jobs", headers=AUTH, json={"operation": "analyze_stl", "sha256": "0" * 64}).status_code == 404
        digest = upload(client, stl())
        assert client.post("/v1/jobs", headers=AUTH, json={"operation": "analyze_stl", "sha256": digest, "scale": 2}).status_code == 422
        assert client.post("/v1/jobs", headers=AUTH, json={"operation": "transform_stl", "sha256": digest, "scale": -1}).status_code == 422
        assert client.post("/v1/jobs", headers=AUTH, json={"operation": "transform_stl", "sha256": digest, "extra": True}).status_code == 422


def test_transform_artifacts_and_provenance(tmp_path):
    with TestClient(create_app(tmp_path, TOKEN)) as client:
        original = stl()
        digest = upload(client, original)
        response = client.post("/v1/jobs", headers=AUTH, json={"operation": "transform_stl", "sha256": digest,
                                                              "scale": 2, "translation": [1, 2, 3]})
        assert response.status_code == 201
        job = wait_for(client, response.json()["id"])
        assert job["status"] == "completed"
        assert job["result"]["bounds_min"] == [1, 2, 3]
        assert job["result"]["bounds_max"] == [3, 4, 3]
        assert [e["message"] for e in job["events"]] == ["queued", "running", "completed"]
        output_hash = job["result"]["sha256"]
        result = client.get("/v1/artifacts/" + output_hash, headers=AUTH)
        assert hashlib.sha256(result.content).hexdigest() == output_hash
        assert client.get("/v1/artifacts/" + digest, headers=AUTH).content == original
        assert client.post("/v1/jobs/" + job["id"] + "/cancel", headers=AUTH).status_code == 409
        assert client.get("/v1/jobs?limit=1", headers=AUTH).json()["jobs"][0]["id"] == job["id"]
        assert client.get("/v1/jobs?limit=101", headers=AUTH).status_code == 422


def test_corrupted_artifact_is_rejected(tmp_path):
    with TestClient(create_app(tmp_path, TOKEN)) as client:
        digest = upload(client, stl())
        (tmp_path / "artifacts" / digest).write_bytes(stl(2))
        job_id = client.post("/v1/jobs", headers=AUTH, json={"operation": "analyze_stl", "sha256": digest}).json()["id"]
        job = wait_for(client, job_id)
        assert job["status"] == "failed" and "checksum" in job["error"]


def test_running_job_can_be_cancelled(tmp_path, monkeypatch):
    import meshory.queue as queue_module

    entered = threading.Event()

    def slow_process(source, destination, scale, translation, progress, cancelled):
        entered.set()
        deadline = time.monotonic() + 5
        while time.monotonic() < deadline:
            if cancelled():
                raise Cancelled()
            time.sleep(0.01)
        raise AssertionError("Cancellation was not received")

    monkeypatch.setattr(queue_module, "process_stl", slow_process)
    with TestClient(create_app(tmp_path, TOKEN)) as client:
        digest = upload(client, stl())
        job_id = client.post("/v1/jobs", headers=AUTH, json={"operation": "analyze_stl", "sha256": digest}).json()["id"]
        assert entered.wait(5)
        assert client.post("/v1/jobs/" + job_id + "/cancel", headers=AUTH).status_code == 200
        assert wait_for(client, job_id)["status"] == "cancelled"


def test_invalid_input_and_retry_are_durable(tmp_path):
    with TestClient(create_app(tmp_path, TOKEN)) as client:
        digest = upload(client, b"invalid")
        job_id = client.post("/v1/jobs", headers=AUTH, json={"operation": "analyze_stl", "sha256": digest}).json()["id"]
        assert wait_for(client, job_id)["status"] == "failed"
        retry_id = client.post("/v1/jobs/" + job_id + "/retry", headers=AUTH).json()["id"]
        assert wait_for(client, retry_id)["parent"] == job_id
    with TestClient(create_app(tmp_path, TOKEN)) as client:
        assert client.get("/v1/jobs/" + retry_id, headers=AUTH).json()["status"] == "failed"


def test_interrupted_jobs_resume_and_lock_is_exclusive(tmp_path):
    queue = Queue(tmp_path)
    queue.start()
    other = Queue(tmp_path)
    try:
        with pytest.raises(RuntimeError):
            other.start()
        job = queue.create({"operation": "analyze_stl", "sha256": "0" * 64, "scale": 1, "translation": [0, 0, 0]})
    finally:
        queue.close()
    with queue.connect() as db:
        db.execute("UPDATE jobs SET status='running' WHERE id=?", (job["id"],))
    with TestClient(create_app(tmp_path, TOKEN)) as client:
        assert client.get("/v1/jobs/" + job["id"], headers=AUTH).json()["status"] == "interrupted"
        assert client.post("/v1/jobs/" + job["id"] + "/resume", headers=AUTH).status_code == 200
        assert wait_for(client, job["id"])["status"] == "failed"


def test_mesh_bounds_degeneracy_and_cancel(tmp_path):
    source = tmp_path / "source"
    source.write_bytes(stl(2048))
    with pytest.raises(Cancelled):
        process_stl(source, tmp_path / "partial", 1, (0, 0, 0), lambda _: None, lambda: True)
    malformed = bytearray(stl())
    struct.pack_into("<f", malformed, 96, float("nan"))
    source.write_bytes(malformed)
    with pytest.raises(ValueError, match="non-finite"):
        process_stl(source, None, 1, (0, 0, 0), lambda _: None, lambda: False)
    source.write_bytes(b"\0" * 80 + struct.pack("<I", 1) + b"\0" * 50)
    result = process_stl(source, None, 1, (0, 0, 0), lambda _: None, lambda: False)
    assert result["degenerate_triangles"] == 1
