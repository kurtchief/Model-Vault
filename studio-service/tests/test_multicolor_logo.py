import io
import time
from collections import Counter
from hashlib import sha256
from xml.etree import ElementTree as ET
from zipfile import ZipFile

import pytest
from fastapi.testclient import TestClient
from PIL import Image, ImageDraw

from meshory.api import create_app
from meshory.image_tools import ImageRecipe
from meshory.mesh import Cancelled
from meshory.multicolor_logo import create_multicolor_logo

TOKEN = "synthetic-test-" + "x" * 24
AUTH = {"Authorization": "Bearer " + TOKEN}
NS = {"m": "http://schemas.microsoft.com/3dmanufacturing/core/2015/02"}


def recipe():
    return {
        "operation": "relief",
        "width": 512,
        "scale_factor": 2,
        "brightness": 1,
        "contrast": 1,
        "saturation": 1,
        "key_color": "#00FF00",
        "tolerance": 30,
        "width_mm": 80,
        "base_mm": 2,
        "relief_mm": 1.2,
        "resolution": 32,
        "invert": False,
        "normal_strength": 1,
        "template_id": "X13",
        "border_mm": 6,
        "base_color": "#303030",
        "palette": ["#F02040", "#20A0E0", "#F0D020"],
    }


def logo_image():
    image = Image.new("RGBA", (32, 32), (0, 0, 0, 0))
    draw = ImageDraw.Draw(image)
    draw.rectangle((0, 0, 15, 31), fill="#F02040")
    draw.rectangle((16, 0, 31, 15), fill="#20A0E0")
    draw.rectangle((16, 16, 31, 31), fill="#F0D020")
    return image


def assert_closed_by_material(model):
    faces = model.findall(".//m:triangle", NS)
    vertices = model.findall(".//m:vertex", NS)
    edges_by_material = {}
    winding_by_material = {}
    for face in faces:
        material = int(face.attrib["p1"])
        indices = [int(face.attrib[key]) for key in ("v1", "v2", "v3")]
        assert len(set(indices)) == 3
        assert max(indices) < len(vertices)
        edges = edges_by_material.setdefault(material, Counter())
        winding = winding_by_material.setdefault(material, Counter())
        for first, second in zip(indices, indices[1:] + indices[:1]):
            edge = tuple(sorted((first, second)))
            edges[edge] += 1
            winding[edge] += 1 if first < second else -1
    assert len(edges_by_material) >= 3
    assert all(count == 2 for edges in edges_by_material.values() for count in edges.values())
    assert all(value == 0 for winding in winding_by_material.values() for value in winding.values())
    return len(faces), len(vertices), len(edges_by_material)


def test_multicolor_logo_creates_closed_palette_shells_and_fit_report(tmp_path):
    progress = []
    destination = tmp_path / "logo.3mf"
    result = create_multicolor_logo(
        logo_image(), destination, recipe(), progress.append, lambda: False
    )

    assert result["template"] == "X13"
    assert result["format"] == "3mf"
    assert result["units"] == "mm"
    assert result["fit_report"]["width_mm"] == 80
    assert result["fit_report"]["base_mm"] == 2
    assert result["fit_report"]["total_height_mm"] == pytest.approx(3.2)
    assert result["fit_report"]["grid_cells"] == [32, 32]
    assert len(result["fit_report"]["material_colors"]) == 4
    assert progress == sorted(progress) and progress[-1] == 1

    with ZipFile(destination) as package:
        model = ET.fromstring(package.read("3D/3dmodel.model"))
    assert model.attrib["unit"] == "millimeter"
    faces, vertices, materials = assert_closed_by_material(model)
    assert faces == result["triangles"]
    assert vertices > 32 * 32
    assert materials == result["materials"] == 4


def test_multicolor_logo_rejects_out_of_bounds_and_cleans_cancellation(tmp_path):
    for changes in (
        {"width_mm": 19.9},
        {"base_mm": 0.9},
        {"relief_mm": 3.1},
        {"resolution": 97},
        {"base_color": "#F02040"},
    ):
        with pytest.raises(ValueError):
            ImageRecipe.model_validate({**recipe(), **changes})

    destination = tmp_path / "cancelled.3mf"
    with pytest.raises(Cancelled):
        create_multicolor_logo(logo_image(), destination, recipe(), lambda _: None, lambda: True)
    assert not destination.exists()
    assert list(tmp_path.iterdir()) == []


def test_multicolor_logo_gallery_and_authenticated_job_endpoint(tmp_path):
    image_data = io.BytesIO()
    logo_image().save(image_data, format="PNG")
    payload = image_data.getvalue()
    digest = sha256(payload).hexdigest()

    with TestClient(create_app(tmp_path / "service", TOKEN)) as client:
        presets = client.get("/v1/templates", headers=AUTH).json()["print_templates"]
        preset = next(item for item in presets if item["id"] == "X13")
        assert preset["editor"] == "multicolor_logo"
        assert preset["parameter_schema"]["properties"]["resolution"]["maximum"] == 96

        assert client.put(f"/v1/artifacts/{digest}", headers=AUTH, content=payload).status_code == 201
        body = {"sha256": digest, "recipe": recipe()}
        assert client.post("/v1/images/process?format=stl", headers=AUTH, json=body).status_code == 422
        response = client.post("/v1/images/process?format=3mf", headers=AUTH, json=body)
        assert response.status_code == 201

        job = client.get(f"/v1/jobs/{response.json()['id']}", headers=AUTH).json()
        for _ in range(500):
            if job["status"] in ("completed", "failed", "cancelled", "interrupted"):
                break
            time.sleep(0.02)
            job = client.get(f"/v1/jobs/{response.json()['id']}", headers=AUTH).json()
        assert job["status"] == "completed", job.get("error")
        assert job["result"]["template"] == "X13"
        artifact = client.get(f"/v1/artifacts/{job['result']['sha256']}", headers=AUTH)
        assert artifact.status_code == 200
        assert artifact.content[:2] == b"PK"
