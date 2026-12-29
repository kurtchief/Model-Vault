import struct

import pytest

from meshory.mesh import Cancelled
from meshory.mesh_deviation import evaluate_deviation_limit, sampled_surface_deviation


def write_stl(path, triangles):
    records = [struct.pack("<12fH", 0, 0, 1,
                           *(coordinate for point in triangle for coordinate in point), 0)
               for triangle in triangles]
    path.write_bytes(b"deviation fixture".ljust(80, b"\0") + struct.pack("<I", len(triangles)) +
                     b"".join(records))


def test_identical_surface_has_zero_sampled_deviation(tmp_path):
    triangle = ((0, 0, 0), (1, 0, 0), (0, 1, 0))
    source, output = tmp_path / "source.stl", tmp_path / "output.stl"
    write_stl(source, [triangle])
    write_stl(output, [triangle])
    result = sampled_surface_deviation(source, output)
    assert result["status"] == "sampled"
    assert result["sample_count"] == 8
    assert result["max_distance"] == pytest.approx(0, abs=1e-12)
    assert result["rms_distance"] == pytest.approx(0, abs=1e-12)


def test_translated_surface_reports_symmetric_distance_and_units(tmp_path):
    source, output = tmp_path / "source.stl", tmp_path / "output.stl"
    write_stl(source, [((0, 0, 0), (1, 0, 0), (0, 1, 0))])
    write_stl(output, [((0, 0, 2), (1, 0, 2), (0, 1, 2))])
    result = sampled_surface_deviation(source, output)
    assert result["max_distance"] == pytest.approx(2)
    assert result["rms_distance"] == pytest.approx(2)
    assert result["units"] == "source_model_units"


def test_retriangulated_coplanar_surface_remains_close(tmp_path):
    source, output = tmp_path / "source.stl", tmp_path / "output.stl"
    write_stl(source, [((0, 0, 0), (1, 0, 0), (1, 1, 0)),
                       ((0, 0, 0), (1, 1, 0), (0, 1, 0))])
    write_stl(output, [((0, 0, 0), (1, 0, 0), (0, 1, 0)),
                       ((1, 0, 0), (1, 1, 0), (0, 1, 0))])
    result = sampled_surface_deviation(source, output)
    assert result["status"] == "sampled"
    assert result["max_distance"] == pytest.approx(0, abs=1e-12)


def test_degenerate_triangles_do_not_crash_distance_query(tmp_path):
    source, output = tmp_path / "source.stl", tmp_path / "output.stl"
    degenerate = ((0, 0, 0), (1, 0, 0), (2, 0, 0))
    write_stl(source, [degenerate])
    write_stl(output, [degenerate])
    assert sampled_surface_deviation(source, output)["max_distance"] == pytest.approx(0, abs=1e-12)


def test_large_inputs_report_bounded_skip_instead_of_unbounded_work(tmp_path):
    source, output = tmp_path / "source.stl", tmp_path / "output.stl"
    record = struct.pack("<12fH", 0, 0, 1, 0, 0, 0, 1, 0, 0, 0, 1, 0, 0)
    source.write_bytes(b"large".ljust(80, b"\0") + struct.pack("<I", 50_001) + record * 50_001)
    write_stl(output, [((0, 0, 0), (1, 0, 0), (0, 1, 0))])
    result = sampled_surface_deviation(source, output)
    assert result == {"status": "not_computed", "reason": "triangle_limit",
                      "max_distance": None, "rms_distance": None}


def test_sampling_observes_cancellation(tmp_path):
    source, output = tmp_path / "source.stl", tmp_path / "output.stl"
    triangle = ((0, 0, 0), (1, 0, 0), (0, 1, 0))
    write_stl(source, [triangle] * 16)
    write_stl(output, [triangle] * 16)
    with pytest.raises(Cancelled):
        sampled_surface_deviation(source, output, lambda: True)


def test_user_deviation_gate_passes_fails_and_fails_closed_when_unavailable():
    sampled = {"status": "sampled", "max_distance": 0.2}
    assert evaluate_deviation_limit(sampled, 0.25)["status"] == "within_limit"
    failed = evaluate_deviation_limit(sampled, 0.1)
    assert failed["status"] == "exceeds_limit" and failed["passed"] is False
    unavailable = evaluate_deviation_limit({"status": "not_computed"}, 0.25)
    assert unavailable["status"] == "unverified" and unavailable["passed"] is False
    assert evaluate_deviation_limit(sampled, None)["status"] == "not_requested"
