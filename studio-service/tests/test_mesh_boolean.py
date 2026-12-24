import struct

import pytest

from meshory.mesh_boolean import (
    from_triangles,
    boolean_stl,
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


def _write_stl(path, triangles):
    with path.open("wb") as output:
        output.write(b"synthetic boolean input".ljust(80, b"\0"))
        output.write(struct.pack("<I", len(triangles)))
        for triangle in triangles:
            output.write(struct.pack("<12fH", 0, 0, 0,
                                     *(coordinate for point in triangle for coordinate in point), 0))


@pytest.mark.parametrize("operation", ("union", "difference", "intersection"))
def test_bounded_boolean_stl_workflow_emits_closed_result_and_preserves_inputs(tmp_path, operation):
    source = tmp_path / "source.stl"
    operand = tmp_path / "operand.stl"
    destination = tmp_path / "result.stl"
    _write_stl(source, tetrahedron())
    _write_stl(operand, tetrahedron(0.2))
    originals = source.read_bytes(), operand.read_bytes()
    progress = []

    result = boolean_stl(source, operand, destination, operation, progress.append,
                         lambda: False)

    assert result["operation"] == operation and result["closed_manifold"]
    assert result["triangles"] > 0 and result["volume"] > 0
    assert progress[-1] == 1.0
    assert (source.read_bytes(), operand.read_bytes()) == originals
    assert destination.is_file()
    output = destination.read_bytes()
    assert output[80:84] == struct.pack("<I", result["triangles"])
    assert len(output) == 84 + result["triangles"] * 50


def test_boolean_cancellation_removes_partial_output(tmp_path):
    source = tmp_path / "source.stl"
    operand = tmp_path / "operand.stl"
    destination = tmp_path / "partial.stl"
    _write_stl(source, tetrahedron())
    _write_stl(operand, tetrahedron(0.2))

    calls = 0

    def cancel_during_output():
        nonlocal calls
        calls += 1
        return calls >= 5

    from meshory.mesh import Cancelled
    with pytest.raises(Cancelled):
        boolean_stl(source, operand, destination, "union", lambda _: None,
                    cancel_during_output)
    assert not destination.exists()


def test_boolean_does_not_replace_or_remove_an_existing_destination(tmp_path):
    source = tmp_path / "source.stl"
    operand = tmp_path / "operand.stl"
    destination = tmp_path / "existing.stl"
    _write_stl(source, tetrahedron())
    _write_stl(operand, tetrahedron(0.2))
    existing = b"user data that must survive"
    destination.write_bytes(existing)

    with pytest.raises(FileExistsError):
        boolean_stl(source, operand, destination, "union", lambda _: None,
                    lambda: False)
    assert destination.read_bytes() == existing
