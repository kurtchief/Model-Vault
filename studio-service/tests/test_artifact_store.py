import asyncio
import hashlib
import threading
from concurrent.futures import ThreadPoolExecutor

import pytest

from meshory.artifact_store import ArtifactQuotaError, ArtifactStore
from meshory.queue import Queue


def _chunks(data):
    async def iterator():
        yield data

    return iterator()


def test_upload_duplicate_fits_full_quota_and_unique_content_is_rejected(tmp_path):
    store = ArtifactStore(tmp_path, quota_bytes=4)
    first = b"mesh"
    digest = hashlib.sha256(first).hexdigest()

    assert asyncio.run(store.upload(digest, _chunks(first), max_bytes=16)) == len(first)
    assert asyncio.run(store.upload(digest, _chunks(first), max_bytes=16)) == len(first)
    with pytest.raises(ArtifactQuotaError):
        asyncio.run(store.upload(hashlib.sha256(b"new!").hexdigest(), _chunks(b"new!"), max_bytes=16))

    assert store.capacity() == {
        "used_bytes": 4,
        "reserved_bytes": 0,
        "max_bytes": 4,
        "available_bytes": 0,
    }
    assert sorted(path.name for path in tmp_path.iterdir()) == [digest]


def test_concurrent_upload_reservations_cannot_overcommit_quota(tmp_path):
    payloads = (b"parallel artifact", b"model-vault asset")
    assert len(payloads[0]) == len(payloads[1])
    barrier = threading.Barrier(2)
    store = ArtifactStore(tmp_path, quota_bytes=len(payloads[0]))

    async def upload_after_reserving(digest, data):
        async def chunks():
            barrier.wait(timeout=5)
            yield data

        return await store.upload(digest, chunks(), max_bytes=100)

    requests = [(hashlib.sha256(value).hexdigest(), value) for value in payloads]
    with ThreadPoolExecutor(max_workers=2) as executor:
        futures = [executor.submit(asyncio.run, upload_after_reserving(digest, data))
                   for digest, data in requests]
        results = []
        for future in futures:
            try:
                results.append(future.result(timeout=10))
            except ArtifactQuotaError:
                results.append(None)

    assert sorted(value is None for value in results) == [False, True]
    assert store.capacity()["used_bytes"] == len(payloads[0])
    assert store.capacity()["reserved_bytes"] == 0
    assert not list(tmp_path.glob("*.partial"))


def test_interrupted_upload_releases_reservation_and_partial_file(tmp_path):
    store = ArtifactStore(tmp_path, quota_bytes=100)

    async def interrupted_chunks():
        yield b"first chunk"
        raise OSError("synthetic interrupted stream")

    with pytest.raises(OSError, match="synthetic interrupted stream"):
        asyncio.run(store.upload("0" * 64, interrupted_chunks(), max_bytes=100))

    assert store.capacity()["used_bytes"] == 0
    assert store.capacity()["reserved_bytes"] == 0
    assert not list(tmp_path.iterdir())


def test_restart_removes_only_owned_orphan_temporaries(tmp_path):
    queue = Queue(tmp_path, artifact_quota_bytes=100)
    owned = queue.artifacts / ("a" * 32 + ".partial")
    unrelated = queue.artifacts / "keep-this.partial"
    owned.write_bytes(b"interrupted upload")
    unrelated.write_bytes(b"preserve")

    queue.start()
    try:
        assert not owned.exists()
        assert unrelated.read_bytes() == b"preserve"
        assert queue.artifact_store.capacity()["used_bytes"] == len(b"preserve")
    finally:
        queue.close()

