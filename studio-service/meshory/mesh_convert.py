"""Bounded deterministic conversion from validated binary STL to Wavefront OBJ."""

import hashlib
import math
import struct
import tempfile
from pathlib import Path

from .mesh import Cancelled, process_stl
from .mesh_edit import MAX_EDIT_TRIANGLES, normal


def _triangulate_convex_face(points):
    """Fan-triangulate only bounded, planar, convex, simple mesh polygons."""
    if len(points) == 3:
        if normal(points) == (0.0, 0.0, 0.0):
            raise ValueError("Mesh face is degenerate")
        return [tuple(points)]
    normal_vector = [0.0, 0.0, 0.0]
    for current, following in zip(points, points[1:] + points[:1]):
        normal_vector[0] += (current[1] - following[1]) * (current[2] + following[2])
        normal_vector[1] += (current[2] - following[2]) * (current[0] + following[0])
        normal_vector[2] += (current[0] - following[0]) * (current[1] + following[1])
    magnitude = math.sqrt(sum(value * value for value in normal_vector))
    if magnitude <= 1e-12:
        raise ValueError("OBJ polygon is degenerate")
    unit_normal = tuple(value / magnitude for value in normal_vector)
    origin = points[0]
    scale = max(1.0, *(abs(value - base) for point in points for value, base in zip(point, origin)))
    tolerance = scale * 1e-7
    if any(abs(sum((point[axis] - origin[axis]) * unit_normal[axis]
                   for axis in range(3))) > tolerance for point in points[1:]):
        raise ValueError("OBJ polygon is not planar")

    drop_axis = max(range(3), key=lambda axis: abs(unit_normal[axis]))
    projected = [tuple(point[axis] for axis in range(3) if axis != drop_axis)
                 for point in points]

    def cross(a, b, c):
        return ((b[0] - a[0]) * (c[1] - b[1]) -
                (b[1] - a[1]) * (c[0] - b[0]))

    crosses = [cross(projected[index - 1], projected[index],
                     projected[(index + 1) % len(projected)])
               for index in range(len(projected))]
    nonzero = [value for value in crosses if abs(value) > tolerance * tolerance]
    if not nonzero or any(value * nonzero[0] < 0 for value in nonzero):
        raise ValueError("OBJ polygon must be convex")
    def orientation(a, b, c):
        return cross(a, b, c)

    def on_segment(a, b, point):
        return (min(a[0], b[0]) - tolerance <= point[0] <= max(a[0], b[0]) + tolerance and
                min(a[1], b[1]) - tolerance <= point[1] <= max(a[1], b[1]) + tolerance)

    for first in range(len(projected)):
        a, b = projected[first], projected[(first + 1) % len(projected)]
        for second in range(first + 1, len(projected)):
            if second in (first, (first + 1) % len(projected)) or (second + 1) % len(projected) == first:
                continue
            c, d = projected[second], projected[(second + 1) % len(projected)]
            ab_c, ab_d = orientation(a, b, c), orientation(a, b, d)
            cd_a, cd_b = orientation(c, d, a), orientation(c, d, b)
            intersects = ((ab_c * ab_d < 0 and cd_a * cd_b < 0) or
                          (abs(ab_c) <= tolerance*tolerance and on_segment(a, b, c)) or
                          (abs(ab_d) <= tolerance*tolerance and on_segment(a, b, d)) or
                          (abs(cd_a) <= tolerance*tolerance and on_segment(c, d, a)) or
                          (abs(cd_b) <= tolerance*tolerance and on_segment(c, d, b)))
            if intersects:
                raise ValueError("OBJ polygon is self-intersecting")
    triangles = [tuple(points[0:1] + [points[index], points[index + 1]])
                 for index in range(1, len(points) - 1)]
    if any(normal(triangle) == (0.0, 0.0, 0.0) for triangle in triangles):
        raise ValueError("OBJ polygon contains a degenerate fan triangle")
    return triangles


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


