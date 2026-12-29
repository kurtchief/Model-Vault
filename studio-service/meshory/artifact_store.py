"""Quota-accounted content-addressed artifacts and bounded temporary work."""

import hashlib
import hmac
import os
import re
import threading
import uuid
from pathlib import Path


DEFAULT_ARTIFACT_QUOTA_BYTES = 10 * 1024 * 1024 * 1024
_OWNED_TEMPORARY = re.compile(r"^[0-9a-f]{32}(?:\.glb)?\.partial$")


class ArtifactQuotaError(RuntimeError):
    """Raised when a write cannot fit within the configured artifact quota."""


class ArtifactSizeError(ValueError):
    """Raised when one artifact exceeds the supported per-file size."""


class ArtifactDigestError(ValueError):
    """Raised when uploaded content does not match its content address."""


class QuotaReservation:
    def __init__(self, store, amount):
        self.store = store
        self.remaining = amount
        self.closed = False

    def grow(self, amount):
        self.store._grow(self, amount)

    def release(self):
        self.store._release(self)


class ArtifactStore:
    """Single-service accounting for persistent blobs and active writes.

    A service-level filesystem lock ensures there is one store owner. The
    in-process lock serializes API uploads, generated artifacts and worker jobs.
    """

    def __init__(self, root: Path, quota_bytes: int = DEFAULT_ARTIFACT_QUOTA_BYTES):
        if isinstance(quota_bytes, bool) or not isinstance(quota_bytes, int) or quota_bytes <= 0:
            raise ValueError("MESHORY_ARTIFACT_QUOTA_BYTES must be a positive integer")
        self.root = root
        self.quota_bytes = quota_bytes
        self.lock = threading.RLock()
        self.used_bytes = self._scan_bytes()
        self.reserved_bytes = 0

    def _scan_bytes(self):
        total = 0
        pending = [self.root]
        while pending:
            directory = pending.pop()
            try:
                entries = list(os.scandir(directory))
            except FileNotFoundError:
                continue
            for entry in entries:
                try:
                    if entry.is_dir(follow_symlinks=False):
                        pending.append(Path(entry.path))
                    elif entry.is_file(follow_symlinks=False):
                        total += entry.stat(follow_symlinks=False).st_size
                except FileNotFoundError:
                    continue
        return total

    def reconcile(self):
        """Remove only this service's stale temporary files after taking its lock."""
        with self.lock:
            for entry in self.root.iterdir():
                if _OWNED_TEMPORARY.fullmatch(entry.name) and entry.is_file() and not entry.is_symlink():
                    entry.unlink(missing_ok=True)
            self.used_bytes = self._scan_bytes()
            self.reserved_bytes = 0

    def capacity(self):
        with self.lock:
            return {
                "used_bytes": self.used_bytes,
                "reserved_bytes": self.reserved_bytes,
                "max_bytes": self.quota_bytes,
                "available_bytes": max(0, self.quota_bytes - self.used_bytes - self.reserved_bytes),
            }

    def reserve(self, amount: int):
        if isinstance(amount, bool) or not isinstance(amount, int) or amount < 0:
            raise ValueError("Artifact reservation must be a non-negative integer")
        with self.lock:
            if self.used_bytes + self.reserved_bytes + amount > self.quota_bytes:
                raise ArtifactQuotaError("Artifact storage quota is full")
            lease = QuotaReservation(self, amount)
            self.reserved_bytes += amount
            return lease

    def _grow(self, lease, amount):
        if isinstance(amount, bool) or not isinstance(amount, int) or amount < 0:
            raise ValueError("Artifact reservation growth must be a non-negative integer")
        with self.lock:
            self._require_open_lease(lease)
            if self.used_bytes + self.reserved_bytes + amount > self.quota_bytes:
                raise ArtifactQuotaError("Artifact storage quota is full")
            lease.remaining += amount
            self.reserved_bytes += amount

    def _release(self, lease):
        with self.lock:
            if lease.store is not self or lease.closed:
                return
            self.reserved_bytes -= lease.remaining
            lease.remaining = 0
            lease.closed = True

    def _require_open_lease(self, lease):
        if lease.store is not self or lease.closed:
            raise RuntimeError("Artifact quota reservation is no longer active")

    def publish_existing(self, temporary: Path, digest: str, lease: QuotaReservation):
        """Atomically publish a staged file, consuming its reservation if new."""
        target = self.root / digest
        with self.lock:
            self._require_open_lease(lease)
            if target.exists():
                if not target.is_file() or target.is_symlink():
                    raise OSError("Artifact destination is not a regular file")
                temporary.unlink(missing_ok=True)
                return False
            size = temporary.stat().st_size
            if size > lease.remaining:
                raise ArtifactQuotaError("Artifact output exceeded its reserved storage")
            os.replace(temporary, target)
            lease.remaining -= size
            self.reserved_bytes -= size
            self.used_bytes += size
            return True

    def put_bytes(self, data: bytes):
        digest = hashlib.sha256(data).hexdigest()
        target = self.root / digest
        with self.lock:
            if target.is_file() and not target.is_symlink():
                return digest
        lease = self.reserve(len(data))
        temporary = self.root / (uuid.uuid4().hex + ".partial")
        try:
            with temporary.open("xb") as output:
                output.write(data)
            self.publish_existing(temporary, digest, lease)
            return digest
        finally:
            temporary.unlink(missing_ok=True)
            lease.release()

    async def upload(self, digest: str, chunks, max_bytes: int):
        """Stream a verified upload while reserving quota before every write."""
        target = self.root / digest
        with self.lock:
            duplicate = target.is_file() and not target.is_symlink()
        lease = None if duplicate else self.reserve(0)
        temporary = None if duplicate else self.root / (uuid.uuid4().hex + ".partial")
        hasher, size = hashlib.sha256(), 0
        try:
            output = temporary.open("xb") if temporary else None
            try:
                async for chunk in chunks:
                    size += len(chunk)
                    if size > max_bytes:
                        raise ArtifactSizeError("Artifact exceeds size limit")
                    hasher.update(chunk)
                    if output:
                        lease.grow(len(chunk))
                        output.write(chunk)
            finally:
                if output:
                    output.close()
            if not hmac.compare_digest(hasher.hexdigest(), digest):
                raise ArtifactDigestError("Artifact checksum mismatch")
            if temporary:
                self.publish_existing(temporary, digest, lease)
            return size
        finally:
            if temporary:
                temporary.unlink(missing_ok=True)
            if lease:
                lease.release()
