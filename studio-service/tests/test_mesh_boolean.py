import pytest

from meshory.mesh_boolean import (
    from_triangles,
    subtract_closed_meshes,
    to_triangles,
    union_closed_meshes,
)


def tetrahedron(offset_x=0.0):
    a = (offset_x, 0.0, 0.0)
    b = (offset_x + 1.0, 0.0, 0.0)
    c = (offset_x, 1.0, 0.0)
    d = (offset_x, 0.0, 1.0)
    return ((a, c, b), (a, b, d), (a, d, c), (b, c, d))


def test_mesh_boolean_imports_unions_and_subtracts_closed_solids():
    first = from_triangles(tetrahedron())
    adjacent = from_triangles(tetrahedron(1.0))
    assert first.volume() == pytest.approx(1 / 6)

    joined = union_closed_meshes((first, adjacent))
    assert joined.status().name == "NoError"
    assert joined.volume() == pytest.approx(1 / 3)

    cutter = from_triangles(tetrahedron(0.2))
    reduced = subtract_closed_meshes(joined, (cutter,))
    assert reduced.status().name == "NoError"
    assert 0 < reduced.volume() < joined.volume()

    triangles = list(to_triangles(reduced))
    assert triangles
    assert from_triangles(triangles).volume() == pytest.approx(reduced.volume())