def obj_to_stl(source: Path, destination: Path, progress, cancelled) -> dict:
    """Convert a bounded OBJ subset with triangular faces to deterministic STL."""
    size = source.stat().st_size
    if not 1 <= size <= 64 * 1024 * 1024:
        raise ValueError("OBJ size is outside the supported range")
    if cancelled():
        raise Cancelled()
    digest = hashlib.sha256()
    vertices, triangles = [], []
    face_count = quad_count = 0
    with source.open("rb") as stream:
        line_number = 0
        while True:
            raw = stream.readline(4097)
            if not raw:
                break
            line_number += 1
            if len(raw) > 4096 or not raw.endswith(b"\n"):
                raise ValueError("OBJ line is truncated or exceeds its limit")
            digest.update(raw)
            if line_number % 1024 == 0:
                if cancelled():
                    raise Cancelled()
                progress(min(0.75, line_number * 4096 / size * 0.75))
            try:
                fields = raw.decode("utf-8", "strict").split("#", 1)[0].split()
            except UnicodeDecodeError:
                raise ValueError("OBJ must contain UTF-8 text") from None
            if not fields:
                continue
            if fields[0] == "v":
                if len(fields) != 4 or len(vertices) >= MAX_EDIT_TRIANGLES * 3:
                    raise ValueError("OBJ supports at most 150,000 three-coordinate vertices")
                try:
                    point = tuple(float(value) for value in fields[1:])
                except ValueError:
                    raise ValueError("OBJ vertex coordinates are invalid") from None
                if not all(math.isfinite(value) and abs(value) <= 1e30 for value in point):
                    raise ValueError("OBJ contains non-finite or excessive coordinates")
                vertices.append(point)
            elif fields[0] == "f":
                if not 4 <= len(fields) <= 34:
                    raise ValueError("OBJ faces must contain 3 to 32 vertices")
                indices = []
                try:
                    for reference in fields[1:]:
                        parts = reference.split("/")
                        if (not 1 <= len(parts) <= 3 or not parts[0] or
                                (len(parts) == 2 and not parts[1]) or
                                (len(parts) == 3 and not (parts[1] or parts[2])) or
                                any(part and int(part) == 0 for part in parts)):
                            raise ValueError
                        index = int(parts[0])
                        resolved = index - 1 if index > 0 else len(vertices) + index
                        if not 0 <= resolved < len(vertices):
                            raise ValueError
                        indices.append(resolved)
                except ValueError:
                    raise ValueError("OBJ contains an invalid face vertex reference") from None
                face_count += 1
                quad_count += len(indices) == 4
                face_triangles = _triangulate_convex_face([vertices[index] for index in indices])
                if len(triangles) + len(face_triangles) > MAX_EDIT_TRIANGLES:
                    raise ValueError("OBJ conversion exceeds 50,000 triangles")
                triangles.extend(face_triangles)
            elif fields[0] not in {"vt", "vn", "o", "g", "s", "usemtl", "mtllib"}:
                raise ValueError("OBJ statement is unsupported")
        if not vertices or not triangles:
            raise ValueError("OBJ must contain vertices and triangular faces")
        if source.stat().st_size != size:
            raise ValueError("OBJ changed while it was being converted")

    created = False
    try:
        with destination.open("xb") as output:
            created = True
            output.write(b"Meshory bounded OBJ conversion".ljust(80, b"\0"))
            output.write(struct.pack("<I", len(triangles)))
            for index, triangle in enumerate(triangles):
                if index % 512 == 0:
                    if cancelled():
                        raise Cancelled()
                    progress(0.75 + 0.24 * index / len(triangles))
                face_normal = normal(triangle)
                if face_normal == (0.0, 0.0, 0.0):
                    raise ValueError("OBJ contains a degenerate triangle")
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
    return {"format": "stl", "source_encoding": "obj", "triangles": len(triangles),
            "faces": face_count, "quad_faces": quad_count,
            "vertices": len(vertices), "input_bytes": size,
            "output_bytes": destination.stat().st_size, "source_sha256": digest.hexdigest()}


