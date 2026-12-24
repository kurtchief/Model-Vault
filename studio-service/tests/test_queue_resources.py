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


def test_mesh_engine_timeout_is_configurable_and_bounded(tmp_path, monkeypatch):
    monkeypatch.setenv("MESHORY_ENGINE_TIMEOUT_SECONDS", "42")
    assert Queue(tmp_path / "configured").mesh_engine_timeout_seconds == 42

    monkeypatch.setenv("MESHORY_ENGINE_TIMEOUT_SECONDS", "3601")
    with pytest.raises(ValueError, match="between 1 and 3600"):
        Queue(tmp_path / "too-long")


def test_generation_and_background_removal_use_serial_provider_lane(tmp_path):
    class SyntheticGenerator:
        devices = [{"id": "cpu", "kind": "cpu"}, {"id": "cuda:0", "kind": "cuda"},
                   {"id": "cuda:1", "kind": "cuda"}]

    queue = Queue(tmp_path, generator=SyntheticGenerator())
    assert queue.resource_claims({"operation": "image_to_3d"}) == ("cpu",)
    assert queue.resource_claims({"operation": "image_to_3d", "device": "cuda:1"}) == ("cuda:1",)
    assert queue.resource_claims({"operation": "text_to_image"}) == ("provider", "cuda:0", "cuda:1")
    assert queue.resource_claims({"operation": "text_to_3d", "recipe": {"device": "cuda:0"}}) == (
        "cuda:0", "provider", "cuda:1")
    assert queue.resource_claims({"operation": "image_edit", "recipe": {"operation": "remove_background"}}) == (
        "provider", "cuda:0", "cuda:1")
    assert queue.resource_claims({"operation": "transform_stl"}) == ("cpu",)
    assert queue.resource_claims({"operation": "image_edit", "recipe": {"operation": "invert"}}) == (
        "cpu",)


def test_unavailable_gpu_request_does_not_claim_a_missing_worker(tmp_path):
    class CpuOnlyGenerator:
        devices = [{"id": "cpu", "kind": "cpu"}]

    queue = Queue(tmp_path, generator=CpuOnlyGenerator())
    assert queue.resource_claims({"operation": "image_to_3d", "device": "cuda:1"}) == ("cpu",)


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
        resources = queue.resource_claims(request)
        resource = resources[0]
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
            {"operation": "text_to_image", "sha256": "2" * 64},
            {"operation": "text_to_image", "sha256": "3" * 64},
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


def test_image_to_3d_uses_independent_single_job_lanes_per_gpu(tmp_path):
    class SyntheticGenerator:
        devices = [
            {"id": "cpu", "kind": "cpu"},
            {"id": "cuda:0", "kind": "cuda", "memory_bytes": 16 * 1024**3},
            {"id": "cuda:1", "kind": "cuda", "memory_bytes": 16 * 1024**3},
        ]

    queue = Queue(tmp_path, generator=SyntheticGenerator(), cpu_workers=2)
    queue.start()
    first_gpu_pair = threading.Barrier(2)
    overlap = threading.Event()
    lock = threading.Lock()
    seen_gpu = set()
    active = {"cuda:0": 0, "cuda:1": 0}
    maximum = {"cuda:0": 0, "cuda:1": 0}
    barrier_errors = []

    def execute(job_id, request):
        resources = queue.resource_claims(request)
        resource = resources[0]
        if resource.startswith("cuda:"):
            with lock:
                active[resource] += 1
                maximum[resource] = max(maximum[resource], active[resource])
                first_use = resource not in seen_gpu
                seen_gpu.add(resource)
            if first_use:
                try:
                    first_gpu_pair.wait(timeout=5)
                    overlap.set()
                    time.sleep(0.03)
                except threading.BrokenBarrierError:
                    barrier_errors.append(resource)
            else:
                time.sleep(0.01)

        with queue.connect() as db:
            db.execute("UPDATE jobs SET status='completed',progress=1,updated=? WHERE id=?",
                       (time.time(), job_id))
            queue.event(db, job_id, "completed")

        if resource.startswith("cuda:"):
            with lock:
                active[resource] -= 1

    queue.execute = execute
    try:
        requests = [
            {"operation": "image_to_3d", "device": "cuda:0", "sha256": "0" * 64},
            {"operation": "image_to_3d", "device": "cuda:1", "sha256": "1" * 64},
            {"operation": "image_to_3d", "device": "cuda:0", "sha256": "2" * 64},
            {"operation": "image_to_3d", "device": "cpu", "sha256": "3" * 64},
        ]
        jobs = [queue.create(request)["id"] for request in requests]
        deadline = time.monotonic() + 8
        completed = 0
        while time.monotonic() < deadline:
            with queue.connect() as db:
                completed = db.execute(
                    "SELECT COUNT(*) FROM jobs WHERE status='completed' AND id IN (?, ?, ?, ?)", jobs
                ).fetchone()[0]
            if completed == len(jobs):
                break
            time.sleep(0.01)

        assert completed == len(jobs)
        assert not barrier_errors
        assert overlap.is_set()
        assert maximum == {"cuda:0": 1, "cuda:1": 1}
        assert queue.worker_capacity() == {
            "cpu": {"limit": 2, "running": 0},
            "provider": {"limit": 1, "running": 0},
            "cuda:0": {"limit": 1, "running": 0},
            "cuda:1": {"limit": 1, "running": 0},
        }
    finally:
        queue.close()


