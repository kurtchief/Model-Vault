import io
import time
from collections import Counter
from xml.etree import ElementTree as ET
from zipfile import ZipFile

import pytest
from fastapi.testclient import TestClient

from meshory.api import create_app
from meshory.mesh import Cancelled
from meshory.multicolor_sign import MulticolorSign, create_multicolor_sign

TOKEN = "synthetic-test-" + "x" * 24
AUTH = {"Authorization": "Bearer " + TOKEN}
NS = {"m": "http://schemas.microsoft.com/3dmanufacturing/core/2015/02"}


def wait_for(client, job_id):
    deadline = time.monotonic() + 15
    while time.monotonic() < deadline:
        job = client.get("/v1/jobs/" + job_id, headers=AUTH).json()
        if job["status"] in ("completed", "failed", "cancelled", "interrupted"):
            return job
        time.sleep(0.02)
    raise AssertionError("Print job did not finish")


def test_multicolor_sign_exports_closed_two_material_3mf(tmp_path):
    recipe = {
        "shape": "multicolor_sign",
        "text": "MESHORY",
        "width": 120,
        "depth": 40,
        "base": 2,
        "relief": 1,
        "base_color": "#25324A",
        "text_color": "#F3C969",
    }
    with TestClient(create_app(tmp_path, TOKEN)) as client:
        templates = client.get("/v1/templates", headers=AUTH).json()["print_templates"]
        template = next(item for item in templates if item["id"] == "X04")
        assert template["editor"] == "multicolor_sign"
        assert template["parameter_schema"]["properties"]["text"]["maxLength"] == 99
        assert client.post("/v1/print/primitives", headers=AUTH, json=recipe).status_code == 422

        response = client.post("/v1/print/primitives?format=3mf", headers=AUTH, json=recipe)
        assert response.status_code == 201
        job = wait_for(client, response.json()["id"])
        assert job["status"] == "completed", job["error"]
        assert job["result"]["format"] == "3mf"
        assert job["result"]["template"] == "X04"
        assert job["result"]["fit_report"]["colors_are_assigned_to_mesh_facets"]

        package = client.get("/v1/artifacts/" + job["result"]["sha256"], headers=AUTH).content
    with ZipFile(io.BytesIO(package)) as archive:
        model = ET.fromstring(archive.read("3D/3dmodel.model"))
    palette = model.find(".//m:basematerials", NS)
    assert [item.attrib["displaycolor"] for item in palette] == ["#25324AFF", "#F3C969FF"]
    vertices = model.findall(".//m:vertex", NS)
    faces = model.findall(".//m:triangle", NS)
    assert 10_000 < len(faces) < 100_000
    assert {face.attrib["p1"] for face in faces} == {"0", "1"}
    assert all(face.attrib["pid"] == "1" for face in faces)

    edge_counts = Counter()
    edge_winding = Counter()
    for face in faces:
        indices = [int(face.attrib[key]) for key in ("v1", "v2", "v3")]
        assert len(set(indices)) == 3 and max(indices) < len(vertices)
        for first, second in zip(indices, indices[1:] + indices[:1]):
            edge = tuple(sorted((first, second)))
            edge_counts[edge] += 1
            edge_winding[edge] += 1 if first < second else -1
    assert all(count == 2 for count in edge_counts.values())
    assert all(winding == 0 for winding in edge_winding.values())


def test_multicolor_sign_rejects_invalid_palette_and_bounds():
    valid = {"shape": "multicolor_sign", "text": "A", "width": 50, "depth": 20, "base": 2, "relief": 1}
    for changes in ({"text": "---"}, {"text_color": "#25324a"}, {"width": 29.9}, {"depth": 150.1}):
        with pytest.raises(ValueError):
            MulticolorSign.model_validate({**valid, **changes})
    for text in ("ONE\n\nTHREE", "ONE\nTWO\nTHREE\nFOUR\nFIVE", "x" * 25):
        with pytest.raises(ValueError):
            MulticolorSign.model_validate({**valid, "text": text})
    assert MulticolorSign.model_validate({**valid, "text": "MESH\nORY"})


def test_multicolor_sign_cancellation_does_not_publish_output(tmp_path):
    recipe = MulticolorSign.model_validate({
        "shape": "multicolor_sign", "text": "A", "width": 50, "depth": 20, "base": 2, "relief": 1,
    }).model_dump(mode="json")
    destination = tmp_path / "cancelled.3mf"
    with pytest.raises(Cancelled):
        create_multicolor_sign(recipe, destination, lambda _: None, lambda: True)
    assert not destination.exists()
