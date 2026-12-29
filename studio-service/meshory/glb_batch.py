"""Bounded lossless batch packaging for standalone GLB files and GLB ZIPs."""

import hashlib
import json
import struct
from pathlib import Path, PurePosixPath
from zipfile import ZIP_DEFLATED, BadZipFile, ZipFile, ZipInfo

from .glb_geometry import optimize_glb_geometry, simplify_glb_geometry
from .mesh import MAX_BYTES, Cancelled

MAX_GLB_BATCH_ITEMS = 64
MAX_GLB_BATCH_TOTAL_BYTES = 64 * 1024 * 1024
MAX_GLB_COMPRESSION_RATIO = 200
MAX_GLB_JSON_BYTES = 16 * 1024 * 1024
CHUNK_SIZE = 1024 * 1024


def _validate_glb(data: bytes) -> int:
    if not 20 <= len(data) <= MAX_BYTES:
        raise ValueError("GLB size is outside the supported range")
    magic, version, declared_size = struct.unpack_from("<4sII", data)
    if magic != b"glTF" or version != 2 or declared_size != len(data):
        raise ValueError("GLB header, version, or declared length is invalid")
    json_size, chunk_type = struct.unpack_from("<I4s", data, 12)
    end = 20 + json_size
    if (chunk_type != b"JSON" or json_size > MAX_GLB_JSON_BYTES or end > len(data)
            or json_size % 4):
        raise ValueError("GLB JSON chunk is invalid or exceeds its limit")
    try:
        document = json.loads(data[20:end].decode("utf-8"))
    except (UnicodeDecodeError, json.JSONDecodeError):
        raise ValueError("GLB JSON document is invalid") from None
    if not isinstance(document, dict) or not isinstance(document.get("asset"), dict) \
            or document["asset"].get("version") != "2.0":
        raise ValueError("GLB must declare glTF asset version 2.0")
    offset = end
    while offset < len(data):
        if offset + 8 > len(data):
            raise ValueError("GLB chunk header is truncated")
        chunk_size, _ = struct.unpack_from("<I4s", data, offset)
        offset += 8
        if chunk_size % 4 or offset + chunk_size > len(data):
            raise ValueError("GLB chunk length is invalid")
        offset += chunk_size
    if offset != len(data):
        raise ValueError("GLB chunks do not fill the declared file length")
    return len(document.get("meshes", [])) if isinstance(document.get("meshes", []), list) else 0


def compact_glb_json(data: bytes) -> tuple[bytes, int]:
    """Minify the GLB JSON chunk, preserving every other chunk byte-for-byte."""
    _validate_glb(data)
    json_size = struct.unpack_from("<I", data, 12)[0]
    end = 20 + json_size

    def unique_keys(pairs):
        result = {}
        for key, value in pairs:
            if key in result:
                raise ValueError("GLB JSON contains duplicate object keys")
            result[key] = value
        return result

    try:
        document = json.loads(data[20:end].decode("utf-8"), object_pairs_hook=unique_keys,
                              parse_constant=lambda _: (_ for _ in ()).throw(
                                  ValueError("GLB JSON contains a non-finite number")))
        compact = json.dumps(document, separators=(",", ":"), ensure_ascii=False,
                             allow_nan=False).encode("utf-8")
    except (UnicodeError, json.JSONDecodeError, ValueError):
        raise ValueError("GLB JSON cannot be compacted safely") from None
    compact += b" " * (-len(compact) % 4)
    if len(compact) >= json_size:
        return data, 0

    chunks = [(b"JSON", compact)]
    offset = end
    while offset < len(data):
        size, kind = struct.unpack_from("<I4s", data, offset)
        offset += 8
        chunks.append((kind, data[offset:offset + size]))
        offset += size
    output = bytearray(b"glTF\x02\x00\x00\x00\x00\x00\x00\x00")
    for kind, payload in chunks:
        output.extend(struct.pack("<I4s", len(payload), kind))
        output.extend(payload)
    struct.pack_into("<I", output, 8, len(output))
    return bytes(output), json_size - len(compact)


def _entry_name(name: str) -> str:
    path = PurePosixPath(name)
    if (not name or not path.parts or "\\" in name or path.is_absolute() or path.as_posix() != name
            or any(part in ("", ".", "..") for part in path.parts)
            or ":" in path.parts[0] or path.suffix.casefold() != ".glb"):
        raise ValueError("Archive contains an unsafe or unsupported member name")
    return name


def _zip_info(name: str) -> ZipInfo:
    info = ZipInfo(name, (2000, 1, 1, 0, 0, 0))
    info.compress_type = ZIP_DEFLATED
    info.external_attr = 0o100644 << 16
    return info


