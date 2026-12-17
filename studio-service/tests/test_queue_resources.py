import threading
import time

import pytest

from meshory.queue import Queue


def test_cpu_worker_limit_is_configurable_but_bounded(tmp_path, monkeypatch):
    monkeypatch.setenv("MESHORY_CPU_WORKERS", "3")
    queue = Queue(tmp_path)
    assert queue.cpu_workers == 3

    monkeypatch.setenv("MESHORY_CPU_WORKERS", "0")
    with pytest.raises(ValueError, match="from 1 to 4"):
        Queue(tmp_path / "zero")

    monkeypatch.setenv("MESHORY_CPU_WORKERS", "5")
    with pytest.raises(ValueError, match="from 1 to 4"):
        Queue(tmp_path / "five")


def test_generation_and_background_removal_use_serial_provider_lane():
    assert Queue.resource_group({"operation": "image_to_3d"}) == "provider"
    assert Queue.resource_group({"operation": "text_to_image"}) == "provider"
    assert Queue.resource_group({"operation": "image_edit", "recipe": {"operation": "remove_background"}}) == "provider"
    assert Queue.resource_group({"operation": "transform_stl"}) == "cpu"
    assert Queue.resource_group({"operation": "image_edit", "recipe": {"operation": "invert"}}) == "cpu"


def test_cpu_jobs_run_in_parallel_with_a_serial_provider_lane(tmp_path):
    queue = Queue(tmp_path, cpu_workers=2)
    queue.start()
    cpu_pair = threading.Barrier(2)
    cpu_pair_running = threading.Event()
    provider_running = threading.Event()
    lock = threading.Lock()
    active = {"cpu": 0, "provider": 0}
    maximum = {"cpu": 0, "provider": 0}

    def execute(job_id, request):
        resource = queue.resource_group(request)
        with lock:
            active[resource] += 1
            maximum[resource] = max(maximum[resource], active[resource])
        try:
            if resource == "cpu":
                cpu_pair.wait(timeout=5)
                cpu_pair_running.set()
                assert provider_running.wait(5)
            else:
                provider_running.set()
                assert cpu_pair_running.wait(5)
                time.sleep(0.03)
            with queue.connect() as db:
                db.execute("UPDATE jobs SET status='completed',progress=1,updated=? WHERE id=?",
                           (time.time(), job_id))
                queue.event(db, job_id, "completed")
        finally:
            with lock:
                active[resource] -= 1

    queue.execute = execute
    try:
        requests = [
            {"operation": "analyze_stl", "sha256": "0" * 64},
            {"operation": "analyze_stl", "sha256": "1" * 64},
            {"operation": "image_to_3d", "sha256": "2" * 64},
            {"operation": "image_to_3d", "sha256": "3" * 64},
        ]
        jobs = [queue.create(request)["id"] for request in requests]
        deadline = time.monotonic() + 8
        while time.monotonic() < deadline:
            with queue.connect() as db:
                completed = db.execute(
                    "SELECT COUNT(*) FROM jobs WHERE status='completed' AND id IN (?, ?, ?, ?)", jobs
                ).fetchone()[0]
            if completed == len(jobs):
                break
            time.sleep(0.01)
        assert completed == len(jobs)
        assert maximum == {"cpu": 2, "provider": 1}
        assert queue.worker_capacity() == {
            "cpu": {"limit": 2, "running": 0},
            "provider": {"limit": 1, "running": 0},
        }
    finally:
        queue.close()