def copy_obj_without_material_libraries(source: Path, destination: Path, cancelled) -> dict:
    """Copy validated-bounds OBJ geometry while stripping external MTL references."""
    size = source.stat().st_size
    if not 1 <= size <= 64 * 1024 * 1024:
        raise ValueError("OBJ size is outside the supported range")
    digest = hashlib.sha256()
    created = False
    try:
        with source.open("rb") as input_stream, destination.open("xb") as output_stream:
            created = True
            for raw in iter(input_stream.readline, b""):
                if cancelled():
                    raise Cancelled()
                if len(raw) > 4096 or not raw.endswith(b"\n"):
                    raise ValueError("OBJ line is truncated or exceeds its limit")
                try:
                    statement = raw.decode("utf-8", "strict").split("#", 1)[0].split()
                except UnicodeDecodeError:
                    raise ValueError("OBJ must contain UTF-8 text") from None
                if statement and statement[0] == "mtllib":
                    continue
                output_stream.write(raw)
                digest.update(raw)
        if source.stat().st_size != size:
            raise ValueError("OBJ changed while preparing its isolated engine copy")
    except BaseException:
        if created:
            destination.unlink(missing_ok=True)
        raise
    return {"bytes": destination.stat().st_size, "sha256": digest.hexdigest(),
            "stripped_material_library_references": True}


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
    """Convert a bounded ASCII polygon subset or binary triangle PLY subset to STL."""
    size = source.stat().st_size
    if not 1 <= size <= 64 * 1024 * 1024:
        raise ValueError("PLY size is outside the supported range")
    if cancelled():
        raise Cancelled()

    with source.open("rb") as probe:
        probe.readline(256)
        format_line = probe.readline(256).decode("ascii", "strict").rstrip("\r\n")
    if format_line == "format ascii 1.0":
        return _ascii_ply_to_stl(source, destination, size, progress, cancelled)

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
        legacy_schema = (len(lines) == 12 and
                         lines[3:9] == ["property float x", "property float y", "property float z",
                                        "property float nx", "property float ny", "property float nz"] and
                         lines[10] == "property list uchar uint vertex_indices")
        if (header_bytes <= 16 * 1024 and lines[0:2] ==
                ["ply", "format binary_little_endian 1.0"] and
                lines[-1] == "end_header" and not legacy_schema):
            return _binary_indexed_ply_to_stl(source, destination, size, header_raw,
                                               header_bytes, lines, progress, cancelled)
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


