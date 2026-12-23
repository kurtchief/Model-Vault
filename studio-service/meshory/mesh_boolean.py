"""Bounded, validated Boolean operations for generated closed meshes."""

from __future__ import annotations

from collections.abc import Iterable

import manifold3d
import numpy as np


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


def to_triangles(solid: manifold3d.Manifold):
    """Yield oriented triangle coordinates from a validated Boolean result."""
    if solid.status() != manifold3d.Error.NoError or solid.is_empty():
        raise ValueError(f"Boolean result is not a nonempty manifold ({solid.status()})")
    mesh = solid.to_mesh()
    points = mesh.vert_properties[:, :3]
    for face in mesh.tri_verts:
        yield tuple(tuple(float(value) for value in points[index]) for index in face)
