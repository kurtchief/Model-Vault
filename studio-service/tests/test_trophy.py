import io
import struct
import time
from collections import Counter
from xml.etree import ElementTree as ET
from zipfile import ZipFile

import pytest
from fastapi.testclient import TestClient

from meshory.api import create_app
from meshory.mesh import Cancelled
from meshory.print_primitives import create_primitive
from meshory.trophy import Trophy, create_trophy

TOKEN = "synthetic-test-" + "x" * 24
AUTH = {"Authorization": "Bearer " + TOKEN}
NS = {"m": "http://schemas.microsoft.com/3dmanufacturing/core/2015/02"}


def recipe():
    return {
        "shape": "trophy",
        "base_diameter": 48,
        "base_height": 4,
        "stem_diameter": 9,
        "stem_height": 24,
        "cup_diameter": 38,
        "cup_height": 28,
        "wall_thickness": 1.6,
    }


def assert_closed_stl(data):
    count = struct.unpack_from("<I", data, 80)[0]
    assert len(data) == 84 + count * 50
    edges = Counter()
    winding = Counter()
    for index in range(count):
        record = struct.unpack_from("<12fH", data, 84 + index * 50)
        points = [tuple(record[3 + vertex * 3:6 + vertex * 3]) for vertex in range(3)]
        assert len(set(points)) == 3
        for first, second in zip(points, points[1:] + points[:1]):
            edge = tuple(sorted((first, second)))
            edges[edge] += 1
            winding[edge] += 1 if first < second else -1
    assert all(value == 2 for value in edges.values())
    assert all(value == 0 for value in winding.values())
    return count


def test_trophy_exports_closed_dimensioned_stl_and_3mf(tmp_path):
    source = tmp_path / "trophy.stl"
    result = create_primitive(recipe(), source, lambda _: None, lambda: False)
    data = source.read_bytes()
    count = assert_closed_stl(data)
    assert result["template"] == "X09"
    assert result["triangles"] == count
    fit = result["fit_report"]
    assert fit["base_diameter_mm"] == 48
    assert fit["stem_diameter_mm"] == 9
    assert fit["cup_opening_diameter_mm"] == pytest.approx(34.8)
    assert fit["cup_wall_mm"] == 1.6
    assert fit["overall_height_mm"] == 56
    assert fit["overall_envelope_mm"] == pytest.approx([48, 48, 56])
    assert result["dimensions_mm"] == pytest.approx([48, 48, 56])
    assert fit["handles"] is False and fit["engraving"] is False

    with TestClient(create_app(tmp_path / "service", TOKEN)) as client:
        templates = client.get("/v1/templates", headers=AUTH).json()["print_templates"]
        entry = next(item for item in templates if item["id"] == "X09")
        assert entry["editor"] == "trophy"
        assert entry["parameter_schema"]["properties"]["wall_thickness"]["minimum"] == 1
        assert entry["parameter_schema"]["properties"]["inscription"]["maxLength"] == 99
        response = client.post("/v1/print/primitives?format=3mf", headers=AUTH, json=recipe())
        assert response.status_code == 201
        job_id = response.json()["id"]
        job = client.get("/v1/jobs/" + job_id, headers=AUTH).json()
        for _ in range(500):
            if job["status"] in ("completed", "failed", "cancelled", "interrupted"):
                break
            time.sleep(0.02)
            job = client.get("/v1/jobs/" + job_id, headers=AUTH).json()
        assert job["status"] == "completed", job.get("error")
        assert job["result"]["format"] == "3mf"
        assert job["result"]["template"] == "X09"
        package = client.get("/v1/artifacts/" + job["result"]["sha256"], headers=AUTH).content

    with ZipFile(io.BytesIO(package)) as archive:
        model = ET.fromstring(archive.read("3D/3dmodel.model"))
    vertices = model.findall(".//m:vertex", NS)
    faces = model.findall(".//m:triangle", NS)
    assert len(faces) == count
    assert len(vertices) > 100
    assert max(float(vertex.attrib["z"]) for vertex in vertices) == pytest.approx(56)
    edge_counts = Counter()
    edge_winding = Counter()
    for face in faces:
        points = [int(face.attrib[key]) for key in ("v1", "v2", "v3")]
        assert len(set(points)) == 3 and max(points) < len(vertices)
        for first, second in zip(points, points[1:] + points[:1]):
            edge = tuple(sorted((first, second)))
            edge_counts[edge] += 1
            edge_winding[edge] += 1 if first < second else -1
    assert all(value == 2 for value in edge_counts.values())
    assert all(value == 0 for value in edge_winding.values())


def test_trophy_rejects_unprintable_proportions_and_cleans_cancellation(tmp_path):
    for changes in (
        {"cup_diameter": 15},
        {"cup_height": 4.8},
        {"base_diameter": 20},
        {"stem_height": 100},
        {"inscription":"ONE\n\nTHREE"},
        {"inscription":"ONE\nTWO\nTHREE\nFOUR\nFIVE"},
        {"inscription":"x" * 25},
    ):
        with pytest.raises(ValueError):
            Trophy.model_validate({**recipe(), **changes})

    cancelled = tmp_path / "cancelled.stl"
    with pytest.raises(Cancelled):
        create_trophy(Trophy.model_validate(recipe()).model_dump(mode="json"), cancelled,
                      lambda _: None, lambda: True)
    assert not cancelled.exists()


