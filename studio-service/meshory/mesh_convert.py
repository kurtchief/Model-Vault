"""Bounded deterministic conversion from validated binary STL to Wavefront OBJ."""

import hashlib
import math
import struct
from pathlib import Path

from .mesh import Cancelled, process_stl
from .mesh_edit import MAX_EDIT_TRIANGLES, normal


def stl_to_obj(source: Path, destination: Path, progress, cancelled) -> dict:
    """Export the exact STL triangle coordinates and geometric normals as OBJ."""
    checked = process_stl(source, None, 1, (0, 0, 0),
                          lambda value: progress(value * 0.2), cancelled)
    size = source.stat().st_size
    digest = hashlib.sha256()
    vertices = []
    lookup = {}
    faces = []
    normals = []
    with source.open("rb") as stream:
        header = stream.read(84)
        count = struct.unpack_from("<I", header, 80)[0]
        if not 0 < count <= MAX_EDIT_TRIANGLES or size != 84 + count * 50:
            raise ValueError("Conversion supports up to 50,000 complete binary STL triangles")
        digest.update(header)
        for index in range(count):
            if index % 1024 == 0:
                if cancelled():
                    raise Cancelled()
                progress(0.2 + 0.45 * index / count)
            record = stream.read(50)
            digest.update(record)
            values = struct.unpack("<12fH", record)
            if not all(math.isfinite(value) for value in values[:12]):
                raise ValueError("STL contains non-finite coordinates")
            triangle = [tuple(values[3 + vertex * 3 + axis] for axis in range(3))
                        for vertex in range(3)]
            face = []
            for point in triangle:
                if point not in lookup:
                    lookup[point] = len(vertices) + 1
                    vertices.append(point)
                face.append(lookup[point])
            faces.append(tuple(face))
            normals.append(normal(triangle))

    with destination.open("x", encoding="ascii", newline="\n") as output:
        output.write("# Meshory OBJ export from validated binary STL\n")
        for index, point in enumerate(vertices):
            if index % 1024 == 0:
                if cancelled():
                    raise Cancelled()
                progress(0.65 + 0.2 * index / max(1, len(vertices)))
            output.write("v " + " ".join(format(value, ".9g") for value in point) + "\n")
        for face_normal in normals:
            output.write("vn " + " ".join(format(value, ".9g") for value in face_normal) + "\n")
        for index, face in enumerate(faces, 1):
            if index % 1024 == 0 and cancelled():
                raise Cancelled()
            output.write("f " + " ".join(f"{vertex}//{index}" for vertex in face) + "\n")
            if index % 1024 == 0:
                progress(0.85 + 0.14 * index / len(faces))

    if cancelled():
        raise Cancelled()
    progress(1.0)
    return {"format": "obj", "triangles": len(faces), "vertices": len(vertices),
            "input_bytes": size, "output_bytes": destination.stat().st_size,
            "source_sha256": digest.hexdigest()}


def stl_to_ply(source: Path, destination: Path, progress, cancelled) -> dict:
    """Convert bounded binary STL to deterministic little-endian binary PLY."""
    checked = process_stl(source, None, 1, (0, 0, 0),
                          lambda value: progress(value * 0.2), cancelled)
    size = source.stat().st_size
    count = checked["triangles"]
    if not 0 < count <= MAX_EDIT_TRIANGLES or size != 84 + count * 50:
        raise ValueError("Conversion supports up to 50,000 complete binary STL triangles")

    with destination.open("xb") as output, source.open("rb") as input_stream:
        header = input_stream.read(84)
        source_count = struct.unpack_from("<I", header, 80)[0]
        if source_count != count:
            raise ValueError("STL changed while it was being converted")
        output.write(("ply\nformat binary_little_endian 1.0\n"
                      f"element vertex {count * 3}\n"
                      "property float x\nproperty float y\nproperty float z\n"
                      "property float nx\nproperty float ny\nproperty float nz\n"
                      f"element face {count}\n"
                      "property list uchar uint vertex_indices\nend_header\n").encode("ascii"))
        digest = hashlib.sha256(header)
        face_data = bytearray()
        for index in range(count):
            if index % 512 == 0:
                if cancelled():
                    raise Cancelled()
                progress(0.2 + 0.75 * index / count)
            record = input_stream.read(50)
            if len(record) != 50:
                raise ValueError("STL changed or ended during conversion")
            digest.update(record)
            values = struct.unpack("<12fH", record)
            if not all(math.isfinite(value) for value in values[:12]):
                raise ValueError("STL contains non-finite coordinates")
            triangle = [tuple(values[3 + vertex * 3 + axis] for axis in range(3))
                        for vertex in range(3)]
            face_normal = normal(triangle)
            for point in triangle:
                output.write(struct.pack("<6f", *point, *face_normal))
            face_data.extend(struct.pack("<BIII", 3, index * 3, index * 3 + 1, index * 3 + 2))
        output.write(face_data)

    if cancelled():
        raise Cancelled()
    progress(1.0)
    return {"format": "ply", "encoding": "binary_little_endian", "triangles": count,
            "vertices": count * 3, "input_bytes": size,
            "output_bytes": destination.stat().st_size, "source_sha256": digest.hexdigest()}


