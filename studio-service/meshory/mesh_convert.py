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