def test_text_to_3d_reserves_its_gpu_and_shared_provider_together(tmp_path):
    class SyntheticGenerator:
        devices = [
            {"id": "cpu", "kind": "cpu"},
            {"id": "cuda:0", "kind": "cuda"},
            {"id": "cuda:1", "kind": "cuda"},
        ]

    queue = Queue(tmp_path, generator=SyntheticGenerator(), cpu_workers=2)
    queue.start()
    lock = threading.Lock()
    active_gpu = {"cuda:0": 0, "cuda:1": 0}
    maximum_gpu = {"cuda:0": 0, "cuda:1": 0}
    active_provider = 0
    maximum_provider = 0

    def execute(job_id, request):
        nonlocal active_provider, maximum_provider
        resources = queue.resource_claims(request)
        gpu = request.get("device", request.get("recipe", {}).get("device", "cpu"))
        with lock:
            if gpu.startswith("cuda:"):
                active_gpu[gpu] += 1
                maximum_gpu[gpu] = max(maximum_gpu[gpu], active_gpu[gpu])
            uses_provider = "provider" in resources
            if uses_provider:
                active_provider += 1
                maximum_provider = max(maximum_provider, active_provider)
        time.sleep(0.04)
        with queue.connect() as db:
            db.execute("UPDATE jobs SET status='completed',progress=1,updated=? WHERE id=?",
                       (time.time(), job_id))
            queue.event(db, job_id, "completed")
        with lock:
            if gpu.startswith("cuda:"):
                active_gpu[gpu] -= 1
            if uses_provider:
                active_provider -= 1

    queue.execute = execute
    try:
        requests = [
            {"operation": "text_to_3d", "recipe": {"device": "cuda:0"}, "sha256": "0" * 64},
            {"operation": "image_to_3d", "device": "cuda:0", "sha256": "1" * 64},
            {"operation": "text_to_3d", "recipe": {"device": "cuda:1"}, "sha256": "2" * 64},
        ]
        jobs = [queue.create(request)["id"] for request in requests]
        deadline = time.monotonic() + 8
        completed = 0
        while time.monotonic() < deadline:
            with queue.connect() as db:
                completed = db.execute(
                    "SELECT COUNT(*) FROM jobs WHERE status='completed' AND id IN (?, ?, ?)", jobs
                ).fetchone()[0]
            if completed == len(jobs):
                break
            time.sleep(0.01)

        assert completed == len(jobs)
        assert maximum_gpu == {"cuda:0": 1, "cuda:1": 1}
        assert maximum_provider == 1
    finally:
        queue.close()
