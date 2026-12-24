"""Bounded, validated Boolean operations for generated closed meshes."""

from __future__ import annotations

from collections.abc import Iterable
import math
import struct
from pathlib import Path

import manifold3d
import numpy as np

from .mesh import Cancelled, process_stl
from .mesh_edit import normal

MAX_BOOLEAN_INPUT_TRIANGLES = 50_000
MAX_BOOLEAN_OUTPUT_TRIANGLES = 1_000_000


def from_triangles(triangles: Iterable[tuple[tuple[float, float, float], ...]]) -> manifold3d.Manifold:
    """Import a closed, oriented triangle surface into the Boolean backend."""
    vertices: list[tuple[float, float, float]] = []
    faces: list[tuple[int, int, int]] = []
    indices: dict[tuple[float, float, float], int] = {}
    for triangle in triangles:
        face: list[int] = []
        for point in triangle:
            key = tuple(float(value) for value in point)
            index = indices.get(key)
            if index is None:
                index = len(vertices)
                indices[key] = index
                vertices.append(key)
            face.append(index)
        faces.append((face[0], face[1], face[2]))
    if not faces:
        raise ValueError("Boolean input must contain triangles")
    mesh = manifold3d.Mesh(
        np.asarray(vertices, dtype=np.float32),
        np.asarray(faces, dtype=np.uint32),
    )
    solid = manifold3d.Manifold(mesh)
    if solid.status() != manifold3d.Error.NoError or solid.is_empty():
        raise ValueError(f"Boolean input is not a closed oriented mesh ({solid.status()})")
    return solid


def union_closed_meshes(meshes: Iterable[manifold3d.Manifold]) -> manifold3d.Manifold:
    """Return a single manifold solid for intersecting or touching solids."""
    solids = tuple(meshes)
    if not solids:
        raise ValueError("Boolean union requires at least one solid")
    result = manifold3d.Manifold.batch_boolean(solids, manifold3d.OpType.Add)
    if result.status() != manifold3d.Error.NoError or result.is_empty():
        raise ValueError(f"Boolean union failed ({result.status()})")
    return result


def subtract_closed_meshes(
    solid: manifold3d.Manifold, cutters: Iterable[manifold3d.Manifold]
) -> manifold3d.Manifold:
    """Subtract a bounded set of closed tools from a closed solid."""
    tools = tuple(cutters)
    if not tools:
        return solid
    result = manifold3d.Manifold.batch_boolean(
        (solid, *tools), manifold3d.OpType.Subtract
    )
    if result.status() != manifold3d.Error.NoError or result.is_empty():
        raise ValueError(f"Boolean difference failed ({result.status()})")
    return result


def intersect_closed_meshes(solids: Iterable[manifold3d.Manifold]) -> manifold3d.Manifold:
    """Return the common volume of two or more validated closed solids."""
    operands = tuple(solids)
    if len(operands) < 2:
        raise ValueError("Boolean intersection requires at least two solids")
    result = manifold3d.Manifold.batch_boolean(operands, manifold3d.OpType.Intersect)
    if result.status() != manifold3d.Error.NoError or result.is_empty():
        raise ValueError(f"Boolean intersection failed ({result.status()})")
    return result


def _read_binary_stl_solid(path: Path, cancelled, progress) -> manifold3d.Manifold:
    size = path.stat().st_size
    if not 84 <= size <= 64 * 1024 * 1024:
        raise ValueError("Boolean input size is outside the supported range")
    with path.open("rb") as stream:
        header = stream.read(84)
        count = struct.unpack_from("<I", header, 80)[0]
        if not 0 < count <= MAX_BOOLEAN_INPUT_TRIANGLES or size != 84 + count * 50:
            raise ValueError("Boolean input must be a complete binary STL with at most 50,000 triangles")
        triangles = []
        for index in range(count):
            if index % 512 == 0:
                if cancelled():
                    raise Cancelled()
                progress(index / count)
            record = struct.unpack("<12fH", stream.read(50))
            if not all(math.isfinite(value) for value in record[:12]):
                raise ValueError("Boolean input contains non-finite coordinates")
            triangles.append(tuple(tuple(float(record[3 + vertex * 3 + axis])
                                         for axis in range(3)) for vertex in range(3)))
    return from_triangles(triangles)


def boolean_stl(source: Path, operand: Path, destination: Path, operation: str,
                progress, cancelled) -> dict:
    """Combine two bounded closed binary STL artifacts without modifying either input."""
    if operation not in ("union", "difference", "intersection"):
        raise ValueError("Unsupported Boolean operation")
    first = _read_binary_stl_solid(source, cancelled, lambda value: progress(value * 0.2))
    second = _read_binary_stl_solid(operand, cancelled,
                                    lambda value: progress(0.2 + value * 0.2))
    if cancelled():
        raise Cancelled()
    if operation == "union":
        result = union_closed_meshes((first, second))
    elif operation == "difference":
        result = subtract_closed_meshes(first, (second,))
    else:
        result = intersect_closed_meshes((first, second))
    triangle_count = result.num_tri()
    if triangle_count <= 0 or triangle_count > MAX_BOOLEAN_OUTPUT_TRIANGLES:
        raise ValueError("Boolean result triangle count is outside the supported range")
    created = False
    try:
        output = destination.open("xb")
        created = True
        with output:
            output.write(f"Meshory Boolean {operation}".encode("ascii").ljust(80, b"\0"))
            output.write(struct.pack("<I", triangle_count))
            for index, triangle in enumerate(to_triangles(result)):
                if index % 1024 == 0:
                    if cancelled():
                        raise Cancelled()
                    progress(0.4 + 0.6 * index / triangle_count)
                output.write(struct.pack("<12fH", *normal(triangle),
                                         *(value for point in triangle for value in point), 0))
        checked = process_stl(destination, None, 1, (0, 0, 0),
                              lambda value: progress(0.9 + value * 0.1), cancelled)
        if checked["triangles"] != triangle_count or checked["degenerate_triangles"]:
            raise ValueError("Serialized Boolean output failed STL validation")
    except BaseException:
        if created:
            destination.unlink(missing_ok=True)
        raise
    if cancelled():
        if created:
            destination.unlink(missing_ok=True)
        raise Cancelled()
    progress(1.0)
    return {"format": "stl", "operation": operation, "triangles": triangle_count,
            "volume": result.volume(), "closed_manifold": True,
            "source_preserved": True}


def to_triangles(solid: manifold3d.Manifold):
    """Yield oriented triangle coordinates from a validated Boolean result."""
    if solid.status() != manifold3d.Error.NoError or solid.is_empty():
        raise ValueError(f"Boolean result is not a nonempty manifold ({solid.status()})")
    mesh = solid.to_mesh()
    points = mesh.vert_properties[:, :3]
    for face in mesh.tri_verts:
        yield tuple(tuple(float(value) for value in points[index]) for index in face)