def ply_to_stl(source: Path, destination: Path, progress, cancelled) -> dict:
    """Convert this service's bounded binary little-endian triangle PLY subset to STL."""
    size = source.stat().st_size
    if not 1 <= size <= 64 * 1024 * 1024:
        raise ValueError("PLY size is outside the supported range")
    if cancelled():
        raise Cancelled()

    digest = hashlib.sha256()
    header_raw = bytearray()
    with source.open("rb") as input_stream:
        lines = []
        header_bytes = 0
        while header_bytes <= 16 * 1024:
            line = input_stream.readline(256)
            if not line or not line.endswith(b"\n"):
                raise ValueError("PLY header is truncated or exceeds its limit")
            try:
                lines.append(line.decode("ascii", "strict").rstrip("\r\n"))
            except UnicodeDecodeError:
                raise ValueError("PLY header must contain ASCII declarations") from None
            header_raw.extend(line)
            header_bytes += len(line)
            if lines[-1] == "end_header":
                break
        if header_bytes > 16 * 1024 or len(lines) != 12:
            raise ValueError("PLY schema is unsupported")
        if lines[0:2] != ["ply", "format binary_little_endian 1.0"]:
            raise ValueError("Only binary little-endian PLY version 1.0 is supported")
        if (lines[3:9] != ["property float x", "property float y", "property float z",
                           "property float nx", "property float ny", "property float nz"]
                or lines[10] != "property list uchar uint vertex_indices"
                or lines[11] != "end_header"):
            raise ValueError("PLY must contain XYZ/normal vertices and triangle index lists")
        try:
            vertex_line = lines[2].split()
            face_line = lines[9].split()
            vertex_count = int(vertex_line[2]) if vertex_line[:2] == ["element", "vertex"] else 0
            face_count = int(face_line[2]) if face_line[:2] == ["element", "face"] else 0
        except (IndexError, ValueError):
            raise ValueError("PLY element counts are invalid") from None
        if not 0 < face_count <= MAX_EDIT_TRIANGLES or vertex_count != face_count * 3:
            raise ValueError("PLY must contain 1–50,000 triangles with three vertices per face")
        expected_body_size = vertex_count * 24 + face_count * 13
        if size - header_bytes != expected_body_size:
            raise ValueError("PLY body size does not match its declared elements")
        digest.update(header_raw)
        vertices = []
        for index in range(vertex_count):
            if index % 1024 == 0:
                if cancelled():
                    raise Cancelled()
                progress(0.1 + 0.4 * index / vertex_count)
            raw = input_stream.read(24)
            if len(raw) != 24:
                raise ValueError("PLY vertex data is truncated")
            digest.update(raw)
            values = struct.unpack("<6f", raw)
            if not all(math.isfinite(value) and abs(value) <= 1e30 for value in values):
                raise ValueError("PLY contains unsupported non-finite or excessive values")
            vertices.append(tuple(values[:3]))

        created = False
        try:
            with destination.open("xb") as output:
                created = True
                output.write(b"Meshory bounded binary PLY conversion".ljust(80, b"\0"))
                output.write(struct.pack("<I", face_count))
                for index in range(face_count):
                    if index % 512 == 0:
                        if cancelled():
                            raise Cancelled()
                        progress(0.5 + 0.49 * index / face_count)
                    raw = input_stream.read(13)
                    if len(raw) != 13:
                        raise ValueError("PLY face data is truncated")
                    digest.update(raw)
                    record = struct.unpack("<BIII", raw)
                    if record[0] != 3 or any(vertex >= vertex_count for vertex in record[1:]):
                        raise ValueError("PLY contains an invalid non-triangle or vertex index")
                    triangle = [vertices[vertex] for vertex in record[1:]]
                    face_normal = normal(triangle)
                    output.write(struct.pack("<12fH", *face_normal,
                                              *(coordinate for point in triangle for coordinate in point), 0))
        except BaseException:
            if created:
                destination.unlink(missing_ok=True)
            raise

    if cancelled():
        destination.unlink(missing_ok=True)
        raise Cancelled()
    progress(1.0)
    return {"format": "stl", "triangles": face_count, "vertices": vertex_count,
            "input_bytes": size, "output_bytes": destination.stat().st_size,
            "source_sha256": digest.hexdigest()}