def test_trophy_optional_handles_are_fused_closed_and_reported(tmp_path):
    destination = tmp_path / "handled.stl"
    result = create_trophy({**recipe(), "handles": True}, destination,
                           lambda _: None, lambda: False)
    assert result["fit_report"]["handles"] is True
    assert result["fit_report"]["handle_projection_mm"] == 14
    assert result["degenerate_triangles"] == 0
    assert result["triangles"] == assert_closed_stl(destination.read_bytes())
    assert result["bounds_max"][0] > recipe()["cup_diameter"] / 2 + 10
    assert result["fit_report"]["overall_width_mm"] == pytest.approx(66)
    assert result["fit_report"]["overall_depth_mm"] == pytest.approx(48)
    assert result["fit_report"]["overall_height_mm"] == pytest.approx(56)


def test_trophy_fit_report_includes_handles_past_the_cup_rim(tmp_path):
    small_cup = {**recipe(), "cup_diameter":24, "cup_height":12,
                 "handles":True, "handle_projection":24, "handle_tube_diameter":6}
    destination = tmp_path / "small-cup-handled.stl"
    result = create_trophy(small_cup, destination, lambda _: None, lambda: False)
    fit = result["fit_report"]
    measured = [result["bounds_max"][axis] - result["bounds_min"][axis]
                for axis in range(3)]
    assert fit["overall_envelope_mm"] == pytest.approx(measured)
    assert result["dimensions_mm"] == pytest.approx(measured)
    assert fit["overall_width_mm"] == pytest.approx(72)
    assert fit["overall_depth_mm"] == pytest.approx(48)
    assert fit["overall_height_mm"] == pytest.approx(41.8)
    assert fit["overall_height_mm"] > small_cup["base_height"] + small_cup["stem_height"] + small_cup["cup_height"]


def test_trophy_raised_inscription_plaque_is_fused_and_bounded(tmp_path):
    destination = tmp_path / "inscribed.stl"
    result = create_trophy({**recipe(), "inscription":"Γειά\n2026",
                            "inscription_font":"ibm_plex_sans_semibold"}, destination,
                           lambda _: None, lambda: False)
    assert result["fit_report"]["raised_inscription"] is True
    assert result["fit_report"]["inscription_text"] == "Γειά\n2026"
    assert result["fit_report"]["inscription_line_count"] == 2
    assert result["fit_report"]["inscription_font"] == "IBM Plex Sans"
    assert result["fit_report"]["inscription_font_id"] == "ibm_plex_sans_semibold"
    assert result["fit_report"]["inscription_font_license"] == "SIL Open Font License 1.1"
    assert result["fit_report"]["engraving"] is False
    assert result["degenerate_triangles"] == 0
    assert result["triangles"] == assert_closed_stl(destination.read_bytes())

    recessed = tmp_path / "recessed.stl"
    cut_result = create_trophy({**recipe(), "inscription":"MVP\n2026",
                                "inscription_style":"recessed"}, recessed,
                               lambda _: None, lambda: False)
    assert cut_result["fit_report"]["raised_inscription"] is False
    assert cut_result["fit_report"]["engraving"] is True
    assert cut_result["fit_report"]["inscription_line_count"] == 2
    assert cut_result["fit_report"]["inscription_depth_mm"] == 0.6
    assert cut_result["degenerate_triangles"] == 0
    assert cut_result["triangles"] == assert_closed_stl(recessed.read_bytes())

    with TestClient(create_app(tmp_path / "service", TOKEN)) as client:
        response = client.post("/v1/print/primitives?format=3mf", headers=AUTH,
                               json={**recipe(), "handles":True, "inscription":"MVP\n2026",
                                     "inscription_style":"recessed"})
        assert response.status_code == 201
        job = client.get("/v1/jobs/" + response.json()["id"], headers=AUTH).json()
        for _ in range(500):
            if job["status"] in ("completed", "failed", "cancelled", "interrupted"):
                break
            time.sleep(0.02)
            job = client.get("/v1/jobs/" + response.json()["id"], headers=AUTH).json()
        assert job["status"] == "completed", job.get("error")
        assert job["result"]["fit_report"]["raised_inscription"] is False
        assert job["result"]["fit_report"]["engraving"] is True
        assert job["result"]["fit_report"]["inscription_line_count"] == 2
        assert job["result"]["fit_report"]["handles"] is True
        assert job["result"]["fit_report"]["overall_envelope_mm"] == pytest.approx([66, 48, 56])
        package = client.get("/v1/artifacts/" + job["result"]["sha256"], headers=AUTH).content
    with ZipFile(io.BytesIO(package)) as archive:
        model = ET.fromstring(archive.read("3D/3dmodel.model"))
    assert model.findall(".//m:triangle", NS)