def _read_bounded(stream, expected_size: int, cancelled) -> bytes:
    content = bytearray()
    while len(content) <= MAX_BYTES:
        if cancelled():
            raise Cancelled()
        chunk = stream.read(min(CHUNK_SIZE, MAX_BYTES + 1 - len(content)))
        if not chunk:
            break
        content.extend(chunk)
    if len(content) != expected_size or len(content) > MAX_BYTES:
        raise ValueError("GLB member is truncated or exceeds its size limit")
    return bytes(content)


def compress_glb_batch(source: Path, destination: Path, source_format: str,
                       progress, cancelled, compression_level: int = 6,
                       compact_json: bool = False, optimize_geometry: bool = False,
                       simplify_geometry: bool = False,
                       max_surface_deviation: float | None = None) -> dict:
    """Package one GLB or safe GLB-only archive and report per-file outcomes."""
    if cancelled():
        raise Cancelled()
    source_bytes = source.stat().st_size
    if not 1 <= source_bytes <= MAX_BYTES:
        raise ValueError("GLB batch source is outside the 64 MiB limit")

    entries: list[tuple[str, bytes | None, str | None, int]] = []
    total_declared = 0
    if source_format == "glb":
        with source.open("rb") as stream:
            entries.append(("model.glb", _read_bounded(stream, source_bytes, cancelled), None, source_bytes))
    elif source_format == "zip":
        try:
            with ZipFile(source) as input_archive:
                files = [item for item in input_archive.infolist() if not item.is_dir()]
                if not files or len(files) > MAX_GLB_BATCH_ITEMS:
                    raise ValueError("GLB batch archive must contain 1–64 files")
                names: set[str] = set()
                for info in files:
                    name = _entry_name(info.filename)
                    mode = (info.external_attr >> 16) & 0xFFFF
                    if mode and (mode & 0o170000) not in (0, 0o100000):
                        raise ValueError("GLB batch archive contains a non-regular file")
                    folded = name.casefold()
                    if folded in names:
                        raise ValueError("GLB batch archive contains duplicate member names")
                    names.add(folded)
                    total_declared += info.file_size
                    if info.file_size <= 0 or info.file_size > MAX_BYTES:
                        entries.append((name, None, "Member size is outside the supported range", info.file_size))
                        continue
                    ratio = info.file_size / max(1, info.compress_size)
                    if ratio > MAX_GLB_COMPRESSION_RATIO:
                        entries.append((name, None, "Member compression ratio exceeds the safety limit", info.file_size))
                        continue
                    if total_declared > MAX_GLB_BATCH_TOTAL_BYTES:
                        raise ValueError("GLB batch archive exceeds the 64 MiB expanded-size limit")
                    try:
                        with input_archive.open(info) as stream:
                            data = _read_bounded(stream, info.file_size, cancelled)
                        entries.append((name, data, None, info.file_size))
                    except ValueError:
                        entries.append((name, None, "Member is truncated or exceeds its size limit", info.file_size))
                    except (BadZipFile, OSError, RuntimeError):
                        entries.append((name, None, "Member could not be read safely", info.file_size))
        except BadZipFile:
            raise ValueError("Input is not a valid ZIP archive") from None
    else:
        raise ValueError("Batch compression accepts standalone GLB or ZIP input")

    if sum(item[3] for item in entries) > MAX_GLB_BATCH_TOTAL_BYTES:
        raise ValueError("GLB batch exceeds the 64 MiB total input limit")
    manifest_items = []
    success_count = 0
    compacted_count = 0
    glb_bytes_saved = 0
    optimized_count = 0
    geometry_vertices_removed = 0
    geometry_bytes_saved = 0
    source_digest = hashlib.sha256()
    if not 1 <= compression_level <= 9:
        raise ValueError("Compression level must be between 1 and 9")
    if optimize_geometry and simplify_geometry:
        raise ValueError("Exact deduplication and lossy simplification must be run separately")
    if simplify_geometry != (max_surface_deviation is not None):
        raise ValueError("A surface-deviation limit is required only for lossy simplification")
    if simplify_geometry and (not isinstance(max_surface_deviation, (int, float))
                              or not 0.000001 <= max_surface_deviation <= 1000):
        raise ValueError("GLB surface deviation must be between 0.000001 and 1000 scene units")
    simplification_count = 0
    simplification_triangles_removed = 0
    simplification_bytes_saved = 0
    with ZipFile(destination, "x", compression=ZIP_DEFLATED,
                 compresslevel=compression_level) as output:
        for index, (name, data, prior_error, declared_size) in enumerate(entries):
            if cancelled():
                raise Cancelled()
            record = {"name": name, "input_bytes": declared_size, "status": "failed"}
            if prior_error is not None:
                record["error"] = prior_error
            else:
                assert data is not None
                digest = hashlib.sha256(data).hexdigest()
                record["source_sha256"] = digest
                try:
                    mesh_count = _validate_glb(data)
                except ValueError as error:
                    record["error"] = str(error)
                else:
                    geometry_report = None
                    simplification_report = None
                    if optimize_geometry:
                        try:
                            geometry_data, geometry_report = optimize_glb_geometry(data, cancelled)
                        except ValueError as error:
                            record["error"] = str(error)
                            manifest_items.append(record)
                            progress(0.9 * (index + 1) / len(entries))
                            continue
                    else:
                        geometry_data = data
                    if simplify_geometry:
                        try:
                            geometry_data, simplification_report = simplify_glb_geometry(
                                geometry_data, float(max_surface_deviation), cancelled)
                        except ValueError as error:
                            record["error"] = str(error)
                            manifest_items.append(record)
                            progress(0.9 * (index + 1) / len(entries))
                            continue
                    output_data, json_bytes_saved = (compact_glb_json(geometry_data) if compact_json
                                                     else (geometry_data, 0))
                    source_digest.update(name.encode("utf-8") + b"\0" + bytes.fromhex(digest))
                    with output.open(_zip_info(name), "w", force_zip64=True) as member:
                        for offset in range(0, len(output_data), CHUNK_SIZE):
                            if cancelled():
                                raise Cancelled()
                            member.write(output_data[offset:offset + CHUNK_SIZE])
                    compressed_bytes = output.getinfo(name).compress_size
                    glb_bytes_saved += json_bytes_saved
                    compacted_count += json_bytes_saved > 0
                    if geometry_report is not None:
                        optimized_count += geometry_report["optimized"]
                        geometry_vertices_removed += geometry_report["vertices_removed"]
                        geometry_bytes_saved += geometry_report["geometry_bytes_saved"]
                    if simplification_report is not None:
                        simplification_count += simplification_report["optimized"]
                        simplification_triangles_removed += max(
                            0, simplification_report["source_triangles"]
                            - simplification_report["output_triangles"])
                        simplification_bytes_saved += simplification_report["geometry_bytes_saved"]
                    record.update({"status": "compressed", "source_sha256": digest,
                                   "output_bytes": len(output_data),
                                   "output_sha256": hashlib.sha256(output_data).hexdigest(),
                                   "glb_json_bytes_saved": json_bytes_saved,
                                   "archive_member_bytes": compressed_bytes,
                                   "archive_member_bytes_saved": len(output_data) - compressed_bytes,
                                   "archive_member_ratio": round(compressed_bytes / len(output_data), 6),
                                   "meshes": mesh_count})
                    if geometry_report is not None:
                        record["geometry_optimization"] = geometry_report
                    if simplification_report is not None:
                        record["geometry_simplification"] = simplification_report
                    success_count += 1
            manifest_items.append(record)
            progress(0.9 * (index + 1) / len(entries))
        if success_count == 0:
            raise ValueError("No valid GLB files were available to compress")
        manifest = {"version": 1, "format": "glb_batch", "compression_level": compression_level,
                    "compact_json": compact_json, "glb_json_compacted_files": compacted_count,
                    "glb_json_bytes_saved": glb_bytes_saved,
                    "optimize_geometry": optimize_geometry,
                    "geometry_optimized_files": optimized_count,
                    "geometry_vertices_removed": geometry_vertices_removed,
                    "geometry_bytes_saved": geometry_bytes_saved,
                    "simplify_geometry": simplify_geometry,
                    "max_surface_deviation": max_surface_deviation,
                    "geometry_simplified_files": simplification_count,
                    "geometry_triangles_removed": simplification_triangles_removed,
                    "geometry_simplification_bytes_saved": simplification_bytes_saved,
                    "files": manifest_items,
                    "successful_files": success_count, "failed_files": len(entries) - success_count,
                    "lossless": simplification_count == 0}
        output.writestr(_zip_info("manifest.json"),
                        json.dumps(manifest, sort_keys=True, separators=(",", ":")))
    if cancelled():
        raise Cancelled()
    progress(1.0)
    input_bytes = total_declared or source_bytes
    archive_bytes = destination.stat().st_size
    return {"format": "zip", "input_files": len(entries), "successful_files": success_count,
            "failed_files": len(entries) - success_count, "input_bytes": input_bytes,
            "archive_bytes": archive_bytes,
            "archive_bytes_saved": input_bytes - archive_bytes,
            "archive_ratio": round(archive_bytes / input_bytes, 6),
            "compression_level": compression_level,
            "compact_json": compact_json, "glb_json_compacted_files": compacted_count,
            "glb_json_bytes_saved": glb_bytes_saved,
            "optimize_geometry": optimize_geometry, "geometry_optimized_files": optimized_count,
            "geometry_vertices_removed": geometry_vertices_removed,
            "geometry_bytes_saved": geometry_bytes_saved,
            "simplify_geometry": simplify_geometry,
            "max_surface_deviation": max_surface_deviation,
            "geometry_simplified_files": simplification_count,
            "geometry_triangles_removed": simplification_triangles_removed,
            "geometry_simplification_bytes_saved": simplification_bytes_saved,
            "source_sha256": source_digest.hexdigest(),
            "lossless": simplification_count == 0, "files": manifest_items}