def _binary_indexed_ply_to_stl(source: Path, destination: Path, size: int,
                               header_raw: bytes, header_bytes: int,
                               lines: list[str], progress, cancelled) -> dict:
    """Convert indexed binary PLY with bounded scalar XYZ vertex properties."""
    type_codes = {"char":"b", "uchar":"B", "short":"h", "ushort":"H",
                  "int":"i", "uint":"I", "float":"f", "double":"d"}
    elements = []
    for line in lines[2:-1]:
        fields = line.split()
        if fields and fields[0] in ("comment", "obj_info"):
            continue
        if len(fields) == 3 and fields[0] == "element":
            try:
                count = int(fields[2])
            except ValueError:
                raise ValueError("PLY element counts are invalid") from None
            if count < 0:
                raise ValueError("PLY element counts are invalid")
            elements.append({"name":fields[1], "count":count, "properties":[]})
        elif len(fields) == 3 and fields[0] == "property" and elements and fields[1] in type_codes:
            elements[-1]["properties"].append((fields[1], fields[2]))
        elif (len(fields) == 5 and fields[0:2] == ["property", "list"] and elements and
              fields[2] == "uchar" and fields[3] in {"int", "uint"}):
            elements[-1]["properties"].append(("list", fields[2], fields[3], fields[4]))
        else:
            raise ValueError("Indexed binary PLY declaration is unsupported")
    if len(elements) != 2 or elements[0]["name"] != "vertex" or elements[1]["name"] != "face":
        raise ValueError("Indexed binary PLY must declare vertices followed by faces")
    vertex_element, face_element = elements
    properties = vertex_element["properties"]
    names = [prop[1] for prop in properties]
    if (not 3 <= len(properties) <= 16 or len(set(names)) != len(names) or
            not {"x", "y", "z"}.issubset(names) or
            len(face_element["properties"]) != 1 or
            face_element["properties"][0] not in {
                ("list", "uchar", "uint", "vertex_indices"),
                ("list", "uchar", "int", "vertex_indices")}):
        raise ValueError("Indexed binary PLY must contain scalar XYZ vertices and indexed faces")
    try:
        vertex_count, face_count = vertex_element["count"], face_element["count"]
        formats = "".join(type_codes[prop[0]] for prop in properties)
    except (IndexError, KeyError):
        raise ValueError("Indexed binary PLY properties are unsupported") from None
    coordinate_indices = tuple(names.index(axis) for axis in ("x", "y", "z"))
    face_index_format = "I" if face_element["properties"][0][2] == "uint" else "i"
    stride = struct.calcsize("<" + formats)
    vertex_bytes = vertex_count * stride
    body_bytes = size - header_bytes
    if (not 3 <= vertex_count <= MAX_EDIT_TRIANGLES * 3 or
            not 0 < face_count <= MAX_EDIT_TRIANGLES or
            not face_count * 13 <= body_bytes - vertex_bytes <= face_count * 129):
        raise ValueError("Indexed PLY counts or body size are outside supported bounds")
    digest = hashlib.sha256(header_raw)
    with source.open("rb") as stream:
        stream.seek(header_bytes)
        vertices = []
        for index in range(vertex_count):
            if index % 1024 == 0:
                if cancelled():
                    raise Cancelled()
                progress(0.1 + 0.35 * index / vertex_count)
            raw = stream.read(stride)
            if len(raw) != stride:
                raise ValueError("Indexed PLY vertex data is truncated")
            digest.update(raw)
            values = struct.unpack("<" + formats, raw)
            for value, property_schema in zip(values, properties):
                if property_schema[0] in ("float", "double") and (
                        not math.isfinite(value) or abs(value) > 1e30):
                    raise ValueError("Indexed PLY contains non-finite or excessive properties")
            point = tuple(values[position] for position in coordinate_indices)
            vertices.append(point)
        triangles = []
        for index in range(face_count):
            if index % 512 == 0:
                if cancelled():
                    raise Cancelled()
                progress(0.45 + 0.25 * index / face_count)
            count_raw = stream.read(1)
            if len(count_raw) != 1:
                raise ValueError("Indexed PLY face data is truncated")
            digest.update(count_raw)
            vertex_indices = count_raw[0]
            if not 3 <= vertex_indices <= 32:
                raise ValueError("Indexed PLY faces must contain 3 to 32 vertex indices")
            raw = stream.read(vertex_indices * 4)
            if len(raw) != vertex_indices * 4:
                raise ValueError("Indexed PLY face data is truncated")
            digest.update(raw)
            indices = struct.unpack("<" + face_index_format * vertex_indices, raw)
            if any(vertex < 0 or vertex >= vertex_count for vertex in indices):
                raise ValueError("Indexed PLY contains an invalid face index")
            face_triangles = _triangulate_convex_face([vertices[vertex] for vertex in indices])
            if len(triangles) + len(face_triangles) > MAX_EDIT_TRIANGLES:
                raise ValueError("Indexed PLY conversion exceeds 50,000 triangles")
            triangles.extend(face_triangles)
        if stream.read(1) or source.stat().st_size != size:
            raise ValueError("Indexed PLY body size changed during conversion")

    created = False
    try:
        with destination.open("xb") as output:
            created = True
            output.write(b"Meshory indexed binary PLY conversion".ljust(80, b"\0"))
            output.write(struct.pack("<I", len(triangles)))
            for index, triangle in enumerate(triangles):
                if index % 512 == 0:
                    if cancelled():
                        raise Cancelled()
                    progress(0.7 + 0.29 * index / len(triangles))
                face_normal = normal(triangle)
                if face_normal == (0.0, 0.0, 0.0):
                    raise ValueError("Indexed PLY contains a degenerate triangle")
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
    return {"format": "stl", "source_encoding": "binary_indexed_ply",
            "triangles": len(triangles), "vertices": vertex_count, "input_bytes": size,
            "output_bytes": destination.stat().st_size, "source_sha256": digest.hexdigest()}


