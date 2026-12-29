"""Deterministic, lossless archive packaging for bounded binary STL assets."""

import hashlib
import json
import struct
from pathlib import Path
from zipfile import ZIP_DEFLATED, ZipFile, ZipInfo

from .mesh import MAX_BYTES, Cancelled, process_stl

CHUNK_SIZE = 1024 * 1024


def compress_stl(source: Path, destination: Path, progress, cancelled) -> dict:
    """Validate and package an STL without changing its bytes."""
    size = source.stat().st_size
    if not 84 <= size <= MAX_BYTES:
        raise ValueError("STL size is outside the supported range")

    checked = process_stl(source, None, 1, (0, 0, 0),
                          lambda value: progress(value * 0.2), cancelled)
    digest = hashlib.sha256()
    info = ZipInfo("model.stl", (2000, 1, 1, 0, 0, 0))
    info.compress_type = ZIP_DEFLATED
    info.external_attr = 0o100644 << 16

    with ZipFile(destination, "x", compression=ZIP_DEFLATED, compresslevel=6) as archive:
        with source.open("rb") as input_stream, archive.open(info, "w", force_zip64=True) as output_stream:
            copied = 0
            while True:
                if cancelled():
                    raise Cancelled()
                chunk = input_stream.read(CHUNK_SIZE)
                if not chunk:
                    break
                output_stream.write(chunk)
                digest.update(chunk)
                copied += len(chunk)
                progress(0.2 + 0.7 * copied / size)
        manifest = {
            "version": 1,
            "format": "binary_stl",
            "file": "model.stl",
            "input_bytes": size,
            "triangles": checked["triangles"],
            "source_sha256": digest.hexdigest(),
            "lossless": True,
        }
        manifest_info = ZipInfo("manifest.json", (2000, 1, 1, 0, 0, 0))
        manifest_info.compress_type = ZIP_DEFLATED
        manifest_info.external_attr = 0o100644 << 16
        archive.writestr(manifest_info, json.dumps(manifest, sort_keys=True, separators=(",", ":")))

    if cancelled():
        raise Cancelled()
    progress(1.0)
    return {"format": "zip", "triangles": checked["triangles"], "input_bytes": size,
            "archive_bytes": destination.stat().st_size, "source_sha256": digest.hexdigest(),
            "lossless": True}
