import hashlib
import io
import time
import xml.etree.ElementTree as ET
from zipfile import ZipFile

import pytest
from PIL import Image
from fastapi.testclient import TestClient
from pydantic import ValidationError

from meshory.api import create_app
from meshory.image_tools import ImageRecipe, process_image
from meshory.mesh import Cancelled


TOKEN = "test-token-" + "x" * 32
AUTH = {"Authorization": "Bearer " + TOKEN}
NS = "http://schemas.microsoft.com/3dmanufacturing/core/2015/02"


def striped_png_bytes():
    image = Image.new("RGB", (64, 48))
    pixels = image.load()
    for y in range(image.height):
        for x in range(image.width):
            value = 24 if x < 21 else 128 if x < 43 else 244
            pixels[x, y] = (value, value, value)
    output = io.BytesIO()
    image.save(output, format="PNG")
    return output.getvalue()


def recipe(**overrides):
    value = {
        "operation": "relief",
        "width_mm": 80,
        "base_mm": 2,
        "relief_mm": 1.2,
        "resolution": 32,
        "invert": False,
        "template_id": "X07",
        "base_color": "#303030",
        "palette": ["#CC3300", "#FFCC00", "#FFFFFF"],
    }
    value.update(overrides)
    return value


def test_layered_relief_exports_a_closed_mesh_with_real_palette_facets(tmp_path):
    source = tmp_path / "source.png"
    first = tmp_path / "first.3mf"
    second = tmp_path / "second.3mf"
    source.write_bytes(striped_png_bytes())
    settings = recipe()

    result = process_image(source, first, settings, lambda _value: None, lambda: False)
    repeated = process_image(source, second, settings, lambda _value: None, lambda: False)

    assert result["format"] == "3mf" and result["template"] == "X07"
    assert result["materials"] == 4 and result["triangles"] > 1000
    assert result["fit_report"]["grid_cells"] == [32, 24]
    assert result["fit_report"]["relief_mm"] == pytest.approx(1.2)
    assert result["fit_report"]["total_height_mm"] == pytest.approx(3.2)
    assert first.read_bytes() == second.read_bytes()

    with ZipFile(first) as package:
        model = ET.fromstring(package.read("3D/3dmodel.model"))
    materials = model.findall(f".//{{{NS}}}basematerials/{{{NS}}}base")
    triangles = model.findall(f".//{{{NS}}}triangle")
    vertices = model.findall(f".//{{{NS}}}vertex")
    assignments = {int(triangle.attrib["p1"]) for triangle in triangles}
    assert [material.attrib["displaycolor"] for material in materials] == [
        "#303030FF", "#CC3300FF", "#FFCC00FF", "#FFFFFFFF"
    ]
    assert assignments == {0, 1, 2, 3}
    assert max(float(vertex.attrib["z"]) for vertex in vertices) == pytest.approx(3.2)
    assert result["triangles"] == len(triangles)
    edges = {}
    for triangle in triangles:
        face = [int(triangle.attrib[f"v{i}"]) for i in (1, 2, 3)]
        for start, end in zip(face, face[1:] + face[:1]):
            key = (min(start, end), max(start, end))
            count, winding = edges.get(key, (0, 0))
            edges[key] = (count + 1, winding + (1 if start < end else -1))
    assert all(count == 2 and winding == 0 for count, winding in edges.values())


def test_layered_relief_schema_rejects_duplicate_colors_and_unbounded_grid():
    assert ImageRecipe.model_validate(recipe()).template_id == "X07"
    with pytest.raises(ValidationError):
        ImageRecipe.model_validate(recipe(palette=["#303030", "#FFFFFF"]))
    with pytest.raises(ValidationError):
        ImageRecipe.model_validate(recipe(resolution=65))
    with pytest.raises(ValidationError):
        ImageRecipe.model_validate(recipe(palette=["#FF0000", "#GG0000"]))


def test_layered_relief_cancellation_does_not_publish_partial_output(tmp_path):
    source = tmp_path / "source.png"
    destination = tmp_path / "cancelled.3mf"
    source.write_bytes(striped_png_bytes())

    with pytest.raises(Cancelled):
        process_image(source, destination, recipe(), lambda _value: None, lambda: True)

    assert not destination.exists()