def _ascii_ply_to_stl(source: Path, destination: Path, size: int,
                      progress, cancelled) -> dict:
    """Convert ASCII PLY with XYZ vertices and vertex-index triangle faces."""
    digest = hashlib.sha256()
    elements = []
    header_bytes = 0
    with source.open("rb") as stream:
        while header_bytes <= 16 * 1024:
            raw = stream.readline(257)
            if not raw or not raw.endswith(b"\n") or len(raw) > 256:
                raise ValueError("PLY header is truncated or exceeds its limit")
            header_bytes += len(raw)
            digest.update(raw)
            try:
                line = raw.decode("ascii", "strict").strip()
            except UnicodeDecodeError:
                raise ValueError("PLY header must contain ASCII declarations") from None
            fields = line.split()
            if not fields or fields[0] in ("comment", "obj_info"):
                continue
            if line == "end_header":
                break
            if line == "ply" or (fields[0] == "format" and fields == ["format", "ascii", "1.0"]):
                continue
            if fields[0] == "element" and len(fields) == 3:
                try:
                    count = int(fields[2])
                except ValueError:
                    raise ValueError("PLY element count is invalid") from None
                if count < 0:
                    raise ValueError("PLY element count is invalid")
                elements.append({"name": fields[1], "count": count, "properties": []})
            elif fields[0] == "property" and elements:
                if len(fields) == 3 and fields[1] in {
                        "char", "uchar", "short", "ushort", "int", "uint", "float", "double"}:
                    elements[-1]["properties"].append(("scalar", fields[1], fields[2]))
                elif (len(fields) == 5 and fields[1] == "list" and
                      fields[2] in {"char", "uchar", "short", "ushort", "int", "uint"} and
                      fields[3] in {"char", "uchar", "short", "ushort", "int", "uint"}):
                    elements[-1]["properties"].append(("list", fields[2], fields[3], fields[4]))
                else:
                    raise ValueError("PLY property declaration is unsupported")
            else:
                raise ValueError("PLY header declaration is unsupported")
        else:
            raise ValueError("PLY header exceeds its limit")

        if (len(elements) != 2 or elements[0]["name"] != "vertex" or
                elements[1]["name"] != "face"):
            raise ValueError("ASCII PLY must declare vertices followed by faces")
        vertex_element, face_element = elements
        vertex_properties = vertex_element["properties"]
        if (not 0 < vertex_element["count"] <= MAX_EDIT_TRIANGLES * 3 or
                not 0 < face_element["count"] <= MAX_EDIT_TRIANGLES or
                any(prop[0] != "scalar" for prop in vertex_properties) or
                not 3 <= len(vertex_properties) <= 16 or
                len({prop[2] for prop in vertex_properties}) != len(vertex_properties) or
                not {"x", "y", "z"}.issubset({prop[2] for prop in vertex_properties}) or
                len(face_element["properties"]) != 1 or
                face_element["properties"][0][0] != "list" or
                face_element["properties"][0][3] not in {"vertex_indices", "vertex_index"}):
            raise ValueError("ASCII PLY must contain bounded XYZ vertices and indexed faces")
        coordinate_indices = tuple(next(index for index, prop in enumerate(vertex_properties)
                                        if prop[2] == axis) for axis in ("x", "y", "z"))
        vertices = []
        for index in range(vertex_element["count"]):
            if index % 1024 == 0:
                if cancelled():
                    raise Cancelled()
                progress(0.1 + 0.35 * index / vertex_element["count"])
            raw = stream.readline(4097)
            if not raw or len(raw) > 4096 or not raw.endswith(b"\n"):
                raise ValueError("ASCII PLY vertex record is truncated or oversized")
            digest.update(raw)
            try:
                values = raw.decode("ascii", "strict").split()
                if len(values) != len(vertex_properties):
                    raise ValueError
                parsed = []
                for token, property_schema in zip(values, vertex_properties):
                    property_type = property_schema[1]
                    if property_type in {"char", "uchar", "short", "ushort", "int", "uint"}:
                        value = int(token)
                        limits = {"char":(-128, 127), "uchar":(0, 255),
                                  "short":(-32768, 32767), "ushort":(0, 65535),
                                  "int":(-2147483648, 2147483647),
                                  "uint":(0, 4294967295)}[property_type]
                        if not limits[0] <= value <= limits[1]:
                            raise ValueError
                        parsed.append(float(value))
                    else:
                        value = float(token)
                        if not math.isfinite(value) or abs(value) > 1e30:
                            raise ValueError
                        parsed.append(value)
                point = tuple(parsed[position] for position in coordinate_indices)
            except (UnicodeDecodeError, ValueError):
                raise ValueError("ASCII PLY vertex record is invalid") from None
            if not all(math.isfinite(value) and abs(value) <= 1e30 for value in point):
                raise ValueError("PLY contains non-finite or excessive coordinates")
            vertices.append(point)

        triangles = []
        for index in range(face_element["count"]):
            if index % 512 == 0:
                if cancelled():
                    raise Cancelled()
                progress(0.45 + 0.5 * index / face_element["count"])
            raw = stream.readline(4097)
            if not raw or len(raw) > 4096 or not raw.endswith(b"\n"):
                raise ValueError("ASCII PLY face record is truncated or oversized")
            digest.update(raw)
            try:
                values = [int(value) for value in raw.decode("ascii", "strict").split()]
            except (UnicodeDecodeError, ValueError):
                raise ValueError("ASCII PLY face record is invalid") from None
            if not values or not 3 <= values[0] <= 32 or len(values) != values[0] + 1:
                raise ValueError("ASCII PLY faces must contain 3 to 32 vertex indices")
            indices = values[1:]
            if any(vertex < 0 or vertex >= len(vertices) for vertex in indices):
                raise ValueError("ASCII PLY contains an invalid vertex index")
            face_triangles = _triangulate_convex_face([vertices[vertex] for vertex in indices])
            if len(triangles) + len(face_triangles) > MAX_EDIT_TRIANGLES:
                raise ValueError("ASCII PLY conversion exceeds 50,000 triangles")
            triangles.extend(face_triangles)

        if stream.read(1):
            raise ValueError("ASCII PLY contains undeclared trailing data")
        if source.stat().st_size != size:
            raise ValueError("PLY changed while it was being converted")

    created = False
    try:
        with destination.open("xb") as output:
            created = True
            output.write(b"Meshory bounded ASCII PLY conversion".ljust(80, b"\0"))
            output.write(struct.pack("<I", len(triangles)))
            for index, triangle in enumerate(triangles):
                if index % 512 == 0 and cancelled():
                    raise Cancelled()
                face_normal = normal(triangle)
                if face_normal == (0.0, 0.0, 0.0):
                    raise ValueError("ASCII PLY contains a degenerate triangle")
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
    return {"format": "stl", "source_encoding": "ascii", "triangles": len(triangles),
            "vertices": vertex_element["count"], "input_bytes": size,
            "output_bytes": destination.stat().st_size, "source_sha256": digest.hexdigest()}