def test_mid_process_cancellation_removes_staged_3mf(tmp_path):
    source = tmp_path / "source.png"
    destination = tmp_path / "cancelled.3mf"
    source.write_bytes(striped_png_bytes())
    state = {"cancel": False}

    def report(value):
        if value >= 0.5:
            state["cancel"] = True

    with pytest.raises(Cancelled):
        process_image(source, destination, recipe(), report, lambda: state["cancel"])

    assert not destination.exists()
    assert not list(tmp_path.glob(".meshory-x07-*"))


def test_black_image_is_a_closed_base_only_surface(tmp_path):
    source = tmp_path / "black.png"
    destination = tmp_path / "base-only.3mf"
    Image.new("RGB", (32, 24), (0, 0, 0)).save(source)

    result = process_image(source, destination, recipe(), lambda _value: None, lambda: False)

    assert result["materials"] == 1
    assert result["fit_report"]["relief_mm"] == 0
    with ZipFile(destination) as package:
        model = ET.fromstring(package.read("3D/3dmodel.model"))
    vertices = model.findall(f".//{{{NS}}}vertex")
    assert {float(vertex.attrib["z"]) for vertex in vertices} == {0.0, 2.0}


def test_layered_relief_accepts_the_maximum_bounded_grid(tmp_path):
    source = tmp_path / "maximum-grid.png"
    destination = tmp_path / "maximum-grid.3mf"
    image = Image.new("RGB", (128, 192))
    for y in range(image.height):
        color = (32, 32, 32) if y < 64 else (144, 144, 144) if y < 128 else (248, 248, 248)
        for x in range(image.width):
            image.putpixel((x, y), color)
    image.save(source)

    result = process_image(
        source, destination, recipe(resolution=64), lambda _value: None, lambda: False
    )

    assert result["fit_report"]["grid_cells"] == [64, 96]
    assert result["triangles"] > 10_000
    assert destination.stat().st_size < 20_000_000


def test_layered_relief_does_not_overwrite_existing_destination(tmp_path):
    source = tmp_path / "source.png"
    destination = tmp_path / "reserved.3mf"
    source.write_bytes(striped_png_bytes())
    destination.write_bytes(b"existing output")

    with pytest.raises(FileExistsError):
        process_image(source, destination, recipe(), lambda _value: None, lambda: False)

    assert destination.read_bytes() == b"existing output"
    assert not list(tmp_path.glob(".meshory-x07-*"))


def test_authenticated_image_route_requires_3mf_and_completes_layered_job(tmp_path):
    data = striped_png_bytes()
    digest = hashlib.sha256(data).hexdigest()
    with TestClient(create_app(tmp_path, TOKEN)) as client:
        upload = client.put(f"/v1/artifacts/{digest}", content=data, headers=AUTH)
        assert upload.status_code == 201
        gallery = client.get("/v1/templates", headers=AUTH).json()["print_templates"]
        entry = next(template for template in gallery if template["id"] == "X07")
        assert entry["editor"] == "layered_relief"
        assert "palette" in entry["parameter_schema"]["properties"]
        payload = {"sha256": digest, "recipe": recipe()}

        wrong_format = client.post("/v1/images/process?format=stl", json=payload, headers=AUTH)
        assert wrong_format.status_code == 422
        response = client.post("/v1/images/process?format=3mf", json=payload, headers=AUTH)
        assert response.status_code == 201
        job_id = response.json()["id"]

        job = client.get(f"/v1/jobs/{job_id}", headers=AUTH).json()
        deadline = time.monotonic() + 15
        while job["status"] not in ("completed", "failed", "cancelled", "interrupted"):
            if time.monotonic() >= deadline:
                raise AssertionError("Layered relief job did not finish")
            time.sleep(0.02)
            job = client.get(f"/v1/jobs/{job_id}", headers=AUTH).json()

        assert job["status"] == "completed", job["error"]
        assert job["result"]["format"] == "3mf"
        assert job["result"]["template"] == "X07"
        assert client.get(f"/v1/artifacts/{job['result']['sha256']}", headers=AUTH).status_code == 200