def obj_to_ply(source: Path, destination: Path, progress, cancelled) -> dict:
    """Convert supported OBJ geometry to binary PLY through checked binary STL."""
    try:
        with tempfile.TemporaryDirectory(prefix="meshory-convert-", dir=destination.parent) as scratch:
            intermediate = Path(scratch) / "validated.stl"
            obj_result = obj_to_stl(
                source, intermediate, lambda value: progress(value * 0.55), cancelled)
            ply_result = stl_to_ply(
                intermediate, destination, lambda value: progress(0.55 + value * 0.45),
                cancelled)
            if cancelled():
                raise Cancelled()
            progress(1.0)
            return {
                **ply_result,
                "format": "ply",
                "source_sha256": obj_result["source_sha256"],
                "lossless": False,
                "losses": [
                    "OBJ object/group names, texture coordinates, normals and materials are not preserved",
                    "Supported convex polygons are triangulated; vertex normals are recomputed",
                ],
            }
    except BaseException:
        destination.unlink(missing_ok=True)
        raise


def ply_to_obj(source: Path, destination: Path, progress, cancelled) -> dict:
    """Convert supported ASCII/binary PLY geometry to OBJ through checked STL."""
    try:
        with tempfile.TemporaryDirectory(prefix="meshory-convert-", dir=destination.parent) as scratch:
            intermediate = Path(scratch) / "validated.stl"
            ply_result = ply_to_stl(
                source, intermediate, lambda value: progress(value * 0.55), cancelled)
            obj_result = stl_to_obj(
                intermediate, destination, lambda value: progress(0.55 + value * 0.45),
                cancelled)
            if cancelled():
                raise Cancelled()
            progress(1.0)
            return {
                **obj_result,
                "format": "obj",
                "source_sha256": ply_result["source_sha256"],
                "lossless": False,
                "losses": [
                    "PLY properties beyond XYZ coordinates and face vertex indices are not preserved",
                    "Supported convex polygons are triangulated; vertex normals are recomputed",
                ],
            }
    except BaseException:
        destination.unlink(missing_ok=True)
        raise
