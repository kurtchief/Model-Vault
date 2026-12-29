import hashlib
import math
import struct
import sys
import threading
import time
import io
import json
import tempfile
from pathlib import Path

import pytest
from fastapi.testclient import TestClient
from PIL import Image, ImageDraw

from meshory.api import create_app
from meshory.mesh import Cancelled, process_stl
from meshory.mesh_convert import stl_to_obj, stl_to_ply
from meshory.mesh_edit import _triangulate_planar_hole
from meshory.mesh_deviation import sampled_silhouette_error
from meshory.print_primitives import create_primitive
from meshory.queue import Queue, QueueCapacityError
from meshory.workflows import run_workflow, workflow_step_rerun_request

TOKEN = "test-token-" + "x" * 32
AUTH = {"Authorization": "Bearer " + TOKEN}


def stl(triangles=1):
    record = struct.pack("<12fH", 0, 0, 1, 0, 0, 0, 1, 0, 0, 0, 1, 0, 0)
    return b"test".ljust(80, b"\0") + struct.pack("<I", triangles) + record * triangles


def closed_tetrahedron_stl(scale=1.0, offset_x=0.0):
    def point(x, y, z):
        return (x * scale + offset_x, y * scale, z * scale)
    a, b, c, d = point(0, 0, 0), point(1, 0, 0), point(0, 1, 0), point(0, 0, 1)
    triangles = ((a, c, b), (a, b, d), (a, d, c), (b, c, d))
    data = bytearray(b"synthetic tetrahedron".ljust(80, b"\0") + struct.pack("<I", len(triangles)))
    for triangle in triangles:
        data.extend(struct.pack("<12fH", 0, 0, 0,
                                *(coordinate for point in triangle for coordinate in point), 0))
    return bytes(data)


def closed_cube_stl(scale_x=1.0):
    vertices = ((0,0,0),(1,0,0),(1,1,0),(0,1,0),
                (0,0,1),(1,0,1),(1,1,1),(0,1,1))
    vertices = tuple((x * scale_x, y, z) for x, y, z in vertices)
    quads = ((0,3,2,1),(4,5,6,7),(0,1,5,4),
             (1,2,6,5),(2,3,7,6),(3,0,4,7))
    triangles = [(vertices[quad[a]], vertices[quad[b]], vertices[quad[c]])
                 for quad in quads for a,b,c in ((0,1,2),(0,2,3))]
    output = bytearray(b"synthetic cube".ljust(80, b"\0") + struct.pack("<I", len(triangles)))
    for triangle in triangles:
        output.extend(struct.pack("<12fH", 0,0,0,
                                  *(coordinate for point in triangle for coordinate in point), 0))
    return bytes(output)


def glb(meshes=0, padding=0):
    document = json.dumps({"asset":{"version":"2.0"},
                           "extras":{"padding":"x" * padding},
                           "meshes":[{} for _ in range(meshes)]},
                          separators=(",", ":")).encode("utf-8")
    document += b" " * (-len(document) % 4)
    return (struct.pack("<4sII", b"glTF", 2, 20 + len(document))
            + struct.pack("<I4s", len(document), b"JSON") + document)


def wait_for(client, job_id, statuses=("completed", "failed", "cancelled", "interrupted"),
             timeout_seconds=15):
    deadline = time.monotonic() + timeout_seconds
    while time.monotonic() < deadline:
        job = client.get("/v1/jobs/" + job_id, headers=AUTH).json()
        if job["status"] in statuses:
            return job
        time.sleep(0.02)
    raise AssertionError("Job did not finish")


def three_mf_dimensions(package_data):
    import xml.etree.ElementTree as ET
    import zipfile

    with zipfile.ZipFile(io.BytesIO(package_data)) as package:
        assert package.testzip() is None
        model = ET.fromstring(package.read("3D/3dmodel.model"))
    namespace = "{http://schemas.microsoft.com/3dmanufacturing/core/2015/02}"
    vertices = model.findall(f".//{namespace}vertex")
    assert vertices
    coordinates = [[float(vertex.get(axis)) for vertex in vertices] for axis in ("x", "y", "z")]
    return [max(axis) - min(axis) for axis in coordinates]


def upload(client, data):
    digest = hashlib.sha256(data).hexdigest()
    response = client.put("/v1/artifacts/" + digest, content=data, headers=AUTH)
    assert response.status_code == 201
    return digest


def test_authentication_and_validation(tmp_path):
    from meshory.api import JobRequest

    cleanup_request = JobRequest.model_validate({
        "operation": "blender_mesh", "sha256": "a" * 64,
        "engine_operation": "cleanup", "engine_parameters": {"merge_distance": 0.001}})
    assert cleanup_request.engine_operation == "cleanup"
    remesh_gate = JobRequest.model_validate({
        "operation":"quad_remesh", "sha256":"a" * 64,
        "target_quads":100, "max_surface_deviation":0.25})
    assert remesh_gate.max_surface_deviation == 0.25
    with pytest.raises(ValueError):
        JobRequest.model_validate({"operation":"analyze_stl", "sha256":"a" * 64,
                                   "max_surface_deviation":0.25})
    with pytest.raises(RuntimeError):
        create_app(tmp_path, "short")
    with TestClient(create_app(tmp_path, TOKEN)) as client:
        assert client.get("/v1/health").status_code == 401
        health = client.get("/v1/health", headers=AUTH).json()
        assert health["worker_ready"] and not health["generation_available"]
        assert "raster_vectorize" in health["operations"]
        assert "quad_remesh" in health["operations"]
        assert "blender_mesh" in health["operations"]
        assert {engine["id"] for engine in health["mesh_engines"]} >= {
            "autoremesher", "instant_meshes", "blender"}
        assert all(engine["status"] in ("available", "disabled")
                   and "executable" not in engine for engine in health["mesh_engines"])
        assert health["worker_capacity"] == {
            "cpu": {"limit": 1, "running": 0},
            "provider": {"limit": 1, "running": 0},
        }
        assert health["artifact_capacity"]["max_bytes"] == 10 * 1024 * 1024 * 1024
        assert health["history_retention"]["retention_days"] == 90
        assert health["history_retention"]["max_terminal_jobs"] == 10_000
        assert health["history_retention"]["max_events_per_job"] == 100
        assert client.put("/v1/artifacts/" + "0" * 64, content=b"wrong", headers=AUTH).status_code == 422
        assert client.get("/v1/artifacts/invalid", headers=AUTH).status_code == 422
        assert client.post("/v1/jobs", headers=AUTH, json={"operation": "analyze_stl", "sha256": "0" * 64}).status_code == 404
        digest = upload(client, stl())
        assert client.post("/v1/jobs", headers=AUTH, json={"operation": "analyze_stl", "sha256": digest, "scale": 2}).status_code == 422
        assert client.post("/v1/jobs", headers=AUTH, json={"operation": "transform_stl", "sha256": digest, "scale": -1}).status_code == 422
        assert client.post("/v1/jobs", headers=AUTH, json={"operation": "transform_stl", "sha256": digest, "extra": True}).status_code == 422
        assert client.post("/v1/jobs", headers=AUTH,
                           json={"operation": "analyze_stl", "sha256": digest,
                                 "compact_glb_json": True}).status_code == 422
        assert client.post("/v1/jobs", headers=AUTH,
                           json={"operation": "analyze_stl", "sha256": digest,
                                 "optimize_geometry": True}).status_code == 422
        assert client.post("/v1/jobs", headers=AUTH,
                           json={"operation": "quad_remesh", "sha256": digest}).status_code == 422
        assert client.post("/v1/jobs", headers=AUTH,
                           json={"operation": "quad_remesh", "sha256": digest,
                                 "target_quads": 3}).status_code == 422
        assert client.post("/v1/jobs", headers=AUTH,
                           json={"operation": "quad_remesh", "sha256": digest,
                                 "target_quads": 100, "scale": 2}).status_code == 422
        assert client.post("/v1/jobs", headers=AUTH,
                           json={"operation": "blender_mesh", "sha256": digest,
                                 "engine_operation": "decimate",
                                 "engine_parameters": {"ratio": 0}}).status_code == 422
        assert client.post("/v1/jobs", headers=AUTH,
                           json={"operation": "blender_mesh", "sha256": digest,
                                 "engine_operation": "decimate",
                                 "engine_parameters": {"ratio": 0.5},
                                 "scale": 2}).status_code == 422
        assert client.post("/v1/jobs", headers=AUTH,
                           json={"operation": "blender_mesh", "sha256": digest,
                                 "engine_operation": "cleanup",
                                 "engine_parameters": {"merge_distance": 51}}).status_code == 422


def test_quad_remesh_job_validates_and_publishes_synthetic_obj(tmp_path, monkeypatch):
    from meshory.mesh_engines import MeshEngine
    import meshory.api as api
    import meshory.queue as queue_module

    engine = MeshEngine("autoremesher", "AutoRemesher", Path(sys.executable),
                        "synthetic test", ("quad_remesh",))
    monkeypatch.setattr(api, "discover_mesh_engines", lambda: [engine])
    source_mesh = closed_cube_stl()
    engine_output = ("v 0 0 0\nv 1 0 0\nv 1 1 0\nv 0 1 0\n"
                     "v 0 0 1\nv 1 0 1\nv 1 1 1\nv 0 1 1\n"
                     "f 1 4 3 2\nf 5 6 7 8\nf 1 2 6 5\n"
                     "f 2 3 7 6\nf 3 4 8 7\nf 4 1 5 8\n").encode()

    def synthetic_runner(_engine, input_path, scratch_root, target_quads,
                         _timeout, progress, cancelled, validate_output, publish_output):
        assert b"\nv " in input_path.read_bytes()
        assert target_quads == 100
        output = scratch_root / "synthetic-remesh.obj"
        output.write_bytes(engine_output)
        validation = validate_output(output)
        assert validation["valid"] and validation["closed_consistent_edges"]
        assert validation["quad_faces"] == 6 and validation["quad_count_delta"] == -94
        assert validation["surface_deviation"]["status"] == "sampled"
        assert validation["surface_deviation"]["max_distance"] == pytest.approx(0, abs=1e-12)
        import hashlib
        digest = hashlib.sha256(output.read_bytes()).hexdigest()
        published = publish_output(output, digest, {"validation": validation})
        output.unlink()
        progress(1)
        return {"sha256": digest, "validation": validation, **published}

    monkeypatch.setattr(queue_module, "run_autoremesher", synthetic_runner)
    with TestClient(create_app(tmp_path, TOKEN)) as client:
        source_hash = upload(client, source_mesh)
        response = client.post("/v1/jobs", headers=AUTH,
                               json={"operation": "quad_remesh", "sha256": source_hash,
                                     "target_quads": 100})
        assert response.status_code == 201, response.text
        result = wait_for(client, response.json()["id"])
        assert result["status"] == "completed", result["error"]
        assert result["result"]["format"] == "obj"
        assert result["result"]["validation"]["closed_consistent_edges"] is True
        assert result["result"]["validation"]["quad_faces"] == 6
        assert result["result"]["validation"]["quality_gate"]["status"] == "not_requested"
        assert result["result"]["validation"]["surface_deviation"]["rms_distance"] == pytest.approx(0, abs=1e-12)
        assert client.get("/v1/artifacts/" + source_hash, headers=AUTH).content == source_mesh
        derived = client.get("/v1/artifacts/" + result["result"]["sha256"], headers=AUTH).content
        assert derived.startswith(b"v ") and b"mtllib" not in derived


def test_quad_remesh_job_fails_cleanly_when_optional_engine_is_unavailable(tmp_path, monkeypatch):
    import meshory.api as api

    monkeypatch.setattr(api, "discover_mesh_engines", lambda: [])
    source_obj = closed_cube_stl()
    with TestClient(create_app(tmp_path, TOKEN)) as client:
        source_hash = upload(client, source_obj)
        response = client.post("/v1/jobs", headers=AUTH,
                               json={"operation": "quad_remesh", "sha256": source_hash,
                                     "target_quads": 100})
        job = wait_for(client, response.json()["id"])
        assert job["status"] == "failed"
        assert job["error"] == "Optional AutoRemesher engine is unavailable"
        response = client.post("/v1/jobs", headers=AUTH,
                               json={"operation": "quad_remesh", "sha256": source_hash,
                                     "target_quads": 100, "remesher": "instant_meshes"})
        instant_job = wait_for(client, response.json()["id"])
        assert instant_job["status"] == "failed"
        assert instant_job["error"] == "Optional Instant Meshes engine is unavailable"
        assert client.get("/v1/artifacts/" + source_hash, headers=AUTH).content == source_obj


@pytest.mark.parametrize("provider", ["quad_remesh", "blender_mesh"])
@pytest.mark.parametrize("sample,gate_status,expected_error", [
    ({"status":"sampled", "max_distance":1.0}, "exceeds_limit",
     "exceeds the requested sampled deviation limit"),
    ({"status":"not_computed", "reason":"triangle_limit"}, "unverified",
     "could not be verified within the requested sampled deviation limit"),
])
def test_direct_mesh_quality_gate_rejects_before_publication(
        tmp_path, monkeypatch, provider, sample, gate_status, expected_error):
    from meshory.mesh_engines import MeshEngine
    import meshory.api as api
    import meshory.queue as queue_module

    engine_id = "blender" if provider == "blender_mesh" else "autoremesher"
    engine = MeshEngine(engine_id, engine_id, Path(sys.executable), "synthetic", ("quad_remesh",))
    monkeypatch.setattr(api, "discover_mesh_engines", lambda: [engine])
    monkeypatch.setattr(queue_module, "sampled_surface_deviation", lambda *_args: sample)
    output_obj = ("v 0 0 0\nv 1 0 0\nv 1 1 0\nv 0 1 0\n"
                  "f 1 2 3 4\n").encode()
    publications = []

    def reject_runner(_engine, _input, scratch_root, *args):
        validate, publish = args[-2:]
        with tempfile.TemporaryDirectory(dir=scratch_root) as scratch:
            output = Path(scratch) / "synthetic-remesh.obj"
            output.write_bytes(output_obj)
            report = validate(output)
            assert report["quality_gate"]["status"] == gate_status
            assert report["valid"] is False and report["error"]
            if report["valid"]:
                publications.append(publish(output, "synthetic", {"validation":report}))
            raise ValueError(report["error"])

    if provider == "blender_mesh":
        monkeypatch.setattr(queue_module, "run_blender_operation", reject_runner)
    else:
        monkeypatch.setattr(queue_module, "run_autoremesher", reject_runner)

    source = closed_tetrahedron_stl()
    with TestClient(create_app(tmp_path, TOKEN)) as client:
        source_hash = upload(client, source)
        request = ({"operation":"blender_mesh", "engine_operation":"quad_remesh",
                    "engine_parameters":{"target_faces":4}}
                   if provider == "blender_mesh" else
                   {"operation":"quad_remesh", "target_quads":4})
        response = client.post("/v1/jobs", headers=AUTH, json={
            **request, "sha256":source_hash, "max_surface_deviation":0.1})
        assert response.status_code == 201, response.text
        job = wait_for(client, response.json()["id"])
        assert job["status"] == "failed" and expected_error in job["error"]
        assert publications == []
        assert client.get("/v1/artifacts/" + source_hash, headers=AUTH).content == source
        assert {path.name for path in (tmp_path / "artifacts").iterdir()} == {source_hash}


def test_quad_remesh_workflow_step_uses_optional_provider_and_retains_stl(tmp_path, monkeypatch):
    from meshory.mesh_engines import MeshEngine
    import meshory.api as api
    import meshory.workflows as workflow_module

    engine = MeshEngine("autoremesher", "AutoRemesher", Path(sys.executable), None,
                        ("quad_remesh",))
    monkeypatch.setattr(api, "discover_mesh_engines", lambda: [engine])
    output_obj = b"v 0 0 0\nv 1 0 0\nv 1 1 0\nv 0 1 0\nf 1 2 3 4\n"

    def synthetic_runner(_engine, _input, scratch_root, target, _timeout, progress,
                         cancelled, validate, publish):
        assert target == 4
        output = scratch_root / "workflow-remesh.obj"
        output.write_bytes(output_obj)
        report = validate(output)
        assert report["quad_faces"] == 1
        if not report["valid"]:
            raise ValueError(report["error"])
        published = publish(output, "synthetic", {"validation": report})
        output.unlink()
        progress(1)
        return {"validation": report, **published}

    monkeypatch.setattr(workflow_module, "run_autoremesher", synthetic_runner)
    with TestClient(create_app(tmp_path, TOKEN)) as client:
        source_hash = upload(client, stl(2))
        response = client.post("/v1/workflows/run", headers=AUTH, json={
            "sha256": source_hash,
            "steps": [{"id": "remesh", "operation": "quad_remesh",
                       "target_quads": 4, "remesher": "autoremesher",
                       "max_surface_deviation": 5}]})
        assert response.status_code == 201, response.text
        job = wait_for(client, response.json()["id"])
        assert job["status"] == "completed", job["error"]
        step = job["result"]["steps"][0]["result"]
        assert step["format"] == "stl" and step["triangles"] == 2
        assert step["validation"]["surface_deviation"]["status"] == "sampled"
        assert step["validation"]["quality_gate"]["status"] == "within_limit"
        assert len(client.get("/v1/artifacts/" + step["sha256"], headers=AUTH).content) > 84


@pytest.mark.parametrize("provider", ["quad_remesh", "blender_mesh"])
@pytest.mark.parametrize("sample,gate_status,expected_error", [
    ({"status": "sampled", "max_distance": 1.0}, "exceeds_limit",
     "exceeds the requested sampled deviation limit"),
    ({"status": "not_computed"}, "unverified",
     "could not be verified within the requested sampled deviation limit"),
])
def test_external_mesh_deviation_failure_publishes_no_output(
        tmp_path, monkeypatch, provider, sample, gate_status, expected_error):
    from meshory.mesh_engines import MeshEngine
    import meshory.api as api
    import meshory.workflows as workflow_module

    engine_id = "blender" if provider == "blender_mesh" else "autoremesher"
    engine = MeshEngine(engine_id, engine_id, Path(sys.executable), None, ("quad_remesh",))
    monkeypatch.setattr(api, "discover_mesh_engines", lambda: [engine])
    monkeypatch.setattr(workflow_module, "sampled_surface_deviation", lambda *_args: sample)
    output_obj = b"v 0 0 0\nv 1 0 0\nv 1 1 0\nv 0 1 0\nf 1 2 3 4\n"
    publications = []

    def reject_output(_engine, _input, scratch_root, *args):
        validate = args[-2]
        publish = args[-1]
        output = scratch_root / "synthetic-remesh.obj"
        output.write_bytes(output_obj)
        report = validate(output)
        assert report["quality_gate"]["status"] == gate_status
        assert report["valid"] is False
        assert report["error"]
        if report["valid"]:
            publications.append(publish(output, "synthetic", {"validation": report}))
        output.unlink(missing_ok=True)
        raise ValueError(report["error"])

    if provider == "blender_mesh":
        monkeypatch.setattr(workflow_module, "run_blender_operation", reject_output)
    else:
        monkeypatch.setattr(workflow_module, "run_autoremesher", reject_output)

    with TestClient(create_app(tmp_path, TOKEN)) as client:
        source_hash = upload(client, stl(2))
        step = ({"id": "mesh", "operation": "blender_mesh", "engine_operation": "cleanup",
                 "engine_settings": {"merge_distance": 0.01}, "max_surface_deviation": 0.1}
                if provider == "blender_mesh" else
                {"id": "mesh", "operation": "quad_remesh", "remesher": "autoremesher",
                 "target_quads": 4, "max_surface_deviation": 0.1})
        response = client.post("/v1/workflows/run", headers=AUTH,
                               json={"sha256": source_hash, "steps": [step]})
        job = wait_for(client, response.json()["id"])
        assert job["status"] == "failed"
        assert expected_error in job["error"]
        assert publications == []
        assert client.get("/v1/artifacts/" + source_hash, headers=AUTH).content == stl(2)


def test_boolean_workflow_combines_two_prior_mesh_outputs_and_keeps_source(tmp_path):
    source = closed_tetrahedron_stl()
    with TestClient(create_app(tmp_path, TOKEN)) as client:
        source_hash = upload(client, source)
        response = client.post("/v1/workflows/run", headers=AUTH, json={
            "sha256": source_hash,
            "steps": [
                {"id": "scaled", "operation": "transform_stl", "scale": 2},
                {"id": "union", "operation": "boolean_stl", "input": "scaled",
                 "operand": "$source", "boolean_operation": "union"},
                {"id": "inspect", "operation": "analyze_stl", "input": "union"}]})
        assert response.status_code == 201, response.text
        job = wait_for(client, response.json()["id"])
        assert job["status"] == "completed", job["error"]
        boolean = job["result"]["steps"][1]["result"]
        assert boolean["format"] == "stl" and boolean["volume"] > 0
        assert boolean["source_preserved"] is True
        assert client.get("/v1/artifacts/" + source_hash, headers=AUTH).content == source
        missing_operand = client.post("/v1/workflows/run", headers=AUTH, json={
            "sha256":source_hash, "operand_sha256":"f" * 64,
            "steps":[{"id":"union", "operation":"boolean_stl", "input":"$source",
                      "operand":"$operand", "boolean_operation":"union"}]})
        assert missing_operand.status_code == 404
        output = client.get("/v1/artifacts/" + boolean["sha256"], headers=AUTH).content
        assert len(output) == 84 + struct.unpack_from("<I", output, 80)[0] * 50
        rerun_response = client.post(
            f"/v1/workflows/{job['id']}/steps/union/rerun", headers=AUTH)
        assert rerun_response.status_code == 201, rerun_response.text
        rerun = wait_for(client, rerun_response.json()["id"])
        assert rerun["status"] == "completed", rerun["error"]
        assert rerun["request"]["sha256"] == job["result"]["steps"][0]["result"]["sha256"]
        assert rerun["request"]["operand_sha256"] == source_hash
        assert rerun["request"]["steps"][0]["operand"] == "$operand"
        assert rerun["result"]["volume"] == pytest.approx(boolean["volume"])
        assert client.get("/v1/artifacts/" + source_hash, headers=AUTH).content == source
        rerun_again_response = client.post(
            f"/v1/workflows/{rerun['id']}/steps/union/rerun", headers=AUTH)
        assert rerun_again_response.status_code == 201, rerun_again_response.text
        rerun_again = wait_for(client, rerun_again_response.json()["id"])
        assert rerun_again["status"] == "completed", rerun_again["error"]
        assert rerun_again["request"]["operand_sha256"] == source_hash
        assert rerun_again["result"]["volume"] == pytest.approx(boolean["volume"])


def test_boolean_workflow_runs_as_a_partial_success_batch(tmp_path):
    with TestClient(create_app(tmp_path, TOKEN)) as client:
        first = upload(client, closed_tetrahedron_stl())
        second = upload(client, closed_tetrahedron_stl(scale=2, offset_x=2))
        invalid = upload(client, b"not an STL")
        response = client.post("/v1/workflows/batch", headers=AUTH, json={
            "sources": [first, second, invalid],
            "steps": [
                {"id": "scaled", "operation": "transform_stl", "scale": 2},
                {"id": "union", "operation": "boolean_stl", "input": "scaled",
                 "operand": "$source", "boolean_operation": "union"}]})
        assert response.status_code == 201, response.text
        batch = response.json()
        jobs = [wait_for(client, job_id) for job_id in batch["job_ids"]]
        assert [job["status"] for job in jobs] == ["completed", "completed", "failed"]
        assert all(job["batch_id"] == batch["id"] for job in jobs)
        for job in jobs[:2]:
            result = job["result"]["steps"][1]["result"]
            assert result["format"] == "stl" and result["volume"] > 0


def test_quad_remesh_workflow_routes_blender_through_adapter(tmp_path, monkeypatch):
    from meshory.mesh_engines import MeshEngine
    import meshory.api as api
    import meshory.workflows as workflow_module

    engine = MeshEngine("blender", "Blender", Path(sys.executable), "synthetic", ("quad_remesh",))
    monkeypatch.setattr(api, "discover_mesh_engines", lambda: [engine])
    output_obj = b"v 0 0 0\nv 1 0 0\nv 1 1 0\nv 0 1 0\nf 1 2 3 4\n"

    def synthetic_blender(_engine, _input, scratch_root, operation, settings, _timeout,
                          progress, _cancelled, validate, publish):
        assert operation == "quad_remesh" and settings["target_faces"] == 4
        output = scratch_root / "blender-workflow-remesh.obj"
        output.write_bytes(output_obj)
        report = validate(output)
        published = publish(output, "synthetic", {"validation": report})
        output.unlink()
        progress(1)
        return {"engine_id": "blender", "engine_version": "synthetic",
                "validation": report, **published}

    monkeypatch.setattr(workflow_module, "run_blender_operation", synthetic_blender)
    with TestClient(create_app(tmp_path, TOKEN)) as client:
        source_hash = upload(client, stl(2))
        response = client.post("/v1/workflows/run", headers=AUTH, json={
            "sha256": source_hash,
            "steps": [{"id": "remesh", "operation": "quad_remesh",
                       "target_quads": 4, "remesher": "blender"}]})
        assert response.status_code == 201, response.text
        job = wait_for(client, response.json()["id"])
        assert job["status"] == "completed", job["error"]
        step = job["result"]["steps"][0]["result"]
        assert step["engine_id"] == "blender"
        assert step["validation"]["quad_faces"] == 1
        assert client.get("/v1/artifacts/" + source_hash, headers=AUTH).content == stl(2)


def test_quad_remesh_workflow_reports_unavailable_engine_without_mutating_source(tmp_path, monkeypatch):
    import meshory.api as api

    monkeypatch.setattr(api, "discover_mesh_engines", lambda: [])
    source = stl(2)
    with TestClient(create_app(tmp_path, TOKEN)) as client:
        source_hash = upload(client, source)
        response = client.post("/v1/workflows/run", headers=AUTH, json={
            "sha256": source_hash,
            "steps": [{"id": "remesh", "operation": "quad_remesh",
                       "target_quads": 4, "remesher": "blender"}]})
        assert response.status_code == 201, response.text
        job = wait_for(client, response.json()["id"])
        assert job["status"] == "failed"
        assert job["error"] == "Optional blender mesh engine is unavailable"
        assert client.get("/v1/artifacts/" + source_hash, headers=AUTH).content == source


def test_blender_processing_workflow_routes_cleanup_through_shared_provider(tmp_path, monkeypatch):
    from meshory.mesh_engines import MeshEngine
    import meshory.api as api
    import meshory.workflows as workflow_module

    engine = MeshEngine("blender", "Blender", Path(sys.executable), "synthetic", ("geometry_cleanup",))
    monkeypatch.setattr(api, "discover_mesh_engines", lambda: [engine])
    output_obj = b"v 0 0 0\nv 1 0 0\nv 0 1 0\nf 1 2 3\n"

    def synthetic_blender(_engine, _input, scratch_root, operation, settings, _timeout,
                          progress, _cancelled, validate, publish):
        assert operation == "cleanup" and settings["merge_distance"] == 0.01
        output = scratch_root / "blender-workflow-cleanup.obj"
        output.write_bytes(output_obj)
        report = validate(output)
        assert report["capability"] == "cleanup"
        published = publish(output, "synthetic", {"validation": report})
        output.unlink()
        progress(1)
        return {"engine_id": "blender", "engine_version": "synthetic",
                "validation": report, **published}

    monkeypatch.setattr(workflow_module, "run_blender_operation", synthetic_blender)
    with TestClient(create_app(tmp_path, TOKEN)) as client:
        source = stl(2)
        source_hash = upload(client, source)
        response = client.post("/v1/workflows/run", headers=AUTH, json={
            "sha256": source_hash,
            "steps": [{"id": "clean", "operation": "blender_mesh",
                       "engine_operation": "cleanup",
                       "engine_settings": {"merge_distance": 0.01}}]})
        assert response.status_code == 201, response.text
        job = wait_for(client, response.json()["id"])
        assert job["status"] == "completed", job["error"]
        result = job["result"]["steps"][0]["result"]
        assert result["validation"]["capability"] == "cleanup"
        assert result["format"] == "stl"
        assert client.get("/v1/artifacts/" + source_hash, headers=AUTH).content == source


def test_blender_uv_workflow_publishes_obj_with_uvs_as_terminal_output(tmp_path, monkeypatch):
    from meshory.mesh_engines import MeshEngine
    import meshory.api as api
    import meshory.workflows as workflow_module

    engine = MeshEngine("blender", "Blender", Path(sys.executable), "synthetic", ("uv_unwrap",))
    monkeypatch.setattr(api, "discover_mesh_engines", lambda: [engine])
    output_obj = (b"v 0 0 0\nv 1 0 0\nv 0 1 0\n"
                  b"vt 0 0\nvt 1 0\nvt 0 1\nf 1/1 2/2 3/3\n")

    def synthetic_blender(_engine, _input, scratch_root, operation, settings, _timeout,
                          progress, _cancelled, validate, publish):
        assert operation == "uv_unwrap" and settings["island_margin"] == 0.02
        output = scratch_root / "blender-workflow-uv.obj"
        output.write_bytes(output_obj)
        report = validate(output)
        assert report["valid"] and report["uv_coordinates"] == 3
        assert report["source_triangles"] == 2 and report["triangle_delta"] == -1
        assert "bounds_min" in report and "manifold_valid" in report
        published = publish(output, "synthetic", {"validation": report})
        output.unlink()
        progress(1)
        return {"engine_id": "blender", "engine_version": "synthetic",
                "validation": report, **published}

    monkeypatch.setattr(workflow_module, "run_blender_operation", synthetic_blender)
    with TestClient(create_app(tmp_path, TOKEN)) as client:
        source = stl(2)
        source_hash = upload(client, source)
        response = client.post("/v1/workflows/run", headers=AUTH, json={
            "sha256": source_hash,
            "steps": [{"id": "uv", "operation": "blender_mesh",
                       "engine_operation": "uv_unwrap",
                       "engine_settings": {"island_margin": 0.02}}]})
        assert response.status_code == 201, response.text
        job = wait_for(client, response.json()["id"])
        assert job["status"] == "completed", job["error"]
        output_hash = job["result"]["sha256"]
        output = client.get("/v1/artifacts/" + output_hash, headers=AUTH).content
        assert b"vt " in output and job["result"]["format"] == "obj"
        assert job["result"]["uv_coordinates"] == 3
        assert client.get("/v1/artifacts/" + source_hash, headers=AUTH).content == source


def test_quad_remesh_job_cancellation_leaves_source_and_no_output(tmp_path, monkeypatch):
    from meshory.mesh_engines import MeshEngine
    import meshory.api as api
    import meshory.queue as queue_module

    engine = MeshEngine("autoremesher", "AutoRemesher", Path(sys.executable),
                        "synthetic test", ("quad_remesh",))
    monkeypatch.setattr(api, "discover_mesh_engines", lambda: [engine])
    started = threading.Event()
    source_obj = closed_cube_stl()

    def cancellable_runner(_engine, _input_path, _scratch_root, _target_quads,
                           _timeout, _progress, cancelled, _validate, _publish):
        started.set()
        deadline = time.monotonic() + 5
        while not cancelled() and time.monotonic() < deadline:
            time.sleep(0.01)
        if cancelled():
            from meshory.mesh import Cancelled
            raise Cancelled()
        raise AssertionError("Cancellation was not delivered to the provider")

    monkeypatch.setattr(queue_module, "run_autoremesher", cancellable_runner)
    with TestClient(create_app(tmp_path, TOKEN)) as client:
        source_hash = upload(client, source_obj)
        response = client.post("/v1/jobs", headers=AUTH,
                               json={"operation": "quad_remesh", "sha256": source_hash,
                                     "target_quads": 100})
        job_id = response.json()["id"]
        assert started.wait(5)
        cancellation = client.post(f"/v1/jobs/{job_id}/cancel", headers=AUTH)
        assert cancellation.status_code == 200
        job = wait_for(client, job_id)
        assert job["status"] == "cancelled"
        assert client.get("/v1/artifacts/" + source_hash, headers=AUTH).content == source_obj
        assert not any(path.suffix == ".obj" and path.name != source_hash
                       for path in (tmp_path / "artifacts").iterdir())


def test_blender_mesh_job_routes_to_shared_provider_and_publishes_obj(tmp_path, monkeypatch):
    from meshory.mesh_engines import MeshEngine
    import meshory.api as api
    import meshory.queue as queue_module

    engine = MeshEngine("blender", "Blender", Path(sys.executable),
                        "synthetic test", ("decimate", "quad_remesh", "geometry_cleanup"))
    monkeypatch.setattr(api, "discover_mesh_engines", lambda: [engine])
    source_obj = closed_cube_stl()
    engine_output = ("v 0 0 0\nv 1 0 0\nv 1 1 0\nv 0 1 0\n"
                     "v 0 0 1\nv 1 0 1\nv 1 1 1\nv 0 1 1\n"
                     "f 1 4 3 2\nf 5 6 7 8\nf 1 2 6 5\n"
                     "f 2 3 7 6\nf 3 4 8 7\nf 4 1 5 8\n").encode()
    observed = {}

    def synthetic_runner(_engine, input_path, scratch_root, operation, parameters,
                         _timeout, progress, _cancelled, validate_output, publish_output):
        assert b"\nv " in input_path.read_bytes()
        observed.update(operation=operation, parameters=parameters)
        output = scratch_root / "synthetic-blender.obj"
        output.write_bytes(engine_output)
        validation = validate_output(output)
        assert validation["valid"]
        import hashlib
        digest = hashlib.sha256(output.read_bytes()).hexdigest()
        published = publish_output(output, digest, {"validation": validation})
        output.unlink()
        progress(1)
        return {"sha256": digest, "validation": validation, **published}

    monkeypatch.setattr(queue_module, "run_blender_operation", synthetic_runner)
    with TestClient(create_app(tmp_path, TOKEN)) as client:
        source_hash = upload(client, source_obj)
        response = client.post("/v1/jobs", headers=AUTH,
                               json={"operation": "blender_mesh", "sha256": source_hash,
                                     "engine_operation": "decimate",
                                     "engine_parameters": {"ratio": 0.5}})
        assert response.status_code == 201
        result = wait_for(client, response.json()["id"])
        assert result["status"] == "completed", result["error"]
        assert observed == {"operation": "decimate", "parameters": {"ratio": 0.5}}
        assert result["result"]["engine_operation"] == "decimate"
        assert client.get("/v1/artifacts/" + source_hash, headers=AUTH).content == source_obj
        derived = client.get("/v1/artifacts/" + result["result"]["sha256"], headers=AUTH).content
        assert b"mtllib" not in derived


def test_instant_meshes_selection_routes_to_its_provider(tmp_path, monkeypatch):
    from meshory.mesh_engines import MeshEngine
    import meshory.api as api
    import meshory.queue as queue_module

    engine = MeshEngine("instant_meshes", "Instant Meshes", Path(sys.executable),
                        "synthetic test", ("quad_remesh",))
    monkeypatch.setattr(api, "discover_mesh_engines", lambda: [engine])
    source_obj = closed_cube_stl()
    engine_output = ("v 0 0 0\nv 1 0 0\nv 1 1 0\nv 0 1 0\n"
                     "v 0 0 1\nv 1 0 1\nv 1 1 1\nv 0 1 1\n"
                     "f 1 4 3 2\nf 5 6 7 8\nf 1 2 6 5\n"
                     "f 2 3 7 6\nf 3 4 8 7\nf 4 1 5 8\n").encode()
    observed = []

    def synthetic_runner(received_engine, input_path, _scratch, target, _timeout,
                         progress, _cancelled, validate, publish):
        assert b"\nv " in input_path.read_bytes()
        assert received_engine.id == "instant_meshes" and target == 200
        output = _scratch / "instant-output.obj"
        output.write_bytes(engine_output)
        validation = validate(output)
        assert validation["valid"] and validation["quad_faces"] == 6
        import hashlib
        checksum = hashlib.sha256(output.read_bytes()).hexdigest()
        result = publish(output, checksum, {"validation": validation})
        observed.append(received_engine.id)
        progress(1)
        return {"sha256": checksum, "validation": validation, **result}

    monkeypatch.setattr(queue_module, "run_instant_meshes", synthetic_runner)
    with TestClient(create_app(tmp_path, TOKEN)) as client:
        source_hash = upload(client, source_obj)
        response = client.post("/v1/jobs", headers=AUTH,
                               json={"operation": "quad_remesh", "sha256": source_hash,
                                     "target_quads": 200, "remesher": "instant_meshes"})
        job = wait_for(client, response.json()["id"])
        assert job["status"] == "completed", job["error"]
        assert observed == ["instant_meshes"]
        assert job["result"]["validation"]["quad_faces"] == 6
        assert client.get("/v1/artifacts/" + source_hash, headers=AUTH).content == source_obj


def test_raster_vector_job_publishes_svg_artifact_with_contour_report(tmp_path):
    image = Image.new("L", (40, 32), 255)
    draw = ImageDraw.Draw(image)
    draw.rectangle((3, 3, 36, 28), fill=0)
    draw.rectangle((12, 10, 27, 21), fill=255)
    encoded = io.BytesIO()
    image.save(encoded, format="PNG")
    with TestClient(create_app(tmp_path, TOKEN)) as client:
        digest = upload(client, encoded.getvalue())
        response = client.post("/v1/print/raster-vectorize", headers=AUTH,
                               json={"sha256": digest, "threshold": 128,
                                     "min_area_px": 1, "simplify_px": 0})
        assert response.status_code == 201
        job = wait_for(client, response.json()["id"])
        assert job["status"] == "completed"
        assert job["result"]["format"] == "svg"
        assert job["result"]["contours"] == 2 and job["result"]["holes"] == 1
        result = client.get("/v1/artifacts/" + job["result"]["sha256"], headers=AUTH)
        assert result.status_code == 200 and b"<polygon" in result.content
        assert client.get("/v1/artifacts/" + digest, headers=AUTH).content == encoded.getvalue()


def test_raster_stencil_extrudes_holes_and_bridges_to_stl_and_3mf(tmp_path):
    from zipfile import ZipFile

    image = Image.new("L", (64, 64), 255)
    draw = ImageDraw.Draw(image)
    draw.rectangle((3, 3, 60, 60), fill=0)
    draw.rectangle((15, 15, 48, 48), fill=255)
    draw.rectangle((26, 26, 37, 37), fill=0)
    encoded = io.BytesIO()
    image.save(encoded, format="PNG")
    source_bytes = encoded.getvalue()

    with TestClient(create_app(tmp_path, TOKEN)) as client:
        digest = upload(client, source_bytes)
        recipe = {"sha256": digest, "threshold": 128, "min_area_px": 1,
                  "simplify_px": 0, "width_mm": 20, "height_mm": 3}
        disconnected = client.post("/v1/print/raster-stencil", headers=AUTH, json=recipe)
        assert disconnected.status_code == 201
        separate = wait_for(client, disconnected.json()["id"])
        assert separate["status"] == "completed", separate["error"]
        assert separate["result"]["format"] == "stl"
        assert separate["result"]["vectorization"]["contours"] == 3
        assert separate["result"]["holes"] == 1
        assert separate["result"]["bridges"] == 0
        assert separate["result"]["components"] == 2

        connected = client.post("/v1/print/raster-stencil?format=3mf", headers=AUTH,
                                json={**recipe, "bridge_mm": 2})
        assert connected.status_code == 201
        bridged = wait_for(client, connected.json()["id"])
        assert bridged["status"] == "completed", bridged["error"]
        assert bridged["result"]["format"] == "3mf"
        assert bridged["result"]["bridges"] == 1
        assert bridged["result"]["components"] == 1
        package = client.get("/v1/artifacts/" + bridged["result"]["sha256"], headers=AUTH)
        assert package.status_code == 200
        with ZipFile(io.BytesIO(package.content)) as opened:
            assert "3D/3dmodel.model" in opened.namelist()
        assert client.get("/v1/artifacts/" + digest, headers=AUTH).content == source_bytes


def test_line_art_svg_enforces_requested_minimum_width_and_reports_closed_mesh(tmp_path):
    with TestClient(create_app(tmp_path, TOKEN)) as client:
        digest = upload(client, b'<svg><rect width="10" height="0.6"/></svg>')
        payload = {"sha256": digest, "width_mm": 10, "height_mm": 3, "template_id": "T54"}
        assert client.post("/v1/print/svg", headers=AUTH, json=payload).status_code == 422

        too_thin = client.post("/v1/print/svg", headers=AUTH,
                               json={**payload, "minimum_feature_width_mm": 0.8})
        assert too_thin.status_code == 201
        rejected = wait_for(client, too_thin.json()["id"])
        assert rejected["status"] == "failed"
        assert "narrower than the requested minimum width" in rejected["error"]

        accepted = client.post("/v1/print/svg", headers=AUTH,
                               json={**payload, "minimum_feature_width_mm": 0.5})
        assert accepted.status_code == 201
        completed = wait_for(client, accepted.json()["id"])
        assert completed["status"] == "completed", completed["error"]
        assert completed["result"]["template"] == "T54"
        assert completed["result"]["format"] == "stl"
        assert completed["result"]["closed_manifold_output"] is True
        assert completed["result"]["feature_width_check"]["minimum_feature_width_mm"] == 0.5
        assert completed["result"]["feature_width_check"]["maximum_sampled_boundary_deviation_mm"] <= 0.01
        assert client.get("/v1/artifacts/" + digest, headers=AUTH).content == b'<svg><rect width="10" height="0.6"/></svg>'

        nested = upload(client, b'<svg><rect width="20" height="20"/>'
                        b'<rect x="2" y="2" width="16" height="16"/>'
                        b'<rect x="8" y="8" width="4" height="4"/></svg>')
        bridged = client.post("/v1/print/svg", headers=AUTH, json={
            "sha256": nested, "width_mm": 20, "height_mm": 3, "bridge_mm": 0.6,
            "template_id": "T54", "minimum_feature_width_mm": 0.8,
        })
        bridge_job = wait_for(client, bridged.json()["id"])
        assert bridge_job["status"] == "failed"
        assert "bridge is narrower than" in bridge_job["error"]


def test_t54_keychain_composes_a_fused_attachment_loop_in_stl_and_3mf(tmp_path):
    from manifold3d import Manifold
    from meshory.mesh_boolean import _read_binary_stl_solid, subtract_closed_meshes

    source = b'<svg><rect width="30" height="20"/></svg>'
    with TestClient(create_app(tmp_path, TOKEN)) as client:
        digest = upload(client, source)
        recipe = {"sha256":digest,"width_mm":30,"height_mm":3,"template_id":"T54",
                  "minimum_feature_width_mm":0.8,"composition":"keychain"}
        response = client.post("/v1/print/svg", headers=AUTH, json=recipe)
        assert response.status_code == 201
        job = wait_for(client, response.json()["id"])
        assert job["status"] == "completed", job["error"]
        assert job["result"]["composition"] == "keychain"
        assert job["result"]["components"] == 1
        assert job["result"]["closed_manifold_output"] is True
        assert job["result"]["dimensions_mm"] == pytest.approx([30, 31.5, 3])
        attachment = job["result"]["keychain_attachment"]
        assert attachment["hole_diameter_mm"] == 5
        assert attachment["minimum_ring_wall_mm"] >= 0.8
        mesh_path = tmp_path / "keychain.stl"
        mesh_path.write_bytes(client.get("/v1/artifacts/" + job["result"]["sha256"], headers=AUTH).content)
        solid = _read_binary_stl_solid(mesh_path, lambda:False, lambda _:None)
        center_x, center_y = attachment["center_mm"]
        hole = Manifold.cylinder(3.2, 2.4, circular_segments=64).translate((center_x, center_y, -0.1))
        cut = subtract_closed_meshes(solid, [hole])
        assert cut.volume() == pytest.approx(solid.volume(), rel=1e-6)

        package = client.post("/v1/print/svg?format=3mf", headers=AUTH, json=recipe)
        packaged = wait_for(client, package.json()["id"])
        assert packaged["status"] == "completed", packaged["error"]
        data = client.get("/v1/artifacts/" + packaged["result"]["sha256"], headers=AUTH).content
        assert three_mf_dimensions(data) == pytest.approx([30, 31.5, 3])
        assert client.get("/v1/artifacts/" + digest, headers=AUTH).content == source

        assert client.post("/v1/print/svg", headers=AUTH,
                           json={**recipe,"width_mm":12}).status_code == 422
        assert client.post("/v1/print/svg", headers=AUTH,
                           json={**recipe,"template_id":"X12"}).status_code == 422
        disconnected = upload(client, b'<svg><rect width="10" height="10"/>'
                              b'<rect x="15" width="10" height="10"/></svg>')
        invalid_body = client.post("/v1/print/svg", headers=AUTH,
                                   json={**recipe,"sha256":disconnected})
        rejected_body = wait_for(client, invalid_body.json()["id"])
        assert rejected_body["status"] == "failed"
        assert "one connected line-art body" in rejected_body["error"]


def test_t54_plaque_fuses_disconnected_line_art_and_reports_bounded_dimensions(tmp_path):
    source = (b'<svg><rect width="10" height="20"/>'
              b'<rect x="20" width="10" height="20"/></svg>')
    with TestClient(create_app(tmp_path, TOKEN)) as client:
        digest = upload(client, source)
        recipe = {"sha256":digest,"width_mm":30,"height_mm":0.8,"template_id":"T54",
                  "minimum_feature_width_mm":0.8,"composition":"plaque",
                  "plaque_base_thickness_mm":1.6}
        response = client.post("/v1/print/svg", headers=AUTH, json=recipe)
        assert response.status_code == 201
        job = wait_for(client, response.json()["id"])
        assert job["status"] == "completed", job["error"]
        assert job["result"]["composition"] == "plaque"
        assert job["result"]["components"] == 1
        assert job["result"]["closed_manifold_output"] is True
        assert job["result"]["dimensions_mm"] == pytest.approx([34, 24, 2.4])
        assert job["result"]["plaque_report"] == {
            "base_footprint_mm":[34,24],"base_thickness_mm":1.6,
            "relief_height_mm":0.8,"border_margin_mm":2.0,"total_height_mm":2.4}
        mesh_path = tmp_path / "plaque.stl"
        mesh_path.write_bytes(client.get("/v1/artifacts/" + job["result"]["sha256"], headers=AUTH).content)
        from meshory.mesh_boolean import _read_binary_stl_solid
        assert len(_read_binary_stl_solid(mesh_path, lambda:False, lambda _:None).decompose()) == 1

        package = client.post("/v1/print/svg?format=3mf", headers=AUTH, json=recipe)
        packaged = wait_for(client, package.json()["id"])
        assert packaged["status"] == "completed", packaged["error"]
        data = client.get("/v1/artifacts/" + packaged["result"]["sha256"], headers=AUTH).content
        assert three_mf_dimensions(data) == pytest.approx([34, 24, 2.4])
        assert client.get("/v1/artifacts/" + digest, headers=AUTH).content == source

        assert client.post("/v1/print/svg", headers=AUTH,
                           json={**recipe,"template_id":"X12"}).status_code == 422
        assert client.post("/v1/print/svg", headers=AUTH,
                           json={**recipe,"height_mm":5.1}).status_code == 422
        assert client.post("/v1/print/svg", headers=AUTH,
                           json={**recipe,"plaque_base_thickness_mm":0.79}).status_code == 422
        assert client.post("/v1/print/svg", headers=AUTH,
                           json={**recipe,"composition":"stencil","plaque_base_thickness_mm":2}).status_code == 422


def test_t54_stamp_mirrors_line_art_and_fuses_a_bounded_handle(tmp_path):
    from meshory.svg_extrude import _mirror_polygons_x

    mirrored, axis = _mirror_polygons_x([[(0, 0), (4, 0), (3, 1), (0, 2)]])
    assert axis == pytest.approx(2)
    assert set(mirrored[0]) == {(4, 0), (0, 0), (1, 1), (4, 2)}
    assert sum(mirrored[0][index][0] * mirrored[0][(index + 1) % 4][1]
               - mirrored[0][(index + 1) % 4][0] * mirrored[0][index][1]
               for index in range(4)) > 0

    source = b'<svg><polygon points="0,0 30,0 25,12 4,20 0,10"/></svg>'
    with TestClient(create_app(tmp_path, TOKEN)) as client:
        digest = upload(client, source)
        recipe = {"sha256":digest,"width_mm":40,"height_mm":0.8,"template_id":"T54",
                  "minimum_feature_width_mm":0.4,"composition":"stamp",
                  "stamp_head_thickness_mm":4,"stamp_handle_height_mm":18}
        response = client.post("/v1/print/svg", headers=AUTH, json=recipe)
        assert response.status_code == 201
        job = wait_for(client, response.json()["id"])
        assert job["status"] == "completed", job["error"]
        result = job["result"]
        assert result["composition"] == "stamp"
        assert result["components"] == 1
        assert result["closed_manifold_output"] is True
        report = result["stamp_report"]
        assert report["mirrored_x"] is True
        assert report["mirror_axis_x_mm"] == pytest.approx(20)
        assert report["face_footprint_mm"] == pytest.approx([44, 30.6666667])
        assert report["head_thickness_mm"] == 4
        assert report["relief_height_mm"] == 0.8
        assert report["border_margin_mm"] == 2
        assert report["handle_diameter_mm"] == 12
        assert report["handle_height_mm"] == 18
        assert report["total_height_mm"] == pytest.approx(22.78)
        assert result["dimensions_mm"] == pytest.approx([44, 30.6666667, 22.78])
        assert client.get("/v1/artifacts/" + digest, headers=AUTH).content == source

        packaged = client.post("/v1/print/svg?format=3mf", headers=AUTH, json=recipe)
        packaged_job = wait_for(client, packaged.json()["id"])
        assert packaged_job["status"] == "completed", packaged_job["error"]
        data = client.get("/v1/artifacts/" + packaged_job["result"]["sha256"], headers=AUTH).content
        assert three_mf_dimensions(data) == pytest.approx([44, 30.6666667, 22.78])
        assert packaged_job["result"]["stamp_report"]["mirrored_x"] is True

        assert client.post("/v1/print/svg", headers=AUTH,
                           json={**recipe,"width_mm":9}).status_code == 422
        assert client.post("/v1/print/svg", headers=AUTH,
                           json={**recipe,"height_mm":2.1}).status_code == 422
        assert client.post("/v1/print/svg", headers=AUTH,
                           json={**recipe,"stamp_head_thickness_mm":2.9}).status_code == 422
        assert client.post("/v1/print/svg", headers=AUTH,
                           json={**recipe,"stamp_handle_height_mm":40.1}).status_code == 422
        assert client.post("/v1/print/svg", headers=AUTH,
                           json={**recipe,"bridge_mm":0.6}).status_code == 422


def test_t54_raster_stamp_exports_closed_3mf_and_preserves_source(tmp_path):
    image = Image.new("L", (64, 64), 255)
    draw = ImageDraw.Draw(image)
    draw.rectangle((4, 4, 60, 60), fill=0)
    draw.rectangle((18, 18, 46, 46), fill=255)
    encoded = io.BytesIO()
    image.save(encoded, format="PNG")
    source = encoded.getvalue()
    with TestClient(create_app(tmp_path, TOKEN)) as client:
        digest = upload(client, source)
        recipe = {"sha256":digest,"threshold":128,"min_area_px":1,"simplify_px":0,
                  "width_mm":40,"height_mm":0.8,"template_id":"T54",
                  "minimum_feature_width_mm":0.4,"composition":"stamp",
                  "stamp_head_thickness_mm":4,"stamp_handle_height_mm":18}
        response = client.post("/v1/print/raster-stencil?format=3mf", headers=AUTH, json=recipe)
        assert response.status_code == 201
        job = wait_for(client, response.json()["id"])
        assert job["status"] == "completed", job["error"]
        assert job["result"]["composition"] == "stamp"
        assert job["result"]["components"] == 1
        assert job["result"]["closed_manifold_output"] is True
        assert job["result"]["stamp_report"]["mirrored_x"] is True
        assert client.get("/v1/artifacts/" + digest, headers=AUTH).content == source
        data = client.get("/v1/artifacts/" + job["result"]["sha256"], headers=AUTH).content
        assert three_mf_dimensions(data) == pytest.approx([44, 44, 22.78])
        assert client.post("/v1/print/raster-stencil", headers=AUTH,
                           json={**recipe,"bridge_mm":0.6}).status_code == 422


def test_svg_preview_returns_bounded_nested_contours_without_modifying_source(tmp_path):
    source = (b'<svg viewBox="0 0 30 20"><rect width="30" height="20"/>'
              b'<rect x="5" y="5" width="20" height="10"/>'
              b'<rect x="10" y="8" width="10" height="4"/></svg>')
    with TestClient(create_app(tmp_path, TOKEN)) as client:
        digest = upload(client, source)
        response = client.post("/v1/print/svg/preview", headers=AUTH,
                               json={"sha256":digest,"width_mm":30})
        assert response.status_code == 200
        preview = response.json()
        assert preview["width_mm"] == 30
        assert preview["height_mm"] == pytest.approx(20)
        assert [contour["depth"] for contour in preview["contours"]] == [0, 1, 2]
        assert [contour["parent"] for contour in preview["contours"]] == [None, 0, 1]
        assert all(3 <= len(contour["points"]) <= 256 for contour in preview["contours"])
        assert all(0 <= x <= 30 and 0 <= y <= 20
                   for contour in preview["contours"] for x, y in contour["points"])
        assert client.get("/v1/artifacts/" + digest, headers=AUTH).content == source
        malformed = upload(client, b'<svg><script>alert(1)</script></svg>')
        assert client.post("/v1/print/svg/preview", headers=AUTH,
                           json={"sha256":malformed,"width_mm":30}).status_code == 422
        assert client.post("/v1/print/svg/preview", headers=AUTH,
                           json={"sha256":digest,"width_mm":0.9}).status_code == 422


def test_minimum_width_offset_rejects_thin_spur_and_keeps_rounded_contours(tmp_path):
    from meshory.svg_extrude import normalized_polygons, verify_minimum_feature_width

    source = tmp_path / "spur.svg"
    source.write_text('<svg><polygon points="0,0 20,0 20,4.75 30,4.75 30,5.25 20,5.25 20,10 0,10"/></svg>')
    polygons = normalized_polygons(source, 30, lambda: False)
    with pytest.raises(ValueError, match="narrower than the requested minimum width"):
        verify_minimum_feature_width(polygons, 0.8, lambda: False)

    source.write_text('<svg><circle cx="5" cy="5" r="5"/></svg>')
    polygons = normalized_polygons(source, 10, lambda: False)
    report = verify_minimum_feature_width(polygons, 0.8, lambda: False)
    assert report["minimum_feature_width_mm"] == 0.8
    assert report["maximum_sampled_boundary_deviation_mm"] <= 0.01


def test_line_art_raster_flow_uses_vector_cleanup_and_closed_3mf(tmp_path):
    from zipfile import ZipFile

    image = Image.new("L", (64, 64), 255)
    ImageDraw.Draw(image).rectangle((10, 10, 53, 53), fill=0)
    encoded = io.BytesIO()
    image.save(encoded, format="PNG")

    with TestClient(create_app(tmp_path, TOKEN)) as client:
        digest = upload(client, encoded.getvalue())
        response = client.post("/v1/print/raster-stencil?format=3mf", headers=AUTH, json={
            "sha256": digest, "threshold": 128, "min_area_px": 1, "simplify_px": 0,
            "width_mm": 20, "height_mm": 3, "template_id": "T54",
            "minimum_feature_width_mm": 0.8, "composition": "keychain",
        })
        assert response.status_code == 201
        job = wait_for(client, response.json()["id"])
        assert job["status"] == "completed", job["error"]
        assert job["result"]["template"] == "T54"
        assert job["result"]["format"] == "3mf"
        assert job["result"]["composition"] == "keychain"
        assert job["result"]["components"] == 1
        assert job["result"]["keychain_attachment"]["hole_diameter_mm"] == 5
        assert job["result"]["closed_manifold_output"] is True
        assert job["result"]["feature_width_check"]["minimum_feature_width_mm"] == 0.8
        package = client.get("/v1/artifacts/" + job["result"]["sha256"], headers=AUTH)
        with ZipFile(io.BytesIO(package.content)) as opened:
            assert "3D/3dmodel.model" in opened.namelist()
        plaque = client.post("/v1/print/raster-stencil?format=3mf", headers=AUTH, json={
            "sha256": digest, "threshold": 128, "min_area_px": 1, "simplify_px": 0,
            "width_mm": 20, "height_mm": 0.8, "template_id": "T54",
            "minimum_feature_width_mm": 0.8, "composition": "plaque",
            "plaque_base_thickness_mm": 1.6,
        })
        plaque_job = wait_for(client, plaque.json()["id"])
        assert plaque_job["status"] == "completed", plaque_job["error"]
        assert plaque_job["result"]["composition"] == "plaque"
        assert plaque_job["result"]["dimensions_mm"] == pytest.approx([24, 24, 2.4])
        assert plaque_job["result"]["plaque_report"]["border_margin_mm"] == 2
        assert client.get("/v1/artifacts/" + digest, headers=AUTH).content == encoded.getvalue()


def test_diagnostics_require_auth_and_omit_local_paths(tmp_path):
    with TestClient(create_app(tmp_path, TOKEN)) as client:
        assert client.get("/v1/diagnostics").status_code == 401
        response = client.get("/v1/diagnostics", headers=AUTH)
        assert response.status_code == 200
        diagnostics = response.json()
        assert diagnostics["api_version"] == 1 and diagnostics["service_version"] == "0.1.0"
        assert diagnostics["worker_alive"] is True
        assert diagnostics["jobs_by_status"] == {}
        assert str(tmp_path) not in response.text
        assert TOKEN not in response.text


def test_artifact_quota_rejects_growth_and_retains_failed_job_provenance(tmp_path):
    source = b"full quota fixture"
    digest = hashlib.sha256(source).hexdigest()
    with TestClient(create_app(tmp_path, TOKEN, artifact_quota_bytes=len(source))) as client:
        first = client.put("/v1/artifacts/" + digest, content=source, headers=AUTH)
        duplicate = client.put("/v1/artifacts/" + digest, content=source, headers=AUTH)
        rejected = client.put("/v1/artifacts/" + hashlib.sha256(b"different").hexdigest(),
                              content=b"different", headers=AUTH)
        assert first.status_code == duplicate.status_code == 201
        assert rejected.status_code == 507
        capacity = client.get("/v1/health", headers=AUTH).json()["artifact_capacity"]
        assert capacity == {"used_bytes": len(source), "reserved_bytes": 0,
                            "max_bytes": len(source), "available_bytes": 0}

        submitted = client.post("/v1/jobs", headers=AUTH,
                                json={"operation": "transform_stl", "sha256": digest})
        job = wait_for(client, submitted.json()["id"])
        assert job["status"] == "failed" and "quota" in job["error"].lower()
        assert job["request"]["sha256"] == digest
        assert client.get("/v1/artifacts/" + digest, headers=AUTH).content == source


def test_transform_artifacts_and_provenance(tmp_path):
    with TestClient(create_app(tmp_path, TOKEN)) as client:
        original = stl()
        digest = upload(client, original)
        response = client.post("/v1/jobs", headers=AUTH, json={"operation": "transform_stl", "sha256": digest,
                                                              "scale": 2, "translation": [1, 2, 3]})
        assert response.status_code == 201
        job = wait_for(client, response.json()["id"])
        assert job["status"] == "completed"
        assert job["result"]["bounds_min"] == [1, 2, 3]
        assert job["result"]["bounds_max"] == [3, 4, 3]
        assert [e["message"] for e in job["events"]] == ["queued", "running", "completed"]
        output_hash = job["result"]["sha256"]
        result = client.get("/v1/artifacts/" + output_hash, headers=AUTH)
        assert hashlib.sha256(result.content).hexdigest() == output_hash
        assert client.get("/v1/artifacts/" + digest, headers=AUTH).content == original
        capacity = client.get("/v1/health", headers=AUTH).json()["artifact_capacity"]
        assert capacity["used_bytes"] == sum(
            path.stat().st_size for path in (tmp_path / "artifacts").iterdir() if path.is_file())
        assert capacity["reserved_bytes"] == 0
        assert client.post("/v1/jobs/" + job["id"] + "/cancel", headers=AUTH).status_code == 409
        assert client.get("/v1/jobs?limit=1", headers=AUTH).json()["jobs"][0]["id"] == job["id"]
        assert client.get("/v1/jobs?limit=101", headers=AUTH).status_code == 422


def test_corrupted_artifact_is_rejected(tmp_path):
    with TestClient(create_app(tmp_path, TOKEN)) as client:
        digest = upload(client, stl())
        (tmp_path / "artifacts" / digest).write_bytes(stl(2))
        job_id = client.post("/v1/jobs", headers=AUTH, json={"operation": "analyze_stl", "sha256": digest}).json()["id"]
        job = wait_for(client, job_id)
        assert job["status"] == "failed" and "checksum" in job["error"]


def test_running_job_can_be_cancelled(tmp_path, monkeypatch):
    import meshory.queue as queue_module

    entered = threading.Event()

    def slow_process(source, destination, scale, translation, progress, cancelled):
        entered.set()
        deadline = time.monotonic() + 5
        while time.monotonic() < deadline:
            if cancelled():
                raise Cancelled()
            time.sleep(0.01)
        raise AssertionError("Cancellation was not received")

    monkeypatch.setattr(queue_module, "process_stl", slow_process)
    with TestClient(create_app(tmp_path, TOKEN)) as client:
        digest = upload(client, stl())
        job_id = client.post("/v1/jobs", headers=AUTH, json={"operation": "analyze_stl", "sha256": digest}).json()["id"]
        assert entered.wait(5)
        assert client.post("/v1/jobs/" + job_id + "/cancel", headers=AUTH).status_code == 200
        assert wait_for(client, job_id)["status"] == "cancelled"


def test_versioned_templates_and_typed_workflows(tmp_path):
    with TestClient(create_app(tmp_path, TOKEN)) as client:
        digest = upload(client, stl())
        templates = client.get("/v1/templates", headers=AUTH).json()["templates"]
        assert {t["id"] for t in templates} == {"inspect_stl", "transform_stl", "transform_inspect"}
        assert all(t["version"] == 1 for t in templates)
        response = client.post("/v1/templates/transform_inspect/run", headers=AUTH,
                               json={"sha256": digest, "scale": 2, "translation": [1, 0, 0]})
        job = wait_for(client, response.json()["id"])
        assert job["status"] == "completed"
        assert job["request"]["template"] == {"id": "transform_inspect", "version": 1}
        assert job["result"]["bounds_max"] == [3, 2, 0]
        assert len(job["result"]["steps"]) == 2
        assert "sha256" in job["result"]["steps"][0]["result"]
        assert job["result"]["sha256"] == job["result"]["steps"][0]["result"]["sha256"]
        cleanup_response = client.post("/v1/templates/transform_inspect/run", headers=AUTH,
                                       json={"sha256": digest, "blender_cleanup": True,
                                             "merge_distance": 0.02,
                                             "max_surface_deviation": 0.1})
        cleanup_job = wait_for(client, cleanup_response.json()["id"])
        assert cleanup_job["request"]["steps"][1]["operation"] == "blender_mesh"
        assert cleanup_job["request"]["steps"][1]["engine_settings"] == {"merge_distance": 0.02}
        assert cleanup_job["request"]["steps"][1]["max_surface_deviation"] == 0.1
        assert cleanup_job["request"]["steps"][2]["input"] == "cleanup"
        assert cleanup_job["status"] == "failed"
        assert cleanup_job["error"] == "Optional Blender mesh engine is unavailable"
        assert client.post("/v1/templates/inspect_stl/run", headers=AUTH,
                           json={"sha256": digest, "blender_cleanup": True}).status_code == 422
        assert client.post("/v1/templates/transform_inspect/run", headers=AUTH,
                           json={"sha256": digest, "merge_distance": 51}).status_code == 422
        assert client.post("/v1/templates/transform_inspect/run", headers=AUTH,
                           json={"sha256": digest, "max_surface_deviation": 0.1}).status_code == 422
        assert client.post("/v1/templates/inspect_stl/run", headers=AUTH, json={"sha256": digest, "scale": 2}).status_code == 422
        assert client.post("/v1/templates/missing/run", headers=AUTH, json={"sha256": digest}).status_code == 404
        invalid = {"sha256": digest, "steps": [{"id": "report", "operation": "analyze_stl"},
                                               {"id": "bad", "operation": "transform_stl", "input": "report"}]}
        assert client.post("/v1/workflows/run", headers=AUTH, json=invalid).status_code == 422
        valid = {"sha256": digest, "steps": [{"id": "scaled", "operation": "transform_stl", "scale": 3},
                                             {"id": "inspect", "operation": "analyze_stl", "input": "scaled"}]}
        custom_id = client.post("/v1/workflows/run", headers=AUTH, json=valid).json()["id"]
        assert wait_for(client, custom_id)["result"]["bounds_max"] == [3, 3, 0]


def test_simplification_workflow_applies_requested_sampled_deviation_limit(tmp_path):
    with TestClient(create_app(tmp_path, TOKEN)) as client:
        digest = upload(client, stl(2))
        response = client.post("/v1/workflows/run", headers=AUTH, json={
            "sha256": digest,
            "steps": [{"id": "simplified", "operation": "simplify_stl",
                       "target_triangles": 1, "max_surface_deviation": 0.1}]})
        assert response.status_code == 201, response.text
        job = wait_for(client, response.json()["id"])
        assert job["status"] == "completed", job["error"]
        validation = job["result"]["steps"][0]["result"]
        assert validation["quality_gate"]["status"] == "within_limit"
        assert validation["surface_deviation"]["status"] == "sampled"


def test_lod_workflow_checks_each_level_against_original_input(tmp_path, monkeypatch):
    import meshory.workflows as workflows
    deviation_sources = []

    def simplify(_source, destination, _target, progress, _cancelled):
        destination.write_bytes(stl())
        progress(1)
        return {"triangles": 1}

    def deviation(source, _output, _cancelled):
        deviation_sources.append(source)
        return {"status": "sampled", "max_distance": 0.05}

    monkeypatch.setattr(workflows, "simplify_stl", simplify)
    monkeypatch.setattr(workflows, "sampled_surface_deviation", deviation)
    with TestClient(create_app(tmp_path, TOKEN)) as client:
        digest = upload(client, stl(3))
        response = client.post("/v1/workflows/run", headers=AUTH, json={
            "sha256": digest,
            "steps": [{"id": "lods", "operation": "generate_lods",
                       "lod_targets": [3, 2], "max_surface_deviation": 0.1}]})
        assert response.status_code == 201, response.text
        job = wait_for(client, response.json()["id"])
        assert job["status"] == "completed", job["error"]
        lod = job["result"]["steps"][0]["result"]["lods"][0]
        assert lod["quality_gate"]["status"] == "within_limit"
        assert lod["surface_deviation"]["status"] == "sampled"
        assert lod["silhouette_error"]["status"] == "sampled"
        assert len(deviation_sources) == 2
        assert deviation_sources[0] == deviation_sources[1]


def test_lod_deviation_failure_publishes_no_staged_levels(tmp_path, monkeypatch):
    import meshory.workflows as workflows
    source = stl(3)
    digest = hashlib.sha256(source).hexdigest()
    (tmp_path / digest).write_bytes(source)
    samples = iter((0.05, 0.2))

    def simplify(_source, destination, _target, progress, _cancelled):
        destination.write_bytes(stl())
        progress(1)
        return {"triangles": 1}

    monkeypatch.setattr(workflows, "simplify_stl", simplify)
    monkeypatch.setattr(workflows, "sampled_surface_deviation", lambda *_args: {
        "status": "sampled", "max_distance": next(samples)})
    published = []
    with pytest.raises(ValueError, match="LOD output exceeds"):
        run_workflow(tmp_path, {"sha256": digest, "steps": [{
            "id": "lods", "operation": "generate_lods", "lod_targets": [2, 1],
            "max_surface_deviation": 0.1}]}, lambda _value: None, lambda: False,
            publish=lambda *args: published.append(args))
    assert published == []
    assert list(tmp_path.iterdir()) == [tmp_path / digest]


def test_optional_generation_adapter_protocol(tmp_path, monkeypatch):
    import meshory.generation as generation

    # This fixture tests process and artifact handling without model weights.
    runner = tmp_path / "runner.py"
    runner.write_text("import sys,struct,json\np=sys.argv[sys.argv.index('--output')+1]\n"
                      "j=json.dumps({'asset':{'version':'2.0'},'meshes':[{'primitives':[{}]}]}).encode()\n"
                      "j+=b' '*((-len(j))%4)\n"
                      "open(p,'wb').write(b'glTF'+struct.pack('<II',2,20+len(j))+struct.pack('<I',len(j))+b'JSON'+j)\n", encoding="utf-8")
    monkeypatch.setattr(generation, "RUNNER", runner)
    adapter = generation.TripoAdapter(sys.executable, tmp_path, [{"id": "cpu", "kind": "cpu"}])
    monkeypatch.setattr(generation.TripoAdapter, "from_environment", lambda: adapter)
    with TestClient(create_app(tmp_path / "data", TOKEN)) as client:
        assert client.get("/v1/health", headers=AUTH).json()["generation_available"]
        digest = upload(client, b"image fixture")
        assert client.post("/v1/generation/triposr", headers=AUTH,
                           json={"sha256": digest, "device": "cuda:1"}).status_code == 422
        response = client.post("/v1/generation/triposr", headers=AUTH, json={"sha256": digest, "seed": 42})
        job = wait_for(client, response.json()["id"])
        assert job["status"] == "completed" and job["result"]["format"] == "glb"
        assert client.get("/v1/artifacts/" + job["result"]["sha256"], headers=AUTH).content[:4] == b"glTF"
        runner.write_text("import sys\nsys.exit(42)\n", encoding="utf-8")
        response = client.post("/v1/generation/triposr", headers=AUTH, json={"sha256": digest})
        job = wait_for(client, response.json()["id"])
        assert job["status"] == "failed" and "memory" in job["error"]


def test_triposr_photo_bust_adapter_accepts_bounded_binary_stl(tmp_path, monkeypatch):
    import meshory.generation as generation

    runner = tmp_path / "runner.py"
    runner.write_text(
        "import struct,sys\n"
        "p=sys.argv[sys.argv.index('--output')+1]\n"
        "v=((0,0,0),(60,0,0),(0,60,0),(0,0,60))\n"
        "f=((0,2,1),(0,1,3),(0,3,2),(1,2,3))\n"
        "d=bytearray(b'photo bust'.ljust(80,b'\\0')+struct.pack('<I',4))\n"
        "for face in f:d.extend(struct.pack('<12fH',0,0,0,*(x for i in face for x in v[i]),0))\n"
        "open(p,'xb').write(d)\n", encoding="utf-8")
    monkeypatch.setattr(generation, "RUNNER", runner)
    adapter = generation.TripoAdapter(sys.executable, tmp_path, [{"id": "cpu", "kind": "cpu"}])
    image = b"portrait fixture"
    digest = hashlib.sha256(image).hexdigest()
    (tmp_path / digest).write_bytes(image)
    output = tmp_path / "photo-bust.stl.partial"
    result = adapter.generate_photo_bust(
        tmp_path, {"sha256": digest, "device": "cpu", "seed": 17, "width_mm": 60},
        output, lambda _value: None, lambda: False)
    assert result == {"engine": "triposr", "format": "stl", "triangles": 4}
    assert output.stat().st_size == 84 + 4 * 50


@pytest.mark.parametrize("output_format", ["stl", "3mf"])
@pytest.mark.parametrize("template_id", ["X08", "P22"])
def test_photo_generation_fuses_base_and_preserves_source(
        tmp_path, monkeypatch, output_format, template_id):
    from types import SimpleNamespace
    from meshory.generation import TripoAdapter

    def generate_photo_bust(_root, request, output, progress, cancelled):
        output.write_bytes(closed_tetrahedron_stl(scale=request["width_mm"]))
        progress(1)
        return {"engine": "triposr", "triangles": 4}

    generator = SimpleNamespace(
        devices=[{"id": "cpu", "kind": "cpu"}],
        generate_photo_bust=generate_photo_bust,
    )
    monkeypatch.setattr(TripoAdapter, "from_environment", lambda: generator)
    with TestClient(create_app(tmp_path / output_format, TOKEN)) as client:
        source = b"synthetic portrait; no model inference performed"
        digest = upload(client, source)
        invalid = client.post("/v1/print/photo-bust", headers=AUTH, json={
            "sha256": digest, "template_id": template_id,
            "width_mm": 60, "base_width_mm": 62,
        })
        assert invalid.status_code == 422
        if template_id == "P22":
            too_wide = client.post("/v1/print/photo-bust", headers=AUTH, json={
                "sha256": digest, "template_id": template_id,
                "width_mm": 60, "base_width_mm": 101,
            })
            assert too_wide.status_code == 422
        unsupported = client.post("/v1/print/photo-bust", headers=AUTH, json={
            "sha256": digest, "template_id": "X03",
        })
        assert unsupported.status_code == 422
        request = {
            "sha256": digest,
            "width_mm": 60, "base_width_mm": 72,
            "base_height_mm": 4, "output_format": output_format,
        }
        if template_id == "P22":
            request["template_id"] = template_id
        response = client.post("/v1/print/photo-bust", headers=AUTH, json=request)
        assert response.status_code == 201
        job = wait_for(client, response.json()["id"])
        assert job["status"] == "completed", job["error"]
        result = job["result"]
        assert result["template"] == template_id and result["engine"] == "triposr"
        assert (result.get("design_kind") == "generated_3d_character_token") == (template_id == "P22")
        assert result["source_sha256"] == digest and result["color_texture_preserved"] is False
        assert result["components"] == 1 and result["closed_manifold_output"]
        assert result["body_width_mm"] == pytest.approx(60)
        assert result["base_width_mm"] == 72 and result["base_height_mm"] == 4
        assert result["source_preserved"] and result["sha256"]
        artifact = client.get("/v1/artifacts/" + result["sha256"], headers=AUTH).content
        assert (artifact[:4] == b"PK\x03\x04") if output_format == "3mf" else (
            len(artifact) >= 84 and artifact[:4] != b"PK\x03\x04")
        assert client.get("/v1/artifacts/" + digest, headers=AUTH).content == source


def test_x08_photo_bust_reports_provider_unavailable(tmp_path, monkeypatch):
    from meshory.generation import TripoAdapter

    monkeypatch.setattr(TripoAdapter, "from_environment", lambda: None)
    with TestClient(create_app(tmp_path, TOKEN)) as client:
        digest = upload(client, b"synthetic portrait")
        response = client.post("/v1/print/photo-bust", headers=AUTH, json={"sha256": digest})
        assert response.status_code == 503


def test_generation_is_disabled_without_opt_in(tmp_path, monkeypatch):
    monkeypatch.delenv("MESHORY_TRIPOSR_ENABLED", raising=False)
    with TestClient(create_app(tmp_path, TOKEN)) as client:
        digest = upload(client, b"image fixture")
        assert not client.get("/v1/health", headers=AUTH).json()["generation_available"]
        assert client.post("/v1/generation/triposr", headers=AUTH, json={"sha256": digest}).status_code == 503


def test_print_topology_closed_open_and_scaled(tmp_path):
    vertices = [(0,0,0), (1,0,0), (0,1,0), (0,0,1)]
    faces = [(0,2,1), (0,1,3), (0,3,2), (1,2,3)]

    def binary(triangles):
        return b"tetra".ljust(80,b"\0") + struct.pack("<I",len(triangles)) + b"".join(
            struct.pack("<12fH", 0,0,0, *(v for i in face for v in vertices[i]), 0) for face in triangles)

    with TestClient(create_app(tmp_path, TOKEN)) as client:
        digest = upload(client, binary(faces))
        response = client.post("/v1/jobs", headers=AUTH, json={"operation":"inspect_print", "sha256":digest, "scale":2})
        result = wait_for(client, response.json()["id"])["result"]
        assert result["closed_consistent_edges"] and result["dimensions_mm"] == [2,2,2]
        assert result["signed_volume_mm3"] == pytest.approx(8/6)
        assert result["manifold_valid"] and result["manifold_components"] == 1
        assert result["manifold_volume_mm3"] == pytest.approx(8/6)
        digest = upload(client, binary(faces[:-1]))
        response = client.post("/v1/jobs", headers=AUTH, json={"operation":"inspect_print", "sha256":digest})
        result = wait_for(client, response.json()["id"])["result"]
        assert not result["closed_consistent_edges"] and result["boundary_edges"] == 3
        assert not result["manifold_valid"]


def test_mesh_orientation_repairs_winding_and_orients_closed_component_outward(tmp_path):
    vertices = [(0,0,0), (1,0,0), (0,1,0), (0,0,1)]
    faces = [(0,2,1), (0,3,1), (0,3,2), (1,2,3)]
    original = b"inconsistent tetra".ljust(80,b"\0") + struct.pack("<I",len(faces)) + b"".join(
        struct.pack("<12fH", 0,0,0, *(v for i in face for v in vertices[i]), 0) for face in faces)

    with TestClient(create_app(tmp_path, TOKEN)) as client:
        digest = upload(client, original)
        response = client.post("/v1/jobs", headers=AUTH,
                               json={"operation":"orient_stl", "sha256":digest})
        repaired = wait_for(client, response.json()["id"])
        assert repaired["status"] == "completed", repaired["error"]
        assert repaired["result"]["reoriented_faces"] >= 1
        assert repaired["result"]["closed_components"] == 1
        checked = client.post("/v1/jobs", headers=AUTH,
                              json={"operation":"inspect_print", "sha256":repaired["result"]["sha256"]})
        result = wait_for(client, checked.json()["id"])["result"]
        assert result["closed_consistent_edges"] and result["manifold_valid"]
        assert result["signed_volume_mm3"] > 0
        repeated = client.post("/v1/jobs", headers=AUTH,
                               json={"operation":"orient_stl", "sha256":repaired["result"]["sha256"]})
        repeated_result = wait_for(client, repeated.json()["id"])
        assert repeated_result["status"] == "completed", repeated_result["error"]
        assert repeated_result["result"]["reoriented_faces"] == 0
        assert client.get("/v1/artifacts/" + digest, headers=AUTH).content == original


def test_mesh_orientation_rejects_nonmanifold_edges(tmp_path):
    vertices = [(0,0,0), (1,0,0), (0,1,0), (0,-1,0), (0,0,1)]
    faces = [(0,1,2), (1,0,3), (0,1,4)]
    original = b"nonmanifold edge".ljust(80,b"\0") + struct.pack("<I",len(faces)) + b"".join(
        struct.pack("<12fH", 0,0,0, *(v for i in face for v in vertices[i]), 0) for face in faces)

    with TestClient(create_app(tmp_path, TOKEN)) as client:
        digest = upload(client, original)
        response = client.post("/v1/jobs", headers=AUTH,
                               json={"operation":"orient_stl", "sha256":digest})
        result = wait_for(client, response.json()["id"])
        assert result["status"] == "failed"
        assert "nonmanifold" in result["error"].lower()
        assert client.get("/v1/artifacts/" + digest, headers=AUTH).content == original


def test_lossless_stl_archive_is_deterministic_and_preserves_source(tmp_path):
    import io
    import json
    from zipfile import ZipFile

    original = stl(2)
    with TestClient(create_app(tmp_path, TOKEN)) as client:
        digest = upload(client, original)
        assert "compress_stl" in client.get("/v1/health", headers=AUTH).json()["operations"]
        archive_hashes = []
        for _ in range(2):
            response = client.post("/v1/jobs", headers=AUTH,
                                   json={"operation":"compress_stl", "sha256":digest})
            job = wait_for(client, response.json()["id"])
            assert job["status"] == "completed", job["error"]
            result = job["result"]
            assert result["format"] == "zip" and result["lossless"]
            assert result["input_bytes"] == len(original) and result["triangles"] == 2
            archive_hashes.append(result["sha256"])
            data = client.get("/v1/artifacts/" + result["sha256"], headers=AUTH).content
            assert result["archive_bytes"] == len(data)
            with ZipFile(io.BytesIO(data)) as archive:
                assert archive.testzip() is None
                assert set(archive.namelist()) == {"model.stl", "manifest.json"}
                assert archive.read("model.stl") == original
                manifest = json.loads(archive.read("manifest.json"))
                assert manifest["source_sha256"] == digest
                assert manifest["lossless"] and manifest["triangles"] == 2
        assert archive_hashes[0] == archive_hashes[1]
        assert client.get("/v1/artifacts/" + digest, headers=AUTH).content == original
        assert client.post("/v1/jobs", headers=AUTH,
                           json={"operation":"compress_stl", "sha256":digest, "scale":2}).status_code == 422
    from meshory.mesh_archive import compress_stl
    source = tmp_path / "compress-source.stl"
    source.write_bytes(original)
    cancelled_output = tmp_path / "cancelled.zip"
    with pytest.raises(Cancelled):
        compress_stl(source, cancelled_output, lambda _: None, lambda: True)
    assert not cancelled_output.exists()


def test_stl_to_obj_conversion_is_deterministic_and_preserves_faces(tmp_path):
    original = stl(2)
    with TestClient(create_app(tmp_path, TOKEN)) as client:
        digest = upload(client, original)
        assert "stl_to_obj" in client.get("/v1/health", headers=AUTH).json()["operations"]
        output_hashes = []
        for _ in range(2):
            response = client.post("/v1/jobs", headers=AUTH,
                                   json={"operation":"stl_to_obj", "sha256":digest})
            job = wait_for(client, response.json()["id"])
            assert job["status"] == "completed", job["error"]
            result = job["result"]
            assert result["format"] == "obj" and result["triangles"] == 2 and result["vertices"] == 3
            output_hashes.append(result["sha256"])
            text = client.get("/v1/artifacts/" + result["sha256"], headers=AUTH).content.decode("ascii")
            assert result["output_bytes"] == len(text.encode("ascii"))
            assert text.count("\nv ") == 3 and text.count("\nvn ") == 2
            assert text.count("\nf 1//") == 2
        assert output_hashes[0] == output_hashes[1]
        assert client.get("/v1/artifacts/" + digest, headers=AUTH).content == original
        assert client.post("/v1/jobs", headers=AUTH,
                           json={"operation":"stl_to_obj", "sha256":digest, "scale":2}).status_code == 422


def test_stl_to_binary_ply_conversion_is_deterministic_and_preserves_triangles(tmp_path):
    original = stl(2)
    with TestClient(create_app(tmp_path, TOKEN)) as client:
        digest = upload(client, original)
        assert "stl_to_ply" in client.get("/v1/health", headers=AUTH).json()["operations"]
        output_hashes = []
        for _ in range(2):
            response = client.post("/v1/jobs", headers=AUTH,
                                   json={"operation":"stl_to_ply", "sha256":digest})
            job = wait_for(client, response.json()["id"])
            assert job["status"] == "completed", job["error"]
            result = job["result"]
            assert result["format"] == "ply" and result["triangles"] == 2
            assert result["vertices"] == 6 and result["encoding"] == "binary_little_endian"
            output_hashes.append(result["sha256"])
            data = client.get("/v1/artifacts/" + result["sha256"], headers=AUTH).content
            header, body = data.split(b"end_header\n", 1)
            header += b"end_header\n"
            assert b"element vertex 6\n" in header and b"element face 2\n" in header
            assert result["output_bytes"] == len(data)
            assert len(body) == 6 * 24 + 2 * 13
            assert struct.unpack_from("<6f", body, 0) == (0, 0, 0, 0, 0, 1)
            assert struct.unpack_from("<BIII", body, 6 * 24) == (3, 0, 1, 2)
            assert struct.unpack_from("<BIII", body, 6 * 24 + 13) == (3, 3, 4, 5)
        assert output_hashes[0] == output_hashes[1]
        assert client.get("/v1/artifacts/" + digest, headers=AUTH).content == original
        assert client.post("/v1/jobs", headers=AUTH,
                           json={"operation":"stl_to_ply", "sha256":digest,
                                 "translation":[1,0,0]}).status_code == 422
    from meshory.mesh_convert import stl_to_ply
    source = tmp_path / "convert-source.stl"
    source.write_bytes(original)
    cancelled_output = tmp_path / "cancelled.ply"
    with pytest.raises(Cancelled):
        stl_to_ply(source, cancelled_output, lambda _: None, lambda: True)
    assert not cancelled_output.exists()


def test_binary_ply_round_trips_to_stl_and_rejects_invalid_face_indices(tmp_path):
    original = stl(2)
    with TestClient(create_app(tmp_path, TOKEN)) as client:
        source_digest = upload(client, original)
        converted = client.post("/v1/jobs", headers=AUTH,
                                json={"operation":"stl_to_ply", "sha256":source_digest})
        ply_job = wait_for(client, converted.json()["id"])
        assert ply_job["status"] == "completed", ply_job["error"]
        ply_data = client.get("/v1/artifacts/" + ply_job["result"]["sha256"],
                              headers=AUTH).content
        ply_digest = upload(client, ply_data)
        assert "ply_to_stl" in client.get("/v1/health", headers=AUTH).json()["operations"]
        response = client.post("/v1/jobs", headers=AUTH,
                               json={"operation":"ply_to_stl", "sha256":ply_digest})
        stl_job = wait_for(client, response.json()["id"])
        assert stl_job["status"] == "completed", stl_job["error"]
        data = client.get("/v1/artifacts/" + stl_job["result"]["sha256"],
                          headers=AUTH).content
        assert stl_job["result"]["format"] == "stl"
        assert stl_job["result"]["source_sha256"] == ply_digest
        assert struct.unpack_from("<I", data, 80)[0] == 2
        assert data[84:] == original[84:]

        bad_ply = bytearray(ply_data)
        bad_ply[-4:] = struct.pack("<I", 99)
        bad_digest = upload(client, bytes(bad_ply))
        response = client.post("/v1/jobs", headers=AUTH,
                               json={"operation":"ply_to_stl", "sha256":bad_digest})
        bad_job = wait_for(client, response.json()["id"])
        assert bad_job["status"] == "failed"
        assert "index" in bad_job["error"].lower()
        assert client.post("/v1/jobs", headers=AUTH,
                           json={"operation":"ply_to_stl", "sha256":ply_digest,
                                 "scale":2}).status_code == 422
    from meshory.mesh_convert import ply_to_stl
    source = tmp_path / "roundtrip.ply"
    source.write_bytes(ply_data)
    cancelled_output = tmp_path / "cancelled-roundtrip.stl"
    with pytest.raises(Cancelled):
        ply_to_stl(source, cancelled_output, lambda _: None, lambda: True)
    assert not cancelled_output.exists()


def test_ascii_ply_triangle_conversion_is_deterministic_and_bounded(tmp_path):
    source = (b"ply\nformat ascii 1.0\ncomment synthetic test\n"
              b"element vertex 3\nproperty float x\nproperty float y\nproperty float z\n"
              b"element face 1\nproperty list uchar int vertex_indices\nend_header\n"
              b"0 0 0\n1 0 0\n0 1 0\n3 0 1 2\n")
    with TestClient(create_app(tmp_path, TOKEN)) as client:
        digest = upload(client, source)
        output_hashes = []
        for _ in range(2):
            response = client.post("/v1/jobs", headers=AUTH,
                                   json={"operation":"ply_to_stl", "sha256":digest})
            job = wait_for(client, response.json()["id"])
            assert job["status"] == "completed", job["error"]
            result = job["result"]
            assert result["format"] == "stl" and result["source_encoding"] == "ascii"
            assert result["source_sha256"] == digest
            assert result["vertices"] == 3 and result["triangles"] == 1
            output_hashes.append(result["sha256"])
            data = client.get("/v1/artifacts/" + result["sha256"], headers=AUTH).content
            assert struct.unpack_from("<I", data, 80)[0] == 1
            assert struct.unpack_from("<9f", data, 96) == pytest.approx(
                (0, 0, 0, 1, 0, 0, 0, 1, 0))
        assert output_hashes[0] == output_hashes[1]
        rich_ascii = (b"ply\nformat ascii 1.0\nelement vertex 3\n"
                      b"property float x\nproperty float y\nproperty float z\n"
                      b"property float nx\nproperty float ny\nproperty float nz\n"
                      b"property uchar red\nproperty uchar green\nproperty uchar blue\n"
                      b"element face 1\nproperty list uchar int vertex_indices\nend_header\n"
                      b"0 0 0 0 0 1 255 0 0\n1 0 0 0 0 1 0 255 0\n"
                      b"0 1 0 0 0 1 0 0 255\n3 0 1 2\n")
        rich_digest = upload(client, rich_ascii)
        response = client.post("/v1/jobs", headers=AUTH,
                               json={"operation":"ply_to_stl", "sha256":rich_digest})
        rich_job = wait_for(client, response.json()["id"])
        assert rich_job["status"] == "completed", rich_job["error"]
        assert rich_job["result"]["triangles"] == 1
        quad = (b"ply\nformat ascii 1.0\nelement vertex 4\nproperty float x\n"
                b"property float y\nproperty float z\nelement face 1\n"
                b"property list uchar int vertex_indices\nend_header\n"
                b"0 0 0\n1 0 0\n1 1 0\n0 1 0\n4 0 1 2 3\n")
        quad_digest = upload(client, quad)
        response = client.post("/v1/jobs", headers=AUTH,
                               json={"operation":"ply_to_stl", "sha256":quad_digest})
        quad_job = wait_for(client, response.json()["id"])
        assert quad_job["status"] == "completed", quad_job["error"]
        assert quad_job["result"]["triangles"] == 2
        concave = (b"ply\nformat ascii 1.0\nelement vertex 5\nproperty float x\n"
                   b"property float y\nproperty float z\nelement face 1\n"
                   b"property list uchar int vertex_indices\nend_header\n"
                   b"0 0 0\n2 0 0\n1 1 0\n2 2 0\n0 2 0\n5 0 1 2 3 4\n")
        concave_digest = upload(client, concave)
        response = client.post("/v1/jobs", headers=AUTH,
                               json={"operation":"ply_to_stl", "sha256":concave_digest})
        concave_job = wait_for(client, response.json()["id"])
        assert concave_job["status"] == "failed" and "convex" in concave_job["error"].lower()
        invalid = upload(client, source.rsplit(b"3 0 1 2", 1)[0] + b"3 0 1 8\n")
        response = client.post("/v1/jobs", headers=AUTH,
                               json={"operation":"ply_to_stl", "sha256":invalid})
        failed = wait_for(client, response.json()["id"])
        assert failed["status"] == "failed" and "index" in failed["error"].lower()


def test_binary_indexed_ply_conversion_preserves_shared_vertex_faces(tmp_path):
    header = (b"ply\nformat binary_little_endian 1.0\nelement vertex 4\n"
              b"property float x\nproperty float y\nproperty float z\n"
              b"element face 2\nproperty list uchar uint vertex_indices\nend_header\n")
    vertices = b"".join(struct.pack("<3f", *point) for point in
                       ((0, 0, 0), (1, 0, 0), (1, 1, 0), (0, 1, 0)))
    faces = struct.pack("<BIII", 3, 0, 1, 2) + struct.pack("<BIII", 3, 0, 2, 3)
    source = header + vertices + faces
    with TestClient(create_app(tmp_path, TOKEN)) as client:
        digest = upload(client, source)
        response = client.post("/v1/jobs", headers=AUTH,
                               json={"operation":"ply_to_stl", "sha256":digest})
        job = wait_for(client, response.json()["id"])
        assert job["status"] == "completed", job["error"]
        assert job["result"]["source_encoding"] == "binary_indexed_ply"
        assert job["result"]["source_sha256"] == digest
        assert job["result"]["vertices"] == 4 and job["result"]["triangles"] == 2
        output = client.get("/v1/artifacts/" + job["result"]["sha256"], headers=AUTH).content
        assert struct.unpack_from("<I", output, 80)[0] == 2
        rich_header = (b"ply\nformat binary_little_endian 1.0\nelement vertex 4\n"
                       b"property float x\nproperty float y\nproperty float z\n"
                       b"property float nx\nproperty float ny\nproperty float nz\n"
                       b"property uchar red\nproperty uchar green\nproperty uchar blue\n"
                       b"element face 2\nproperty list uchar int vertex_indices\nend_header\n")
        rich_vertices = b"".join(struct.pack("<6f3B", *point, 0, 0, 1, *color)
                                  for point, color in zip(
                                      ((0, 0, 0), (1, 0, 0), (1, 1, 0), (0, 1, 0)),
                                      ((255, 0, 0), (0, 255, 0), (0, 0, 255), (255, 255, 255))))
        rich_faces = struct.pack("<Biii", 3, 0, 1, 2) + struct.pack("<Biii", 3, 0, 2, 3)
        rich_source = rich_header + rich_vertices + rich_faces
        rich_digest = upload(client, rich_source)
        response = client.post("/v1/jobs", headers=AUTH,
                               json={"operation":"ply_to_stl", "sha256":rich_digest})
        rich_job = wait_for(client, response.json()["id"])
        assert rich_job["status"] == "completed", rich_job["error"]
        assert rich_job["result"]["vertices"] == 4 and rich_job["result"]["triangles"] == 2
        quad_header = (b"ply\nformat binary_little_endian 1.0\nelement vertex 4\n"
                       b"property float x\nproperty float y\nproperty float z\n"
                       b"element face 1\nproperty list uchar int vertex_indices\nend_header\n")
        quad_vertices = b"".join(struct.pack("<3f", *point) for point in
                                  ((0, 0, 0), (1, 0, 0), (1, 1, 0), (0, 1, 0)))
        quad_data = quad_header + quad_vertices + struct.pack("<Biiii", 4, 0, 1, 2, 3)
        quad_digest = upload(client, quad_data)
        response = client.post("/v1/jobs", headers=AUTH,
                               json={"operation":"ply_to_stl", "sha256":quad_digest})
        quad_job = wait_for(client, response.json()["id"])
        assert quad_job["status"] == "completed", quad_job["error"]
        assert quad_job["result"]["triangles"] == 2
        concave_header = (b"ply\nformat binary_little_endian 1.0\nelement vertex 5\n"
                          b"property float x\nproperty float y\nproperty float z\n"
                          b"element face 1\nproperty list uchar uint vertex_indices\nend_header\n")
        concave_vertices = b"".join(struct.pack("<3f", *point) for point in
                                     ((0, 0, 0), (2, 0, 0), (1, 1, 0), (2, 2, 0), (0, 2, 0)))
        concave_data = concave_header + concave_vertices + struct.pack(
            "<BIIIII", 5, 0, 1, 2, 3, 4)
        concave_digest = upload(client, concave_data)
        response = client.post("/v1/jobs", headers=AUTH,
                               json={"operation":"ply_to_stl", "sha256":concave_digest})
        concave_job = wait_for(client, response.json()["id"])
        assert concave_job["status"] == "failed" and "convex" in concave_job["error"].lower()
        invalid = header + vertices + struct.pack("<BIII", 3, 0, 1, 9) + struct.pack("<BIII", 3, 0, 2, 3)
        bad_digest = upload(client, invalid)
        response = client.post("/v1/jobs", headers=AUTH,
                               json={"operation":"ply_to_stl", "sha256":bad_digest})
        failed = wait_for(client, response.json()["id"])
        assert failed["status"] == "failed" and "index" in failed["error"].lower()
        invalid_signed = rich_header + rich_vertices + struct.pack(
            "<Biii", 3, 0, -1, 2) + struct.pack("<Biii", 3, 0, 2, 3)
        signed_digest = upload(client, invalid_signed)
        response = client.post("/v1/jobs", headers=AUTH,
                               json={"operation":"ply_to_stl", "sha256":signed_digest})
        signed_job = wait_for(client, response.json()["id"])
        assert signed_job["status"] == "failed" and "index" in signed_job["error"].lower()
    from meshory.mesh_convert import ply_to_stl
    indexed_source = tmp_path / "cancelled-indexed.ply"
    indexed_source.write_bytes(rich_source)
    cancelled_output = tmp_path / "cancelled-indexed.stl"
    calls = 0
    def cancel_during_vertices():
        nonlocal calls
        calls += 1
        return calls >= 2
    with pytest.raises(Cancelled):
        ply_to_stl(indexed_source, cancelled_output, lambda _: None,
                   cancel_during_vertices)
    assert not cancelled_output.exists()


def test_obj_to_stl_conversion_handles_relative_indices_and_rejects_bad_faces(tmp_path):
    source = (b"# synthetic OBJ\no square\nv 0 0 0\nv 1 0 0\nv 1 1 0\nv 0 1 0\n"
              b"f -4 -3 -2 -1\n")
    with TestClient(create_app(tmp_path, TOKEN)) as client:
        digest = upload(client, source)
        assert "obj_to_stl" in client.get("/v1/health", headers=AUTH).json()["operations"]
        output_hashes = []
        for _ in range(2):
            response = client.post("/v1/jobs", headers=AUTH,
                                   json={"operation":"obj_to_stl", "sha256":digest})
            job = wait_for(client, response.json()["id"])
            assert job["status"] == "completed", job["error"]
            assert job["result"]["source_sha256"] == digest
            assert job["result"]["triangles"] == 2
            output_hashes.append(job["result"]["sha256"])
            data = client.get("/v1/artifacts/" + job["result"]["sha256"], headers=AUTH).content
            assert struct.unpack_from("<I", data, 80)[0] == 2
        assert output_hashes[0] == output_hashes[1]
        for malformed in (b"v 0 0 0\nv 1 0 0\nv 0 1 0\nf 0 2 3\n",
                          b"v 0 0 0\nv 1 0 0\nv 0 1 0\nf 1 2 5\n",
                          b"v 0 0 0\nv 2 0 0\nv 1 1 0\nv 2 2 0\nv 0 2 0\nf 1 2 3 4 5\n",
                          b"v 0 0 0\nv 1 0 0\nv 1 1 0\nv 0 1 0.2\nf 1 2 3 4\n"):
            bad_digest = upload(client, malformed)
            response = client.post("/v1/jobs", headers=AUTH,
                                   json={"operation":"obj_to_stl", "sha256":bad_digest})
            failed = wait_for(client, response.json()["id"])
            assert failed["status"] == "failed"
    from meshory.mesh_convert import obj_to_stl
    source_path = tmp_path / "cancelled-source.obj"
    source_path.write_bytes(source)
    cancelled_output = tmp_path / "cancelled-output.stl"
    with pytest.raises(Cancelled):
        obj_to_stl(source_path, cancelled_output, lambda _: None, lambda: True)
    assert not cancelled_output.exists()


def test_obj_ply_cross_conversions_are_deterministic_bounded_and_report_losses(tmp_path):
    original = (b"# synthetic OBJ with material and UV metadata\n"
                b"o square\nv 0 0 0\nv 1 0 0\nv 1 1 0\nv 0 1 0\n"
                b"vt 0 0\nvt 1 0\nvt 1 1\nvt 0 1\nvn 0 0 1\n"
                b"usemtl red\nf -4/-4/1 -3/-3/1 -2/-2/1 -1/-1/1\n")
    with TestClient(create_app(tmp_path, TOKEN)) as client:
        obj_digest = upload(client, original)
        operations = client.get("/v1/health", headers=AUTH).json()["operations"]
        assert "obj_to_ply" in operations and "ply_to_obj" in operations
        ply_hashes = []
        for _ in range(2):
            response = client.post("/v1/jobs", headers=AUTH,
                                   json={"operation":"obj_to_ply", "sha256":obj_digest})
            job = wait_for(client, response.json()["id"])
            assert job["status"] == "completed", job["error"]
            result = job["result"]
            assert result["format"] == "ply" and result["triangles"] == 2
            assert result["source_sha256"] == obj_digest and not result["lossless"]
            assert len(result["losses"]) == 2 and "materials" in result["losses"][0]
            ply_hashes.append(result["sha256"])
            ply_bytes = client.get("/v1/artifacts/" + result["sha256"],
                                   headers=AUTH).content
            assert b"format binary_little_endian 1.0\n" in ply_bytes
            assert result["output_bytes"] == len(ply_bytes)
        assert ply_hashes[0] == ply_hashes[1]
        assert client.get("/v1/artifacts/" + obj_digest, headers=AUTH).content == original
        assert client.post("/v1/jobs", headers=AUTH,
                           json={"operation":"obj_to_ply", "sha256":obj_digest,
                                 "translation":[1, 0, 0]}).status_code == 422

        ply_digest = ply_hashes[0]
        obj_hashes = []
        for _ in range(2):
            response = client.post("/v1/jobs", headers=AUTH,
                                   json={"operation":"ply_to_obj", "sha256":ply_digest})
            job = wait_for(client, response.json()["id"])
            assert job["status"] == "completed", job["error"]
            result = job["result"]
            assert result["format"] == "obj" and result["triangles"] == 2
            assert result["vertices"] == 4 and result["source_sha256"] == ply_digest
            assert not result["lossless"] and "PLY properties" in result["losses"][0]
            obj_hashes.append(result["sha256"])
            output = client.get("/v1/artifacts/" + result["sha256"],
                                headers=AUTH).content.decode("ascii")
            assert output.count("\nv ") == 4 and output.count("\nf ") == 2
        assert obj_hashes[0] == obj_hashes[1]
        assert client.get("/v1/artifacts/" + ply_digest, headers=AUTH).content == ply_bytes

    from meshory.mesh_convert import obj_to_ply, ply_to_obj
    direct_obj = tmp_path / "cancelled-source.obj"
    direct_obj.write_bytes(original)
    cancelled_ply = tmp_path / "cancelled-output.ply"
    with pytest.raises(Cancelled):
        obj_to_ply(direct_obj, cancelled_ply, lambda _: None, lambda: True)
    assert not cancelled_ply.exists()

    direct_ply = tmp_path / "cancelled-source.ply"
    direct_ply.write_bytes(ply_bytes)
    cancelled_obj = tmp_path / "cancelled-output.obj"
    with pytest.raises(Cancelled):
        ply_to_obj(direct_ply, cancelled_obj, lambda _: None, lambda: True)
    assert not cancelled_obj.exists()
    assert not list(tmp_path.glob("meshory-convert-*"))


def test_glb_batch_compression_is_deterministic_and_retains_partial_failures(tmp_path):
    import zipfile

    archive_bytes = io.BytesIO()
    inputs = {"models/one.glb":glb(1), "models/bad.glb":b"not a GLB",
              "models/two.glb":glb(2)}
    with zipfile.ZipFile(archive_bytes, "w", compression=zipfile.ZIP_STORED) as archive:
        for name, data in inputs.items():
            archive.writestr(name, data)
    original = archive_bytes.getvalue()
    with TestClient(create_app(tmp_path, TOKEN)) as client:
        digest = upload(client, original)
        assert "compress_glb_batch" in client.get("/v1/health", headers=AUTH).json()["operations"]
        results = []
        for _ in range(2):
            response = client.post("/v1/jobs", headers=AUTH,
                                   json={"operation":"compress_glb_batch", "sha256":digest,
                                         "source_format":"zip", "compression_level":9})
            job = wait_for(client, response.json()["id"])
            assert job["status"] == "completed", job["error"]
            assert job["result"]["input_files"] == 3
            assert job["result"]["successful_files"] == 2
            assert job["result"]["failed_files"] == 1
            assert job["result"]["compression_level"] == 9
            assert job["result"]["archive_ratio"] == round(
                job["result"]["archive_bytes"] / job["result"]["input_bytes"], 6)
            assert job["result"]["archive_bytes_saved"] == (
                job["result"]["input_bytes"] - job["result"]["archive_bytes"])
            results.append(job["result"])
        assert results[0]["sha256"] == results[1]["sha256"]
        compressed = client.get("/v1/artifacts/" + results[0]["sha256"], headers=AUTH).content
        with zipfile.ZipFile(io.BytesIO(compressed)) as output:
            manifest = json.loads(output.read("manifest.json"))
            assert manifest["compression_level"] == 9
            assert output.read("models/one.glb") == inputs["models/one.glb"]
            assert output.read("models/two.glb") == inputs["models/two.glb"]
            assert "models/bad.glb" not in output.namelist()
        assert manifest["successful_files"] == 2 and manifest["failed_files"] == 1
        assert [entry["status"] for entry in manifest["files"]] == [
            "compressed", "failed", "compressed"]
        for entry in (manifest["files"][0], manifest["files"][2]):
            assert entry["archive_member_bytes_saved"] == (
                entry["input_bytes"] - entry["archive_member_bytes"])
            assert entry["archive_member_ratio"] == round(
                entry["archive_member_bytes"] / entry["input_bytes"], 6)
        assert manifest["files"][1]["input_bytes"] == len(inputs["models/bad.glb"])
        assert manifest["files"][1]["source_sha256"] == hashlib.sha256(
            inputs["models/bad.glb"]).hexdigest()
        assert client.get("/v1/artifacts/" + digest, headers=AUTH).content == original
        invalid_level = client.post("/v1/jobs", headers=AUTH,
                                    json={"operation":"compress_glb_batch", "sha256":digest,
                                          "source_format":"zip", "compression_level":10})
        assert invalid_level.status_code == 422


def test_glb_batch_compression_rejects_traversal_and_invalid_source_format(tmp_path):
    import zipfile

    archive_bytes = io.BytesIO()
    with zipfile.ZipFile(archive_bytes, "w", compression=zipfile.ZIP_STORED) as archive:
        archive.writestr("../escape.glb", glb())
    with TestClient(create_app(tmp_path, TOKEN)) as client:
        digest = upload(client, archive_bytes.getvalue())
        wrong_format = client.post("/v1/jobs", headers=AUTH,
                                   json={"operation":"compress_glb_batch", "sha256":digest,
                                         "source_format":"glb"})
        wrong_job = wait_for(client, wrong_format.json()["id"])
        assert wrong_job["status"] == "failed"
        response = client.post("/v1/jobs", headers=AUTH,
                               json={"operation":"compress_glb_batch", "sha256":digest,
                                     "source_format":"zip"})
        job = wait_for(client, response.json()["id"])
        assert job["status"] == "failed"
        assert "unsafe" in job["error"].lower()


def test_glb_batch_compression_enforces_item_and_expansion_limits(tmp_path):
    import zipfile

    too_many = io.BytesIO()
    with zipfile.ZipFile(too_many, "w", compression=zipfile.ZIP_STORED) as archive:
        for index in range(65):
            archive.writestr(f"{index}.glb", glb())
    bomb = io.BytesIO()
    with zipfile.ZipFile(bomb, "w", compression=zipfile.ZIP_DEFLATED) as archive:
        archive.writestr("high-ratio.glb", glb(padding=250_000))
    with TestClient(create_app(tmp_path, TOKEN)) as client:
        for archive_bytes, fragment in ((too_many.getvalue(), "1–64"),
                                        (bomb.getvalue(), "No valid GLB")):
            digest = upload(client, archive_bytes)
            response = client.post("/v1/jobs", headers=AUTH,
                                   json={"operation":"compress_glb_batch", "sha256":digest,
                                         "source_format":"zip"})
            job = wait_for(client, response.json()["id"])
            assert job["status"] == "failed"
            assert fragment.lower() in job["error"].lower()


def test_glb_batch_compression_accepts_standalone_glb(tmp_path):
    import zipfile

    original = glb(meshes=1)
    with TestClient(create_app(tmp_path, TOKEN)) as client:
        digest = upload(client, original)
        response = client.post("/v1/jobs", headers=AUTH,
                               json={"operation":"compress_glb_batch", "sha256":digest,
                                     "source_format":"glb"})
        job = wait_for(client, response.json()["id"])
        assert job["status"] == "completed", job["error"]
        assert job["result"]["input_files"] == job["result"]["successful_files"] == 1
        package = client.get("/v1/artifacts/" + job["result"]["sha256"], headers=AUTH).content
        with zipfile.ZipFile(io.BytesIO(package)) as archive:
            assert archive.read("model.glb") == original


def test_glb_batch_compacts_json_and_preserves_binary_chunks(tmp_path):
    import zipfile

    document = json.dumps({"asset": {"version": "2.0"}, "extras": {"label": "synthetic " * 30},
                           "meshes": [{"name": "test mesh"}]}, indent=2).encode()
    document += b" " * (-len(document) % 4)
    binary = bytes(range(64))
    original = (struct.pack("<4sII", b"glTF", 2, 20 + len(document) + 8 + len(binary))
                + struct.pack("<I4s", len(document), b"JSON") + document
                + struct.pack("<I4s", len(binary), b"BIN\0") + binary)
    with TestClient(create_app(tmp_path, TOKEN)) as client:
        digest = upload(client, original)
        response = client.post("/v1/jobs", headers=AUTH,
                               json={"operation": "compress_glb_batch", "sha256": digest,
                                     "source_format": "glb", "compact_glb_json": True})
        job = wait_for(client, response.json()["id"])
        assert job["status"] == "completed", job["error"]
        result = job["result"]
        assert result["compact_json"] is True
        assert result["glb_json_compacted_files"] == 1
        assert result["glb_json_bytes_saved"] > 0
        package = client.get("/v1/artifacts/" + result["sha256"], headers=AUTH).content
        with zipfile.ZipFile(io.BytesIO(package)) as archive:
            compacted = archive.read("model.glb")
            manifest = json.loads(archive.read("manifest.json"))
        assert compacted != original and len(compacted) < len(original)
        assert _read_glb_chunks(compacted) == (json.loads(document), binary)
        file_record = manifest["files"][0]
        assert file_record["glb_json_bytes_saved"] == result["glb_json_bytes_saved"]
        assert file_record["output_sha256"] == hashlib.sha256(compacted).hexdigest()
        assert file_record["source_sha256"] == hashlib.sha256(original).hexdigest()
        assert client.get("/v1/artifacts/" + digest, headers=AUTH).content == original


def test_glb_batch_exact_geometry_optimization_deduplicates_vertices_losslessly(tmp_path):
    import zipfile

    positions = [(0,0,0),(1,0,0),(0,1,0),(0,0,0),(0,1,0),(1,1,0),(0,0,0)]
    normals = [(0,0,1)] * 6 + [(0,0,-1)]
    position_bytes = struct.pack("<21f", *(value for point in positions for value in point))
    normal_bytes = struct.pack("<21f", *(value for point in normals for value in point))
    index_bytes = struct.pack("<9H", 0,1,2,3,4,5,6,1,2)
    geometry_bytes = position_bytes + normal_bytes + index_bytes
    binary = geometry_bytes + b"\0" * (-len(geometry_bytes) % 4)
    document = {"asset":{"version":"2.0"},"buffers":[{"byteLength":len(geometry_bytes)}],
                "bufferViews":[{"buffer":0,"byteOffset":0,"byteLength":len(position_bytes),"target":34962},
                               {"buffer":0,"byteOffset":len(position_bytes),"byteLength":len(normal_bytes),"target":34962},
                               {"buffer":0,"byteOffset":len(position_bytes)+len(normal_bytes),"byteLength":len(index_bytes),"target":34963}],
                "accessors":[{"bufferView":0,"componentType":5126,"count":7,"type":"VEC3",
                              "min":[0,0,0],"max":[1,1,0]},
                             {"bufferView":1,"componentType":5126,"count":7,"type":"VEC3"},
                             {"bufferView":2,"componentType":5123,"count":9,"type":"SCALAR",
                              "min":[0],"max":[6]}],
                "meshes":[{"primitives":[{"attributes":{"POSITION":0,"NORMAL":1},"indices":2}]}],
                "nodes":[{"mesh":0}],"scenes":[{"nodes":[0]}],"scene":0}
    def build_glb(glb_document):
        json_bytes = json.dumps(glb_document, indent=2).encode("utf-8")
        json_bytes += b" " * (-len(json_bytes) % 4)
        return (struct.pack("<4sII",b"glTF",2,20+len(json_bytes)+8+len(binary))
                + struct.pack("<I4s",len(json_bytes),b"JSON") + json_bytes
                + struct.pack("<I4s",len(binary),b"BIN\0") + binary)
    supported = build_glb(document)
    unsupported_document = {**document, "animations":[{}]}
    unsupported = build_glb(unsupported_document)
    malformed = build_glb({**document, "nodes":None})
    source_buffer = io.BytesIO()
    with zipfile.ZipFile(source_buffer, "w", compression=zipfile.ZIP_STORED) as source_archive:
        source_archive.writestr("models/deduplicate.glb", supported)
        source_archive.writestr("models/animated.glb", unsupported)
        source_archive.writestr("models/malformed.glb", malformed)
    original = source_buffer.getvalue()

    with TestClient(create_app(tmp_path, TOKEN)) as client:
        digest = upload(client, original)
        response = client.post("/v1/jobs", headers=AUTH, json={
            "operation":"compress_glb_batch","sha256":digest,"source_format":"zip",
            "optimize_geometry":True})
        job = wait_for(client, response.json()["id"])
        assert job["status"] == "completed", job["error"]
        result = job["result"]
        assert result["optimize_geometry"] is True
        assert result["geometry_optimized_files"] == 1
        assert result["geometry_vertices_removed"] == 2
        assert result["geometry_bytes_saved"] == 57
        assert result["successful_files"] == 1 and result["failed_files"] == 2
        package = client.get("/v1/artifacts/" + result["sha256"], headers=AUTH).content
        with zipfile.ZipFile(io.BytesIO(package)) as archive:
            optimized = archive.read("models/deduplicate.glb")
            manifest = json.loads(archive.read("manifest.json"))
            assert "models/animated.glb" not in archive.namelist()
            assert "models/malformed.glb" not in archive.namelist()
        optimized_document, optimized_binary = _read_glb_chunks(optimized)
        primitive = optimized_document["meshes"][0]["primitives"][0]
        position_accessor = optimized_document["accessors"][primitive["attributes"]["POSITION"]]
        normal_accessor = optimized_document["accessors"][primitive["attributes"]["NORMAL"]]
        assert position_accessor["count"] == normal_accessor["count"] == 5
        assert position_accessor["componentType"] == normal_accessor["componentType"] == 5126
        position_view = optimized_document["bufferViews"][position_accessor["bufferView"]]
        normal_view = optimized_document["bufferViews"][normal_accessor["bufferView"]]
        index_accessor = optimized_document["accessors"][primitive["indices"]]
        index_view = optimized_document["bufferViews"][index_accessor["bufferView"]]
        def view_bytes(view):
            offset = view.get("byteOffset", 0)
            return optimized_binary[offset:offset + view["byteLength"]]
        output_positions = struct.unpack("<15f", view_bytes(position_view))
        output_normals = struct.unpack("<15f", view_bytes(normal_view))
        output_indices = struct.unpack("<9B", view_bytes(index_view))
        assert output_indices == (0,1,2,0,2,3,4,1,2)
        assert output_normals[-3:] == (0,0,-1)
        source_triangles = [(positions[index], normals[index]) for index in (0,1,2,3,4,5,6,1,2)]
        optimized_triangles = [
            (tuple(output_positions[index*3:index*3+3]),
             tuple(output_normals[index*3:index*3+3])) for index in output_indices]
        assert optimized_triangles == source_triangles
        report = manifest["files"][0]["geometry_optimization"]
        assert report["optimized"] is True and report["visual_error"] == 0
        assert report["vertices_removed"] == 2
        assert report["geometry_bytes_saved"] == 57
        assert manifest["files"][1]["status"] == "failed"
        assert "static untextured" in manifest["files"][1]["error"]
        assert manifest["files"][2]["status"] == "failed"
        assert "node list is invalid" in manifest["files"][2]["error"]
        assert client.get("/v1/artifacts/" + digest, headers=AUTH).content == original


def _read_glb_chunks(data):
    offset = 12
    chunks = []
    while offset < len(data):
        size, kind = struct.unpack_from("<I4s", data, offset)
        offset += 8
        chunks.append((kind, data[offset:offset + size]))
        offset += size
    assert chunks[0][0] == b"JSON"
    return json.loads(chunks[0][1]), next((payload for kind, payload in chunks if kind == b"BIN\0"), b"")


def _subdivided_cube_glb(steps=4):
    import numpy as np

    directions = [
        ((1, 0, 0), (0, 1, 0), (0, 0, 1)),
        ((-1, 0, 0), (0, 1, 0), (0, 0, -1)),
        ((0, 1, 0), (0, 0, 1), (1, 0, 0)),
        ((0, -1, 0), (0, 0, 1), (-1, 0, 0)),
        ((0, 0, 1), (1, 0, 0), (0, 1, 0)),
        ((0, 0, -1), (1, 0, 0), (0, -1, 0)),
    ]
    positions, position_index, triangles = [], {}, []

    def point(center, u, v, x, y):
        values = tuple(center[axis] + u[axis] * (2 * x / steps - 1)
                       + v[axis] * (2 * y / steps - 1) for axis in range(3))
        if values not in position_index:
            position_index[values] = len(positions)
            positions.append(values)
        return position_index[values]

    for center, u, v in directions:
        grid = [[point(center, u, v, x, y) for y in range(steps + 1)]
                for x in range(steps + 1)]
        for x in range(steps):
            for y in range(steps):
                a, b, c, d = grid[x][y], grid[x + 1][y], grid[x][y + 1], grid[x + 1][y + 1]
                triangles.extend(((a, b, d), (a, d, c)))

    position_data = np.asarray(positions, dtype="<f4").tobytes()
    index_component = "H" if len(positions) <= 65535 else "I"
    index_data = struct.pack("<" + index_component * (len(triangles) * 3),
                             *(index for triangle in triangles for index in triangle))
    binary = position_data + index_data
    document = {
        "asset": {"version": "2.0"},
        "buffers": [{"byteLength": len(binary)}],
        "bufferViews": [
            {"buffer": 0, "byteOffset": 0, "byteLength": len(position_data), "target": 34962},
            {"buffer": 0, "byteOffset": len(position_data), "byteLength": len(index_data), "target": 34963},
        ],
        "accessors": [
            {"bufferView": 0, "componentType": 5126, "count": len(positions), "type": "VEC3"},
            {"bufferView": 1, "componentType": 5123 if index_component == "H" else 5125,
             "count": len(triangles) * 3, "type": "SCALAR"},
        ],
        "meshes": [{"primitives": [{"attributes": {"POSITION": 0}, "indices": 1}]}],
        "nodes": [{"mesh": 0}], "scenes": [{"nodes": [0]}], "scene": 0,
    }
    json_bytes = json.dumps(document, separators=(",", ":")).encode("utf-8")
    json_bytes += b" " * (-len(json_bytes) % 4)
    binary += b"\0" * (-len(binary) % 4)
    size = 12 + 8 + len(json_bytes) + 8 + len(binary)
    return (struct.pack("<4sII", b"glTF", 2, size)
            + struct.pack("<I4s", len(json_bytes), b"JSON") + json_bytes
            + struct.pack("<I4s", len(binary), b"BIN\0") + binary), len(triangles)


def test_glb_batch_simplifies_closed_solid_with_surface_tolerance(tmp_path):
    import zipfile

    source, source_triangles = _subdivided_cube_glb()
    with TestClient(create_app(tmp_path, TOKEN)) as client:
        digest = upload(client, source)
        response = client.post("/v1/jobs", headers=AUTH, json={
            "operation": "compress_glb_batch", "sha256": digest, "source_format": "glb",
            "simplify_geometry": True, "max_surface_deviation": 0.1})
        job = wait_for(client, response.json()["id"])
        assert job["status"] == "completed", job["error"]
        result = job["result"]
        assert result["lossless"] is False
        assert result["geometry_simplified_files"] == 1
        assert result["geometry_triangles_removed"] > 0
        assert result["max_surface_deviation"] == 0.1
        package = client.get("/v1/artifacts/" + result["sha256"], headers=AUTH).content
        with zipfile.ZipFile(io.BytesIO(package)) as archive:
            simplified = archive.read("model.glb")
            manifest = json.loads(archive.read("manifest.json"))
        document, binary = _read_glb_chunks(simplified)
        primitive = document["meshes"][0]["primitives"][0]
        positions = document["accessors"][primitive["attributes"]["POSITION"]]
        indices = document["accessors"][primitive["indices"]]
        assert positions["count"] < 98
        assert indices["count"] // 3 < source_triangles
        report = manifest["files"][0]["geometry_simplification"]
        assert report["source_triangles"] == source_triangles
        assert report["output_triangles"] == indices["count"] // 3
        assert report["max_surface_deviation"] == 0.1
        assert client.get("/v1/artifacts/" + digest, headers=AUTH).content == source
        repeated_response = client.post("/v1/jobs", headers=AUTH, json={
            "operation": "compress_glb_batch", "sha256": digest, "source_format": "glb",
            "simplify_geometry": True, "max_surface_deviation": 0.1})
        repeated = wait_for(client, repeated_response.json()["id"])
        assert repeated["status"] == "completed", repeated["error"]
        assert repeated["result"]["sha256"] == result["sha256"]


def test_glb_batch_simplification_rejects_unsupported_attributes_and_bad_options(tmp_path):
    import zipfile

    source, _ = _subdivided_cube_glb()
    supported = source
    document, binary = _read_glb_chunks(source)
    document["meshes"][0]["primitives"][0]["attributes"]["NORMAL"] = 0
    json_bytes = json.dumps(document, separators=(",", ":")).encode("utf-8")
    json_bytes += b" " * (-len(json_bytes) % 4)
    source = (struct.pack("<4sII", b"glTF", 2, 12 + 8 + len(json_bytes) + 8 + len(binary))
              + struct.pack("<I4s", len(json_bytes), b"JSON") + json_bytes
              + struct.pack("<I4s", len(binary), b"BIN\0") + binary)
    source_archive = io.BytesIO()
    with zipfile.ZipFile(source_archive, "w", compression=zipfile.ZIP_STORED) as archive:
        archive.writestr("supported.glb", supported)
        archive.writestr("unsupported-attributes.glb", source)
    with TestClient(create_app(tmp_path, TOKEN)) as client:
        digest = upload(client, source_archive.getvalue())
        response = client.post("/v1/jobs", headers=AUTH, json={
            "operation": "compress_glb_batch", "sha256": digest, "source_format": "zip",
            "simplify_geometry": True, "max_surface_deviation": 0.1})
        job = wait_for(client, response.json()["id"])
        assert job["status"] == "completed", job["error"]
        assert job["result"]["successful_files"] == 1
        assert job["result"]["failed_files"] == 1
        assert "POSITION-only" in job["result"]["files"][1]["error"]
        assert client.post("/v1/jobs", headers=AUTH, json={
            "operation": "compress_glb_batch", "sha256": digest, "source_format": "glb",
            "simplify_geometry": True}).status_code == 422
        assert client.post("/v1/jobs", headers=AUTH, json={
            "operation": "compress_glb_batch", "sha256": digest, "source_format": "glb",
            "simplify_geometry": True, "optimize_geometry": True,
            "max_surface_deviation": 0.1}).status_code == 422


def test_glb_simplification_preserves_rigid_scene_node_matrix():
    from meshory.glb_geometry import simplify_glb_geometry

    source, _ = _subdivided_cube_glb()
    document, binary = _read_glb_chunks(source)
    matrix = [0, 1, 0, 0, -1, 0, 0, 0, 0, 0, 1, 0, 3, -4, 5, 1]
    document["nodes"][0]["matrix"] = matrix
    json_bytes = json.dumps(document, separators=(",", ":")).encode("utf-8")
    json_bytes += b" " * (-len(json_bytes) % 4)
    source = (struct.pack("<4sII", b"glTF", 2,
                          12 + 8 + len(json_bytes) + 8 + len(binary))
              + struct.pack("<I4s", len(json_bytes), b"JSON") + json_bytes
              + struct.pack("<I4s", len(binary), b"BIN\0") + binary)

    output, report = simplify_glb_geometry(source, 0.1, lambda: False)
    output_document, _ = _read_glb_chunks(output)
    assert output_document["nodes"][0]["matrix"] == matrix
    assert report["output_triangles"] < report["source_triangles"]

    for invalid_matrix in (
        [2, 0, 0, 0, 0, 1, 0, 0, 0, 0, 1, 0, 0, 0, 0, 1],
        [1, 0, 0, 0.01, 0, 1, 0, 0, 0, 0, 1, 0, 0, 0, 0, 1],
    ):
        document["nodes"][0]["matrix"] = invalid_matrix
        json_bytes = json.dumps(document, separators=(",", ":")).encode("utf-8")
        json_bytes += b" " * (-len(json_bytes) % 4)
        invalid = (struct.pack("<4sII", b"glTF", 2,
                               12 + 8 + len(json_bytes) + 8 + len(binary))
                   + struct.pack("<I4s", len(json_bytes), b"JSON") + json_bytes
                   + struct.pack("<I4s", len(binary), b"BIN\0") + binary)
        with pytest.raises(ValueError, match="rigid, unscaled"):
            simplify_glb_geometry(invalid, 0.1, lambda: False)


def test_mesh_edits_preserve_source_and_fill_triangular_boundary(tmp_path):
    vertices = [(0,0,0), (1,0,0), (0,1,0), (0,0,1)]
    faces = [(0,2,1), (0,1,3), (0,3,2), (1,2,3)]

    def binary(triangles):
        return b"tetra".ljust(80,b"\0") + struct.pack("<I",len(triangles)) + b"".join(
            struct.pack("<12fH", 0,0,0, *(v for i in face for v in vertices[i]), 0) for face in triangles)

    with TestClient(create_app(tmp_path, TOKEN)) as client:
        original = binary(faces[:-1])
        digest = upload(client, original)
        response = client.post("/v1/jobs", headers=AUTH, json={"operation":"fill_triangle_holes", "sha256":digest})
        filled = wait_for(client, response.json()["id"])
        assert filled["status"] == "completed" and filled["result"]["added_triangles"] == 1
        output = filled["result"]["sha256"]
        check = client.post("/v1/jobs", headers=AUTH, json={"operation":"inspect_print", "sha256":output})
        assert wait_for(client, check.json()["id"])["result"]["closed_consistent_edges"]
        response = client.post("/v1/jobs", headers=AUTH,
                               json={"operation":"smooth_stl", "sha256":output, "iterations":2, "strength":0.1})
        smoothed = wait_for(client, response.json()["id"])
        assert smoothed["status"] == "completed" and smoothed["result"]["sha256"] != output
        assert client.get("/v1/artifacts/" + digest, headers=AUTH).content == original
        assert client.post("/v1/jobs", headers=AUTH,
                           json={"operation":"smooth_stl", "sha256":digest, "iterations":11}).status_code == 422


def test_mesh_edit_fills_a_simple_planar_quad_hole_and_reports_nonplanar_remainder(tmp_path):
    vertices = [(0,0,0), (1,0,0), (1,1,0), (0,1,0),
                (0,0,1), (1,0,1), (1,1,1), (0,1,1)]
    faces = [(0,2,1), (0,3,2), (0,1,5), (0,5,4), (1,2,6), (1,6,5),
             (2,3,7), (2,7,6), (3,0,4), (3,4,7)]

    def binary(points, triangles):
        return b"open cube".ljust(80,b"\0") + struct.pack("<I",len(triangles)) + b"".join(
            struct.pack("<12fH", 0,0,0, *(v for i in face for v in points[i]), 0) for face in triangles)

    with TestClient(create_app(tmp_path, TOKEN)) as client:
        original = binary(vertices, faces)
        digest = upload(client, original)
        response = client.post("/v1/jobs", headers=AUTH,
                               json={"operation":"fill_triangle_holes", "sha256":digest})
        filled = wait_for(client, response.json()["id"])
        assert filled["status"] == "completed", filled["error"]
        assert filled["result"]["added_triangles"] == 2
        assert filled["result"]["unfilled_holes"] == 0
        check = client.post("/v1/jobs", headers=AUTH,
                            json={"operation":"inspect_print", "sha256":filled["result"]["sha256"]})
        topology = wait_for(client, check.json()["id"])["result"]
        assert topology["closed_consistent_edges"] and topology["manifold_valid"]
        assert topology["manifold_volume_mm3"] == pytest.approx(1)
        assert client.get("/v1/artifacts/" + digest, headers=AUTH).content == original

        nonplanar = list(vertices)
        nonplanar[6] = (1,1,1.1)
        bad_hash = upload(client, binary(nonplanar, faces))
        rejected = client.post("/v1/jobs", headers=AUTH,
                               json={"operation":"fill_triangle_holes", "sha256":bad_hash})
        unresolved = wait_for(client, rejected.json()["id"])
        assert unresolved["status"] == "completed"
        assert unresolved["result"]["added_triangles"] == 0
        assert unresolved["result"]["unfilled_holes"] == 1


def test_mesh_edit_triangulates_a_concave_planar_six_edge_hole(tmp_path):
    polygon = [(0,0), (2,0), (2,1), (1,1), (1,2), (0,2)]
    vertices = [(x,y,z) for z in (0,1) for x,y in polygon]
    n = len(polygon)
    faces = [(0,3,1), (1,3,2), (0,5,3), (3,5,4)]
    for index in range(n):
        following = (index + 1) % n
        faces.extend(((index, following, following + n),
                      (index, following + n, index + n)))
    original = b"concave prism".ljust(80,b"\0") + struct.pack("<I",len(faces)) + b"".join(
        struct.pack("<12fH", 0,0,0, *(v for i in face for v in vertices[i]), 0) for face in faces)

    with TestClient(create_app(tmp_path, TOKEN)) as client:
        digest = upload(client, original)
        response = client.post("/v1/jobs", headers=AUTH,
                               json={"operation":"fill_triangle_holes", "sha256":digest})
        filled = wait_for(client, response.json()["id"])
        assert filled["status"] == "completed", filled["error"]
        assert filled["result"]["added_triangles"] == 4
        assert filled["result"]["unfilled_holes"] == 0
        check = client.post("/v1/jobs", headers=AUTH,
                            json={"operation":"inspect_print", "sha256":filled["result"]["sha256"]})
        topology = wait_for(client, check.json()["id"])["result"]
        assert topology["closed_consistent_edges"] and topology["manifold_valid"]
        assert topology["manifold_volume_mm3"] == pytest.approx(3)


def test_planar_hole_triangulator_accepts_collinear_boundary_vertices():
    vertices = [(0,0,0), (0.5,0,0), (1,0,0), (1,1,0), (0,1,0)]
    cap = _triangulate_planar_hole(vertices, [0,1,2,3,4])
    assert cap is not None
    assert len(cap) == 3
    assert {index for triangle in cap for index in triangle} == set(range(5))


def test_planar_hole_triangulator_rejects_self_intersection_and_degenerate_loop():
    points = [(math.cos(index * 2 * math.pi / 5), math.sin(index * 2 * math.pi / 5), 0)
              for index in range(5)]
    star = [points[index] for index in (0,2,4,1,3)]
    assert _triangulate_planar_hole(star, list(range(5))) is None
    assert _triangulate_planar_hole([(0,0,0), (1,0,0), (2,0,0)], [0,1,2]) is None


def test_mesh_edit_reports_a_self_intersecting_boundary_without_claiming_repair(tmp_path):
    outline = [(math.cos(index * 2 * math.pi / 5), math.sin(index * 2 * math.pi / 5))
               for index in (0,2,4,1,3)]
    vertices = [(x,y,z) for z in (0,1) for x,y in outline] + [(0,0,0)]
    center = len(vertices) - 1
    faces = [(center, (index + 1) % 5, index) for index in range(5)]
    for index in range(5):
        following = (index + 1) % 5
        faces.extend(((index, following, following + 5),
                      (index, following + 5, index + 5)))
    original = b"self-intersection".ljust(80,b"\0") + struct.pack("<I",len(faces)) + b"".join(
        struct.pack("<12fH", 0,0,0, *(v for i in face for v in vertices[i]), 0) for face in faces)

    with TestClient(create_app(tmp_path, TOKEN)) as client:
        digest = upload(client, original)
        response = client.post("/v1/jobs", headers=AUTH,
                               json={"operation":"fill_triangle_holes", "sha256":digest})
        result = wait_for(client, response.json()["id"])
        assert result["status"] == "completed", result["error"]
        assert result["result"]["added_triangles"] == 0
        assert result["result"]["unfilled_holes"] == 1
        assert result["result"]["sha256"] != digest
        assert client.get("/v1/artifacts/" + digest, headers=AUTH).content == original


def test_dimensioned_print_primitives_are_closed(tmp_path):
    with TestClient(create_app(tmp_path, TOKEN)) as client:
        for recipe in ({"shape":"plate", "width":40, "depth":20, "height":3},
                       {"shape":"disc", "diameter":30, "height":3},
                       {"shape":"disc", "diameter":30, "height":3, "hole_diameter":4}):
            response = client.post("/v1/print/primitives", headers=AUTH, json=recipe)
            assert response.status_code == 201
            job = wait_for(client, response.json()["id"])
            assert job["status"] == "completed" and job["result"]["units"] == "mm"
            check = client.post("/v1/jobs", headers=AUTH,
                                json={"operation":"inspect_print", "sha256":job["result"]["sha256"]})
            topology = wait_for(client, check.json()["id"])["result"]
            assert topology["closed_consistent_edges"] and topology["signed_volume_mm3"] > 0
        assert client.post("/v1/print/primitives", headers=AUTH,
                           json={"shape":"disc", "diameter":10, "height":2, "hole_diameter":10}).status_code == 422


def test_material_3mf_contains_two_closed_solids(tmp_path):
    import io
    from collections import defaultdict
    from xml.etree import ElementTree as ET
    from zipfile import ZipFile

    recipe = {"shape":"disc", "diameter":30, "hole_diameter":4, "height":3,
              "materials":{"base_color":"#123456", "top_color":"#ABCDEF", "top_height":1}}
    with TestClient(create_app(tmp_path, TOKEN)) as client:
        job = wait_for(client, client.post("/v1/print/primitives", headers=AUTH, json=recipe).json()["id"])
        assert job["status"] == "completed" and job["result"]["format"] == "3mf"
        data = client.get("/v1/artifacts/" + job["result"]["sha256"], headers=AUTH).content
        with ZipFile(io.BytesIO(data)) as package:
            assert package.testzip() is None
            assert set(package.namelist()) == {"[Content_Types].xml", "_rels/.rels", "3D/3dmodel.model"}
            model = ET.fromstring(package.read("3D/3dmodel.model"))
        ns = {"m":"http://schemas.microsoft.com/3dmanufacturing/core/2015/02"}
        assert model.attrib["unit"] == "millimeter"
        assert len(model.findall("m:resources/m:basematerials/m:base", ns)) == 2
        objects = model.findall("m:resources/m:object", ns)
        assert len(objects) == 3 and objects[2].find("m:components", ns) is not None
        for index, obj in enumerate(objects[:2]):
            assert obj.attrib["pindex"] == str(index)
            vertices = obj.findall("m:mesh/m:vertices/m:vertex", ns)
            zs = {float(v.attrib["z"]) for v in vertices}
            assert zs == ({0,2} if index == 0 else {2,3})
            edges = defaultdict(list)
            for face in obj.findall("m:mesh/m:triangles/m:triangle", ns):
                a,b,c = (int(face.attrib[key]) for key in ("v1","v2","v3"))
                assert len({a,b,c}) == 3 and max(a,b,c) < len(vertices)
                for x,y in ((a,b),(b,c),(c,a)):
                    edges[tuple(sorted((x,y)))].append((x,y))
            assert all(len(pair) == 2 and pair[0] == pair[1][::-1] for pair in edges.values())
        recipe["materials"]["top_height"] = 3
        assert client.post("/v1/print/primitives", headers=AUTH, json=recipe).status_code == 422


def test_clustering_reduces_faces_and_rejects_empty_output(tmp_path):
    triangles = [((0,0,0),(1,0,0),(0,1,0)), ((0,0,0),(0.01,0,0),(0,0.01,0))]
    original = b"cluster".ljust(80,b"\0") + struct.pack("<I",2) + b"".join(
        struct.pack("<12fH", 0,0,0, *(v for p in face for v in p), 0) for face in triangles)
    with TestClient(create_app(tmp_path, TOKEN)) as client:
        digest = upload(client, original)
        request = {"operation":"cluster_stl", "sha256":digest, "cell_size":0.1}
        job = wait_for(client, client.post("/v1/jobs", headers=AUTH, json=request).json()["id"])
        assert job["status"] == "completed" and job["result"]["removed_triangles"] == 1
        assert job["result"]["triangles"] == 1
        assert job["result"]["max_vertex_displacement"] > 0
        assert job["result"]["rms_vertex_displacement"] > 0
        assert job["result"]["max_vertex_displacement"] <= (3 ** 0.5) * request["cell_size"]
        request["cell_size"] = 10
        failed = wait_for(client, client.post("/v1/jobs", headers=AUTH, json=request).json()["id"])
        assert failed["status"] == "failed"
        assert client.get("/v1/artifacts/" + digest, headers=AUTH).content == original
        request["cell_size"] = 0
        assert client.post("/v1/jobs", headers=AUTH, json=request).status_code == 422


def test_smart_low_poly_honors_target_and_preserves_source(tmp_path):
    triangles = [((0,0,0),(1,0,0),(0,1,0)), ((0,0,0),(0.01,0,0),(0,0.01,0))]
    original = b"simplify".ljust(80,b"\0") + struct.pack("<I",2) + b"".join(
        struct.pack("<12fH", 0,0,0, *(v for p in face for v in p), 0) for face in triangles)
    with TestClient(create_app(tmp_path, TOKEN)) as client:
        digest = upload(client, original)
        assert "simplify_stl" in client.get("/v1/health", headers=AUTH).json()["operations"]
        assert client.post("/v1/jobs", headers=AUTH,
                           json={"operation":"simplify_stl", "sha256":digest,
                                 "target_triangles":50_000}).status_code == 422
        response = client.post("/v1/jobs", headers=AUTH,
                               json={"operation":"simplify_stl", "sha256":digest,
                                     "target_triangles":1})
        job = wait_for(client, response.json()["id"])
        assert job["status"] == "completed", job["error"]
        assert job["result"]["source_triangles"] == 2
        assert job["result"]["target_triangles"] == 1
        assert 1 <= job["result"]["triangles"] <= 1
        assert job["result"]["removed_triangles"] == 1
        assert job["result"]["max_vertex_displacement"] > 0
        silhouette = job["result"]["silhouette_error"]
        assert silhouette["status"] == "sampled"
        assert silhouette["method"] == "three_axis_orthographic_raster_iou"
        assert 0 <= silhouette["mean_error"] <= silhouette["max_error"] <= 1
        output = client.get("/v1/artifacts/" + job["result"]["sha256"], headers=AUTH).content
        assert struct.unpack_from("<I", output, 80)[0] == 1
        assert client.get("/v1/artifacts/" + digest, headers=AUTH).content == original


def test_silhouette_error_is_zero_for_identical_mesh_and_reports_scaled_outline(tmp_path):
    source = tmp_path / "source.stl"
    identical = tmp_path / "identical.stl"
    compressed = tmp_path / "compressed.stl"
    source.write_bytes(closed_cube_stl())
    identical.write_bytes(closed_cube_stl())
    compressed.write_bytes(closed_cube_stl(scale_x=0.65))

    same = sampled_silhouette_error(source, identical)
    changed = sampled_silhouette_error(source, compressed)
    assert same["status"] == "sampled"
    assert same["max_error"] == 0
    assert len(same["views"]) == 3
    assert changed["status"] == "sampled"
    assert changed["max_error"] > 0
    assert changed["max_error"] <= 1


def test_image_tools_and_relief_preserve_source(tmp_path):
    import io
    from PIL import Image

    image = Image.new("RGB", (4, 3), (0, 255, 0))
    image.putpixel((1, 1), (255, 0, 0))
    buffer = io.BytesIO()
    image.save(buffer, format="PNG")
    original = buffer.getvalue()
    with TestClient(create_app(tmp_path, TOKEN)) as client:
        digest = upload(client, original)
        outputs = {}
        for operation in ("resize", "adjust", "chroma_key", "relief"):
            response = client.post("/v1/images/process", headers=AUTH,
                                   json={"sha256":digest,"recipe":{"operation":operation,"width":8,"resolution":4}})
            assert response.status_code == 201
            job = wait_for(client, response.json()["id"])
            assert job["status"] == "completed", job["error"]
            outputs[operation] = job["result"]
        assert outputs["resize"]["dimensions_px"] == [8, 6]
        png = client.get("/v1/artifacts/" + outputs["chroma_key"]["sha256"], headers=AUTH).content
        with Image.open(io.BytesIO(png)) as result:
            assert result.getpixel((0,0))[3] == 0 and result.getpixel((1,1))[3] == 255
        check = client.post("/v1/jobs", headers=AUTH,
                            json={"operation":"inspect_print", "sha256":outputs["relief"]["sha256"]})
        topology = wait_for(client, check.json()["id"])["result"]
        assert topology["closed_consistent_edges"] and topology["signed_volume_mm3"] > 0
        assert client.get("/v1/artifacts/" + digest, headers=AUTH).content == original
        bad = upload(client, b"not an image")
        response = client.post("/v1/images/process", headers=AUTH, json={"sha256":bad,"recipe":{"operation":"resize"}})
        assert wait_for(client, response.json()["id"])["status"] == "failed"


def test_t55_grayscale_photo_relief_reports_scale_and_exports_closed_3mf(tmp_path):
    from meshory.image_tools import ImageRecipe

    image = Image.new("RGB", (48, 32), "black")
    for y in range(image.height):
        for x in range(image.width):
            value = round(255 * x / (image.width - 1))
            image.putpixel((x, y), (value, value, value))
    encoded = io.BytesIO()
    image.save(encoded, format="PNG")
    original = encoded.getvalue()
    recipe = {"operation":"relief", "template_id":"T55", "width_mm":120,
              "base_mm":2, "relief_mm":3, "resolution":64}
    with TestClient(create_app(tmp_path, TOKEN)) as client:
        digest = upload(client, original)
        response = client.post("/v1/images/process", headers=AUTH,
                               json={"sha256":digest,"recipe":recipe})
        assert response.status_code == 201
        job = wait_for(client, response.json()["id"])
        assert job["status"] == "completed", job["error"]
        relief = job["result"]["relief_report"]
        assert job["result"]["template"] == "T55"
        assert job["result"]["format"] == "stl"
        assert relief["method"] == "deterministic grayscale luminance height field; no inferred photo depth"
        assert relief["width_mm"] == 120
        assert relief["depth_mm"] == 80
        assert relief["base_thickness_mm"] == 2
        assert relief["relief_amplitude_mm"] == 3
        assert relief["luminance_range"] == [0, 255]
        assert relief["minimum_surface_height_mm"] == 2
        assert relief["maximum_height_mm"] == 5
        assert relief["configured_maximum_height_mm"] == 5
        assert relief["grid_cells"] == [64, 43]
        assert relief["sample_pitch_mm"] == pytest.approx([120 / 63, 80 / 42])
        inspection = client.post("/v1/jobs", headers=AUTH,
                                 json={"operation":"inspect_print","sha256":job["result"]["sha256"]})
        topology = wait_for(client, inspection.json()["id"])["result"]
        assert topology["closed_consistent_edges"] is True and topology["manifold_valid"] is True
        response = client.post("/v1/images/process?format=3mf", headers=AUTH,
                               json={"sha256":digest,"recipe":recipe})
        package_job = wait_for(client, response.json()["id"])
        assert package_job["status"] == "completed", package_job["error"]
        assert package_job["result"]["format"] == "3mf"
        output = client.get("/v1/artifacts/" + package_job["result"]["sha256"], headers=AUTH).content
        assert three_mf_dimensions(output) == pytest.approx([120, 80, 5])
        assert client.get("/v1/artifacts/" + digest, headers=AUTH).content == original

    assert ImageRecipe.model_validate(recipe).template_id == "T55"
    for invalid in (
        {**recipe,"width_mm":19}, {**recipe,"base_mm":0.9},
        {**recipe,"relief_mm":0.3}, {**recipe,"resolution":31},
        {**recipe,"invert":True}, {**recipe,"operation":"resize"},
    ):
        with pytest.raises(ValueError):
            ImageRecipe.model_validate(invalid)


def test_p15_relief_wall_art_exports_closed_stl_and_3mf_with_scale_report(tmp_path):
    from meshory.image_tools import ImageRecipe

    image = Image.new("RGB", (48, 32), "black")
    for y in range(image.height):
        for x in range(image.width):
            value = round(255 * x / (image.width - 1))
            image.putpixel((x, y), (value, value, value))
    encoded = io.BytesIO()
    image.save(encoded, format="PNG")
    original = encoded.getvalue()
    recipe = {"operation":"relief", "template_id":"P15", "width_mm":120,
              "base_mm":2, "relief_mm":4, "resolution":64}
    with TestClient(create_app(tmp_path, TOKEN)) as client:
        digest = upload(client, original)
        response = client.post("/v1/images/process", headers=AUTH,
                               json={"sha256":digest,"recipe":recipe})
        assert response.status_code == 201
        job = wait_for(client, response.json()["id"])
        assert job["status"] == "completed", job["error"]
        relief = job["result"]["relief_report"]
        assert job["result"]["template"] == "P15"
        assert job["result"]["format"] == "stl"
        assert relief["method"] == "deterministic grayscale relief plaque height field; hidden photo depth is not inferred"
        assert relief["width_mm"] == 120
        assert relief["depth_mm"] == 80
        assert relief["base_thickness_mm"] == 2
        assert relief["relief_amplitude_mm"] == 4
        assert relief["minimum_surface_height_mm"] == 2
        assert relief["maximum_height_mm"] == 6
        assert relief["grid_cells"] == [64, 43]
        inspection = client.post("/v1/jobs", headers=AUTH,
                                 json={"operation":"inspect_print","sha256":job["result"]["sha256"]})
        topology = wait_for(client, inspection.json()["id"])["result"]
        assert topology["closed_consistent_edges"] is True and topology["manifold_valid"] is True

        response = client.post("/v1/images/process?format=3mf", headers=AUTH,
                               json={"sha256":digest,"recipe":recipe})
        package_job = wait_for(client, response.json()["id"])
        assert package_job["status"] == "completed", package_job["error"]
        assert package_job["result"]["format"] == "3mf"
        output = client.get("/v1/artifacts/" + package_job["result"]["sha256"], headers=AUTH).content
        assert three_mf_dimensions(output) == pytest.approx([120, 80, 6])
        assert client.get("/v1/artifacts/" + digest, headers=AUTH).content == original

    assert ImageRecipe.model_validate(recipe).template_id == "P15"
    for invalid in (
        {**recipe,"width_mm":19}, {**recipe,"base_mm":0.9},
        {**recipe,"relief_mm":0.3}, {**recipe,"resolution":31},
        {**recipe,"invert":True}, {**recipe,"operation":"resize"},
    ):
        with pytest.raises(ValueError):
            ImageRecipe.model_validate(invalid)


def test_p16_photo_ornament_exports_fused_open_hanger_and_3mf(tmp_path):
    import manifold3d
    from meshory.image_tools import ImageRecipe
    from meshory.mesh_boolean import from_triangles

    image = Image.new("RGB", (48, 32), "black")
    for y in range(image.height):
        for x in range(image.width):
            value = round(255 * x / (image.width - 1))
            image.putpixel((x, y), (value, value, value))
    encoded = io.BytesIO()
    image.save(encoded, format="PNG")
    original = encoded.getvalue()
    recipe = {"operation":"relief", "template_id":"P16", "width_mm":80,
              "base_mm":2, "relief_mm":3, "resolution":64}
    with TestClient(create_app(tmp_path, TOKEN)) as client:
        digest = upload(client, original)
        response = client.post("/v1/images/process", headers=AUTH,
                               json={"sha256":digest,"recipe":recipe})
        assert response.status_code == 201
        job = wait_for(client, response.json()["id"])
        assert job["status"] == "completed", job["error"]
        result = job["result"]
        assert result["template"] == "P16"
        assert result["format"] == "stl"
        assert result["bounds_min"] == pytest.approx([0, 0, 0])
        assert result["bounds_max"] == pytest.approx([80, 80 * 2 / 3 + 10.5, 5])
        assert result["relief_report"]["grid_cells"] == [64, 43]
        assert result["relief_report"]["method"] == (
            "deterministic grayscale photo ornament plaque and hanger; hidden photo depth is not inferred"
        )
        hanger = result["ornament_report"]
        assert hanger["loop_outer_diameter_mm"] == 12
        assert hanger["loop_hole_diameter_mm"] == 4
        assert hanger["connector_width_mm"] == 4
        assert hanger["closed_manifold"] is True

        stl_bytes = client.get("/v1/artifacts/" + result["sha256"], headers=AUTH).content
        triangle_count = struct.unpack_from("<I", stl_bytes, 80)[0]
        triangles = []
        for index in range(triangle_count):
            values = struct.unpack_from("<12fH", stl_bytes, 84 + index * 50)
            triangles.append((values[3:6], values[6:9], values[9:12]))
        solid = from_triangles(triangles)
        assert solid.status() == manifold3d.Error.NoError
        assert solid.slice(1).num_contour() == 2  # outer perimeter plus the real through-hole

        def section_contains(section, x, y):
            contained = False
            for polygon in section.to_polygons():
                inside = False
                for index, first in enumerate(polygon):
                    second = polygon[(index + 1) % len(polygon)]
                    if ((first[1] > y) != (second[1] > y)
                            and x < (second[0] - first[0]) * (y - first[1])
                            / (second[1] - first[1]) + first[0]):
                        inside = not inside
                if inside:
                    contained = not contained
            return contained

        middle = 80 / 3
        height_section = solid.slice(4)
        assert not section_contains(height_section, 10, middle)
        assert section_contains(height_section, 70, middle)
        inspection = client.post("/v1/jobs", headers=AUTH,
                                 json={"operation":"inspect_print","sha256":result["sha256"]})
        topology = wait_for(client, inspection.json()["id"])["result"]
        assert topology["closed_consistent_edges"] is True and topology["manifold_valid"] is True
        assert topology["manifold_components"] == 1

        response = client.post("/v1/images/process?format=3mf", headers=AUTH,
                               json={"sha256":digest,"recipe":recipe})
        package_job = wait_for(client, response.json()["id"])
        assert package_job["status"] == "completed", package_job["error"]
        assert package_job["result"]["format"] == "3mf"
        output = client.get("/v1/artifacts/" + package_job["result"]["sha256"], headers=AUTH).content
        assert three_mf_dimensions(output) == pytest.approx([80, 80 * 2 / 3 + 10.5, 5])
        assert client.get("/v1/artifacts/" + digest, headers=AUTH).content == original

    assert ImageRecipe.model_validate(recipe).template_id == "P16"
    for invalid in (
        {**recipe,"width_mm":29}, {**recipe,"base_mm":0.9},
        {**recipe,"relief_mm":0.3}, {**recipe,"resolution":31},
        {**recipe,"invert":True}, {**recipe,"operation":"resize"},
    ):
        with pytest.raises(ValueError):
            ImageRecipe.model_validate(invalid)


def test_phone_stand_profile_is_closed_and_validates_fit(tmp_path):
    recipe = {"shape":"phone_stand", "width":60, "depth":120, "height":55,
              "slot":12, "base":4, "wall":4, "lip":10, "tilt":15}
    with TestClient(create_app(tmp_path, TOKEN)) as client:
        for tilt in (0, 15, 30):
            recipe["tilt"] = tilt
            response = client.post("/v1/print/primitives", headers=AUTH, json=recipe)
            assert response.status_code == 201
            job = wait_for(client, response.json()["id"])
            assert job["status"] == "completed", job["error"]
            check = client.post("/v1/jobs", headers=AUTH,
                                json={"operation":"inspect_print", "sha256":job["result"]["sha256"]})
            report = wait_for(client, check.json()["id"])["result"]
            assert report["closed_consistent_edges"] and report["signed_volume_mm3"] > 0
            assert report["dimensions_mm"] == pytest.approx([60,120,55])
        recipe["depth"] = 10
        assert client.post("/v1/print/primitives", headers=AUTH, json=recipe).status_code == 422
        recipe["depth"], recipe["lip"] = 120, 3
        assert client.post("/v1/print/primitives", headers=AUTH, json=recipe).status_code == 422


def test_phone_stand_reports_declared_device_fit_and_rejects_mismatch(tmp_path):
    recipe = {"shape":"phone_stand", "width":80, "depth":110, "height":45,
              "slot":14, "base":4, "wall":4, "lip":10, "tilt":12,
              "device_width":74, "device_thickness":12, "fit_clearance":0.5}
    with TestClient(create_app(tmp_path, TOKEN)) as client:
        response = client.post("/v1/print/primitives", headers=AUTH, json=recipe)
        assert response.status_code == 201
        job = wait_for(client, response.json()["id"])
        assert job["status"] == "completed", job["error"]
        fit = job["result"]["fit_report"]
        assert fit["fit_check"] == "dimension_only"
        assert fit["width_clearance_per_side_mm"] == pytest.approx(3)
        assert fit["slot_clearance_per_side_mm"] == pytest.approx(1)
        assert fit["fit_clearance_per_side_mm"] == pytest.approx(0.5)

        for patch in ({"device_width":80}, {"device_thickness":14}, {"device_width":None}):
            bad = {**recipe, **patch}
            assert client.post("/v1/print/primitives", headers=AUTH, json=bad).status_code == 422


def test_phone_stand_cable_channel_is_centered_and_preserves_closed_dimensions(tmp_path):
    recipe = {"shape":"phone_stand", "width":60, "depth":120, "height":55,
              "slot":12, "base":4, "wall":4, "lip":10, "tilt":15}
    with TestClient(create_app(tmp_path, TOKEN)) as client:
        plain_response = client.post("/v1/print/primitives", headers=AUTH, json=recipe)
        assert plain_response.status_code == 201
        plain = wait_for(client, plain_response.json()["id"])
        assert plain["status"] == "completed", plain["error"]
        original_bytes = client.get("/v1/artifacts/" + plain["result"]["sha256"], headers=AUTH).content
        plain_check = client.post("/v1/jobs", headers=AUTH,
                                  json={"operation":"inspect_print", "sha256":plain["result"]["sha256"]})
        plain_topology = wait_for(client, plain_check.json()["id"])["result"]

        recipe["cable_channel_width"] = 12
        response = client.post("/v1/print/primitives", headers=AUTH, json=recipe)
        assert response.status_code == 201
        stl_job = wait_for(client, response.json()["id"])
        assert stl_job["status"] == "completed", stl_job["error"]
        stl_result = stl_job["result"]
        assert stl_result["template"] == "X14"
        assert stl_result["fit_report"]["cable_channel"] == {
            "side":"front_lip", "width_mm":12, "opening_height_mm":6,
            "opens_to_slot":True}
        check = client.post("/v1/jobs", headers=AUTH,
                            json={"operation":"inspect_print", "sha256":stl_result["sha256"]})
        topology = wait_for(client, check.json()["id"])["result"]
        assert topology["closed_consistent_edges"] and topology["manifold_valid"]
        assert topology["dimensions_mm"] == pytest.approx([60,120,55])
        assert topology["manifold_volume_mm3"] < plain_topology["manifold_volume_mm3"]
        cable_stl = client.get("/v1/artifacts/" + stl_result["sha256"], headers=AUTH).content
        vertices = [tuple(tuple(record[start:start + 3]) for start in (3,6,9))
                    for record in struct.iter_unpack("<12fH", cable_stl[84:])]
        assert any(all(abs(point[0] - 24) < 0.001 for point in triangle)
                   for triangle in vertices)
        assert any(all(abs(point[0] - 36) < 0.001 for point in triangle)
                   for triangle in vertices)
        assert not any(all(abs(point[1]) < 0.001 for point in triangle)
                       and 24 < sum(point[0] for point in triangle) / 3 < 36
                       and sum(point[2] for point in triangle) / 3 > 4
                       for triangle in vertices)
        assert client.get("/v1/artifacts/" + plain["result"]["sha256"], headers=AUTH).content == original_bytes

        response = client.post("/v1/print/primitives?format=3mf", headers=AUTH, json=recipe)
        assert response.status_code == 201
        job = wait_for(client, response.json()["id"])
        assert job["status"] == "completed", job["error"]
        result = job["result"]
        package = client.get("/v1/artifacts/" + result["sha256"], headers=AUTH).content
        assert three_mf_dimensions(package) == pytest.approx([60,120,55])

        for patch in ({"cable_channel_width":5}, {"cable_channel_width":51},
                      {"cable_channel_width":12, "lip":6.5}):
            bad = {**recipe, **patch}
            assert client.post("/v1/print/primitives", headers=AUTH, json=bad).status_code == 422


def test_phone_stand_accepts_minimum_clearance_boundary_and_reports_3mf(tmp_path):
    recipe = {"shape":"phone_stand", "width":61, "depth":120, "height":55,
              "slot":11, "base":4, "wall":4, "lip":10, "tilt":15,
              "device_width":60, "device_thickness":10, "fit_clearance":0.5}
    with TestClient(create_app(tmp_path, TOKEN)) as client:
        response = client.post("/v1/print/primitives?format=3mf", headers=AUTH, json=recipe)
        assert response.status_code == 201
        job = wait_for(client, response.json()["id"])
        assert job["status"] == "completed", job["error"]
        result = job["result"]
        assert result["format"] == "3mf"
        fit = result["fit_report"]
        assert fit["fit_check"] == "dimension_only"
        assert fit["fit_clearance_per_side_mm"] == pytest.approx(0.5)
        assert fit["width_clearance_per_side_mm"] == pytest.approx(0.5)
        assert fit["slot_clearance_per_side_mm"] == pytest.approx(0.5)
        package = client.get("/v1/artifacts/" + result["sha256"], headers=AUTH)
        assert package.status_code == 200
        assert three_mf_dimensions(package.content) == pytest.approx([61, 120, 55])


def test_phone_stand_cancellation_removes_partial_output(tmp_path):
    recipe = {"shape":"phone_stand", "width":60, "depth":120, "height":55,
              "slot":12, "base":4, "wall":4, "lip":10, "tilt":15}
    destination = tmp_path / "cancelled-phone-stand.stl"

    def cancelled():
        return True

    with pytest.raises(Cancelled):
        create_primitive(recipe, destination, lambda _: None, cancelled)
    assert not destination.exists()


def test_batch_is_validated_before_enqueue_and_retains_group_on_retry(tmp_path):
    with TestClient(create_app(tmp_path, TOKEN)) as client:
        first = upload(client, stl())
        second = upload(client, stl(2))
        body = {"sources":[first, second], "steps":[{"id":"move", "operation":"transform_stl", "scale":2},
                                                   {"id":"check", "operation":"analyze_stl", "input":"move"}]}
        bad = {**body, "sources":[first, "0"*64]}
        assert client.post("/v1/workflows/batch", headers=AUTH, json=bad).status_code == 404
        assert client.get("/v1/jobs", headers=AUTH).json()["jobs"] == []
        invalid = {**body, "steps":[{"id":"bad", "operation":"analyze_stl", "input":"missing"}]}
        assert client.post("/v1/workflows/batch", headers=AUTH, json=invalid).status_code == 422
        response = client.post("/v1/workflows/batch", headers=AUTH, json=body)
        assert response.status_code == 201
        batch = response.json()
        assert len(batch["job_ids"]) == 2
        for job_id, digest in zip(batch["job_ids"], (first, second)):
            job = wait_for(client, job_id)
            assert job["status"] == "completed" and job["batch_id"] == batch["id"]
            assert job["request"]["sha256"] == digest
        broken = upload(client, b"invalid STL")
        failed_batch = client.post("/v1/workflows/batch", headers=AUTH, json={**body, "sources":[broken]}).json()
        failed_id = failed_batch["job_ids"][0]
        assert wait_for(client, failed_id)["status"] == "failed"
        retry = client.post("/v1/jobs/" + failed_id + "/retry", headers=AUTH).json()
        assert retry["parent"] == failed_id and retry["batch_id"] == failed_batch["id"]


def test_conditional_workflows_skip_and_pass_mesh_through(tmp_path):
    with TestClient(create_app(tmp_path, TOKEN)) as client:
        digest = upload(client, stl())
        steps = [
            {"id":"measure", "operation":"analyze_stl"},
            {"id":"skip", "operation":"transform_stl", "scale":2,
             "condition":{"step":"measure", "metric":"triangles", "operator":"gt", "value":10}},
            {"id":"apply", "operation":"transform_stl", "input":"skip", "scale":3,
             "condition":{"step":"measure", "metric":"triangles", "operator":"eq", "value":1}},
            {"id":"at_least", "operation":"transform_stl", "input":"apply", "scale":1,
             "condition":{"step":"measure", "metric":"triangles", "operator":"gte", "value":1}},
            {"id":"at_most", "operation":"transform_stl", "input":"at_least", "scale":1,
             "condition":{"step":"measure", "metric":"degenerate_triangles", "operator":"lte", "value":0}},
            {"id":"below", "operation":"transform_stl", "input":"at_most", "scale":1,
             "condition":{"step":"measure", "metric":"triangles", "operator":"lt", "value":1}},
            {"id":"check", "operation":"analyze_stl", "input":"below"},
        ]
        response = client.post("/v1/workflows/run", headers=AUTH, json={"sha256":digest,"steps":steps})
        assert response.status_code == 201
        result = wait_for(client, response.json()["id"])["result"]
        assert result["steps"][1]["result"] == {"skipped":True,"sha256":digest,"format":"stl"}
        assert result["sha256"] != digest
        assert result["steps"][3]["result"].get("skipped") is not True
        assert result["steps"][4]["result"].get("skipped") is not True
        assert result["steps"][5]["result"]["skipped"] is True
        assert result["steps"][5]["result"]["sha256"] == result["steps"][4]["result"]["sha256"]
        assert result["steps"][6]["result"]["triangles"] == result["steps"][4]["result"]["triangles"]
        steps[1]["condition"]["step"] = "apply"
        assert client.post("/v1/workflows/run", headers=AUTH, json={"sha256":digest,"steps":steps}).status_code == 422


def test_completed_workflow_can_rerun_a_step_from_its_recorded_input(tmp_path):
    with TestClient(create_app(tmp_path, TOKEN)) as client:
        source = upload(client, stl())
        response = client.post("/v1/workflows/run", headers=AUTH, json={
            "sha256": source,
            "steps": [
                {"id": "move", "operation": "transform_stl", "scale": 2},
                {"id": "inspect", "operation": "analyze_stl", "input": "move"},
            ],
        })
        parent = wait_for(client, response.json()["id"])
        assert parent["status"] == "completed", parent["error"]
        input_digest = parent["result"]["steps"][0]["result"]["sha256"]

        rerun_response = client.post(
            f"/v1/workflows/{parent['id']}/steps/inspect/rerun", headers=AUTH)
        assert rerun_response.status_code == 201, rerun_response.text
        rerun_job = rerun_response.json()
        assert rerun_job["request"]["sha256"] == input_digest
        assert rerun_job["request"]["rerun_of"] == {
            "job_id": parent["id"], "step_id": "inspect"}
        assert rerun_job["request"]["steps"] == [{
            "id": "inspect", "operation": "analyze_stl", "input": "$source",
            "operand": None, "boolean_operation": None, "scale": 1.0,
            "translation": [0.0, 0.0, 0.0], "target_triangles": None,
            "target_quads": None, "max_surface_deviation": None,
            "remesher": "autoremesher", "engine_operation": None,
            "engine_settings": {}, "lod_targets": None, "base_shape": None,
            "base_margin": None, "base_thickness": None, "width_mm": None,
            "height_mm": None, "bridge_mm": None, "condition": None,
        }]
        rerun = wait_for(client, rerun_job["id"])
        assert rerun["status"] == "completed", rerun["error"]
        assert rerun["result"]["triangles"] == 1

        assert client.post("/v1/workflows/not-a-job/steps/inspect/rerun",
                           headers=AUTH).status_code == 422


def test_workflow_step_rerun_rejects_skipped_and_two_input_steps():
    digest = "a" * 64
    skipped_job = {
        "id": "b" * 32, "status": "completed",
        "request": {"operation": "workflow", "sha256": digest, "steps": [
            {"id": "measure", "operation": "analyze_stl"},
            {"id": "skip", "operation": "transform_stl", "condition": {
                "step": "measure", "metric": "triangles", "operator": "gt", "value": 10}},
        ]},
        "result": {"steps": [
            {"id": "measure", "operation": "analyze_stl", "result": {"triangles": 1}},
            {"id": "skip", "operation": "transform_stl", "result": {
                "skipped": True, "sha256": digest, "format": "stl"}},
        ]},
    }
    with pytest.raises(ValueError, match="skipped"):
        workflow_step_rerun_request(skipped_job, "skip")

    boolean_job = {
        "id": "c" * 32, "status": "completed",
        "request": {"operation": "workflow", "sha256": digest, "steps": [
            {"id": "left", "operation": "transform_stl"},
            {"id": "cut", "operation": "boolean_stl", "input": "left",
             "operand": "$source", "boolean_operation": "difference"},
        ]},
        "result": {"steps": [
            {"id": "left", "operation": "transform_stl", "result": {
                "sha256": "d" * 64, "format": "stl"}},
            {"id": "cut", "operation": "boolean_stl", "result": {
                "sha256": "e" * 64, "format": "stl"}},
        ]},
    }
    rerun = workflow_step_rerun_request(boolean_job, "cut")
    assert rerun["sha256"] == "d" * 64
    assert rerun["operand_sha256"] == digest
    assert rerun["steps"][0]["input"] == "$source"
    assert rerun["steps"][0]["operand"] == "$operand"
    assert rerun["steps"][0]["boolean_operation"] == "difference"


def test_batch_simplification_uses_shared_remesh_step_and_keeps_partial_results(tmp_path):
    with TestClient(create_app(tmp_path, TOKEN)) as client:
        first, second, broken = (upload(client, data) for data in (stl(4), stl(2), b"not an STL"))
        body = {"sources":[first, second, broken], "steps":[
            {"id":"reduce", "operation":"simplify_stl", "target_triangles":1},
            {"id":"measure", "operation":"analyze_stl", "input":"reduce"},
        ]}
        assert client.post("/v1/workflows/batch", headers=AUTH,
                           json={**body,"steps":[{"id":"bad","operation":"simplify_stl",
                                                   "target_triangles":50_000}]}).status_code == 422
        response = client.post("/v1/workflows/batch", headers=AUTH, json=body)
        assert response.status_code == 201
        batch = response.json()
        jobs = [wait_for(client, job_id) for job_id in batch["job_ids"]]
        assert [job["status"] for job in jobs] == ["completed", "completed", "failed"], [
            job.get("error") for job in jobs]
        assert all(job["batch_id"] == batch["id"] for job in jobs)
        for job in jobs[:2]:
            steps = job["result"]["steps"]
            assert steps[0]["operation"] == "simplify_stl"
            assert steps[0]["result"]["triangles"] <= 1
            assert steps[1]["result"]["triangles"] == steps[0]["result"]["triangles"]
            assert client.get("/v1/artifacts/" + job["result"]["sha256"],
                              headers=AUTH).status_code == 200
        assert client.get("/v1/artifacts/" + first, headers=AUTH).content == stl(4)
        assert client.get("/v1/artifacts/" + second, headers=AUTH).content == stl(2)


def test_batch_simplification_accepts_mixed_stl_obj_and_ply_sources(tmp_path):
    source_data = stl(4)
    source_path = tmp_path / "source.stl"
    obj_path = tmp_path / "source.obj"
    ply_path = tmp_path / "source.ply"
    source_path.write_bytes(source_data)
    stl_to_obj(source_path, obj_path, lambda _value: None, lambda: False)
    stl_to_ply(source_path, ply_path, lambda _value: None, lambda: False)
    obj_data, ply_data = obj_path.read_bytes(), ply_path.read_bytes()

    with TestClient(create_app(tmp_path / "service", TOKEN)) as client:
        sources = [upload(client, data) for data in
                   (source_data, obj_data, ply_data, b"broken STL input")]
        body = {"sources": sources, "source_formats": ["stl", "obj", "ply", "stl"],
                "steps": [
                    {"id": "reduce", "operation": "simplify_stl", "target_triangles": 1},
                    {"id": "measure", "operation": "analyze_stl", "input": "reduce"},
                ]}
        assert client.post("/v1/workflows/batch", headers=AUTH,
                           json={**body, "source_formats": ["stl", "obj"]}).status_code == 422
        assert client.post("/v1/workflows/batch", headers=AUTH,
                           json={**body, "source_formats": ["stl", "3mf", "ply", "stl"]}).status_code == 422

        response = client.post("/v1/workflows/batch", headers=AUTH, json=body)
        assert response.status_code == 201
        jobs = [wait_for(client, job_id) for job_id in response.json()["job_ids"]]
        assert [job["status"] for job in jobs] == ["completed", "completed", "completed", "failed"], [
            job.get("error") for job in jobs]
        for job, source_format, source_hash in zip(jobs[:3], ("stl", "obj", "ply"), sources[:3]):
            result = job["result"]
            assert result["steps"][0]["result"]["triangles"] <= 1
            assert result["steps"][1]["result"]["triangles"] <= 1
            assert client.get("/v1/artifacts/" + result["sha256"], headers=AUTH).status_code == 200
            if source_format == "stl":
                assert "source_conversion" not in result
            else:
                assert result["source_conversion"] == {
                    "source_format": source_format, "format": "stl", "input_sha256": source_hash,
                    "triangles": 4,
                    "input_bytes": len(obj_data if source_format == "obj" else ply_data),
                    "output_bytes": 284,
                }
        assert [client.get("/v1/artifacts/" + digest, headers=AUTH).content
                for digest in sources[:3]] == [source_data, obj_data, ply_data]


@pytest.mark.parametrize("source_format", ("obj", "ply"))
def test_single_mesh_workflow_accepts_bounded_obj_and_ply_sources(tmp_path, source_format):
    base = [(1, 0, 0), (-1, 0, 0), (0, 1, 0), (0, -1, 0), (0, 0, 1), (0, 0, -1)]
    vertices = base + [(x + 10, y, z) for x, y, z in base]
    one = [(0, 2, 4), (2, 1, 4), (1, 3, 4), (3, 0, 4),
           (2, 0, 5), (1, 2, 5), (3, 1, 5), (0, 3, 5)]
    faces = one + [tuple(index + 6 for index in face) for face in one]
    source_data = b"octahedron".ljust(80, b"\0") + struct.pack("<I", len(faces)) + b"".join(
        struct.pack("<12fH", 0, 0, 0,
                    *(coordinate for index in face for coordinate in vertices[index]), 0)
        for face in faces)
    source_path = tmp_path / "source.stl"
    converted_path = tmp_path / ("source." + source_format)
    source_path.write_bytes(source_data)
    converter = stl_to_obj if source_format == "obj" else stl_to_ply
    converter(source_path, converted_path, lambda _value: None, lambda: False)
    source_bytes = converted_path.read_bytes()

    with TestClient(create_app(tmp_path / "service", TOKEN)) as client:
        digest = upload(client, source_bytes)
        response = client.post("/v1/workflows/run", headers=AUTH, json={
            "sha256": digest, "source_format": source_format,
            "steps": [{"id": "lods", "operation": "generate_lods", "lod_targets": [10, 8]}],
        })
        assert response.status_code == 201
        job = wait_for(client, response.json()["id"])
        assert job["status"] == "completed", job.get("error")
        assert job["result"]["source_conversion"]["source_format"] == source_format
        levels = job["result"]["steps"][0]["result"]["lods"]
        assert [level["target_triangles"] for level in levels] == [10, 8]
        assert all(level["triangles"] <= level["target_triangles"] for level in levels)
        assert all(level["silhouette_error"]["status"] == "sampled" for level in levels)
        assert levels[0]["triangles"] > levels[1]["triangles"]
        assert all(client.get("/v1/artifacts/" + level["sha256"], headers=AUTH).status_code == 200
                   for level in levels)
        assert client.get("/v1/artifacts/" + digest, headers=AUTH).content == source_bytes


def test_workflow_generates_bounded_lod_set_and_preserves_source(tmp_path):
    base = [(1,0,0),(-1,0,0),(0,1,0),(0,-1,0),(0,0,1),(0,0,-1)]
    vertices = base + [(x+10,y,z) for x,y,z in base]
    one = [(0,2,4),(2,1,4),(1,3,4),(3,0,4),(2,0,5),(1,2,5),(3,1,5),(0,3,5)]
    faces = one + [tuple(i+6 for i in face) for face in one]
    original = b"octahedron".ljust(80,b"\0") + struct.pack("<I",len(faces)) + b"".join(
        struct.pack("<12fH", 0,0,0, *(v for i in face for v in vertices[i]), 0) for face in faces)
    with TestClient(create_app(tmp_path, TOKEN)) as client:
        source = upload(client, original)
        body = {"sha256":source,"steps":[{"id":"levels","operation":"generate_lods",
                                              "lod_targets":[10,8]}]}
        assert client.post("/v1/workflows/run", headers=AUTH,
                           json={"sha256":source,"steps":[{"id":"bad","operation":"generate_lods",
                                                             "lod_targets":[8,8]}]}).status_code == 422
        response = client.post("/v1/workflows/run", headers=AUTH, json=body)
        assert response.status_code == 201
        job = wait_for(client, response.json()["id"])
        assert job["status"] == "completed", job["error"]
        levels = job["result"]["steps"][0]["result"]["lods"]
        assert len(levels) == 2
        assert [item["target_triangles"] for item in levels] == [10,8]
        assert levels[0]["triangles"] > levels[1]["triangles"]
        for item in levels:
            assert 1 <= item["triangles"] <= item["target_triangles"]
            data = client.get("/v1/artifacts/" + item["sha256"], headers=AUTH).content
            assert struct.unpack_from("<I", data, 80)[0] == item["triangles"]
        assert client.get("/v1/artifacts/" + source, headers=AUTH).content == original


def test_cancelled_lod_set_removes_all_staged_levels(tmp_path):
    vertices = [(1,0,0),(-1,0,0),(0,1,0),(0,-1,0),(0,0,1),(0,0,-1)]
    base_faces = [(0,2,4),(2,1,4),(1,3,4),(3,0,4),(2,0,5),(1,2,5),(3,1,5),(0,3,5)]
    vertices += [(x+10,y,z) for x,y,z in vertices.copy()]
    faces = base_faces + [tuple(i+6 for i in face) for face in base_faces]
    original = b"cancel-lods".ljust(80,b"\0") + struct.pack("<I",len(faces)) + b"".join(
        struct.pack("<12fH", 0,0,0, *(v for i in face for v in vertices[i]), 0) for face in faces)
    source = hashlib.sha256(original).hexdigest()
    path = tmp_path / source
    path.write_bytes(original)
    stopped = False

    def progress(value):
        nonlocal stopped
        stopped = stopped or value >= 0.5

    with pytest.raises(Cancelled):
        run_workflow(tmp_path, {"sha256":source,"steps":[
            {"id":"levels","operation":"generate_lods","lod_targets":[10,8]}]},
            progress, lambda: stopped)
    assert list(tmp_path.iterdir()) == [path]


def test_conservative_workflow_repair_orients_and_reports_closed_mesh(tmp_path):
    vertices = [(0,0,0),(1,0,0),(0,1,0),(0,0,1)]
    faces = [(0,1,2),(0,1,3),(0,3,2),(1,2,3)]
    original = b"repair".ljust(80,b"\0") + struct.pack("<I",len(faces)) + b"".join(
        struct.pack("<12fH", 0,0,0, *(v for i in face for v in vertices[i]), 0) for face in faces)
    with TestClient(create_app(tmp_path, TOKEN)) as client:
        source = upload(client, original)
        response = client.post("/v1/workflows/run", headers=AUTH, json={"sha256":source,"steps":[
            {"id":"repair","operation":"repair_stl"},
            {"id":"check","operation":"analyze_stl","input":"repair"}]})
        assert response.status_code == 201
        job = wait_for(client, response.json()["id"])
        assert job["status"] == "completed", job["error"]
        repair = job["result"]["steps"][0]["result"]
        report = repair["repair_report"]
        assert report["reoriented_faces"] > 0 and report["closed_components"] == 1
        assert report["added_triangles"] == 0 and report["unfilled_holes"] == 0
        assert repair["sha256"] == job["result"]["sha256"]
        check = client.post("/v1/jobs", headers=AUTH,
                            json={"operation":"inspect_print","sha256":repair["sha256"]})
        topology = wait_for(client, check.json()["id"])["result"]
        assert topology["closed_consistent_edges"] and topology["manifold_valid"]
        assert client.get("/v1/artifacts/" + source, headers=AUTH).content == original
        open_mesh = b"open tetra".ljust(80,b"\0") + struct.pack("<I",3) + b"".join(
            struct.pack("<12fH", 0,0,0, *(v for i in face for v in vertices[i]), 0) for face in faces[1:])
        open_source = upload(client, open_mesh)
        capped = client.post("/v1/workflows/run", headers=AUTH, json={"sha256":open_source,"steps":[
            {"id":"repair","operation":"repair_stl"}]})
        capped_job = wait_for(client, capped.json()["id"])
        assert capped_job["status"] == "completed", capped_job["error"]
        cap_report = capped_job["result"]["steps"][0]["result"]["repair_report"]
        assert cap_report["added_triangles"] == 1 and cap_report["unfilled_holes"] == 0
        assert client.get("/v1/artifacts/" + open_source, headers=AUTH).content == open_mesh


@pytest.mark.parametrize("source_format", ("obj", "ply"))
def test_conservative_repair_workflow_accepts_obj_and_ply_sources(tmp_path, source_format):
    vertices = [(0,0,0),(1,0,0),(0,1,0),(0,0,1)]
    faces = [(0,1,2),(0,1,3),(0,3,2)]
    original = b"open tetra".ljust(80,b"\0") + struct.pack("<I",len(faces)) + b"".join(
        struct.pack("<12fH", 0,0,0, *(value for index in face for value in vertices[index]), 0)
        for face in faces)
    from meshory.mesh_convert import stl_to_obj, stl_to_ply
    source_stl = tmp_path / "open.stl"
    source_path = tmp_path / ("open." + source_format)
    source_stl.write_bytes(original)
    converter = stl_to_obj if source_format == "obj" else stl_to_ply
    converter(source_stl, source_path, lambda _value: None, lambda: False)
    source_bytes = source_path.read_bytes()

    with TestClient(create_app(tmp_path / "service", TOKEN)) as client:
        source = upload(client, source_bytes)
        response = client.post("/v1/workflows/run", headers=AUTH, json={
            "sha256":source, "source_format":source_format,
            "steps":[{"id":"repair","operation":"repair_stl"}]})
        assert response.status_code == 201
        job = wait_for(client, response.json()["id"])
        assert job["status"] == "completed", job.get("error")
        assert job["result"]["source_conversion"]["source_format"] == source_format
        repaired = job["result"]["steps"][0]["result"]
        assert repaired["repair_report"]["added_triangles"] == 1
        assert repaired["repair_report"]["unfilled_holes"] == 0
        check = client.post("/v1/jobs", headers=AUTH, json={
            "operation":"inspect_print", "sha256":repaired["sha256"]})
        topology = wait_for(client, check.json()["id"])["result"]
        assert topology["closed_consistent_edges"] and topology["manifold_valid"]
        assert client.get("/v1/artifacts/" + source, headers=AUTH).content == source_bytes


@pytest.mark.parametrize("shape", ("rectangular", "circular"))
@pytest.mark.parametrize("source_format", ("stl", "obj", "ply"))
def test_workflow_adds_dimensioned_manifold_print_base(tmp_path, shape, source_format):
    import math
    from meshory.mesh_convert import stl_to_obj, stl_to_ply

    vertices = [(0,0,0),(10,0,0),(0,10,0),(0,0,10)]
    faces = [(0,2,1),(0,1,3),(0,3,2),(1,2,3)]
    original = b"base tetra".ljust(80,b"\0") + struct.pack("<I",len(faces)) + b"".join(
        struct.pack("<12fH", 0,0,0, *(v for i in face for v in vertices[i]), 0) for face in faces)
    source_bytes = original
    if source_format != "stl":
        source_stl = tmp_path / "source.stl"
        source_path = tmp_path / ("source." + source_format)
        source_stl.write_bytes(original)
        converter = stl_to_obj if source_format == "obj" else stl_to_ply
        converter(source_stl, source_path, lambda _value: None, lambda: False)
        source_bytes = source_path.read_bytes()
    with TestClient(create_app(tmp_path, TOKEN)) as client:
        source = upload(client, source_bytes)
        response = client.post("/v1/workflows/run", headers=AUTH, json={"sha256":source,
          "source_format":source_format,"steps":[
            {"id":"base","operation":"add_base","base_shape":shape,
             "base_margin":2,"base_thickness":3},
            {"id":"check","operation":"analyze_stl","input":"base"}]})
        assert response.status_code == 201
        job = wait_for(client, response.json()["id"])
        assert job["status"] == "completed", job["error"]
        base_result = job["result"]["steps"][0]["result"]
        expected_footprint = ([14, 14] if shape == "rectangular"
                              else [2 * math.hypot(7, 7)] * 2)
        assert base_result["base"]["footprint"] == pytest.approx(expected_footprint)
        assert base_result["base"]["model_footprint"] == [10, 10]
        assert base_result["base"]["shape"] == shape
        if shape == "circular":
            assert base_result["base"]["radius"] == pytest.approx(math.hypot(7, 7))
        assert base_result["base"]["units"] == "source coordinates"
        assert base_result["bounds_min"][2] == -3
        if source_format == "stl":
            assert "source_conversion" not in job["result"]
        else:
            assert job["result"]["source_conversion"]["source_format"] == source_format
        assert base_result["base"]["solid_volume"] > 0
        assert base_result["base"]["boolean_triangles"] > 0
        check = client.post("/v1/jobs", headers=AUTH,
                            json={"operation":"inspect_print","sha256":base_result["sha256"]})
        topology = wait_for(client, check.json()["id"])["result"]
        assert topology["closed_consistent_edges"] and topology["manifold_valid"]
        assert client.get("/v1/artifacts/" + source, headers=AUTH).content == source_bytes


def test_svg_extrusion_is_a_bounded_workflow_source_and_preserves_input(tmp_path):
    svg_data = (b'<svg><polygon points="0,0 10,0 10,10 0,10"/>'
                b'<polygon points="2,2 8,2 8,8 2,8"/></svg>')
    with TestClient(create_app(tmp_path, TOKEN)) as client:
        source = upload(client, svg_data)
        response = client.post("/v1/workflows/run", headers=AUTH, json={"sha256":source,"steps":[
            {"id":"extrude","operation":"svg_extrude","width_mm":20,"height_mm":3,"bridge_mm":0},
            {"id":"inspect","operation":"analyze_stl","input":"extrude"}]})
        assert response.status_code == 201
        job = wait_for(client, response.json()["id"])
        assert job["status"] == "completed", job["error"]
        extruded = job["result"]["steps"][0]["result"]
        assert extruded["format"] == "stl" and extruded["units"] == "mm"
        assert extruded["contours"] == 2 and extruded["holes"] == 1
        inspected = job["result"]["steps"][1]["result"]
        assert inspected["triangles"] > 0 and inspected["degenerate_triangles"] == 0
        assert client.get("/v1/artifacts/" + source, headers=AUTH).content == svg_data

        rectangle_svg = upload(client, b'<svg><g transform="translate(2 3)">'
                               b'<rect x="0" y="0" width="12" height="8" rx="2" ry="1"/>'
                               b'</g></svg>')
        rectangle_response = client.post("/v1/print/svg", headers=AUTH,
                                         json={"sha256":rectangle_svg,"width_mm":24,"height_mm":3})
        rectangle_job = wait_for(client, rectangle_response.json()["id"])
        assert rectangle_job["status"] == "completed", rectangle_job["error"]
        assert rectangle_job["result"]["contours"] == 1
        rectangle_check = client.post("/v1/jobs", headers=AUTH, json={
            "operation":"inspect_print", "sha256":rectangle_job["result"]["sha256"]})
        rectangle_topology = wait_for(client, rectangle_check.json()["id"])["result"]
        assert rectangle_topology["closed_consistent_edges"] and rectangle_topology["manifold_valid"]
        round_shapes = upload(client, b'<svg><circle cx="6" cy="6" r="5"/>'
                              b'<ellipse cx="22" cy="6" rx="7" ry="4"/></svg>')
        round_response = client.post("/v1/print/svg", headers=AUTH,
                                     json={"sha256":round_shapes,"width_mm":36,"height_mm":3})
        round_job = wait_for(client, round_response.json()["id"])
        assert round_job["status"] == "completed", round_job["error"]
        assert round_job["result"]["contours"] == 2

        polyline_data = (b'<svg viewBox="0 0 8 8"><style>.outline { fill: #222; }</style>'
                         b'<polyline class="outline" points="0,0 8,0 8,4 4,8 0,8"/></svg>')
        polyline_source = upload(client, polyline_data)
        polyline_response = client.post("/v1/print/svg", headers=AUTH,
                                        json={"sha256":polyline_source,"width_mm":20,"height_mm":3})
        polyline_job = wait_for(client, polyline_response.json()["id"])
        assert polyline_job["status"] == "completed", polyline_job["error"]
        assert polyline_job["result"]["contours"] == 1
        polyline_check = client.post("/v1/jobs", headers=AUTH, json={
            "operation":"inspect_print", "sha256":polyline_job["result"]["sha256"]})
        polyline_report = wait_for(client, polyline_check.json()["id"])["result"]
        assert polyline_report["closed_consistent_edges"] and polyline_report["manifold_valid"]
        assert polyline_report["dimensions_mm"] == pytest.approx([20,20,3])
        assert client.get("/v1/artifacts/" + polyline_source, headers=AUTH).content == polyline_data

        unit_svg = upload(client, b'<svg><rect x="1in" y="25.4mm" width="2.54cm" '
                          b'height="72pt" rx="2.54mm"/></svg>')
        unit_response = client.post("/v1/print/svg", headers=AUTH,
                                    json={"sha256":unit_svg,"width_mm":24,"height_mm":3})
        unit_job = wait_for(client, unit_response.json()["id"])
        assert unit_job["status"] == "completed", unit_job["error"]
        assert unit_job["result"]["contours"] == 1

        oversized = b"<svg/>" + b" " * (256 * 1024)
        oversized_hash = upload(client, oversized)
        rejected = client.post("/v1/workflows/run", headers=AUTH, json={"sha256":oversized_hash,"steps":[
            {"id":"extrude","operation":"svg_extrude","width_mm":20,"height_mm":3,"bridge_mm":0}]})
        assert rejected.status_code == 413
        assert client.post("/v1/workflows/run", headers=AUTH, json={"sha256":source,"steps":[
            {"id":"move","operation":"transform_stl"},
            {"id":"extrude","operation":"svg_extrude","width_mm":20,"height_mm":3,"bridge_mm":0}]}).status_code == 422


def test_texture_package_has_seamless_maps_and_manifest(tmp_path):
    import io
    import json
    from zipfile import ZipFile
    from PIL import Image

    image = Image.new("RGB", (32,32))
    image.putdata([(x*7,y*7,(x+y)*3) for y in range(32) for x in range(32)])
    buffer = io.BytesIO()
    image.save(buffer, format="PNG")
    with TestClient(create_app(tmp_path, TOKEN)) as client:
        digest = upload(client, buffer.getvalue())
        recipe = {"operation":"texture", "width":32, "normal_strength":2}
        outputs = []
        for _ in range(2):
            response = client.post("/v1/images/process", headers=AUTH, json={"sha256":digest,"recipe":recipe})
            job = wait_for(client, response.json()["id"])
            assert job["status"] == "completed" and job["result"]["format"] == "zip"
            outputs.append(job["result"]["sha256"])
        assert outputs[0] == outputs[1]
        data = client.get("/v1/artifacts/" + outputs[0], headers=AUTH).content
        with ZipFile(io.BytesIO(data)) as package:
            assert set(package.namelist()) == {"color.png", "normal.png", "roughness.png", "manifest.json"}
            assert json.loads(package.read("manifest.json"))["normal_convention"] == "OpenGL"
            for name in ("color.png", "normal.png", "roughness.png"):
                with Image.open(io.BytesIO(package.read(name))) as result:
                    assert result.size == (32,32)
            with Image.open(io.BytesIO(package.read("color.png"))) as color:
                assert all(color.getpixel((0,y)) == color.getpixel((31,y)) for y in range(32))
                assert all(color.getpixel((x,0)) == color.getpixel((x,31)) for x in range(32))
        recipe["width"] = 8
        assert client.post("/v1/images/process", headers=AUTH, json={"sha256":digest,"recipe":recipe}).status_code == 422


def test_svg_extrusion_rejects_unsafe_or_unsupported_shapes(tmp_path):
    with TestClient(create_app(tmp_path, TOKEN)) as client:
        for shape in ('<polygon points="0,0 10,0 10,4 4,4 4,10 0,10"/>',
                      '<path d="M0 0 H10 V10 H0 Z"/>',
                      '<polygon transform="translate(10 5) scale(2)" points="0,0 10,0 10,10 0,10"/>',
                      '<polygon transform="scale(-1 1)" points="0,0 10,0 10,10 0,10"/>'):
            source = ('<svg xmlns="http://www.w3.org/2000/svg">' + shape + '</svg>').encode()
            digest = upload(client, source)
            response = client.post("/v1/print/svg", headers=AUTH, json={"sha256":digest,"width_mm":20,"height_mm":3})
            job = wait_for(client, response.json()["id"])
            assert job["status"] == "completed", job["error"]
            check = client.post("/v1/jobs", headers=AUTH,
                                json={"operation":"inspect_print", "sha256":job["result"]["sha256"]})
            report = wait_for(client, check.json()["id"])["result"]
            assert report["closed_consistent_edges"] and report["signed_volume_mm3"] > 0
            assert report["dimensions_mm"] == pytest.approx([20,20,3])
        for source in (b'<!DOCTYPE svg><svg/>', b'<svg><path d="M0 0 C1 2 3 4 5 Z"/></svg>',
                       b'<svg><polygon points="0,0 10,10 0,10 10,0"/></svg>'):
            digest = upload(client, source)
            response = client.post("/v1/print/svg", headers=AUTH, json={"sha256":digest,"width_mm":20,"height_mm":3})
            assert wait_for(client, response.json()["id"])["status"] == "failed"


def test_svg_affine_transform_functions_follow_list_order_and_bounds(tmp_path):
    from xml.etree import ElementTree as ET
    from meshory.svg_extrude import _read_shape, read_polygons

    shape = ET.fromstring('<polygon transform="translate(10 5) scale(2)" '
                          'points="0,0 10,0 10,10 0,10"/>')
    assert _read_shape(shape) == [(10, 5), (30, 5), (30, 25), (10, 25)]
    nested = tmp_path / "nested.svg"
    nested.write_text('<svg transform="translate(10 5)"><g transform="scale(2)">'
                      '<polygon points="0,0 10,0 10,10 0,10"/></g></svg>')
    assert read_polygons(nested) == [[(10, 5), (30, 5), (30, 25), (10, 25)]]
    too_many_transforms = ET.fromstring(
        '<polygon transform="' + ' '.join(['translate(1)'] * 33) + '" '
        'points="0,0 1,0 1,1 0,1"/>')
    with pytest.raises(ValueError):
        _read_shape(too_many_transforms)
    nested.write_text('<svg>' + '<g>' * 8 +
                      '<polygon points="0,0 1,0 1,1 0,1"/>' + '</g>' * 8 + '</svg>')
    assert len(read_polygons(nested)) == 1
    nested.write_text('<svg>' + '<g>' * 9 +
                      '<polygon points="0,0 1,0 1,1 0,1"/>' + '</g>' * 9 + '</svg>')
    with pytest.raises(ValueError):
        read_polygons(nested)
    compact = ET.fromstring('<polygon transform="translate(10-5)" '
                            'points="0,0 1,0 1,1 0,1"/>')
    assert _read_shape(compact)[0] == (10, -5)
    pivoted = ET.fromstring('<polygon transform="rotate(90 1 1)" '
                            'points="0,0 2,0 2,2 0,2"/>')
    assert all(point == pytest.approx(expected) for point, expected in zip(
        _read_shape(pivoted), [(2, 0), (2, 2), (0, 2), (0, 0)]))
    rectangle = ET.fromstring('<rect x="1" y="2" width="10" height="6" '
                              'transform="translate(10 5) scale(2)"/>')
    assert _read_shape(rectangle) == [(12, 9), (32, 9), (32, 21), (12, 21)]
    rounded = ET.fromstring('<rect width="10" height="6" rx="2" ry="1"/>')
    rounded_points = _read_shape(rounded)
    assert len(rounded_points) == 36
    assert [min(p[0] for p in rounded_points), min(p[1] for p in rounded_points),
            max(p[0] for p in rounded_points), max(p[1] for p in rounded_points)] == pytest.approx(
                [0, 0, 10, 6])
    for attrs in ('width="0" height="2"', 'width="2" height="2" rx="-1"'):
        with pytest.raises(ValueError):
            _read_shape(ET.fromstring(f'<rect {attrs}/>'))
    circle = ET.fromstring('<circle cx="2" cy="3" r="4"/>')
    circle_points = _read_shape(circle)
    assert len(circle_points) == 64
    assert [min(p[0] for p in circle_points), min(p[1] for p in circle_points),
            max(p[0] for p in circle_points), max(p[1] for p in circle_points)] == pytest.approx(
                [-2, -1, 6, 7])
    ellipse = ET.fromstring('<ellipse cx="3" cy="5" rx="2" ry="1" '
                            'transform="translate(1 2)"/>')
    ellipse_points = _read_shape(ellipse)
    assert [min(p[0] for p in ellipse_points), min(p[1] for p in ellipse_points),
            max(p[0] for p in ellipse_points), max(p[1] for p in ellipse_points)] == pytest.approx(
                [2, 6, 6, 8])
    for attrs in ('r="0"', 'rx="2"', 'rx="1" ry="-1"'):
        tag = "circle" if attrs.startswith("r=") else "ellipse"
        with pytest.raises(ValueError):
            _read_shape(ET.fromstring(f'<{tag} {attrs}/>'))
    absolute_units = ET.fromstring('<rect x="1in" y="2.54cm" width="25.4mm" '
                                   'height="72pt"/>')
    unit_points = _read_shape(absolute_units)
    assert all(point == pytest.approx(expected) for point, expected in zip(
        unit_points, [(96, 96), (192, 96), (192, 192), (96, 192)]))
    for attrs in ('width="50%" height="2"', 'width="2vw" height="2"'):
        with pytest.raises(ValueError):
            _read_shape(ET.fromstring(f'<rect {attrs}/>'))
    em_shape = _read_shape(ET.fromstring('<rect x="1em" y="1ex" width="2rem" height="2ex"/>'))
    assert em_shape == [(16, 8), (48, 8), (48, 24), (16, 24)]
    affine = ET.fromstring('<polygon transform="matrix(1 0.5 0 1 2 3)" '
                           'points="0,0 2,0 2,2 0,2"/>')
    assert _read_shape(affine) == [(2, 3), (4, 4), (4, 6), (2, 5)]
    for transform in ("rotate(90 1)", "skewX(90)", "scale(2) garbage",
                      "translate(1,,2)", "matrix(1 0 0 1 1000001 0)"):
        unsafe = ET.fromstring(f'<polygon transform="{transform}" '
                               'points="0,0 2,0 2,2 0,2"/>')
        with pytest.raises(ValueError):
            _read_shape(unsafe)


def test_svg_relative_shape_units_use_viewbox_or_standalone_viewport(tmp_path):
    from meshory.svg_extrude import read_polygons

    source = tmp_path / "relative.svg"
    source.write_text('<svg viewBox="-10 20 100 50"><rect x="10%" y="20%" '
                      'width="50%" height="40%"/></svg>')
    assert read_polygons(source) == [[(0, 30), (50, 30), (50, 50), (0, 50)]]

    source.write_text('<svg width="50%" height="50%"><rect width="50%" height="50%"/></svg>')
    assert read_polygons(source) == [[(0, 0), (75, 0), (75, 37.5), (0, 37.5)]]

    source.write_text('<svg viewBox="0 0 100 50"><circle r="10%"/></svg>')
    circle = read_polygons(source)[0]
    radius = math.hypot(100, 50) / math.sqrt(2) * 0.1
    assert [min(point[0] for point in circle), min(point[1] for point in circle),
            max(point[0] for point in circle), max(point[1] for point in circle)] == pytest.approx(
                [-radius, -radius, radius, radius])

    for svg in ('<svg viewBox="0 0 0 50"><rect width="1" height="1"/></svg>',
                '<svg viewBox="0 0 100"><rect width="1" height="1"/></svg>',
                '<svg width="0"><rect width="1" height="1"/></svg>'):
        source.write_text(svg)
        with pytest.raises(ValueError):
            read_polygons(source)


def test_svg_css_class_subset_inherits_and_rejects_unsupported_rules(tmp_path):
    from meshory.svg_extrude import read_polygons

    source = tmp_path / "classes.svg"
    source.write_text('<svg><style>.visible { fill: #fff; } .contour { fill-rule: evenodd; }</style>'
                      '<g class="visible"><polygon class="contour" '
                      'points="0,0 10,0 10,10 0,10"/></g></svg>')
    assert read_polygons(source) == [[(0, 0), (10, 0), (10, 10), (0, 10)]]
    source.write_text('<svg><style>.hidden { fill: none; } .visible { fill: #fff; }</style>'
                      '<polygon class="visible hidden" points="0,0 10,0 10,10"/></svg>')
    assert read_polygons(source) == [[(0, 0), (10, 0), (10, 10)]]

    invalid_svgs = (
        '<svg><style>.hidden { fill: none; }</style><polygon class="hidden" points="0,0 1,0 1,1"/></svg>',
        '<svg><style>.bad { fill-rule: inherit; }</style><polygon class="bad" points="0,0 1,0 1,1"/></svg>',
        '<svg><style>.bad { stroke: url(#paint); }</style><polygon class="bad" points="0,0 1,0 1,1"/></svg>',
        '<svg><style>.bad { fill: url(#paint); }</style><polygon class="bad" points="0,0 1,0 1,1"/></svg>',
        '<svg><style>polygon.bad { fill: #000; }</style><polygon class="bad" points="0,0 1,0 1,1"/></svg>',
        '<svg><style>.known { fill: #fff; }</style><polygon class="missing" points="0,0 1,0 1,1"/></svg>',
        '<svg><style>.same { fill: #fff; fill: #000; }</style><polygon class="same" points="0,0 1,0 1,1"/></svg>',
        '<svg><polygon style="fill:#fff; fill:#000" points="0,0 1,0 1,1"/></svg>',
        '<svg><style>.visible { fill: #fff; }</style><polygon class="visible" fill="#000" '
        'style="fill:#f00" points="0,0 1,0 1,1"/></svg>',
        '<svg><style>.same { fill: #fff; }</style><style>.same { fill: #000; }</style>'
        '<polygon class="same" points="0,0 1,0 1,1"/></svg>',
        '<svg><rect fill="none" width="10" height="10"/></svg>',
    )
    for svg in invalid_svgs:
        source.write_text(svg)
        with pytest.raises(ValueError):
            read_polygons(source)


def test_svg_lines_become_bounded_filled_contours(tmp_path):
    from meshory.svg_extrude import read_polygons

    source = tmp_path / "stroked-lines.svg"
    source.write_text('<svg viewBox="0 0 20 20" fill="none">'
                      '<style>.linework { fill: none; }</style>'
                      '<line class="linework" x1="0" y1="10" x2="20" y2="10" '
                      'stroke="black" stroke-width="4"/>'
                      '<line x1="0" y1="0" x2="3" y2="4" stroke="#fff" '
                      'stroke-width="2"/></svg>', encoding="utf-8")
    polygons = read_polygons(source)
    expected = ([(0, 12), (20, 12), (20, 8), (0, 8)],
                [(-0.8, 0.6), (2.2, 4.6), (3.8, 3.4), (0.8, -0.6)])
    assert len(polygons) == len(expected)
    for actual, target in zip(polygons, expected):
        assert all(point == pytest.approx(wanted) for point, wanted in zip(actual, target))

    invalid_svgs = (
        '<svg><line x2="10" y2="0"/></svg>',
        '<svg><line x2="10" y2="0" stroke="none"/></svg>',
        '<svg><line x2="10" y2="0" stroke="url(#paint)"/></svg>',
        '<svg><line x2="10" y2="0" stroke="black" stroke-width="0"/></svg>',
        '<svg><line x2="10" y2="0" stroke="black" stroke-width="501"/></svg>',
        '<svg><line x2="0" y2="0" stroke="black"/></svg>',
        '<svg><line x2="10" y2="0" style="stroke:black; stroke-linejoin:round"/></svg>',
    )
    for svg in invalid_svgs:
        source.write_text(svg, encoding="utf-8")
        with pytest.raises(ValueError):
            read_polygons(source)

    with TestClient(create_app(tmp_path, TOKEN)) as client:
        digest = upload(client, ('<svg viewBox="0 0 30 20"><line x1="10" y1="10" '
                                 'x2="20" y2="10" stroke="black" stroke-width="4" '
                                 'stroke-linecap="round"/></svg>').encode())
        response = client.post("/v1/print/svg", headers=AUTH,
                               json={"sha256":digest,"width_mm":20,"height_mm":3})
        job = wait_for(client, response.json()["id"])
        assert job["status"] == "completed", job["error"]
        assert job["result"]["closed_manifold_output"] is True


def test_svg_line_caps_use_bounded_attributes_and_class_css(tmp_path):
    from meshory.svg_extrude import read_polygons

    source = tmp_path / "line-caps.svg"
    source.write_text(
        '<svg viewBox="0 0 30 20"><style>'
        '.round { stroke: #111; stroke-width: 4; stroke-linecap: round; }'
        '</style><line class="round" x1="10" y1="10" x2="20" y2="10"/>'
        '<line x1="10" y1="4" x2="20" y2="4" stroke="black" '
        'stroke-width="4" stroke-linecap="square"/>'
        '<line x1="10" y1="16" x2="20" y2="16" '
        'style="stroke: #222; stroke-width: 4; stroke-linecap: butt"/></svg>',
        encoding="utf-8")
    round_cap, square_cap, butt_cap = read_polygons(source)

    def bounds(polygon):
        return (min(point[0] for point in polygon), min(point[1] for point in polygon),
                max(point[0] for point in polygon), max(point[1] for point in polygon))

    assert bounds(round_cap) == pytest.approx((8, 8, 22, 12))
    assert bounds(square_cap) == pytest.approx((8, 2, 22, 6))
    assert bounds(butt_cap) == pytest.approx((10, 14, 20, 18))

    invalid_svgs = (
        '<svg><line x2="10" stroke="black" stroke-linecap="projecting"/></svg>',
        '<svg><line x2="10" stroke="black" style="stroke:red"/></svg>',
        '<svg><style>.bad { stroke-dasharray: 2,2; }</style>'
        '<line class="bad" x2="10"/></svg>',
        '<svg><style>.bad { stroke-width: 4; }</style>'
        '<polygon class="bad" points="0,0 10,0 10,10"/></svg>',
    )
    for svg in invalid_svgs:
        source.write_text(svg, encoding="utf-8")
        with pytest.raises(ValueError):
            read_polygons(source)


def test_svg_line_dash_patterns_are_bounded_and_exportable(tmp_path):
    import math
    from xml.etree import ElementTree
    from meshory.svg_extrude import (_stroke_dash_offset, _stroke_dash_pattern,
                                    _unit_context, read_polygons)

    source = tmp_path / "line-dashes.svg"
    source.write_text(
        '<svg viewBox="0 0 24 10"><style>'
        '.dash { stroke: black; stroke-width: 2; stroke-dasharray: 4, 2; }'
        '</style><line class="dash" x1="1" y1="5" x2="19" y2="5"/></svg>',
        encoding="utf-8")
    polygons = read_polygons(source)

    def bounds(polygon):
        return (min(point[0] for point in polygon), min(point[1] for point in polygon),
                max(point[0] for point in polygon), max(point[1] for point in polygon))

    assert [bounds(polygon) for polygon in polygons] == [
        (1, 4, 5, 6), (7, 4, 11, 6), (13, 4, 17, 6)]

    source.write_text(
        '<svg><line x2="12" stroke="black" stroke-width="2" '
        'stroke-dasharray="3 2 1"/></svg>', encoding="utf-8")
    odd_pattern = read_polygons(source)
    assert [bounds(polygon) for polygon in odd_pattern] == [
        (0, -1, 3, 1), (5, -1, 6, 1), (9, -1, 11, 1)]

    source.write_text(
        '<svg><line x2="12" stroke="black" stroke-width="2" '
        'stroke-dasharray="none"/></svg>', encoding="utf-8")
    assert len(read_polygons(source)) == 1

    source.write_text(
        '<svg><style>.offset { stroke: black; stroke-width: 2; '
        'stroke-dasharray: 4 2; stroke-dashoffset: 1; }</style>'
        '<line class="offset" x2="12"/></svg>', encoding="utf-8")
    positive_offset = read_polygons(source)
    assert [bounds(polygon) for polygon in positive_offset] == [
        (0, -1, 3, 1), (5, -1, 9, 1), (11, -1, 12, 1)]

    source.write_text(
        '<svg><line x2="12" stroke="black" stroke-width="2" '
        'stroke-dasharray="4,2" style="stroke-dashoffset:-1"/></svg>',
        encoding="utf-8")
    negative_offset = read_polygons(source)
    assert [bounds(polygon) for polygon in negative_offset] == [
        (1, -1, 5, 1), (7, -1, 11, 1)]

    viewport = _unit_context(ElementTree.fromstring('<svg viewBox="0 0 24 10"/>'))
    normalized_diagonal = math.hypot(24, 10) / math.sqrt(2)
    assert _stroke_dash_pattern("10% 5%", viewport) == pytest.approx(
        (normalized_diagonal * 0.1, normalized_diagonal * 0.05))
    assert _stroke_dash_offset("-10%", viewport) == pytest.approx(-normalized_diagonal * 0.1)

    source.write_text(
        '<svg viewBox="0 0 10 10"><style>.dash { stroke: black; stroke-width: 2; '
        'stroke-dasharray: 40% 20%; stroke-dashoffset: 10%; }</style>'
        '<line class="dash" x2="12"/></svg>', encoding="utf-8")
    assert [bounds(polygon) for polygon in read_polygons(source)] == [
        (0, -1, 3, 1), (5, -1, 9, 1), (11, -1, 12, 1)]

    source.write_text(
        '<svg viewBox="0 0 10 10"><line x2="12" stroke="black" stroke-width="2" '
        'stroke-dasharray="40%,20%" style="stroke-dashoffset: -10%"/></svg>',
        encoding="utf-8")
    assert [bounds(polygon) for polygon in read_polygons(source)] == [
        (1, -1, 5, 1), (7, -1, 11, 1)]

    source.write_text(
        '<svg><line x2="12" stroke="black" stroke-dasharray="none" '
        'stroke-dashoffset="10000"/></svg>', encoding="utf-8")
    assert len(read_polygons(source)) == 1

    invalid_arrays = (
        "0 2", "-1 2", "1,,2", "1001%", "1001",
        "1 1 1 1 1 1 1 1 1 1 1 1 1 1 1 1 1",
    )
    for dash_array in invalid_arrays:
        source.write_text(
            f'<svg><line x2="12" stroke="black" stroke-dasharray="{dash_array}"/></svg>',
            encoding="utf-8")
        with pytest.raises(ValueError):
            read_polygons(source)
    for dash_offset in ("10001", "-10001", "2px 3px"):
        source.write_text(
            f'<svg><line x2="12" stroke="black" stroke-dasharray="4 2" '
            f'stroke-dashoffset="{dash_offset}"/></svg>', encoding="utf-8")
        with pytest.raises(ValueError):
            read_polygons(source)
    source.write_text(
        '<svg viewBox="0 0 1000 1000"><line x2="12" stroke="black" '
        'stroke-dasharray="4 2" stroke-dashoffset="1001%"/></svg>', encoding="utf-8")
    with pytest.raises(ValueError, match="between -10000 and 10000"):
        read_polygons(source)
    source.write_text(
        '<svg><line x2="100" stroke="black" stroke-dasharray="1 1"/></svg>',
        encoding="utf-8")
    with pytest.raises(ValueError, match="16-contour"):
        read_polygons(source)
    source.write_text(
        '<svg><line x2="18" stroke="black" stroke-width="2" '
        'stroke-dasharray="4 2" stroke-linecap="round"/></svg>',
        encoding="utf-8")
    with pytest.raises(ValueError, match="gaps must exceed stroke width"):
        read_polygons(source)
    source.write_text(
        '<svg><style>.bad { stroke-dasharray: 1 1; }</style>'
        '<polygon class="bad" points="0,0 10,0 10,10"/></svg>',
        encoding="utf-8")
    with pytest.raises(ValueError, match="Closed SVG shapes require a visible solid stroke"):
        read_polygons(source)

    valid_svg = ('<svg viewBox="0 0 24 10"><line x1="1" y1="5" x2="19" y2="5" '
                 'stroke="black" stroke-width="2" stroke-dasharray="15% 15%" '
                 'stroke-linecap="round"/></svg>')
    with TestClient(create_app(tmp_path, TOKEN)) as client:
        digest = upload(client, valid_svg.encode())
        response = client.post("/v1/print/svg", headers=AUTH,
                               json={"sha256":digest,"width_mm":20,"height_mm":3})
        job = wait_for(client, response.json()["id"])
        assert job["status"] == "completed", job["error"]
        assert job["result"]["closed_manifold_output"] is True


def test_svg_polyline_strokes_support_bounded_join_styles(tmp_path):
    from meshory.svg_extrude import read_polygons

    source = tmp_path / "joined-polyline.svg"

    def read(join):
        source.write_text(
            f'<svg><polyline points="0,0 10,0 10,10" fill="none" stroke="black" '
            f'stroke-width="2" stroke-linejoin="{join}"/></svg>', encoding="utf-8")
        return read_polygons(source)

    def area(polygon):
        return float(abs(sum(polygon[index][0] * polygon[(index + 1) % len(polygon)][1]
                             - polygon[(index + 1) % len(polygon)][0] * polygon[index][1]
                             for index in range(len(polygon))) / 2))

    bevel = read("bevel")
    miter = read("miter")
    round_join = read("round")
    assert len(bevel) == len(miter) == len(round_join) == 1
    assert area(bevel[0]) < area(round_join[0]) < area(miter[0])
    assert (min(point[0] for point in miter[0]), min(point[1] for point in miter[0]),
            max(point[0] for point in miter[0]), max(point[1] for point in miter[0])) == pytest.approx(
                (0, -1, 11, 10))

    source.write_text(
        '<svg><style>.path { stroke: black; stroke-width: 2; stroke-linecap: round; '
        'stroke-linejoin: round; }</style><polyline class="path" fill="none" '
        'points="0,0 10,0 10,10"/></svg>', encoding="utf-8")
    class_contour = read_polygons(source)[0]
    assert (min(point[0] for point in class_contour), min(point[1] for point in class_contour),
            max(point[0] for point in class_contour), max(point[1] for point in class_contour)) == pytest.approx(
                (-1, -1, 11, 11))

    source.write_text(
        '<svg><polyline points="0,0 10,0 0.152,1.736" fill="none" stroke="black" '
        'stroke-width="2" stroke-linejoin="miter"/></svg>', encoding="utf-8")
    acute_miter = read_polygons(source)[0]
    source.write_text(
        '<svg><polyline points="0,0 10,0 0.152,1.736" fill="none" stroke="black" '
        'stroke-width="2" stroke-linejoin="bevel"/></svg>', encoding="utf-8")
    assert area(acute_miter) == pytest.approx(area(read_polygons(source)[0]))

    source.write_text(
        '<svg><polyline points="0,0 10,0 10,10" fill="none" style="stroke: black; '
        'stroke-width: 2; stroke-linejoin: bevel"/></svg>', encoding="utf-8")
    assert area(read_polygons(source)[0]) == pytest.approx(area(bevel[0]))

    for svg, reason in (
        ('<svg><polyline points="0,0 1,0" stroke="black"/></svg>', "fill=none"),
        ('<svg><polyline points="0,0 1,0" fill="none" stroke="black" '
         'stroke-linejoin="arcs"/></svg>', "line join"),
        ('<svg><polyline points="0,0 1,0" fill="none" stroke="black" '
         'stroke-dasharray="1 0"/></svg>', "dash lengths must be greater"),
        ('<svg><polyline points="0,0 10,10 0,10 10,0" fill="none" '
         'stroke="black"/></svg>', "Self-intersecting"),
        ('<svg><polyline points="0,0 10,0 10,0" fill="none" stroke="black"/></svg>',
         "duplicate points"),
        ('<svg viewBox="0 0 1000 1000"><polyline points="0,0 10,0" fill="none" '
         'stroke="black" stroke-dashoffset="10001%"/></svg>', "between -10000 and 10000"),
    ):
        source.write_text(svg, encoding="utf-8")
        with pytest.raises(ValueError, match=reason):
            read_polygons(source)

    valid_svg = ('<svg viewBox="0 0 30 30"><polyline points="5,5 20,5 20,20" '
                 'fill="none" stroke="black" stroke-width="2" stroke-linejoin="miter"/>'
                 '</svg>')
    with TestClient(create_app(tmp_path, TOKEN)) as client:
        digest = upload(client, valid_svg.encode())
        response = client.post("/v1/print/svg", headers=AUTH,
                               json={"sha256":digest,"width_mm":20,"height_mm":3})
        job = wait_for(client, response.json()["id"])
        assert job["status"] == "completed", job["error"]
        assert job["result"]["closed_manifold_output"] is True


def test_svg_dashed_polyline_strokes_are_bounded_and_exportable(tmp_path):
    from meshory.svg_extrude import read_polygons

    source = tmp_path / "dashed-polyline.svg"

    def bounds(polygon):
        return (min(point[0] for point in polygon), min(point[1] for point in polygon),
                max(point[0] for point in polygon), max(point[1] for point in polygon))

    source.write_text(
        '<svg><polyline points="0,0 5,0 5,5" fill="none" stroke="black" '
        'stroke-width="2" stroke-dasharray="6 3" stroke-linejoin="miter"/></svg>',
        encoding="utf-8")
    joined_dashes = read_polygons(source)
    assert [bounds(polygon) for polygon in joined_dashes] == [
        pytest.approx((0, -1, 6, 1)), pytest.approx((4, 4, 6, 5))]

    source.write_text(
        '<svg viewBox="0 0 10 10"><style>.dash { stroke: black; stroke-width: 2; '
        'stroke-dasharray: 40% 30%; stroke-linecap: round; stroke-linejoin: round; }</style>'
        '<polyline class="dash" style="stroke-dashoffset: 10%" fill="none" '
        'points="0,0 5,0 5,5"/></svg>', encoding="utf-8")
    percentage_dashes = read_polygons(source)
    assert [bounds(polygon) for polygon in percentage_dashes] == [
        pytest.approx((-1, -1, 4, 1)), pytest.approx((4, 0, 6, 6))]

    source.write_text(
        '<svg><polyline points="0,0 100,0 100,1" fill="none" stroke="black" '
        'stroke-dasharray="1 1"/></svg>', encoding="utf-8")
    with pytest.raises(ValueError, match="16-contour"):
        read_polygons(source)

    source.write_text(
        '<svg><polyline points="0,0 5,0 5,5" fill="none" stroke="black" '
        'stroke-width="2" stroke-dasharray="4 2" stroke-linecap="round"/></svg>',
        encoding="utf-8")
    with pytest.raises(ValueError, match="gaps must exceed stroke width"):
        read_polygons(source)

    valid_svg = ('<svg viewBox="0 0 30 30"><polyline points="5,5 20,5 20,20" '
                 'fill="none" stroke="black" stroke-width="2" '
                 'stroke-dasharray="5 3"/></svg>')
    with TestClient(create_app(tmp_path, TOKEN)) as client:
        digest = upload(client, valid_svg.encode())
        response = client.post("/v1/print/svg", headers=AUTH,
                               json={"sha256":digest,"width_mm":20,"height_mm":3})
        job = wait_for(client, response.json()["id"])
        assert job["status"] == "completed", job["error"]
        assert job["result"]["closed_manifold_output"] is True


def test_svg_closed_shape_strokes_create_bounded_outline_meshes(tmp_path):
    from meshory.svg_extrude import read_polygons

    source = tmp_path / "closed-stroke.svg"

    def bounds(polygon):
        return (min(point[0] for point in polygon), min(point[1] for point in polygon),
                max(point[0] for point in polygon), max(point[1] for point in polygon))

    source.write_text(
        '<svg><rect x="0" y="0" width="10" height="8" fill="none" stroke="black" '
        'stroke-width="2" stroke-linejoin="miter"/></svg>', encoding="utf-8")
    rect = read_polygons(source)
    assert len(rect) == 2
    assert sorted(bounds(contour) for contour in rect) == [
        pytest.approx((-1, -1, 11, 9)), pytest.approx((1, 1, 9, 7))]

    source.write_text(
        '<svg><style>.border { stroke: black; stroke-width: 2; stroke-linejoin: bevel; }</style>'
        '<polygon class="border" fill="none" points="0,0 12,0 12,8 0,8"/></svg>',
        encoding="utf-8")
    polygon = read_polygons(source)
    assert len(polygon) == 2

    source.write_text(
        '<svg viewBox="0 0 20 20"><style>.dash { stroke: black; stroke-width: 1; '
        'stroke-linecap: round; stroke-linejoin: round; stroke-dasharray: 20% 10%; '
        'stroke-dashoffset: 5%; }</style>'
        '<rect class="dash" fill="none" width="10" height="8"/></svg>',
        encoding="utf-8")
    dashed = read_polygons(source)
    assert len(dashed) == 6
    assert all(len(contour) >= 4 for contour in dashed)

    source.write_text(
        '<svg><rect fill="none" stroke="black" stroke-width="2" '
        'stroke-dasharray="100 100" width="10" height="8"/></svg>',
        encoding="utf-8")
    assert len(read_polygons(source)) == 2

    for shape in (
        '<circle cx="5" cy="5" r="4" fill="none" stroke="black" stroke-width="2"/>',
        '<ellipse cx="5" cy="5" rx="5" ry="3" fill="none" stroke="black" '
        'stroke-width="2" stroke-linejoin="round"/>',
        '<path d="M0,0 L12,0 L12,8 L0,8 Z" fill="none" stroke="black" '
        'stroke-width="2" stroke-linejoin="bevel"/>',
    ):
        source.write_text(f'<svg>{shape}</svg>', encoding="utf-8")
        assert len(read_polygons(source)) == 2

    for shape in (
        '<rect width="10" height="8"',
        '<circle cx="5" cy="5" r="4"',
        '<ellipse cx="5" cy="5" rx="5" ry="3"',
        '<path d="M0,0 L12,0 L12,8 L0,8 Z"',
        '<polygon points="0,0 12,0 12,8 0,8"',
    ):
        source.write_text(
            f'<svg>{shape} fill="none" stroke="black" stroke-width="1" '
            'stroke-dasharray="3 3"/></svg>', encoding="utf-8")
        assert 1 <= len(read_polygons(source)) <= 16

    for svg, reason in (
        ('<svg><rect width="10" height="8" fill="url(#paint)" stroke="black"/></svg>',
         "solid paint"),
        ('<svg><circle r="5" fill="none" stroke="black" stroke-width="2" '
         'stroke-linecap="round" stroke-dasharray="4 2"/></svg>',
         "dash gaps must exceed stroke width"),
        ('<svg><rect width="10" height="8" fill="none" stroke="black" '
         'stroke-width="2" stroke-dasharray="4 2"/></svg>',
         "dash gaps must exceed stroke width"),
        ('<svg><rect width="100" height="100" fill="none" stroke="black" '
         'stroke-width="0.5" '
         'stroke-dasharray="1 1"/></svg>', "16-contour limit"),
        ('<svg><rect width="10" height="8" fill="none" stroke="black" '
         'stroke-linejoin="arcs"/></svg>', "line join"),
        ('<svg><polygon fill="none" stroke="black" points="0,0 10,10 0,10 10,0"/></svg>',
         "Self-intersecting"),
    ):
        source.write_text(svg, encoding="utf-8")
        with pytest.raises(ValueError, match=reason):
            read_polygons(source)

    valid_svg = ('<svg viewBox="0 0 20 20"><rect x="2" y="3" width="12" height="10" '
                 'fill="none" stroke="black" stroke-width="2" stroke-dasharray="2 4" '
                 'stroke-dashoffset="0"/></svg>')
    with TestClient(create_app(tmp_path, TOKEN)) as client:
        digest = upload(client, valid_svg.encode())
        response = client.post("/v1/print/svg", headers=AUTH,
                               json={"sha256":digest,"width_mm":20,"height_mm":3})
        job = wait_for(client, response.json()["id"])
        assert job["status"] == "completed", job["error"]
        assert job["result"]["closed_manifold_output"] is True


def test_svg_filled_closed_strokes_compose_fill_and_outline(tmp_path):
    from meshory.svg_extrude import read_polygons

    source = tmp_path / "filled-outline.svg"
    source.write_text(
        '<svg viewBox="0 0 100 100"><style>.badge { fill: #fff; '
        'stroke: #000; stroke-width: 4; stroke-linejoin: round; }</style>'
        '<circle class="badge" cx="50" cy="50" r="20"/></svg>',
        encoding="utf-8")
    contours = read_polygons(source)
    assert len(contours) == 1
    bounds = [min(point[0] for point in contours[0]),
              min(point[1] for point in contours[0]),
              max(point[0] for point in contours[0]),
              max(point[1] for point in contours[0])]
    assert bounds == pytest.approx([28, 28, 72, 72], abs=0.1)

    source.write_text(
        '<svg viewBox="0 0 100 100"><circle cx="50" cy="50" r="20" '
        'style="fill:#fff;stroke:#000;stroke-width:4;stroke-dasharray:10 8;"/>'
        '</svg>', encoding="utf-8")
    with pytest.raises(ValueError, match="dashed strokes are unsupported"):
        read_polygons(source)
    source.write_text(
        '<svg viewBox="0 0 100 100"><circle cx="50" cy="50" r="20" '
        'style="fill:#fff;stroke:#000;stroke-width:4;"/></svg>', encoding="utf-8")
    with TestClient(create_app(tmp_path / "service", TOKEN)) as client:
        digest = upload(client, source.read_bytes())
        response = client.post("/v1/print/svg", headers=AUTH,
                               json={"sha256":digest, "width_mm":40, "height_mm":3})
        assert response.status_code == 201, response.text
        job = wait_for(client, response.json()["id"])
        assert job["status"] == "completed", job["error"]
        assert job["result"]["closed_manifold_output"] is True


def test_svg_tspan_multiline_text_uses_licensed_fonts_and_exports_closed_mesh(tmp_path):
    from meshory.svg_extrude import read_polygons

    source = tmp_path / "multiline-label.svg"
    source.write_text(
        '<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 120 60">'
        '<style>.label { fill: #fff; }</style>'
        '<text class="label" font-family="IBM Plex Sans" font-weight="500" font-size="18">'
        '<tspan x="60" y="20" text-anchor="middle">ZONE 1</tspan>'
        '<tspan x="60" y="46" text-anchor="middle" font-family="Aileron" '
        'font-weight="400">'
        'KEEPER</tspan></text></svg>',
        encoding="utf-8")
    contours = read_polygons(source)
    assert len(contours) >= 2
    text_y = [point[1] for contour in contours for point in contour]
    assert max(text_y) - min(text_y) > 20

    source.write_text(
        '<svg viewBox="0 0 120 60"><text x="12" y="12" font-size="16">'
        '<tspan>FIRST</tspan><tspan>SECOND</tspan></text></svg>',
        encoding="utf-8")
    flowed = read_polygons(source)
    source.write_text(
        '<svg viewBox="0 0 120 60"><text font-size="16">'
        '<tspan x="12" y="12">FIRST</tspan>'
        '<tspan x="12" y="31.2">SECOND</tspan></text></svg>',
        encoding="utf-8")
    explicit = read_polygons(source)
    assert len(flowed) == len(explicit)
    contour_bounds = lambda contour: [min(point[0] for point in contour),
                                      min(point[1] for point in contour),
                                      max(point[0] for point in contour),
                                      max(point[1] for point in contour)]
    for actual, expected in zip(flowed, explicit):
        assert contour_bounds(actual) == pytest.approx(contour_bounds(expected), abs=1e-6)
    source.write_text('<svg><text><tspan>O</tspan></text></svg>', encoding="utf-8")
    assert len(read_polygons(source)) == 2

    source.write_text(
        '<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 120 60">'
        '<style>.label { fill: #fff; }</style>'
        '<text class="label" font-family="IBM Plex Sans" font-weight="500" font-size="18">'
        '<tspan x="60" y="20" text-anchor="middle">ZONE 1</tspan>'
        '<tspan x="60" y="46" text-anchor="middle" font-family="Aileron" '
        'font-weight="400">KEEPER</tspan></text></svg>', encoding="utf-8")
    with TestClient(create_app(tmp_path / "service", TOKEN)) as client:
        digest = upload(client, source.read_bytes())
        response = client.post("/v1/print/svg", headers=AUTH,
                               json={"sha256":digest, "width_mm":80, "height_mm":3})
        assert response.status_code == 201, response.text
        job = wait_for(client, response.json()["id"])
        assert job["status"] == "completed", job["error"]
        result = job["result"]
        assert result["closed_manifold_output"] is True
        assert result["text_fonts"] == [{
            "id":"aileron_regular", "name":"Aileron Regular",
            "family":"Aileron Regular (Pillow bundled subset)", "license":"CC0 1.0",
            "source":"Pillow bundled font subset; Aileron by dotcolon", "weight":400,
            "geometry_method":"4x_raster_contours",
        }, {
            "id":"ibm_plex_sans_medium", "name":"IBM Plex Sans Medium",
            "family":"IBM Plex Sans", "license":"SIL Open Font License 1.1",
            "source":"Google Fonts IBM Plex Sans variable font", "weight":500,
            "geometry_method":"4x_raster_contours",
        }]

    for invalid in (
        '<svg><text><tspan y="10">MISSING X</tspan></text></svg>',
        '<svg><text><tspan x="10" y="10">POSITIONED</tspan>'
        '<tspan>FLOWED</tspan></text></svg>',
        '<svg><text><tspan x="10" y="10"><tspan x="10" y="20">NESTED</tspan>'
        '</tspan></text></svg>',
        '<svg><text>' + ''.join(
            f'<tspan x="10" y="{line * 12}">LINE</tspan>' for line in range(1, 6))
        + '</text></svg>',
    ):
        source.write_text(invalid, encoding="utf-8")
        with pytest.raises(ValueError, match="tspan lines"):
            read_polygons(source)


def test_svg_line_extrusion_exports_closed_manifold(tmp_path):
    with TestClient(create_app(tmp_path, TOKEN)) as client:
        digest = upload(client, b'<svg viewBox="0 0 100 40" fill="none">'
                        b'<line x1="10" y1="20" x2="90" y2="20" '
                        b'stroke="black" stroke-width="6"/></svg>')
        response = client.post("/v1/print/svg", headers=AUTH,
                               json={"sha256":digest,"width_mm":80,"height_mm":3})
        assert response.status_code == 201
        job = wait_for(client, response.json()["id"])
        assert job["status"] == "completed", job["error"]
        assert job["result"]["closed_manifold_output"] is True
        check = client.post("/v1/jobs", headers=AUTH, json={
            "operation":"inspect_print", "sha256":job["result"]["sha256"]})
        report = wait_for(client, check.json()["id"])["result"]
        assert report["manifold_valid"] and report["closed_consistent_edges"]
        assert report["dimensions_mm"] == pytest.approx([80, 6, 3])


def test_svg_text_uses_licensed_font_contours_and_reports_provenance(tmp_path):
    from meshory.svg_extrude import _contour_depths, read_polygons

    source = tmp_path / "licensed-text.svg"
    valid_svg = ('<svg viewBox="0 0 100 40"><text x="50" y="30" '
                 'font-size="20" font-family="IBM Plex Sans" '
                 'font-weight="700" text-anchor="middle">O</text></svg>')
    source.write_text(valid_svg, encoding="utf-8")
    polygons = read_polygons(source)
    assert len(polygons) == 2
    parents, depths = _contour_depths(polygons)
    assert sorted(depths) == [0, 1]
    min_x = min(point[0] for polygon in polygons for point in polygon)
    max_x = max(point[0] for polygon in polygons for point in polygon)
    assert (min_x + max_x) / 2 == pytest.approx(50, abs=0.5)
    assert sorted(parent is None for parent in parents) == [False, True]

    for unsupported in (
        '<svg><text font-family="Arial">A</text></svg>',
        '<svg><text font-family="Aileron" font-weight="bold">A</text></svg>',
        '<svg><text text-anchor="justify">A</text></svg>',
        '<svg><text font-size="129">A</text></svg>',
        '<svg><text fill="none">A</text></svg>',
    ):
        source.write_text(unsupported, encoding="utf-8")
        with pytest.raises(ValueError):
            read_polygons(source)

    source.write_text(valid_svg, encoding="utf-8")
    # Keep this service root shallow: Windows temp paths can approach MAX_PATH
    # after the artifact store appends a 64-character SHA-256 filename.
    with TestClient(create_app(tmp_path, TOKEN)) as client:
        digest = upload(client, source.read_bytes())
        response = client.post("/v1/print/svg", headers=AUTH,
                               json={"sha256":digest,"width_mm":20,"height_mm":3})
        assert response.status_code == 201
        job = wait_for(client, response.json()["id"])
        assert job["status"] == "completed", job["error"]
        result = job["result"]
        assert result["closed_manifold_output"] is True
        assert result["holes"] == 1
        assert result["dimensions_mm"][0] == pytest.approx(20)
        assert result["dimensions_mm"][2] == pytest.approx(3)
        assert result["text_fonts"] == [{
            "id":"ibm_plex_sans_bold", "name":"IBM Plex Sans Bold",
            "family":"IBM Plex Sans", "license":"SIL Open Font License 1.1",
            "source":"Google Fonts IBM Plex Sans variable font", "weight":700,
            "geometry_method":"4x_raster_contours",
        }]


def test_svg_extrusion_accepts_css_class_and_viewbox_percentages(tmp_path):
    with TestClient(create_app(tmp_path, TOKEN)) as client:
        svg = upload(client, b'<svg viewBox="0 0 100 50"><style>.stencil { fill: #222; '
                     b'fill-rule: evenodd; }</style><rect class="stencil" x="10%" y="10%" '
                     b'width="50%" height="40%"/></svg>')
        response = client.post("/v1/print/svg", headers=AUTH,
                               json={"sha256":svg,"width_mm":20,"height_mm":3})
        assert response.status_code == 201
        job = wait_for(client, response.json()["id"])
        assert job["status"] == "completed", job["error"]
        assert job["result"]["closed_manifold_output"] is True
        check = client.post("/v1/jobs", headers=AUTH, json={
            "operation":"inspect_print", "sha256":job["result"]["sha256"]})
        report = wait_for(client, check.json()["id"])["result"]
        assert report["closed_consistent_edges"] and report["manifold_valid"]
        assert report["dimensions_mm"] == pytest.approx([20, 8, 3])


def test_nameplate_template_embosses_closed_geometry(tmp_path):
    recipe = {"shape":"nameplate", "text":"Café Γειά\nПривет", "width":100, "depth":30, "base":2, "relief":1,
              "font":"ibm_plex_sans_semibold"}
    with TestClient(create_app(tmp_path, TOKEN)) as client:
        unsupported_default = client.post("/v1/print/primitives", headers=AUTH,
                                          json={**recipe, "font":"aileron_regular"})
        assert unsupported_default.status_code == 422
        assert "U+00E9" in unsupported_default.text
        unsupported_greek = client.post("/v1/print/primitives", headers=AUTH,
                                        json={**recipe,"text":"Γειά","font":"aileron_regular"})
        assert unsupported_greek.status_code == 422
        assert "U+0393" in unsupported_greek.text
        response = client.post("/v1/print/primitives", headers=AUTH, json=recipe)
        assert response.status_code == 201
        job = wait_for(client, response.json()["id"])
        assert job["status"] == "completed", job["error"]
        assert job["result"]["template"] == "X03"
        assert job["result"]["font"] == "IBM Plex Sans"
        assert job["result"]["font_id"] == "ibm_plex_sans_semibold"
        assert job["result"]["font_license"] == "SIL Open Font License 1.1"
        assert job["result"]["text_line_count"] == 2
        check = client.post("/v1/jobs", headers=AUTH, json={"operation":"inspect_print", "sha256":job["result"]["sha256"]})
        report = wait_for(client, check.json()["id"])["result"]
        assert report["closed_consistent_edges"] and report["signed_volume_mm3"] > 0
        assert report["dimensions_mm"] == pytest.approx([100,30,3])
        recipe["text"] = "!!!"
        assert client.post("/v1/print/primitives", headers=AUTH, json=recipe).status_code == 422


def test_font_to_3d_template_reports_licensed_font_and_closed_dimensions(tmp_path):
    with TestClient(create_app(tmp_path, TOKEN)) as client:
        recipe = {"shape":"text_3d", "text":"Γειά\nПривет", "width":80,
                  "depth":24, "base":2, "relief":1, "font":"ibm_plex_sans_regular"}
        response = client.post("/v1/print/primitives", headers=AUTH, json=recipe)
        assert response.status_code == 201, response.text
        job = wait_for(client, response.json()["id"])
        assert job["status"] == "completed", job["error"]
        result = job["result"]
        assert result["template"] == "T28"
        assert result["font"] == "IBM Plex Sans"
        assert result["font_id"] == "ibm_plex_sans_regular"
        assert result["font_license"] == "SIL Open Font License 1.1"
        assert result["text_line_count"] == 2
        assert result["units"] == "mm" and result["triangles"] > 0
        check = client.post("/v1/jobs", headers=AUTH, json={
            "operation":"inspect_print", "sha256":result["sha256"]})
        report = wait_for(client, check.json()["id"])["result"]
        assert report["closed_consistent_edges"] and report["manifold_valid"]
        assert report["dimensions_mm"] == pytest.approx([80,24,3])
        assert client.post("/v1/print/primitives", headers=AUTH, json={
            **recipe,"font":"system"}).status_code == 422


def test_multicolor_sign_reuses_shared_bounded_text_mask(tmp_path):
    with TestClient(create_app(tmp_path, TOKEN)) as client:
        response = client.post("/v1/print/primitives?format=3mf", headers=AUTH, json={
            "shape":"multicolor_sign", "text":"Γειά\nПривет", "width":80, "depth":24,
            "base":2, "relief":1, "base_color":"#25324A", "text_color":"#F3C969",
            "font":"ibm_plex_sans_bold"})
        assert response.status_code == 201, response.text
        job = wait_for(client, response.json()["id"])
        assert job["status"] == "completed", job["error"]
        assert job["result"]["template"] == "X04"
        assert job["result"]["format"] == "3mf"
        assert job["result"]["fit_report"]["colors_are_assigned_to_mesh_facets"] is True
        assert job["result"]["font_id"] == "ibm_plex_sans_bold"
        assert job["result"]["font_license"] == "SIL Open Font License 1.1"
        assert job["result"]["text_line_count"] == 2


def test_supported_licensed_font_catalog_and_weight_rendering(tmp_path):
    from meshory.font_masks import font_catalog, render_text_mask

    catalog = {font["id"]: font for font in font_catalog()}
    assert catalog["aileron_regular"]["license"] == "CC0 1.0"
    assert catalog["ibm_plex_sans_regular"]["license"] == "SIL Open Font License 1.1"
    assert [catalog[key]["weight"] for key in (
        "ibm_plex_sans_regular", "ibm_plex_sans_medium",
        "ibm_plex_sans_semibold", "ibm_plex_sans_bold")] == [400, 500, 600, 700]
    regular = render_text_mask("Meshory 42", 90, 22, font_id="ibm_plex_sans_regular")
    bold = render_text_mask("Meshory 42", 90, 22, font_id="ibm_plex_sans_bold")
    assert regular.size == bold.size
    assert regular.tobytes() != bold.tobytes()
    accented = render_text_mask("Café Žlutý", 90, 22, font_id="ibm_plex_sans_regular")
    assert accented.getbbox() is not None
    multiline = render_text_mask("Meshory\nStudio", 90, 30,
                                 font_id="ibm_plex_sans_semibold", multiline=True)
    assert multiline.size == (152, 51)
    assert multiline.getbbox() is not None
    for font_id in ("ibm_plex_sans_regular", "ibm_plex_sans_medium",
                    "ibm_plex_sans_semibold", "ibm_plex_sans_bold"):
        greek_cyrillic = render_text_mask("Μοντέλο Пример", 120, 24, font_id=font_id)
        assert greek_cyrillic.getbbox() is not None
    with pytest.raises(ValueError, match="supported Latin, Greek or Cyrillic"):
        render_text_mask("漢字", 90, 22, font_id="ibm_plex_sans_regular")
    with pytest.raises(ValueError, match=r"U\+00E9"):
        render_text_mask("Café", 90, 22, font_id="aileron_regular")
    with pytest.raises(ValueError, match="supported Latin"):
        render_text_mask("模型", 90, 22, font_id="ibm_plex_sans_regular")
    with pytest.raises(ValueError, match="supported licensed font catalog"):
        render_text_mask("Meshory", 90, 22, font_id="host_system_font")
    with pytest.raises(ValueError, match="one to four lines"):
        render_text_mask("Meshory\n\nStudio", 90, 30,
                         font_id="ibm_plex_sans_regular", multiline=True)
    with pytest.raises(ValueError, match="one to four lines"):
        render_text_mask("\n".join(["Line"] * 5), 90, 30,
                         font_id="ibm_plex_sans_regular", multiline=True)
    with TestClient(create_app(tmp_path, TOKEN)) as client:
        response = client.get("/v1/templates", headers=AUTH)
        assert response.status_code == 200
        api_fonts = response.json()["fonts"]
        assert [font["id"] for font in api_fonts] == list(catalog)
        assert all("path" not in font for font in api_fonts)


def test_multiline_font_recipes_are_bounded_to_four_lines():
    from pydantic import ValidationError

    from meshory.multicolor_sign import MulticolorSign
    from meshory.nameplate import Nameplate
    from meshory.print_primitives import TextMesh

    recipes = (
        lambda text: Nameplate(shape="nameplate", text=text, width=100,
                               depth=40, base=2, relief=1),
        lambda text: TextMesh(shape="text_3d", text=text, width=100,
                              depth=40, base=2, relief=1),
        lambda text: MulticolorSign(shape="multicolor_sign", text=text,
                                    width=100, depth=40, base=2, relief=1),
    )
    for create_recipe in recipes:
        assert create_recipe("First\nSecond\nThird\nFourth")
        for invalid in ("First\n\nThird", "First\nSecond\nThird\nFourth\nFifth",
                        "x" * 25):
            with pytest.raises(ValidationError):
                create_recipe(invalid)


def test_accented_font_validation_is_shared_across_text_consumers():
    from pydantic import ValidationError

    from meshory.image_tools import ImageRecipe
    from meshory.multicolor_sign import MulticolorSign
    from meshory.nameplate import Nameplate
    from meshory.print_primitives import Coaster, Keychain, TextMesh
    from meshory.trophy import Trophy

    factories = (
        lambda font: Nameplate(shape="nameplate", text="Café", width=100, depth=30,
                               base=2, relief=1, font=font),
        lambda font: Coaster(shape="coaster", diameter=80, height=4, text="Café", font=font),
        lambda font: Keychain(shape="keychain", width=50, depth=25, height=3,
                              hole_diameter=4, edge=2, text="Café", font=font),
        lambda font: TextMesh(shape="text_3d", text="Café", width=80, depth=24,
                              base=2, relief=1, font=font),
        lambda font: MulticolorSign(shape="multicolor_sign", text="Café", width=80,
                                    depth=24, base=2, relief=1, font=font),
        lambda font: Trophy(shape="trophy", inscription="Café", inscription_font=font),
        lambda font: ImageRecipe(operation="relief", template_id="X01", overlay_text="Café",
                                 overlay_font=font),
    )
    for create_text_recipe in factories:
        assert create_text_recipe("ibm_plex_sans_regular")
        with pytest.raises(ValidationError, match=r"U\+00E9"):
            create_text_recipe("aileron_regular")


def test_lithophane_template_requires_inverted_relief(tmp_path):
    import io
    from PIL import Image

    image = Image.new("L", (2,2), 255)
    image.putpixel((0,0), 0)
    data = io.BytesIO()
    image.save(data, format="PNG")
    with TestClient(create_app(tmp_path, TOKEN)) as client:
        digest = upload(client, data.getvalue())
        recipe = {"operation":"relief", "template_id":"P11", "resolution":4, "invert":False}
        assert client.post("/v1/images/process", headers=AUTH, json={"sha256":digest,"recipe":recipe}).status_code == 422
        recipe["invert"] = True
        response = client.post("/v1/images/process", headers=AUTH, json={"sha256":digest,"recipe":recipe})
        job = wait_for(client, response.json()["id"])
        assert job["status"] == "completed" and job["result"]["template"] == "P11"
        output = client.get("/v1/artifacts/" + job["result"]["sha256"], headers=AUTH).content
        heights = [v for record in struct.iter_unpack("<12fH", output[84:]) for v in (record[5],record[8],record[11])]
        assert min(heights) == 0 and max(heights) == pytest.approx(5)


def test_custom_magnet_generates_bounded_flat_backed_relief(tmp_path):
    import io
    from PIL import Image

    with TestClient(create_app(tmp_path, TOKEN)) as client:
        image = io.BytesIO()
        Image.new("L", (2, 2), 128).save(image, format="PNG")
        source_bytes = image.getvalue()
        source = upload(client, source_bytes)
        recipe = {"operation":"relief", "template_id":"X01", "width_mm":60,
                  "base_mm":2, "relief_mm":1.5, "resolution":8, "invert":False}
        for output_format in ("stl", "3mf"):
            response = client.post("/v1/images/process?format=" + output_format,
                                   headers=AUTH, json={"sha256":source,"recipe":recipe})
            assert response.status_code == 201
            job = wait_for(client, response.json()["id"])
            assert job["status"] == "completed", job["error"]
            assert job["result"]["template"] == "X01"
            assert job["result"]["format"] == output_format
            assert job["result"]["magnet_pockets"]["count"] == 2
            assert job["result"]["magnet_pockets"]["closed_manifold"] is True
            assert job["result"]["magnet_pockets"]["diameter_mm"] == 6
            if output_format == "stl":
                check = client.post("/v1/jobs", headers=AUTH,
                                    json={"operation":"inspect_print","sha256":job["result"]["sha256"]})
                report = wait_for(client, check.json()["id"])["result"]
                assert report["closed_consistent_edges"]
                assert report["dimensions_mm"] == pytest.approx([60, 60, 2 + 1.5 * 128 / 255])
        overlay_response = client.post("/v1/images/process?format=stl", headers=AUTH, json={
            "sha256": source, "recipe": {**recipe, "resolution":32,
                                           "overlay_text":"Γειά Привет",
                                           "overlay_font":"ibm_plex_sans_regular"}})
        overlay_job = wait_for(client, overlay_response.json()["id"])
        assert overlay_job["status"] == "completed", overlay_job["error"]
        assert overlay_job["result"]["text_overlay"]["text"] == "Γειά Привет"
        assert overlay_job["result"]["text_overlay"]["raised_by_brightness"] is True
        assert overlay_job["result"]["text_overlay"]["font_id"] == "ibm_plex_sans_regular"
        assert overlay_job["result"]["text_overlay"]["font_license"] == "SIL Open Font License 1.1"
        check = client.post("/v1/jobs", headers=AUTH, json={
            "operation":"inspect_print", "sha256":overlay_job["result"]["sha256"]})
        assert wait_for(client, check.json()["id"])["result"]["closed_consistent_edges"]
        assert client.get("/v1/artifacts/" + source, headers=AUTH).content == source_bytes

        for invalid in (
            {**recipe, "invert":True},
            {**recipe, "width_mm":151},
            {**recipe, "base_mm":0.9},
            {**recipe, "relief_mm":5.1},
            {**recipe, "magnet_depth_mm":2},
            {**recipe, "magnet_count":4, "magnet_diameter_mm":12},
            {**recipe, "overlay_text":"MV", "resolution":16},
            {**recipe, "operation":"resize"},
        ):
            assert client.post("/v1/images/process", headers=AUTH,
                               json={"sha256":source,"recipe":invalid}).status_code == 422


def test_custom_magnet_composites_content_addressed_logo_over_photo(tmp_path):
    import io
    from PIL import Image, ImageDraw

    photo = Image.new("RGB", (48, 32), (25, 70, 115))
    photo_bytes = io.BytesIO()
    photo.save(photo_bytes, format="PNG")
    logo = Image.new("RGBA", (16, 12), (0, 0, 0, 0))
    ImageDraw.Draw(logo).polygon([(1, 10), (8, 1), (15, 10)], fill=(245, 210, 45, 255))
    logo_bytes = io.BytesIO()
    logo.save(logo_bytes, format="PNG")
    photo_data, logo_data = photo_bytes.getvalue(), logo_bytes.getvalue()

    with TestClient(create_app(tmp_path, TOKEN)) as client:
        photo_hash, logo_hash = upload(client, photo_data), upload(client, logo_data)
        recipe = {"operation":"relief", "template_id":"X01", "width_mm":60,
                  "base_mm":2, "relief_mm":1.5, "resolution":32, "invert":False}
        base_response = client.post("/v1/images/process", headers=AUTH,
                                    json={"sha256":photo_hash,"recipe":recipe})
        base = wait_for(client, base_response.json()["id"])
        assert base["status"] == "completed", base["error"]
        logo_recipe = {**recipe, "logo_sha256":logo_hash}
        response = client.post("/v1/images/process", headers=AUTH,
                               json={"sha256":photo_hash,"recipe":logo_recipe})
        assert response.status_code == 201
        job = wait_for(client, response.json()["id"])
        assert job["status"] == "completed", job["error"]
        assert job["result"]["sha256"] != base["result"]["sha256"]
        assert job["result"]["logo_overlay"] == {
            "image_sha256":logo_hash, "position":"top_left", "x_pixels":3,
            "y_pixels":2, "width_pixels":12, "height_pixels":9,
            "max_photo_fraction":0.3, "alpha_composited":True,
        }
        check = client.post("/v1/jobs", headers=AUTH,
                            json={"operation":"inspect_print", "sha256":job["result"]["sha256"]})
        report = wait_for(client, check.json()["id"])["result"]
        assert report["closed_consistent_edges"] and report["signed_volume_mm3"] > 0
        assert client.get("/v1/artifacts/" + photo_hash, headers=AUTH).content == photo_data
        assert client.get("/v1/artifacts/" + logo_hash, headers=AUTH).content == logo_data
        assert client.post("/v1/images/process", headers=AUTH, json={
            "sha256":photo_hash,"recipe":{**recipe,"logo_sha256":"f" * 64}
        }).status_code == 404
        assert client.post("/v1/images/process", headers=AUTH, json={
            "sha256":photo_hash,"recipe":{**recipe,"logo_sha256":"not-a-digest"}
        }).status_code == 422
        assert client.post("/v1/images/process", headers=AUTH, json={
            "sha256":photo_hash,"recipe":{"operation":"relief","template_id":"X06",
                "invert":True,"logo_sha256":logo_hash}
        }).status_code == 422


def test_lightbox_panel_is_bounded_closed_and_reproducible(tmp_path):
    import io
    from xml.etree import ElementTree as ET
    from zipfile import ZipFile
    from PIL import Image

    image = Image.new("RGBA", (4, 2), (20, 80, 160, 255))
    image.putpixel((0, 0), (255, 0, 0, 0))
    image.putpixel((3, 1), (250, 250, 250, 255))
    encoded = io.BytesIO()
    image.save(encoded, format="PNG")
    source_bytes = encoded.getvalue()
    recipe = {"operation":"relief", "template_id":"X06", "width_mm":120,
              "base_mm":1.2, "relief_mm":1.8, "resolution":96,
              "border_mm":6, "invert":True}

    with TestClient(create_app(tmp_path, TOKEN)) as client:
        source = upload(client, source_bytes)
        stl_hashes = []
        for _ in range(2):
            response = client.post("/v1/images/process?format=stl", headers=AUTH,
                                   json={"sha256":source,"recipe":recipe})
            job = wait_for(client, response.json()["id"])
            assert job["status"] == "completed", job["error"]
            result = job["result"]
            assert result["template"] == "X06" and result["format"] == "stl"
            assert result["limitations"] == [
                "The output is a grayscale diffuser panel, not an enclosure",
                "Light source, power supply, cable routing, and mounting hardware are not included",
                "Verify the panel in the intended enclosure and with the intended light source",
            ]
            stl_hashes.append(result["sha256"])
            check = client.post("/v1/jobs", headers=AUTH,
                                json={"operation":"inspect_print","sha256":result["sha256"]})
            report = wait_for(client, check.json()["id"])["result"]
            assert report["closed_consistent_edges"] and report["signed_volume_mm3"] > 0
            assert report["dimensions_mm"] == pytest.approx([120, 65.6842105263, 3])
            fit = result["fit_report"]
            assert {key:value for key,value in fit.items() if value is not None} == pytest.approx({
                "width_mm":120, "height_mm":65.6842105263,
                "image_width_mm":107.368421053, "image_height_mm":53.052631579,
                "perimeter_border_mm":6.315789474,
                "minimum_thickness_mm":1.2, "maximum_thickness_mm":3,
                "mounting_holes":0, "enclosure_depth_mm":0,
            })
            assert fit["mount_hole_diameter_mm"] is None
        assert stl_hashes[0] == stl_hashes[1]

        outputs = []
        for _ in range(2):
            response = client.post("/v1/images/process?format=3mf", headers=AUTH,
                                   json={"sha256":source,"recipe":recipe})
            job = wait_for(client, response.json()["id"], timeout_seconds=60)
            assert job["status"] == "completed", job["error"]
            result = job["result"]
            assert result["template"] == "X06" and result["format"] == "3mf"
            package_bytes = client.get("/v1/artifacts/" + result["sha256"], headers=AUTH).content
            with ZipFile(io.BytesIO(package_bytes)) as package:
                assert set(package.namelist()) == {"[Content_Types].xml", "_rels/.rels", "3D/3dmodel.model"}
                model = ET.fromstring(package.read("3D/3dmodel.model"))
                ns = {"m":"http://schemas.microsoft.com/3dmanufacturing/core/2015/02"}
                assert model.attrib["unit"] == "millimeter"
                assert len(model.findall(".//m:triangle", ns)) > 4
            outputs.append(result["sha256"])
        assert outputs[0] == outputs[1]
        assert client.get("/v1/artifacts/" + source, headers=AUTH).content == source_bytes

        for invalid in (
            {**recipe, "invert":False}, {**recipe, "width_mm":301},
            {**recipe, "base_mm":0.9}, {**recipe, "relief_mm":3.1},
            {**recipe, "resolution":31}, {**recipe, "border_mm":2},
            {**recipe, "border_mm":21}, {**recipe, "operation":"resize"},
        ):
            assert client.post("/v1/images/process", headers=AUTH,
                               json={"sha256":source,"recipe":invalid}).status_code == 422


def test_lightbox_mounting_holes_are_cut_through_border(tmp_path):
    import io
    from collections import Counter
    from xml.etree import ElementTree as ET
    from zipfile import ZipFile
    from PIL import Image
    image = Image.new("RGB", (8, 5), (60, 130, 190))
    encoded = io.BytesIO()
    image.save(encoded, format="PNG")
    recipe = {"operation":"relief","template_id":"X06","width_mm":120,
              "base_mm":1.2,"relief_mm":1.8,"resolution":96,"border_mm":6,
              "invert":True,"mounting_holes":True,"mount_hole_diameter_mm":2.4,
              "enclosure_depth_mm":15,"enclosure_wall_mm":2.4}
    with TestClient(create_app(tmp_path, TOKEN)) as client:
        source = upload(client, encoded.getvalue())
        response = client.post("/v1/images/process", headers=AUTH,
                               json={"sha256":source,"recipe":recipe})
        job = wait_for(client, response.json()["id"])
        assert job["status"] == "completed", job["error"]
        result = job["result"]
        assert result["fit_report"]["mounting_holes"] == 4
        assert result["fit_report"]["mount_hole_diameter_mm"] == 2.4
        assert result["fit_report"]["enclosure_depth_mm"] == 15
        assert result["fit_report"]["enclosure_wall_mm"] == 2.4
        assert "rear enclosure is generic" in result["limitations"][0].lower()
        check = client.post("/v1/jobs", headers=AUTH, json={
            "operation":"inspect_print","sha256":result["sha256"]})
        report = wait_for(client, check.json()["id"])["result"]
        assert report["closed_consistent_edges"] and report["signed_volume_mm3"] > 0
        assert report["dimensions_mm"][2] == pytest.approx(18)
        plain_response = client.post("/v1/images/process", headers=AUTH,
                                     json={"sha256":source,"recipe":{**recipe,"mounting_holes":False}})
        plain_job = wait_for(client, plain_response.json()["id"])
        plain_check = client.post("/v1/jobs", headers=AUTH, json={
            "operation":"inspect_print","sha256":plain_job["result"]["sha256"]})
        plain_report = wait_for(client, plain_check.json()["id"])["result"]
        assert report["signed_volume_mm3"] < plain_report["signed_volume_mm3"]

        package_response = client.post("/v1/images/process?format=3mf", headers=AUTH,
                                       json={"sha256":source,"recipe":recipe})
        package_job = wait_for(client, package_response.json()["id"])
        assert package_job["status"] == "completed", package_job["error"]
        package = client.get("/v1/artifacts/" + package_job["result"]["sha256"], headers=AUTH).content
        with ZipFile(io.BytesIO(package)) as archive:
            model = ET.fromstring(archive.read("3D/3dmodel.model"))
        ns = {"m":"http://schemas.microsoft.com/3dmanufacturing/core/2015/02"}
        vertices = model.findall(".//m:vertex", ns)
        faces = model.findall(".//m:triangle", ns)
        assert model.attrib["unit"] == "millimeter" and faces
        edge_counts = Counter()
        for face in faces:
            points = [int(face.attrib[key]) for key in ("v1", "v2", "v3")]
            assert max(points) < len(vertices)
            for first, second in zip(points, points[1:] + points[:1]):
                edge_counts[tuple(sorted((first, second)))] += 1
        assert all(count == 2 for count in edge_counts.values())
        assert client.get("/v1/artifacts/" + source, headers=AUTH).content == encoded.getvalue()


def test_lightbox_cable_exit_is_bounded_and_closed(tmp_path):
    import io
    from PIL import Image

    encoded = io.BytesIO()
    Image.new("RGB", (8, 5), (60, 130, 190)).save(encoded, format="PNG")
    base = {"operation":"relief", "template_id":"X06", "width_mm":120,
            "base_mm":1.2, "relief_mm":1.8, "resolution":64, "border_mm":6,
            "invert":True, "enclosure_depth_mm":15, "enclosure_wall_mm":2.4}
    with TestClient(create_app(tmp_path, TOKEN)) as client:
        source = upload(client, encoded.getvalue())
        results = []
        for recipe in (base, {**base, "cable_exit_width_mm":8, "cable_exit_height_mm":5}):
            response = client.post("/v1/images/process", headers=AUTH,
                                   json={"sha256":source, "recipe":recipe})
            job = wait_for(client, response.json()["id"])
            assert job["status"] == "completed", job["error"]
            result = job["result"]
            check = client.post("/v1/jobs", headers=AUTH, json={
                "operation":"inspect_print", "sha256":result["sha256"]})
            report = wait_for(client, check.json()["id"])["result"]
            assert report["closed_consistent_edges"] and report["signed_volume_mm3"] > 0
            results.append((result, report))
        assert results[1][0]["fit_report"]["cable_exit"] == {
            "side":"right", "width_mm":8, "height_mm":5}
        assert results[1][1]["dimensions_mm"] == pytest.approx(results[0][1]["dimensions_mm"])
        assert results[1][1]["signed_volume_mm3"] < results[0][1]["signed_volume_mm3"]
        for invalid in (
            {**base, "cable_exit_width_mm":8},
            {**base, "cable_exit_width_mm":1, "cable_exit_height_mm":5},
            {**base, "cable_exit_width_mm":8, "cable_exit_height_mm":20},
            {**base, "enclosure_depth_mm":0, "cable_exit_width_mm":8,
             "cable_exit_height_mm":5},
        ):
            response = client.post("/v1/images/process", headers=AUTH,
                                   json={"sha256":source, "recipe":invalid})
            assert response.status_code == 422
        assert client.get("/v1/artifacts/" + source, headers=AUTH).content == encoded.getvalue()


def test_lightbox_declared_strip_channel_is_bounded_and_closed(tmp_path):
    import io
    from xml.etree import ElementTree as ET
    from zipfile import ZipFile
    from PIL import Image

    encoded = io.BytesIO()
    Image.new("RGB", (8, 5), (70, 130, 180)).save(encoded, format="PNG")
    base = {"operation":"relief", "template_id":"X06", "width_mm":120,
            "base_mm":1.2, "relief_mm":1.8, "resolution":64, "border_mm":6,
            "invert":True, "enclosure_depth_mm":15, "enclosure_wall_mm":2.4}
    with TestClient(create_app(tmp_path, TOKEN)) as client:
        source = upload(client, encoded.getvalue())
        baseline_response = client.post("/v1/images/process", headers=AUTH,
                                        json={"sha256":source, "recipe":base})
        baseline = wait_for(client, baseline_response.json()["id"])
        assert baseline["status"] == "completed", baseline["error"]
        baseline_check = client.post("/v1/jobs", headers=AUTH, json={
            "operation":"inspect_print", "sha256":baseline["result"]["sha256"]})
        baseline_report = wait_for(client, baseline_check.json()["id"])["result"]

        recipe = {**base, "light_strip_width_mm":8, "light_strip_thickness_mm":1}
        response = client.post("/v1/images/process", headers=AUTH,
                               json={"sha256":source, "recipe":recipe})
        job = wait_for(client, response.json()["id"])
        assert job["status"] == "completed", job["error"]
        result = job["result"]
        channel = result["fit_report"]["light_strip_channel"]
        assert channel["orientation"] == "horizontal"
        assert {key:value for key,value in channel.items() if key != "orientation"} == pytest.approx({
            "strip_width_mm":8, "strip_thickness_mm":1,
            "channel_width_mm":8.6, "channel_depth_mm":1.4,
            "channel_length_mm":113.2, "remaining_floor_mm":1.0,
        })
        check = client.post("/v1/jobs", headers=AUTH, json={
            "operation":"inspect_print", "sha256":result["sha256"]})
        report = wait_for(client, check.json()["id"])["result"]
        assert report["closed_consistent_edges"] and report["manifold_valid"]
        assert report["dimensions_mm"] == pytest.approx(baseline_report["dimensions_mm"])
        assert report["signed_volume_mm3"] < baseline_report["signed_volume_mm3"]
        assert any("light-strip channel" in item for item in result["limitations"])

        package_response = client.post("/v1/images/process?format=3mf", headers=AUTH,
                                       json={"sha256":source, "recipe":recipe})
        package_job = wait_for(client, package_response.json()["id"])
        assert package_job["status"] == "completed", package_job["error"]
        assert package_job["result"]["format"] == "3mf"
        package = client.get("/v1/artifacts/" + package_job["result"]["sha256"], headers=AUTH).content
        with ZipFile(io.BytesIO(package)) as archive:
            assert set(archive.namelist()) == {
                "[Content_Types].xml", "_rels/.rels", "3D/3dmodel.model"}
            model = ET.fromstring(archive.read("3D/3dmodel.model"))
        ns = {"m":"http://schemas.microsoft.com/3dmanufacturing/core/2015/02"}
        assert model.attrib["unit"] == "millimeter"
        assert model.findall(".//m:vertex", ns) and model.findall(".//m:triangle", ns)

        for invalid in (
            {**base, "light_strip_width_mm":8},
            {**base, "enclosure_depth_mm":0, "light_strip_width_mm":8,
             "light_strip_thickness_mm":1},
            {**base, "enclosure_wall_mm":2, "light_strip_width_mm":8,
             "light_strip_thickness_mm":1},
        ):
            rejected = client.post("/v1/images/process", headers=AUTH,
                                   json={"sha256":source, "recipe":invalid})
            assert rejected.status_code == 422
        assert client.get("/v1/artifacts/" + source, headers=AUTH).content == encoded.getvalue()


def test_lightbox_service_access_is_bounded_and_preserves_closed_mesh(tmp_path):
    import io
    from zipfile import ZipFile
    from PIL import Image

    encoded = io.BytesIO()
    Image.new("RGB", (8, 5), (100, 145, 200)).save(encoded, format="PNG")
    base = {"operation":"relief", "template_id":"X06", "width_mm":120,
            "base_mm":1.2, "relief_mm":1.8, "resolution":64, "border_mm":6,
            "invert":True, "enclosure_depth_mm":15, "enclosure_wall_mm":2.4}
    recipe = {**base, "service_access_width_mm":24,
              "service_access_height_mm":8}
    with TestClient(create_app(tmp_path, TOKEN)) as client:
        source = upload(client, encoded.getvalue())
        baseline_response = client.post("/v1/images/process", headers=AUTH,
                                        json={"sha256":source, "recipe":base})
        baseline = wait_for(client, baseline_response.json()["id"])
        assert baseline["status"] == "completed", baseline["error"]
        baseline_check = client.post("/v1/jobs", headers=AUTH, json={
            "operation":"inspect_print", "sha256":baseline["result"]["sha256"]})
        baseline_report = wait_for(client, baseline_check.json()["id"])["result"]

        response = client.post("/v1/images/process", headers=AUTH,
                               json={"sha256":source, "recipe":recipe})
        job = wait_for(client, response.json()["id"])
        assert job["status"] == "completed", job["error"]
        result = job["result"]
        assert result["fit_report"]["service_access"] == {
            "side":"left", "width_mm":24, "height_mm":8,
            "cover_included":False,
        }
        assert any("service opening has no cover" in item
                   for item in result["limitations"])

        check = client.post("/v1/jobs", headers=AUTH, json={
            "operation":"inspect_print", "sha256":result["sha256"]})
        report = wait_for(client, check.json()["id"])["result"]
        assert report["closed_consistent_edges"] and report["manifold_valid"]
        assert report["dimensions_mm"][0] == pytest.approx(120, abs=0.02)
        assert report["signed_volume_mm3"] < baseline_report["signed_volume_mm3"]

        package_response = client.post("/v1/images/process?format=3mf", headers=AUTH,
                                       json={"sha256":source, "recipe":recipe})
        package_job = wait_for(client, package_response.json()["id"])
        assert package_job["status"] == "completed", package_job["error"]
        assert package_job["result"]["format"] == "3mf"
        package = client.get("/v1/artifacts/" + package_job["result"]["sha256"],
                             headers=AUTH).content
        with ZipFile(io.BytesIO(package)) as archive:
            assert "3D/3dmodel.model" in archive.namelist()
            assert b'unit="millimeter"' in archive.read("3D/3dmodel.model")

        for invalid in (
            {**base, "service_access_width_mm":24},
            {**base, "service_access_width_mm":24,
             "service_access_height_mm":8, "enclosure_depth_mm":0},
            {**base, "service_access_width_mm":8,
             "service_access_height_mm":8},
            {**base, "service_access_width_mm":24,
             "service_access_height_mm":12},
        ):
            rejected = client.post("/v1/images/process", headers=AUTH,
                                   json={"sha256":source, "recipe":invalid})
            assert rejected.status_code == 422

        too_wide = {**base, "service_access_width_mm":80,
                    "service_access_height_mm":8}
        oversized_response = client.post("/v1/images/process", headers=AUTH,
                                         json={"sha256":source, "recipe":too_wide})
        oversized = wait_for(client, oversized_response.json()["id"])
        assert oversized["status"] == "failed"
        assert "does not leave a bounded margin" in oversized["error"]
        assert oversized["result"] is None
        assert client.get("/v1/artifacts/" + source, headers=AUTH).content == encoded.getvalue()


def test_lightbox_large_source_has_bounded_mesh_size(tmp_path):
    import io
    from PIL import Image

    encoded = io.BytesIO()
    Image.new("L", (2048, 2048), 127).save(encoded, format="PNG")
    with TestClient(create_app(tmp_path, TOKEN)) as client:
        source = upload(client, encoded.getvalue())
        response = client.post("/v1/images/process", headers=AUTH,
                               json={"sha256":source,"recipe":{
                                   "operation":"relief", "template_id":"X06", "width_mm":120,
                                   "base_mm":1.2, "relief_mm":1.8, "resolution":96,
                                   "border_mm":6, "invert":True,
                               }})
        job = wait_for(client, response.json()["id"])
        assert job["status"] == "completed", job["error"]
        assert job["result"]["triangles"] < 40_000
        assert client.get("/v1/artifacts/" + source, headers=AUTH).content == encoded.getvalue()


def test_cancelled_lightbox_processing_leaves_no_partial_artifact(tmp_path, monkeypatch):
    import io
    import meshory.image_tools as image_tools
    from PIL import Image

    entered = threading.Event()

    def wait_for_cancellation(image, destination, recipe, progress, cancelled):
        entered.set()
        deadline = time.monotonic() + 5
        while time.monotonic() < deadline and not cancelled():
            time.sleep(0.01)
        if cancelled():
            raise Cancelled()
        raise AssertionError("Cancellation was not received")

    monkeypatch.setattr(image_tools, "lightbox_panel", wait_for_cancellation)
    encoded = io.BytesIO()
    Image.new("L", (8, 4), 128).save(encoded, format="PNG")
    with TestClient(create_app(tmp_path, TOKEN)) as client:
        source = upload(client, encoded.getvalue())
        response = client.post("/v1/images/process", headers=AUTH, json={"sha256":source,"recipe":{
            "operation":"relief", "template_id":"X06", "width_mm":120,
            "base_mm":1.2, "relief_mm":1.8, "resolution":96,
            "border_mm":6, "invert":True, "enclosure_depth_mm":15,
            "enclosure_wall_mm":2.4, "service_access_width_mm":24,
            "service_access_height_mm":8,
        }})
        assert response.status_code == 201
        assert entered.wait(5)
        job_id = response.json()["id"]
        assert client.post(f"/v1/jobs/{job_id}/cancel", headers=AUTH).status_code == 200
        assert wait_for(client, job_id)["status"] == "cancelled"
        artifact_files = list((tmp_path / "artifacts").iterdir())
        assert [path.name for path in artifact_files] == [source]


def test_cookie_cutter_has_closed_tapered_wall_and_accepts_concave_outline(tmp_path):
    with TestClient(create_app(tmp_path, TOKEN)) as client:
        square = upload(client, b'<svg><polygon points="0,0 10,0 10,10 0,10"/></svg>')
        recipe = {"sha256":square, "width_mm":30, "height_mm":15, "wall_mm":1.5, "tip_mm":0.5}
        response = client.post("/v1/print/cookie-cutter", headers=AUTH, json=recipe)
        job = wait_for(client, response.json()["id"])
        assert job["status"] == "completed" and job["result"]["template"] == "P31"
        check = client.post("/v1/jobs", headers=AUTH, json={"operation":"inspect_print", "sha256":job["result"]["sha256"]})
        report = wait_for(client, check.json()["id"])["result"]
        assert report["closed_consistent_edges"] and report["signed_volume_mm3"] > 0
        assert report["dimensions_mm"] == pytest.approx([33,33,15])
        recipe["tip_mm"] = 2
        assert client.post("/v1/print/cookie-cutter", headers=AUTH, json=recipe).status_code == 422
        recipe["tip_mm"] = 0.5
        recipe["sha256"] = upload(client, b'<svg><polygon points="0,0 10,0 10,4 4,4 4,10 0,10"/></svg>')
        response = client.post("/v1/print/cookie-cutter", headers=AUTH, json=recipe)
        concave = wait_for(client, response.json()["id"])
        assert concave["status"] == "completed", concave["error"]
        assert concave["result"]["contours"] == 1
        check = client.post("/v1/jobs", headers=AUTH, json={"operation":"inspect_print", "sha256":concave["result"]["sha256"]})
        report = wait_for(client, check.json()["id"])["result"]
        assert report["closed_consistent_edges"] and report["signed_volume_mm3"] > 0


def test_cookie_cutter_supports_nested_contours_and_exports_3mf(tmp_path):
    import io
    from zipfile import ZipFile
    from xml.etree import ElementTree as ET

    source_svg = b'<svg><polygon points="0,0 20,0 20,20 0,20"/><polygon points="5,5 15,5 15,15 5,15"/></svg>'
    with TestClient(create_app(tmp_path, TOKEN)) as client:
        source = upload(client, source_svg)
        response = client.post("/v1/print/cookie-cutter?format=3mf", headers=AUTH, json={
            "sha256":source,"width_mm":40,"height_mm":12,"wall_mm":1.2,"tip_mm":0.4,
        })
        job = wait_for(client, response.json()["id"])
        assert job["status"] == "completed", job["error"]
        assert job["result"]["format"] == "3mf" and job["result"]["contours"] == 2
        assert job["result"]["closed_manifold_output"]
        data = client.get("/v1/artifacts/" + job["result"]["sha256"], headers=AUTH).content
        with ZipFile(io.BytesIO(data)) as package:
            assert "3D/3dmodel.model" in package.namelist()
            model = ET.fromstring(package.read("3D/3dmodel.model"))
        ns = {"m":"http://schemas.microsoft.com/3dmanufacturing/core/2015/02"}
        vertices = [(float(node.attrib["x"]), float(node.attrib["y"]), float(node.attrib["z"]))
                    for node in model.findall(".//m:vertex", ns)]
        faces = [tuple(int(node.attrib[key]) for key in ("v1", "v2", "v3"))
                 for node in model.findall(".//m:triangle", ns)]
        edges = {}
        volume = 0.0
        for face in faces:
            a, b, c = (vertices[index] for index in face)
            for first, second in zip(face, face[1:] + face[:1]):
                edge = tuple(sorted((first, second)))
                edges[edge] = edges.get(edge, 0) + 1
            volume += (a[0] * (b[1] * c[2] - b[2] * c[1])
                       + a[1] * (b[2] * c[0] - b[0] * c[2])
                       + a[2] * (b[0] * c[1] - b[1] * c[0])) / 6
        assert faces and all(count == 2 for count in edges.values()) and volume > 0
        assert client.get("/v1/artifacts/" + source, headers=AUTH).content == source_svg


def test_single_material_3mf_exports_are_closed_and_reproducible(tmp_path):
    import io
    from xml.etree import ElementTree as ET
    from zipfile import ZipFile
    from PIL import Image

    def check_package(client, response):
        assert response.status_code == 201
        job = wait_for(client, response.json()["id"])
        assert job["status"] == "completed", job["error"]
        assert job["result"]["format"] == "3mf"
        data = client.get("/v1/artifacts/" + job["result"]["sha256"], headers=AUTH).content
        with ZipFile(io.BytesIO(data)) as package:
            assert set(package.namelist()) == {"[Content_Types].xml", "_rels/.rels", "3D/3dmodel.model"}
            model = ET.fromstring(package.read("3D/3dmodel.model"))
            ns = {"m":"http://schemas.microsoft.com/3dmanufacturing/core/2015/02"}
            vertices = model.findall(".//m:vertex", ns)
            triangles = model.findall(".//m:triangle", ns)
            assert model.attrib["unit"] == "millimeter" and len(triangles) >= 4
            edges = {}
            for triangle in triangles:
                face = [int(triangle.attrib[k]) for k in ("v1","v2","v3")]
                assert len(set(face)) == 3 and max(face) < len(vertices)
                for a,b in zip(face, face[1:] + face[:1]):
                    edge = tuple(sorted((a,b)))
                    edges[edge] = edges.get(edge,0) + (1 if a < b else -1)
            assert all(winding == 0 for winding in edges.values())
        return job["result"]["sha256"]

    with TestClient(create_app(tmp_path, TOKEN)) as client:
        recipe = {"shape":"phone_stand","width":80,"depth":100,"height":35,"slot":12,
                  "base":4,"wall":4,"lip":8,"tilt":15}
        hashes = [check_package(client, client.post("/v1/print/primitives?format=3mf", headers=AUTH, json=recipe))
                  for _ in range(2)]
        assert hashes[0] == hashes[1]
        coaster = {"shape":"coaster", "diameter":100, "height":4, "rim_height":1.2, "rim_width":2.5}
        check_package(client, client.post("/v1/print/primitives?format=3mf", headers=AUTH, json=coaster))
        convex_svg = upload(client, b'<svg><polygon points="0,0 10,0 10,10 0,10"/></svg>')
        check_package(client, client.post("/v1/print/cookie-cutter?format=3mf", headers=AUTH,
                                          json={"sha256":convex_svg,"width_mm":30,"height_mm":15,"wall_mm":1.5,"tip_mm":0.5}))
        stencil_svg = upload(client, b'<svg><polygon points="0,0 10,0 10,4 4,4 4,10 0,10"/></svg>')
        check_package(client, client.post("/v1/print/svg?format=3mf", headers=AUTH,
                                          json={"sha256":stencil_svg,"width_mm":20,"height_mm":3}))
        image = io.BytesIO()
        Image.new("L", (2,2), 128).save(image, format="PNG")
        source = upload(client, image.getvalue())
        check_package(client, client.post("/v1/images/process?format=3mf", headers=AUTH,
                                          json={"sha256":source,"recipe":{"operation":"relief","resolution":4}}))
        assert client.post("/v1/images/process?format=3mf", headers=AUTH,
                           json={"sha256":source,"recipe":{"operation":"resize"}}).status_code == 422
        assert client.post("/v1/print/primitives?format=invalid", headers=AUTH, json=recipe).status_code == 422


def test_3mf_conversion_rejects_open_and_cancelled_meshes(tmp_path):
    from meshory.print_3mf import stl_to_3mf

    source = tmp_path / "open.stl"
    source.write_bytes(stl())
    with pytest.raises(ValueError, match="closed"):
        stl_to_3mf(source, tmp_path / "open.3mf", lambda _: None, lambda: False)
    with pytest.raises(Cancelled):
        stl_to_3mf(source, tmp_path / "cancelled.3mf", lambda _: None, lambda: True)


def test_keychain_has_offset_hole_and_closed_geometry(tmp_path):
    with TestClient(create_app(tmp_path, TOKEN)) as client:
        recipe = {"shape":"keychain","width":35,"depth":18,"height":3,"hole_diameter":4,"edge":2}
        for format in ("stl", "3mf"):
            response = client.post("/v1/print/primitives?format=" + format, headers=AUTH, json=recipe)
            job = wait_for(client, response.json()["id"])
            assert job["status"] == "completed", job["error"]
            assert job["result"]["template"] == "X02"
            assert job["result"]["format"] == format
            if format == "stl":
                check = client.post("/v1/jobs", headers=AUTH,
                                    json={"operation":"inspect_print","sha256":job["result"]["sha256"]})
                report = wait_for(client, check.json()["id"])["result"]
                assert report["closed_consistent_edges"] and report["signed_volume_mm3"] > 0
                assert report["dimensions_mm"] == pytest.approx([35,18,3])
        recipe["edge"] = 8
        assert client.post("/v1/print/primitives", headers=AUTH, json=recipe).status_code == 422


def test_keychain_and_coaster_reuse_manifold_text_overlay(tmp_path):
    with TestClient(create_app(tmp_path, TOKEN)) as client:
        recipes = [
            {"shape":"keychain", "width":50, "depth":20, "height":3,
             "hole_diameter":4, "edge":2, "text":"A7", "text_height":0.8,
             "font":"ibm_plex_sans_medium"},
            {"shape":"coaster", "diameter":70, "height":4, "rim_height":1,
             "rim_width":2.5, "text":"A7", "text_height":0.8,
             "font":"ibm_plex_sans_medium"},
        ]
        for base in recipes:
            for style in ("raised", "recessed"):
                recipe = {**base, "text_style":style}
                response = client.post("/v1/print/primitives", headers=AUTH, json=recipe)
                job = wait_for(client, response.json()["id"])
                assert job["status"] == "completed", job["error"]
                overlay = job["result"]["text_overlay"]
                assert overlay["text"] == "A7"
                assert overlay["font_id"] == recipe["font"]
                assert overlay["font_license"] == "SIL Open Font License 1.1"
                if style == "raised":
                    assert overlay["manifold_union"] is True
                    assert overlay["raised_height_mm"] == recipe["text_height"]
                else:
                    assert overlay["manifold_difference"] is True
                    assert overlay["cut_depth_mm"] == recipe["text_height"]
                check = client.post("/v1/jobs", headers=AUTH, json={
                    "operation":"inspect_print", "sha256":job["result"]["sha256"]})
                report = wait_for(client, check.json()["id"])["result"]
                assert report["closed_consistent_edges"]
                assert report["signed_volume_mm3"] > 0
                package = client.post("/v1/print/primitives?format=3mf", headers=AUTH, json=recipe)
                package_job = wait_for(client, package.json()["id"])
                assert package_job["status"] == "completed", package_job["error"]
                assert package_job["result"]["format"] == "3mf"
                assert client.get("/v1/artifacts/" + package_job["result"]["sha256"],
                                  headers=AUTH).content.startswith(b"PK")
        for recipe in recipes:
            without_text = {key:value for key,value in recipe.items()
                            if key not in {"text", "text_height", "font"}}
            assert client.post("/v1/print/primitives", headers=AUTH,
                               json={**without_text, "text_style":"recessed"}).status_code == 422


def test_coaster_composes_bounded_image_relief_and_preserves_source(tmp_path):
    artwork = Image.new("L", (48, 32))
    for y in range(artwork.height):
        for x in range(artwork.width):
            artwork.putpixel((x, y), (x * 5 + y * 3) % 256)
    source = io.BytesIO()
    artwork.save(source, format="PNG")
    image_bytes = source.getvalue()
    digest = hashlib.sha256(image_bytes).hexdigest()
    with TestClient(create_app(tmp_path, TOKEN)) as client:
        assert upload(client, image_bytes) == digest
        recipe = {"shape":"coaster", "diameter":80, "height":4,
                  "rim_height":1.2, "rim_width":3, "image_sha256":digest,
                  "art_relief":1.2}
        for output_format in ("stl", "3mf"):
            response = client.post(f"/v1/print/primitives?format={output_format}",
                                   headers=AUTH, json=recipe)
            job = wait_for(client, response.json()["id"], timeout_seconds=120)
            assert job["status"] == "completed", job["error"]
            art = job["result"]["fit_report"]["artwork"]
            assert art["image_sha256"] == digest
            assert art["manifold_union"] and art["relief_mm"] == pytest.approx(1.2)
            assert art["width_mm"] < 2 * (40 - 3 - 2)
            assert art["depth_mm"] < 2 * (40 - 3 - 2)
            assert client.get("/v1/artifacts/" + digest, headers=AUTH).content == image_bytes
            if output_format == "stl":
                check = client.post("/v1/jobs", headers=AUTH, json={
                    "operation":"inspect_print", "sha256":job["result"]["sha256"]})
                report = wait_for(client, check.json()["id"], timeout_seconds=120)["result"]
                assert report["closed_consistent_edges"] and report["signed_volume_mm3"] > 0
            else:
                assert client.get("/v1/artifacts/" + job["result"]["sha256"],
                                  headers=AUTH).content.startswith(b"PK")
        assert client.post("/v1/print/primitives", headers=AUTH,
                           json={**recipe, "image_sha256":"0" * 64}).status_code == 404


def test_p22_token_supports_image_relief_or_licensed_inscription(tmp_path):
    artwork = Image.new("RGB", (48, 32), (245, 245, 245))
    ImageDraw.Draw(artwork).ellipse((8, 4, 40, 28), fill=(20, 20, 20))
    source = io.BytesIO()
    artwork.save(source, format="PNG")
    image_bytes = source.getvalue()
    digest = hashlib.sha256(image_bytes).hexdigest()
    with TestClient(create_app(tmp_path, TOKEN)) as client:
        assert upload(client, image_bytes) == digest
        image_recipe = {"shape":"token", "diameter":50, "height":3,
                        "rim_height":0.6, "rim_width":1.5,
                        "image_sha256":digest, "art_relief":1.2}
        assert client.post("/v1/print/primitives", headers=AUTH,
                           json={"shape":"token", "diameter":50, "height":3,
                                 "rim_height":0.6, "rim_width":1.5}).status_code == 422
        assert client.post("/v1/print/primitives", headers=AUTH,
                           json={**image_recipe, "text":"Goblin"}).status_code == 422

        response = client.post("/v1/print/primitives?format=stl", headers=AUTH,
                               json=image_recipe)
        job = wait_for(client, response.json()["id"], timeout_seconds=120)
        assert job["status"] == "completed", job["error"]
        assert job["result"]["template"] == "P22"
        assert job["result"]["fit_report"]["design_kind"] == "image_relief"
        assert job["result"]["fit_report"]["artwork"]["manifold_union"]
        assert job["result"]["dimensions_mm"][0:2] == pytest.approx([50, 50], abs=0.1)
        inspected = client.post("/v1/jobs", headers=AUTH, json={
            "operation":"inspect_print", "sha256":job["result"]["sha256"]})
        topology = wait_for(client, inspected.json()["id"], timeout_seconds=120)["result"]
        assert topology["closed_consistent_edges"] and topology["signed_volume_mm3"] > 0
        assert client.get("/v1/artifacts/" + digest, headers=AUTH).content == image_bytes

        text_job_response = client.post("/v1/print/primitives?format=3mf", headers=AUTH,
            json={"shape":"token", "diameter":45, "height":3,
                  "rim_height":0.6, "rim_width":1.5, "text":"Goblin"})
        text_job = wait_for(client, text_job_response.json()["id"], timeout_seconds=120)
        assert text_job["status"] == "completed", text_job["error"]
        text_report = text_job["result"]["fit_report"]
        assert text_report["design_kind"] == "licensed_font_inscription"
        assert text_report["font_id"] == "aileron_regular"
        assert client.get("/v1/artifacts/" + text_job["result"]["sha256"],
                          headers=AUTH).content.startswith(b"PK")


def test_keychain_composes_bounded_logo_relief_away_from_attachment_hole(tmp_path):
    artwork = Image.new("RGB", (48, 32), (255, 255, 255))
    ImageDraw.Draw(artwork).ellipse((7, 5, 41, 27), fill=(20, 20, 20))
    source = io.BytesIO()
    artwork.save(source, format="PNG")
    image_bytes = source.getvalue()
    digest = hashlib.sha256(image_bytes).hexdigest()
    with TestClient(create_app(tmp_path, TOKEN)) as client:
        assert upload(client, image_bytes) == digest
        recipe = {"shape":"keychain", "width":50, "depth":20, "height":3,
                  "hole_diameter":4, "edge":2, "image_sha256":digest,
                  "art_relief":1.1}
        response = client.post("/v1/print/primitives", headers=AUTH, json=recipe)
        job = wait_for(client, response.json()["id"], timeout_seconds=120)
        assert job["status"] == "completed", job["error"]
        art = job["result"]["fit_report"]["artwork"]
        assert art["image_sha256"] == digest
        assert art["manifold_union"] and art["relief_mm"] == pytest.approx(1.1)
        assert art["center_x_mm"] == pytest.approx(3)
        check = client.post("/v1/jobs", headers=AUTH, json={
            "operation":"inspect_print", "sha256":job["result"]["sha256"]})
        report = wait_for(client, check.json()["id"], timeout_seconds=120)["result"]
        assert report["closed_consistent_edges"] and report["signed_volume_mm3"] > 0
        package = client.post("/v1/print/primitives?format=3mf", headers=AUTH, json=recipe)
        package_job = wait_for(client, package.json()["id"], timeout_seconds=120)
        assert package_job["status"] == "completed", package_job["error"]
        assert client.get("/v1/artifacts/" + package_job["result"]["sha256"],
                          headers=AUTH).content.startswith(b"PK")
        assert client.get("/v1/artifacts/" + digest, headers=AUTH).content == image_bytes
        assert client.post("/v1/print/primitives", headers=AUTH,
                           json={**recipe, "text":"A7"}).status_code == 422
        assert client.post("/v1/print/primitives", headers=AUTH, json={
            **recipe, "width":15, "hole_diameter":6, "edge":4}).status_code == 422


def test_spacer_reports_bore_clearance_and_rejects_thin_walls(tmp_path):
    with TestClient(create_app(tmp_path, TOKEN)) as client:
        recipe = {"shape":"spacer","outer_diameter":12,"nominal_bore":6,"clearance":0.2,"height":8}
        response = client.post("/v1/print/primitives", headers=AUTH, json=recipe)
        job = wait_for(client, response.json()["id"])
        assert job["status"] == "completed", job["error"]
        assert job["result"]["template"] == "X10"
        fit = job["result"]["fit_report"]
        assert {key:value for key,value in fit.items()
                if key not in ("flange_diameter_mm", "fit_check", "overall_envelope_mm")} == pytest.approx({
            "outer_diameter_mm":12,
            "nominal_bore_mm":6,
            "bore_diameter_mm":6.2,"radial_wall_mm":2.9,"diametral_clearance_mm":0.2,
            "flange_height_mm":0,"overall_height_mm":8})
        assert fit["flange_diameter_mm"] is None
        assert fit["fit_check"] == "dimension_only"
        assert fit["overall_envelope_mm"] == pytest.approx([12,12,8])
        assert job["result"]["dimensions_mm"] == pytest.approx([12,12,8])
        response = client.post("/v1/print/primitives", headers=AUTH, json=recipe)
        job = wait_for(client, response.json()["id"])
        check = client.post("/v1/jobs", headers=AUTH, json={"operation":"inspect_print",
                            "sha256":job["result"]["sha256"]})
        report = wait_for(client, check.json()["id"])["result"]
        assert report["closed_consistent_edges"] and report["signed_volume_mm3"] > 0
        assert report["dimensions_mm"] == pytest.approx([12,12,8])
        recipe["outer_diameter"] = 7
        assert client.post("/v1/print/primitives", headers=AUTH, json=recipe).status_code == 422


def test_spacer_optional_flange_is_fused_and_reports_fit_envelope(tmp_path):
    import io
    from xml.etree import ElementTree as ET
    from zipfile import ZipFile

    with TestClient(create_app(tmp_path, TOKEN)) as client:
        recipe = {"shape":"spacer","outer_diameter":12,"nominal_bore":6,
                  "clearance":0.2,"height":8,"flange_diameter":24,"flange_height":2}
        response = client.post("/v1/print/primitives", headers=AUTH, json=recipe)
        job = wait_for(client, response.json()["id"])
        assert job["status"] == "completed", job["error"]
        fit = job["result"]["fit_report"]
        assert {key:value for key,value in fit.items()
                if key not in ("fit_check", "overall_envelope_mm")} == pytest.approx({
            "outer_diameter_mm":12,
            "nominal_bore_mm":6,
            "bore_diameter_mm":6.2,"radial_wall_mm":2.9,"diametral_clearance_mm":0.2,
            "flange_diameter_mm":24,"flange_height_mm":2,"overall_height_mm":10})
        assert fit["fit_check"] == "dimension_only"
        assert fit["overall_envelope_mm"] == pytest.approx([24,24,10])
        assert job["result"]["dimensions_mm"] == pytest.approx([24,24,10])
        check = client.post("/v1/jobs", headers=AUTH, json={
            "operation":"inspect_print","sha256":job["result"]["sha256"]})
        report = wait_for(client, check.json()["id"])["result"]
        assert report["closed_consistent_edges"] and report["signed_volume_mm3"] > 0
        assert report["dimensions_mm"] == pytest.approx([24,24,10])
        assert client.post("/v1/print/primitives", headers=AUTH,
                           json={**recipe,"flange_diameter":13}).status_code == 422
        package_response = client.post("/v1/print/primitives?format=3mf", headers=AUTH,
                                       json=recipe)
        package_job = wait_for(client, package_response.json()["id"], timeout_seconds=60)
        assert package_job["status"] == "completed", package_job["error"]
        assert package_job["result"]["format"] == "3mf"
        assert package_job["result"]["fit_report"]["overall_envelope_mm"] == pytest.approx([24,24,10])
        package = client.get("/v1/artifacts/" + package_job["result"]["sha256"], headers=AUTH).content
        with ZipFile(io.BytesIO(package)) as archive:
            assert set(archive.namelist()) == {
                "[Content_Types].xml", "_rels/.rels", "3D/3dmodel.model"}
            model = ET.fromstring(archive.read("3D/3dmodel.model"))
        namespace = {"m":"http://schemas.microsoft.com/3dmanufacturing/core/2015/02"}
        assert model.attrib["unit"] == "millimeter"
        vertices = model.findall(".//m:vertex", namespace)
        bounds = [max(float(vertex.attrib[axis]) for vertex in vertices)
                  - min(float(vertex.attrib[axis]) for vertex in vertices)
                  for axis in ("x", "y", "z")]
        assert bounds == pytest.approx([24,24,10])


def test_svg_spacer_profile_is_bounded_closed_and_preserved(tmp_path):
    import io
    from xml.etree import ElementTree as ET
    from zipfile import ZipFile

    svg_bytes = (b'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 120 80">'
                 b'<rect x="0" y="0" width="120" height="80"/>'
                 b'<circle cx="15" cy="40" r="10"/><circle cx="45" cy="40" r="10"/>'
                 b'<circle cx="75" cy="40" r="10"/><circle cx="105" cy="40" r="10"/></svg>')
    with TestClient(create_app(tmp_path, TOKEN)) as client:
        digest = upload(client, svg_bytes)
        recipe = {"shape":"spacer", "outer_diameter":36, "nominal_bore":5.8,
                  "clearance":0.2, "height":8, "profile_svg_sha256":digest}
        response = client.post("/v1/print/primitives", headers=AUTH, json=recipe)
        job = wait_for(client, response.json()["id"])
        assert job["status"] == "completed", job["error"]
        result = job["result"]
        assert result["template"] == "X10" and result["closed_manifold_output"]
        assert result["dimensions_mm"] == pytest.approx([36,24,8])
        fit = result["fit_report"]
        assert fit["profile_svg_sha256"] == digest
        assert fit["profile_width_mm"] == pytest.approx(36)
        assert fit["profile_depth_mm"] == pytest.approx(24)
        assert fit["target_bore_diameter_mm"] == pytest.approx(6)
        assert fit["bore_diameter_mm"] == pytest.approx(6, abs=0.03)
        assert fit["bore_count"] == 4
        assert len(fit["bore_diameters_mm"]) == len(fit["bore_centers_mm"]) == 4
        assert sorted(center[0] for center in fit["bore_centers_mm"]) == pytest.approx(
            [4.5, 13.5, 22.5, 31.5])
        assert fit["radial_wall_mm"] == pytest.approx(1.5, abs=0.04)
        assert fit["overall_envelope_mm"] == pytest.approx([36,24,8])
        check = client.post("/v1/jobs", headers=AUTH, json={
            "operation":"inspect_print", "sha256":result["sha256"]})
        report = wait_for(client, check.json()["id"])["result"]
        assert report["closed_consistent_edges"] and report["signed_volume_mm3"] > 0
        assert report["dimensions_mm"] == pytest.approx([36,24,8])

        package_response = client.post("/v1/print/primitives?format=3mf",
                                       headers=AUTH, json=recipe)
        package_job = wait_for(client, package_response.json()["id"])
        assert package_job["status"] == "completed", package_job["error"]
        package = client.get("/v1/artifacts/" + package_job["result"]["sha256"],
                             headers=AUTH).content
        with ZipFile(io.BytesIO(package)) as archive:
            model = ET.fromstring(archive.read("3D/3dmodel.model"))
        namespace = {"m":"http://schemas.microsoft.com/3dmanufacturing/core/2015/02"}
        vertices = model.findall(".//m:vertex", namespace)
        bounds = [max(float(vertex.attrib[axis]) for vertex in vertices)
                  - min(float(vertex.attrib[axis]) for vertex in vertices)
                  for axis in ("x", "y", "z")]
        assert model.attrib["unit"] == "millimeter"
        assert bounds == pytest.approx([36,24,8])
        assert client.get("/v1/artifacts/" + digest, headers=AUTH).content == svg_bytes


def test_step_spacer_profile_uses_optional_occt_engine_and_reports_unchecked_bore(tmp_path):
    from meshory.step_spacer import step_import_status

    if not step_import_status()["available"]:
        pytest.skip("optional Node.js/occt-import-js STEP engine is unavailable")
    fixture = Path(__file__).resolve().parents[2] / "node_modules" / "occt-import-js" / "test" / "testfiles" / "simple-basic-cube" / "cube.stp"
    if not fixture.is_file():
        pytest.skip("locked occt-import-js STEP fixture is unavailable")
    source = fixture.read_bytes()
    with TestClient(create_app(tmp_path, TOKEN)) as client:
        assert client.get("/v1/health", headers=AUTH).json()["step_import_available"] is True
        digest = upload(client, source)
        recipe = {"shape":"spacer", "outer_diameter":24, "nominal_bore":6,
                  "clearance":0.2, "height":10, "profile_step_sha256":digest}
        response = client.post("/v1/print/primitives?format=3mf", headers=AUTH, json=recipe)
        assert response.status_code == 201, response.text
        job = wait_for(client, response.json()["id"], timeout_seconds=150)
        assert job["status"] == "completed", job.get("error")
        result = job["result"]
        assert result["template"] == "X10" and result["closed_manifold_output"]
        assert result["dimensions_mm"] == pytest.approx([24, 24, 10], abs=0.05)
        fit = result["fit_report"]
        assert fit["profile_step_sha256"] == digest
        assert fit["source_format"] == "step"
        assert fit["bore_check"] == "not_measured_from_step_tessellation"
        assert fit["bore_diameter_mm"] is None and fit["radial_wall_mm"] is None
        package = client.get("/v1/artifacts/" + result["sha256"], headers=AUTH).content
        assert package.startswith(b"PK")
        assert client.get("/v1/artifacts/" + digest, headers=AUTH).content == source


def test_step_spacer_measures_a_single_circular_bore_across_z_sections(tmp_path):
    from meshory.step_spacer import step_import_status

    if not step_import_status()["available"]:
        pytest.skip("optional Node.js/occt-import-js STEP engine is unavailable")
    fixture = Path(__file__).resolve().parents[2] / "node_modules" / "occt-import-js" / "test" / "testfiles" / "cax-if" / "sg1-c5-214.stp"
    if not fixture.is_file():
        pytest.skip("locked occt-import-js circular-bore STEP fixture is unavailable")
    source = fixture.read_bytes()
    with TestClient(create_app(tmp_path, TOKEN)) as client:
        digest = upload(client, source)
        recipe = {"shape":"spacer", "outer_diameter":80, "nominal_bore":20.76,
                  "clearance":0.2, "height":100, "profile_step_sha256":digest,
                  "profile_step_axis":"z"}
        response = client.post("/v1/print/primitives?format=3mf", headers=AUTH, json=recipe)
        assert response.status_code == 201, response.text
        job = wait_for(client, response.json()["id"], timeout_seconds=150)
        assert job["status"] == "completed", job.get("error")
        result = job["result"]
        assert result["closed_manifold_output"] is True
        fit = result["fit_report"]
        assert fit["bore_check"] == "measured_from_tessellation_at_five_sections"
        assert fit["bore_section_count"] == 5
        assert fit["bore_end_openings_checked"] == 2
        assert fit["bore_diameter_mm"] == pytest.approx(20.96, abs=0.15)
        assert fit["bore_diameter_spread_mm"] < 0.15
        assert fit["bore_axis_shift_mm"] < 0.2
        assert fit["radial_wall_mm"] > 0.8
        assert fit["profile_step_sha256"] == digest
        assert fit["bore_axis_source"] == "z"
        package = client.get("/v1/artifacts/" + result["sha256"], headers=AUTH).content
        assert package.startswith(b"PK")

        mismatch = {**recipe, "nominal_bore":12}
        mismatch_response = client.post("/v1/print/primitives?format=3mf",
                                        headers=AUTH, json=mismatch)
        assert mismatch_response.status_code == 201, mismatch_response.text
        failed = wait_for(client, mismatch_response.json()["id"], timeout_seconds=150)
        assert failed["status"] == "failed"
        assert "requested bore is" in failed["error"]


def test_step_spacer_measures_multiple_circular_bores_in_manifold_sections():
    import manifold3d
    from meshory.step_spacer import _measure_step_bore

    shell = manifold3d.Manifold.cylinder(20, 40, circular_segments=96)
    cutters = [
        manifold3d.Manifold.cylinder(20.2, 5.24, circular_segments=48)
        .translate((center_x, center_y, -0.1))
        for center_x, center_y in ((15, 15), (-15, -15), (15, -15), (-15, 15))
    ]
    solid = manifold3d.Manifold.batch_boolean(
        (shell, *cutters), manifold3d.OpType.Subtract)
    assert solid.status() == manifold3d.Error.NoError

    fit = _measure_step_bore(
        solid, solid.bounding_box(), 0, 0, 1, 10.48, lambda: False)

    assert fit is not None
    assert fit["bore_count"] == 4
    assert fit["bore_diameters_mm"] == pytest.approx([10.48] * 4, abs=0.15)
    rounded_centers = [
        tuple(round(float(value), 6) for value in center)
        for center in fit["bore_centers_mm"]]
    assert rounded_centers == sorted(rounded_centers)
    assert sorted(tuple(round(value, 1) for value in center)
                  for center in rounded_centers) == [(-15, -15), (-15, 15), (15, -15), (15, 15)]
    assert fit["bore_check"] == "measured_from_tessellation_at_five_sections"
    assert fit["bore_section_count"] == 5
    assert fit["bore_end_openings_checked"] == 2
    assert fit["radial_wall_mm"] > 0.8
    assert all(measurement["radial_wall_mm"] > 0.8
               for measurement in fit["bore_measurements"])


def test_step_spacer_circle_classifier_rejects_square_and_keeps_tessellated_circle():
    import math
    from meshory.step_spacer import _circle_from_contour

    polygon = [(8 * math.cos(index * 2 * math.pi / 8),
                8 * math.sin(index * 2 * math.pi / 8))
               for index in range(8)]
    circle = [(8 * math.cos(index * 2 * math.pi / 48),
               8 * math.sin(index * 2 * math.pi / 48))
              for index in range(48)]
    assert _circle_from_contour(polygon) is None
    assert _circle_from_contour(circle)[2] == pytest.approx(8, abs=0.02)


@pytest.mark.parametrize(("source_axis", "rotation"), [
    ("z", (0, 0, 0)), ("x", (0, 90, 0)), ("y", (90, 0, 0)),
    ("arbitrary", (20, 35, 10)),
])
def test_step_spacer_reorients_detected_circular_bores_to_print_axis(
        tmp_path, monkeypatch, source_axis, rotation):
    import manifold3d
    import meshory.step_spacer as step_spacer
    from meshory.mesh_boolean import from_triangles, to_triangles

    outer = manifold3d.Manifold.cylinder(60, 20, circular_segments=96)
    cutter = manifold3d.Manifold.cylinder(60.2, 4, circular_segments=48).translate((0, 0, -0.1))
    solid = manifold3d.Manifold.batch_boolean((outer, cutter), manifold3d.OpType.Subtract)
    source_solid = solid if source_axis == "z" else solid.rotate(rotation)
    triangles = list(to_triangles(source_solid))
    data = bytearray(b"synthetic rotated STEP".ljust(80, b"\0") + struct.pack("<I", len(triangles)))
    for triangle in triangles:
        data.extend(struct.pack("<12fH", 0, 0, 0,
                                *(coordinate for point in triangle for coordinate in point), 0))

    def convert(_source, destination, _cancelled):
        destination.write_bytes(data)
        return {"triangles": len(triangles), "degenerate_triangles": 0}

    monkeypatch.setattr(step_spacer, "convert_step_to_stl", convert)
    source = tmp_path / "source.step"
    source.write_bytes(b"synthetic STEP input")
    recipe = {"outer_diameter":80, "nominal_bore":15.8, "clearance":0.2, "height":100}
    output, report = step_spacer.step_spacer_triangles(
        recipe, source, tmp_path, lambda _value: None, lambda: False)

    assert report["bore_axis_source"] == source_axis
    assert report["bore_axis_reoriented"] is (source_axis != "z")
    assert report["bore_diameter_mm"] == pytest.approx(16, abs=0.15)
    assert report["bore_section_count"] == 5 and report["bore_end_openings_checked"] == 2
    source_bounds = source_solid.bounding_box()
    source_dimensions = [source_bounds[index + 3] - source_bounds[index] for index in range(3)]
    assert report["source_dimensions_mm"] == pytest.approx(source_dimensions)
    assert report["oriented_source_dimensions_mm"] == pytest.approx(
        [40, 40, 60], abs=0.0002)
    axis_vector = report["bore_axis_source_vector"]
    assert sum(value * value for value in axis_vector) == pytest.approx(1, abs=1e-6)
    if source_axis == "arbitrary":
        assert report["bore_axis_reoriented"] is True
        assert max(abs(value) for value in axis_vector) < 0.95
    output_solid = from_triangles(output)
    assert output_solid.status() == manifold3d.Error.NoError
    bounds = output_solid.bounding_box()
    assert [bounds[index + 3] - bounds[index] for index in range(3)] == pytest.approx(
        [80, 80, 100], abs=0.001)


def test_step_spacer_reports_non_circular_step_opening_without_fit_claim(
        tmp_path, monkeypatch):
    import manifold3d
    import meshory.step_spacer as step_spacer
    from meshory.mesh_boolean import from_triangles, to_triangles

    outer = manifold3d.Manifold.cylinder(60, 20, circular_segments=96)
    cutter = manifold3d.Manifold.cube((8, 8, 60.2), center=True).translate((0, 0, 30))
    solid = manifold3d.Manifold.batch_boolean((outer, cutter), manifold3d.OpType.Subtract)
    assert solid.status() == manifold3d.Error.NoError
    triangles = list(to_triangles(solid))
    data = bytearray(b"synthetic square-opening STEP".ljust(80, b"\0")
                     + struct.pack("<I", len(triangles)))
    for triangle in triangles:
        data.extend(struct.pack("<12fH", 0, 0, 0,
                                *(coordinate for point in triangle for coordinate in point), 0))

    def convert(_source, destination, _cancelled):
        destination.write_bytes(data)
        return {"triangles": len(triangles), "degenerate_triangles": 0}

    monkeypatch.setattr(step_spacer, "convert_step_to_stl", convert)
    source = tmp_path / "square-opening.step"
    source.write_bytes(b"synthetic STEP input")
    recipe = {"outer_diameter":80, "nominal_bore":15.8, "clearance":0.2, "height":100}
    output, report = step_spacer.step_spacer_triangles(
        recipe, source, tmp_path, lambda _value: None, lambda: False)

    assert report["bore_axis_source"] == "z"
    assert report["bore_check"] == "non_circular_openings_unverified_for_fit"
    assert report["bore_measurement_status"] == "section_shape_only"
    assert report["non_circular_bore_count"] == 1
    assert "bore_diameter_mm" not in report
    assert report["bore_section_count"] == 5
    assert report["bore_end_openings_checked"] == 2
    assert report["openings"][0]["opening_type"] == "non_circular"
    assert report["openings"][0]["width_mm"] == pytest.approx(16, abs=0.01)
    assert report["openings"][0]["depth_mm"] == pytest.approx(16, abs=0.01)
    result = from_triangles(output)
    assert result.status() == manifold3d.Error.NoError
    bounds = result.bounding_box()
    assert [bounds[index + 3] - bounds[index] for index in range(3)] == pytest.approx(
        [80, 80, 100], abs=0.001)


def test_step_spacer_reports_mixed_circular_and_polygon_openings_without_fit_claim():
    import manifold3d
    from meshory.step_spacer import _inspect_non_circular_step_openings

    shell = manifold3d.Manifold.cylinder(40, 20, circular_segments=96)
    square = manifold3d.Manifold.cube((8, 8, 40.2), center=True).translate((0, 0, 20))
    circle = manifold3d.Manifold.cylinder(40.2, 3, circular_segments=48).translate((10, 0, -0.1))
    solid = manifold3d.Manifold.batch_boolean(
        (shell, square, circle), manifold3d.OpType.Subtract)
    assert solid.status() == manifold3d.Error.NoError

    report = _inspect_non_circular_step_openings(
        solid, solid.bounding_box(), 0, 0, 1, lambda: False)

    assert report is not None
    assert report["bore_measurement_status"] == "section_shape_only"
    assert report["circular_opening_count"] == 1
    assert report["non_circular_bore_count"] == 1
    assert {opening["opening_type"] for opening in report["openings"]} == {
        "circular", "non_circular"}
    assert report["bore_section_count"] == 5
    assert report["bore_end_openings_checked"] == 2


def test_step_spacer_rejects_ambiguous_hole_matching():
    from meshory.step_spacer import _match_section_holes

    duplicate_centers = [(0, 0, 1, 0), (0, 0, 1, 0)]
    assert _match_section_holes(duplicate_centers, duplicate_centers) is None


def test_step_spacer_axis_hint_limits_measurement_to_selected_cardinal_axis(monkeypatch):
    import manifold3d
    from meshory import step_spacer

    calls = []

    def measured(solid, bounds, center_x, center_y, radial_scale, target_bore, cancelled):
        calls.append((solid, bounds, target_bore))
        return {"bore_check":"synthetic_selected_axis"}

    monkeypatch.setattr(step_spacer, "_measure_step_bore", measured)
    solid = manifold3d.Manifold.cube((20, 30, 40), center=True)
    selected, _bounds, _dimensions, report, axis = step_spacer._orient_step_for_bore(
        solid, 30, 6, lambda: False, "x")
    assert axis == "x" and report["bore_check"] == "synthetic_selected_axis"
    assert report["bore_axis_source"] == "x"
    assert report["bore_axis_reoriented"] is True
    assert len(calls) == 1
    assert selected.bounding_box()[5] - selected.bounding_box()[2] == pytest.approx(20)

    monkeypatch.setattr(step_spacer, "_measure_step_bore", lambda *_args: None)
    monkeypatch.setattr(step_spacer, "_inspect_non_circular_step_openings",
                        lambda *_args: None)
    with pytest.raises(ValueError, match="Selected STEP source axis"):
        step_spacer._orient_step_for_bore(
            solid, 30, 6, lambda: False, "z")


def test_step_spacer_axis_hint_requires_a_step_profile():
    from pydantic import ValidationError
    from meshory.print_primitives import Spacer

    recipe = {"shape":"spacer", "outer_diameter":36, "nominal_bore":6,
              "clearance":0.2, "height":10}
    assert Spacer(**recipe).profile_step_axis == "automatic"
    with pytest.raises(ValidationError, match="only with a STEP profile"):
        Spacer(**recipe, profile_step_axis="x")
    selected = Spacer(**recipe, profile_step_axis="x",
                      profile_step_sha256="a" * 64)
    assert selected.profile_step_axis == "x"


def test_step_spacer_infers_oblique_bore_axis_from_rectangular_profile_normals():
    import math
    import manifold3d
    from meshory.step_spacer import _infer_step_axis_from_normals, _rotation_to_print_z

    outer = manifold3d.Manifold.cube((40, 40, 60), center=True).translate((0, 0, 30))
    cutter = manifold3d.Manifold.cylinder(60.2, 4, circular_segments=48).translate((0, 0, -0.1))
    solid = manifold3d.Manifold.batch_boolean((outer, cutter), manifold3d.OpType.Subtract)
    oblique = solid.rotate((20, 35, 10))

    axis = _infer_step_axis_from_normals(oblique, lambda: False)
    assert axis is not None
    x, y, z = (math.radians(value) for value in (20, 35, 10))
    expected = [
        math.cos(z) * math.sin(y) * math.cos(x) + math.sin(z) * math.sin(x),
        math.sin(z) * math.sin(y) * math.cos(x) - math.cos(z) * math.sin(x),
        math.cos(y) * math.cos(x),
    ]
    assert sum(left * right for left, right in zip(axis, expected)) > 0.99999

    rotation = _rotation_to_print_z(axis)
    assert [sum(rotation[row][column] * axis[column] for column in range(3))
            for row in range(3)] == pytest.approx([0, 0, 1], abs=1e-6)
    assert _infer_step_axis_from_normals(outer, lambda: False) is None


def test_step_spacer_axis_hypotheses_keep_competing_cylindrical_axes():
    import math
    import manifold3d
    from meshory.step_spacer import _candidate_step_axes_from_normals

    vertical = manifold3d.Manifold.cylinder(60, 20, circular_segments=64)
    horizontal = manifold3d.Manifold.cylinder(30, 8, circular_segments=48)
    horizontal = horizontal.rotate((0, 90, 0)).translate((-10, 0, 30))
    solid = manifold3d.Manifold.batch_boolean(
        (vertical, horizontal), manifold3d.OpType.Add).rotate((20, 35, 10))
    candidates = _candidate_step_axes_from_normals(solid, lambda: False)

    def rotate_global_xyz(vector):
        x, y, z = (math.radians(value) for value in (20, 35, 10))
        after_x = (vector[0], vector[1] * math.cos(x) - vector[2] * math.sin(x),
                   vector[1] * math.sin(x) + vector[2] * math.cos(x))
        after_y = (after_x[0] * math.cos(y) + after_x[2] * math.sin(y), after_x[1],
                   -after_x[0] * math.sin(y) + after_x[2] * math.cos(y))
        return (after_y[0] * math.cos(z) - after_y[1] * math.sin(z),
                after_y[0] * math.sin(z) + after_y[1] * math.cos(z), after_y[2])

    for expected in (rotate_global_xyz((0, 0, 1)), rotate_global_xyz((1, 0, 0))):
        assert max(abs(sum(left * right for left, right in zip(expected, candidate)))
                   for candidate in candidates) > 0.9999


def test_svg_spacer_profile_rejects_unsupported_geometry_and_flange(tmp_path):
    with TestClient(create_app(tmp_path, TOKEN)) as client:
        recipe = {"shape":"spacer", "outer_diameter":36, "nominal_bore":5.8,
                  "clearance":0.2, "height":8}
        wrong_bore = upload(client, b'<svg viewBox="0 0 120 80"><rect width="120" height="80"/>'
                                  b'<circle cx="15" cy="40" r="9"/></svg>')
        assert client.post("/v1/print/primitives", headers=AUTH,
                           json={**recipe,"profile_svg_sha256":wrong_bore}).status_code == 422
        three_contours = upload(client, b'<svg viewBox="0 0 120 80"><rect width="120" height="80"/>'
                                      b'<circle cx="15" cy="40" r="10"/>'
                                      b'<rect x="80" y="20" width="10" height="10"/></svg>')
        assert client.post("/v1/print/primitives", headers=AUTH,
                           json={**recipe,"profile_svg_sha256":three_contours}).status_code == 422
        close_bores = upload(client, b'<svg viewBox="0 0 120 80"><rect width="120" height="80"/>'
                                   b'<circle cx="15" cy="40" r="10"/><circle cx="30" cy="40" r="10"/></svg>')
        assert client.post("/v1/print/primitives", headers=AUTH,
                           json={**recipe,"profile_svg_sha256":close_bores}).status_code == 422
        no_bore = upload(client, b'<svg viewBox="0 0 120 80"><rect width="120" height="80"/></svg>')
        assert client.post("/v1/print/primitives", headers=AUTH,
                           json={**recipe,"profile_svg_sha256":no_bore}).status_code == 422
        valid_profile = upload(client, b'<svg viewBox="0 0 120 80"><rect width="120" height="80"/>'
                                     b'<circle cx="15" cy="40" r="10"/></svg>')
        assert client.post("/v1/print/primitives", headers=AUTH,
                           json={**recipe,"profile_svg_sha256":valid_profile,
                                 "flange_diameter":44}).status_code == 422
        too_many_bores = upload(client, b'<svg viewBox="0 0 120 80"><rect width="120" height="80"/>'
                                      b'<circle cx="12" cy="40" r="6"/><circle cx="36" cy="40" r="6"/>'
                                      b'<circle cx="60" cy="40" r="6"/><circle cx="84" cy="40" r="6"/>'
                                      b'<circle cx="108" cy="40" r="6"/></svg>')
        assert client.post("/v1/print/primitives", headers=AUTH,
                           json={**recipe,"outer_diameter":60,
                                 "profile_svg_sha256":too_many_bores}).status_code == 422
        oversized = upload(client, b"<svg/>" + b" " * (256 * 1024))
        assert client.post("/v1/print/primitives", headers=AUTH,
                           json={**recipe,"profile_svg_sha256":oversized}).status_code == 413
        valid_profile = (b'<svg viewBox="0 0 120 80"><rect width="120" height="80"/>'
                         b'<circle cx="15" cy="40" r="10"/></svg>')
        source_path = tmp_path / "preserved-profile.svg"
        source_path.write_bytes(valid_profile)
        source_digest = hashlib.sha256(valid_profile).hexdigest()
        source_recipe = {**recipe, "profile_svg_sha256":source_digest}
        existing = tmp_path / "existing-profile-output.stl"
        existing.write_bytes(b"keep existing output")
        with pytest.raises(FileExistsError):
            create_primitive(source_recipe, existing, lambda _: None, lambda: False,
                             profile_svg_source=source_path)
        assert existing.read_bytes() == b"keep existing output"

        cancelled_output = tmp_path / "cancelled-profile-output.stl"
        with pytest.raises(Cancelled):
            create_primitive(source_recipe, cancelled_output, lambda _: None,
                             lambda: True, profile_svg_source=source_path)
        assert not cancelled_output.exists()


def test_spacer_cancellation_removes_partial_output(tmp_path):
    destination = tmp_path / "cancelled-flanged-spacer.stl"
    with pytest.raises(Cancelled):
        create_primitive({"shape":"spacer","outer_diameter":12,"nominal_bore":6,
                          "clearance":0.2,"height":8,"flange_diameter":24,
                          "flange_height":2}, destination, lambda _: None, lambda: True)
    assert not destination.exists()


def test_coaster_template_has_bounded_rim_and_closed_mesh(tmp_path):
    with TestClient(create_app(tmp_path, TOKEN)) as client:
        templates = client.get("/v1/templates", headers=AUTH).json()["print_templates"]
        coaster = next(template for template in templates if template["id"] == "X05")
        assert coaster["editor"] == "coaster"
        assert coaster["parameter_schema"]["properties"]["diameter"]["maximum"] == 150

        recipe = {"shape":"coaster", "diameter":100, "height":4,
                  "rim_height":1.2, "rim_width":2.5}
        response = client.post("/v1/print/primitives", headers=AUTH, json=recipe)
        job = wait_for(client, response.json()["id"])
        assert job["status"] == "completed", job["error"]
        assert job["result"]["template"] == "X05"
        fit = job["result"]["fit_report"]
        assert {key:value for key,value in fit.items() if key != "artwork"} == pytest.approx({
            "diameter_mm":100, "body_thickness_mm":4, "rim_height_mm":1.2, "rim_width_mm":2.5})
        assert fit["artwork"] is None
        check = client.post("/v1/jobs", headers=AUTH,
                            json={"operation":"inspect_print", "sha256":job["result"]["sha256"]})
        report = wait_for(client, check.json()["id"])["result"]
        assert report["closed_consistent_edges"] and report["signed_volume_mm3"] > 0
        assert report["dimensions_mm"] == pytest.approx([100,100,5.2])

        assert client.post("/v1/print/primitives", headers=AUTH,
                           json={**recipe,"rim_width":50}).status_code == 422
        assert client.post("/v1/print/primitives", headers=AUTH,
                           json={**recipe,"height":8,"rim_height":3}).status_code == 422


def test_coaster_accepts_minimum_diameter_with_maximum_rim_width(tmp_path):
    with TestClient(create_app(tmp_path, TOKEN)) as client:
        recipe = {"shape":"coaster", "diameter":50, "height":4,
                  "rim_height":1, "rim_width":12}
        response = client.post("/v1/print/primitives", headers=AUTH, json=recipe)
        job = wait_for(client, response.json()["id"])
        assert job["status"] == "completed", job["error"]
        assert job["result"]["template"] == "X05"
        check = client.post("/v1/jobs", headers=AUTH,
                            json={"operation":"inspect_print", "sha256":job["result"]["sha256"]})
        report = wait_for(client, check.json()["id"])["result"]
        assert report["closed_consistent_edges"]
        assert report["dimensions_mm"] == pytest.approx([50,50,5])


def test_decorative_insert_respects_opening_and_pattern(tmp_path):
    with TestClient(create_app(tmp_path, TOKEN)) as client:
        recipe = {"shape":"decorative_insert","opening_width":40,"opening_depth":30,
                  "clearance":0.3,"base":2,"relief":1,"pattern":"diamond","repeats":4}
        hashes = []
        for pattern in ("diamond","ribs"):
            recipe["pattern"] = pattern
            response = client.post("/v1/print/primitives?format=3mf", headers=AUTH, json=recipe)
            job = wait_for(client, response.json()["id"])
            assert job["status"] == "completed", job["error"]
            assert job["result"]["template"] == "X15"
            assert job["result"]["format"] == "3mf"
            assert job["result"]["fit_report"] == pytest.approx({"width_mm":39.4,"depth_mm":29.4,
                                                                 "clearance_per_side_mm":0.3})
            package = client.get("/v1/artifacts/" + job["result"]["sha256"], headers=AUTH)
            assert package.status_code == 200
            assert three_mf_dimensions(package.content) == pytest.approx([39.4,29.4,3])
            hashes.append(job["result"]["sha256"])
        assert hashes[0] != hashes[1]
        recipe["repeats"] = 11
        assert client.post("/v1/print/primitives", headers=AUTH, json=recipe).status_code == 422


def test_decorative_insert_cancellation_removes_partial_output(tmp_path):
    from meshory.decorative_insert import create_insert
    destination = tmp_path / "cancelled-insert.stl"
    calls = 0

    def cancel_during_write():
        nonlocal calls
        calls += 1
        return calls > 64

    recipe = {"opening_width":40,"opening_depth":30,"clearance":0.3,
              "base":2,"relief":1,"pattern":"diamond","repeats":4}
    with pytest.raises(Cancelled):
        create_insert(recipe, destination, lambda _: None, cancel_during_write)
    assert not destination.exists()


def test_schedules_validate_pause_and_delete(tmp_path):
    with TestClient(create_app(tmp_path, TOKEN)) as client:
        digest = upload(client, stl())
        body = {"sha256":digest,"steps":[{"id":"inspect","operation":"analyze_stl"}],"interval_seconds":60}
        assert client.post("/v1/schedules", json=body).status_code == 401
        assert client.post("/v1/schedules", headers=AUTH, json={**body,"interval_seconds":59}).status_code == 422
        response = client.post("/v1/schedules", headers=AUTH, json=body)
        assert response.status_code == 201
        schedule_id = response.json()["id"]
        assert client.post(f"/v1/schedules/{schedule_id}/pause", headers=AUTH).status_code == 200
        assert not client.get("/v1/schedules", headers=AUTH).json()["schedules"][0]["enabled"]
        assert client.post(f"/v1/schedules/{schedule_id}/resume", headers=AUTH).status_code == 200
        assert client.post(f"/v1/schedules/{schedule_id}/delete", headers=AUTH).status_code == 200
        assert client.get("/v1/schedules", headers=AUTH).json()["schedules"] == []


def test_schedules_coalesce_missed_runs_and_do_not_overlap(tmp_path):
    queue = Queue(tmp_path)
    queue.start()
    queue.close()
    request = {"operation":"workflow","sha256":"0"*64,"steps":[{"id":"inspect","operation":"analyze_stl"}]}
    schedule = queue.create_schedule(request, 60)
    now = schedule["next_run"] + 3600
    queue.enqueue_due(now)
    queue.enqueue_due(now + 61)
    jobs = queue.list_jobs(100, 0)
    assert len(jobs) == 1 and jobs[0]["schedule_id"] == schedule["id"]
    assert queue.schedule(schedule["id"])["next_run"] == now + 121
    queue.change_schedule(schedule["id"], "pause")
    queue.enqueue_due(now + 10000)
    assert len(queue.list_jobs(100, 0)) == 1


def test_durable_queue_capacity_bounds_individual_and_batch_admission(tmp_path, monkeypatch):
    queue = Queue(tmp_path)
    queue.start()
    queue.close()
    monkeypatch.setattr(Queue, "MAX_ACTIVE_JOBS", 3)
    request = {"operation":"analyze_stl", "sha256":"0"*64, "scale":1,
               "translation":[0,0,0]}

    queue.create(request)
    batch = queue.create_batch([request, request])
    assert len(batch["job_ids"]) == 2
    with pytest.raises(QueueCapacityError):
        queue.create(request)
    with pytest.raises(QueueCapacityError):
        queue.create_batch([request, request])

    assert queue.capacity() == {"active":3, "max_active":3}
    with queue.connect() as db:
        assert db.execute("SELECT COUNT(*) FROM jobs").fetchone()[0] == 3
        assert db.execute("SELECT COUNT(*) FROM jobs WHERE status='queued'").fetchone()[0] == 3


def test_resume_checks_capacity_and_succeeds_after_a_slot_is_released(tmp_path, monkeypatch):
    queue = Queue(tmp_path)
    queue.start()
    queue.close()
    request = {"operation":"analyze_stl", "sha256":"0"*64, "scale":1,
               "translation":[0,0,0]}
    active = queue.create(request)
    interrupted = queue.create(request)
    with queue.connect() as db:
        db.execute("UPDATE jobs SET status='interrupted' WHERE id=?", (interrupted["id"],))
    monkeypatch.setattr(Queue, "MAX_ACTIVE_JOBS", 1)

    with pytest.raises(QueueCapacityError):
        queue.change(interrupted["id"], "resume")
    assert queue.get(interrupted["id"])["status"] == "interrupted"
    assert queue.change(active["id"], "cancel")
    assert queue.change(interrupted["id"], "resume")
    assert queue.capacity() == {"active":1, "max_active":1}


def test_due_schedules_wait_without_advancing_when_queue_is_full(tmp_path, monkeypatch):
    queue = Queue(tmp_path)
    queue.start()
    queue.close()
    monkeypatch.setattr(Queue, "MAX_ACTIVE_JOBS", 1)
    request = {"operation":"workflow", "sha256":"0"*64,
               "steps":[{"id":"inspect", "operation":"analyze_stl"}]}
    active = queue.create(request)
    schedule = queue.create_schedule(request, 60)
    due = schedule["next_run"] + 1

    queue.enqueue_due(due)
    assert queue.schedule(schedule["id"])["next_run"] == schedule["next_run"]
    assert [job["id"] for job in queue.list_jobs(100, 0)] == [active["id"]]

    assert queue.change(active["id"], "cancel")
    queue.enqueue_due(due + 1)
    jobs = queue.list_jobs(100, 0)
    assert len(jobs) == 2
    assert next(job for job in jobs if job["schedule_id"] == schedule["id"])["status"] == "queued"
    assert queue.schedule(schedule["id"])["next_run"] == due + 61


def test_queue_capacity_is_reported_as_too_many_requests(tmp_path, monkeypatch):
    def reject(*_args, **_kwargs):
        raise QueueCapacityError("The Studio job queue is at capacity.")

    monkeypatch.setattr(Queue, "create", reject)
    monkeypatch.setattr(Queue, "create_batch", reject)
    with TestClient(create_app(tmp_path, TOKEN)) as client:
        assert client.get("/v1/health", headers=AUTH).json()["queue_capacity"] == {
            "active":0, "max_active":100}
        digest = upload(client, stl())
        job = client.post("/v1/jobs", headers=AUTH, json={
            "operation":"analyze_stl", "sha256":digest})
        assert job.status_code == 429
        assert job.json()["detail"] == "The Studio job queue is at capacity."
        batch = client.post("/v1/workflows/batch", headers=AUTH, json={
            "sources":[digest], "steps":[{"id":"inspect", "operation":"analyze_stl"}]})
        assert batch.status_code == 429


def test_print_gallery_exposes_versioned_schemas(tmp_path):
    with TestClient(create_app(tmp_path, TOKEN)) as client:
        response = client.get("/v1/templates", headers=AUTH)
        presets = response.json()["print_templates"]
        assert {p["id"] for p in presets} == {"P11","P15","P16","P21","P22","P31","T28","T54","T55","X01","X02","X03","X04","X05","X06","X07","X08","X09","X10","X11","X12","X13","X14","X15"}
        assert all(p["version"] == 1 and p["parameter_schema"]["type"] == "object" for p in presets)
        assert len({p["editor"] for p in presets}) == len(presets)
        photo_relief = next(item for item in presets if item["id"] == "T55")
        assert photo_relief["editor"] == "photo_relief"
        assert photo_relief["parameter_schema"]["properties"]["template_id"]["const"] == "T55"
        assert "template_id" in photo_relief["parameter_schema"]["required"]
        wall_art = next(item for item in presets if item["id"] == "P15")
        assert wall_art["editor"] == "wall_art"
        assert wall_art["parameter_schema"]["properties"]["template_id"]["const"] == "P15"
        assert "template_id" in wall_art["parameter_schema"]["required"]
        ornament = next(item for item in presets if item["id"] == "P16")
        assert ornament["editor"] == "ornament"
        assert ornament["parameter_schema"]["properties"]["template_id"]["const"] == "P16"
        assert "template_id" in ornament["parameter_schema"]["required"]
        token = next(item for item in presets if item["id"] == "P22")
        assert token["editor"] == "token"
        assert token["parameter_schema"]["properties"]["shape"]["const"] == "token"


def test_stencil_template_exposes_svg_schema(tmp_path):
    with TestClient(create_app(tmp_path, TOKEN)) as client:
        presets = client.get("/v1/templates", headers=AUTH).json()["print_templates"]
        stencil = next(item for item in presets if item["id"] == "X12")
        assert stencil["editor"] == "stencil"
        assert stencil["parameter_schema"]["properties"]["width_mm"]["maximum"] == 500
        line_art = next(item for item in presets if item["id"] == "T54")
        assert line_art["editor"] == "line_art"
        assert {"template_id", "minimum_feature_width_mm"} <= set(line_art["parameter_schema"]["required"])
        assert line_art["parameter_schema"]["properties"]["composition"]["enum"] == ["stencil", "keychain", "plaque", "stamp"]
        assert "plaque_base_thickness_mm" in line_art["parameter_schema"]["properties"]
        assert "plaque_base_thickness_mm" not in stencil["parameter_schema"]["properties"]
        assert "stamp_head_thickness_mm" in line_art["parameter_schema"]["properties"]
        assert "stamp_handle_height_mm" in line_art["parameter_schema"]["properties"]
        assert "stamp_head_thickness_mm" not in stencil["parameter_schema"]["properties"]


def test_svg_extrusion_supports_disconnected_contours_in_closed_3mf(tmp_path):
    import io
    from xml.etree import ElementTree as ET
    from zipfile import ZipFile

    with TestClient(create_app(tmp_path, TOKEN)) as client:
        svg = upload(client, b'<svg><polygon points="0,0 4,0 4,4 0,4"/>'
                     b'<path d="M 6 0 L 10 0 L 10 4 L 6 4 Z"/></svg>')
        response = client.post("/v1/print/svg?format=3mf", headers=AUTH,
                               json={"sha256":svg,"width_mm":20,"height_mm":3})
        assert response.status_code == 201
        job = wait_for(client, response.json()["id"])
        assert job["status"] == "completed", job["error"]
        content = client.get("/v1/artifacts/" + job["result"]["sha256"], headers=AUTH).content
    with ZipFile(io.BytesIO(content)) as package:
        model = ET.fromstring(package.read("3D/3dmodel.model"))
    vertices = model.findall(".//{*}vertex")
    triangles = model.findall(".//{*}triangle")
    assert len(triangles) == 24
    assert model.attrib["unit"] == "millimeter"
    assert max(float(vertex.attrib["x"]) for vertex in vertices) == pytest.approx(20)
    assert max(float(vertex.attrib["z"]) for vertex in vertices) == pytest.approx(3)


def test_svg_extrusion_uses_nested_contours_as_through_holes_and_islands(tmp_path):
    with TestClient(create_app(tmp_path, TOKEN)) as client:
        svg = upload(client, b'<svg><polygon points="0,0 10,0 10,10 0,10"/>'
                     b'<polygon points="2,2 8,2 8,8 2,8"/>'
                     b'<polygon points="4,4 6,4 6,6 4,6"/></svg>')
        response = client.post("/v1/print/svg", headers=AUTH,
                               json={"sha256":svg,"width_mm":20,"height_mm":3})
        assert response.status_code == 201
        job = wait_for(client, response.json()["id"])
        assert job["status"] == "completed", job["error"]
        assert job["result"]["contours"] == 3
        assert job["result"]["holes"] == 1
        assert job["result"]["closed_manifold_output"] is True
        # (20² - 12² + 4²) × 3 mm after width normalization.
        assert job["result"]["solid_volume_mm3"] == pytest.approx(816, rel=1e-5)
        bridged = client.post("/v1/print/svg", headers=AUTH,
                              json={"sha256":svg,"width_mm":20,"height_mm":3,
                                    "bridge_mm":2})
        assert bridged.status_code == 201
        bridged_job = wait_for(client, bridged.json()["id"])
        assert bridged_job["status"] == "completed", bridged_job["error"]
        assert bridged_job["result"]["bridges"] == 1
        assert bridged_job["result"]["components"] == 1
        assert bridged_job["result"]["solid_volume_mm3"] > 816
        assert client.post("/v1/print/svg", headers=AUTH,
                           json={"sha256":svg,"width_mm":20,"height_mm":3,
                                 "bridge_mm":11}).status_code == 422


def test_svg_extrusion_flattens_quadratic_and_cubic_curves(tmp_path):
    with TestClient(create_app(tmp_path, TOKEN)) as client:
        svg = upload(client, b'<svg><path d="M 0 0 L 20 0 '
                     b'C 20 0 20 20 10 20 Q 0 20 0 0 Z"/></svg>')
        response = client.post("/v1/print/svg", headers=AUTH,
                               json={"sha256":svg,"width_mm":20,"height_mm":3})
        assert response.status_code == 201
        job = wait_for(client, response.json()["id"])
        assert job["status"] == "completed", job["error"]
        assert job["result"]["contours"] == 1
        assert job["result"]["closed_manifold_output"] is True
        assert job["result"]["solid_volume_mm3"] > 0


def test_svg_curve_flattening_rejects_contours_over_vertex_limit(tmp_path):
    curve = "C 1 0 2 1 3 0 "
    path = ("M 0 0 " + curve * 32 + "L 0 4 Z").encode()
    with TestClient(create_app(tmp_path, TOKEN)) as client:
        svg = upload(client, b"<svg><path d=\"" + path + b"\"/></svg>")
        response = client.post("/v1/print/svg", headers=AUTH,
                               json={"sha256":svg,"width_mm":20,"height_mm":3})
        assert response.status_code == 201
        job = wait_for(client, response.json()["id"])
        assert job["status"] == "failed"
        assert "256 flattened vertices" in job["error"]


def test_svg_extrusion_flattens_elliptical_arcs_and_validates_flags(tmp_path):
    with TestClient(create_app(tmp_path, TOKEN)) as client:
        svg = upload(client, b'<svg><path d="M 0 10 A 10 10 0 0 1 20 10 '
                     b'L 20 20 L 0 20 Z"/></svg>')
        response = client.post("/v1/print/svg", headers=AUTH,
                               json={"sha256":svg,"width_mm":20,"height_mm":3})
        assert response.status_code == 201
        job = wait_for(client, response.json()["id"])
        assert job["status"] == "completed", job["error"]
        assert job["result"]["closed_manifold_output"] is True
        assert job["result"]["solid_volume_mm3"] > 0

        invalid = upload(client, b'<svg><path d="M 0 0 A 5 5 0 2 1 10 0 L 0 10 Z"/></svg>')
        response = client.post("/v1/print/svg", headers=AUTH,
                               json={"sha256":invalid,"width_mm":20,"height_mm":3})
        job = wait_for(client, response.json()["id"])
        assert job["status"] == "failed"
        assert "arc flags" in job["error"]


def test_svg_relative_path_commands_match_absolute_lines_curves_and_arcs(tmp_path):
    from meshory.svg_extrude import read_polygons

    source = tmp_path / "relative-path.svg"

    def parse(data):
        source.write_text(f'<svg><path d="{data}"/></svg>', encoding="utf-8")
        return read_polygons(source)[0]

    command_pairs = (
        ("M 0 0 L 20 0 L 20 20 L 0 20 Z",
         "m 0 0 20 0 0 20 -20 0 z"),
        ("M 0 0 H 20 V 20 H 0 Z",
         "m 0 0 h 20 v 20 h -20 z"),
        ("M 0 0 L 20 0 C 20 0 20 20 10 20 Q 0 20 0 0 Z",
         "m 0 0 l 20 0 c 0 0 0 20 -10 20 q -10 0 -10 -20 z"),
        ("M 0 10 A 10 10 0 0 1 20 10 L 20 20 L 0 20 Z",
         "m 0 10 a 10 10 0 0 1 20 0 l 0 10 h -20 z"),
    )
    for absolute, relative in command_pairs:
        expected = parse(absolute)
        actual = parse(relative)
        assert len(actual) == len(expected)
        assert all(point == pytest.approx(target)
                   for point, target in zip(actual, expected))

    source.write_text(
        '<svg><path d="m 0 0 l 1000000 0 1000000 1 l -2000000 0 z"/></svg>',
        encoding="utf-8")
    with pytest.raises(ValueError, match="coordinate exceeds supported bounds"):
        read_polygons(source)


def test_svg_path_coordinates_accept_bounded_units_and_percentages(tmp_path):
    from meshory.svg_extrude import read_polygons

    source = tmp_path / "path-units.svg"

    def parse(data, view_box=""):
        source.write_text(f'<svg {view_box}><path d="{data}"/></svg>', encoding="utf-8")
        return read_polygons(source)[0]

    def assert_points(actual, expected):
        assert len(actual) == len(expected)
        assert all(point == pytest.approx(target)
                   for point, target in zip(actual, expected))

    inch_and_millimeter = parse("M1in 1in h25.4mm v1in h-25.4mm z")
    assert_points(inch_and_millimeter, [(96, 96), (192, 96), (192, 192), (96, 192)])

    relative_font_units = parse("m1em 1ex h1rem v1em h-1rem z")
    assert_points(relative_font_units, [(16, 8), (32, 8), (32, 24), (16, 24)])

    viewport_percentages = parse(
        "M10% 10% h80% v80% h-80% z", 'viewBox="10 20 100 50"')
    assert_points(viewport_percentages, [(20, 25), (100, 25), (100, 65), (20, 65)])

    curved = parse("M0 0 C10mm 0 10mm 10mm 20mm 10mm L0 10mm Z")
    assert curved[0] == pytest.approx((0, 0))
    assert curved[8] == pytest.approx((20 * 96 / 25.4, 10 * 96 / 25.4))
    assert curved[-1] == pytest.approx((0, 10 * 96 / 25.4))

    arc = parse("M0 10mm A10mm 5mm 0 0 1 20mm 10mm L20mm 20mm L0 20mm Z")
    assert arc[0] == pytest.approx((0, 10 * 96 / 25.4))
    assert arc[-3] == pytest.approx((20 * 96 / 25.4, 10 * 96 / 25.4))

    with pytest.raises(ValueError, match="Unsupported SVG path coordinate syntax"):
        parse("M1foo 0 L10 0 L10 10 Z")

    valid_svg = ('<svg viewBox="0 0 20 20"><path d="M2mm 2mm L18mm 2mm '
                 'L18mm 18mm L2mm 18mm Z"/></svg>')
    with TestClient(create_app(tmp_path, TOKEN)) as client:
        digest = upload(client, valid_svg.encode())
        response = client.post("/v1/print/svg", headers=AUTH,
                               json={"sha256":digest,"width_mm":20,"height_mm":3})
        job = wait_for(client, response.json()["id"])
        assert job["status"] == "completed", job["error"]
        assert job["result"]["closed_manifold_output"] is True


def test_dice_tray_p21_exports_closed_stl_and_3mf_with_dimension_report(tmp_path):
    recipe = {"shape":"dice_tray", "width":120, "depth":90, "height":16,
              "floor_mm":2, "wall_mm":2, "compartments_x":2, "compartments_y":2,
              "theme":"chevron"}
    with TestClient(create_app(tmp_path, TOKEN)) as client:
        gallery = client.get("/v1/templates", headers=AUTH).json()["print_templates"]
        preset = next(item for item in gallery if item["id"] == "P21")
        assert preset["editor"] == "dice_tray"
        assert preset["parameter_schema"]["properties"]["compartments_x"]["maximum"] == 4
        for output_format in ("stl", "3mf"):
            response = client.post(f"/v1/print/primitives?format={output_format}",
                                   headers=AUTH, json=recipe)
            job = wait_for(client, response.json()["id"])
            assert job["status"] == "completed", job["error"]
            result = job["result"]
            assert result["template"] == "P21" and result["format"] == output_format
            assert result["dimensions_mm"] == pytest.approx([120, 90, 16])
            fit = result["fit_report"]
            assert fit["compartments_x"] == fit["compartments_y"] == 2
            assert fit["cell_width_mm"] == pytest.approx(57)
            assert fit["cell_depth_mm"] == pytest.approx(42)
            assert fit["floor_thickness_mm"] == 2 and fit["wall_thickness_mm"] == 2
            assert fit["theme_style"] == "chevron"
            assert fit["theme_geometry"]["feature_count"] > 0
            package = client.get("/v1/artifacts/" + result["sha256"], headers=AUTH).content
            if output_format == "stl":
                check = client.post("/v1/jobs", headers=AUTH, json={
                    "operation":"inspect_print", "sha256":result["sha256"]})
                report = wait_for(client, check.json()["id"])["result"]
                assert report["closed_consistent_edges"] and report["signed_volume_mm3"] > 0
            else:
                assert package.startswith(b"PK")


def test_dice_tray_theme_label_uses_licensed_font_and_bounds_reject(tmp_path):
    with TestClient(create_app(tmp_path, TOKEN)) as client:
        for style in ("raised", "recessed"):
            recipe = {"shape":"dice_tray", "width":100, "depth":80, "height":16,
                      "floor_mm":2, "wall_mm":2, "compartments_x":1,
                      "compartments_y":1, "theme":"rune", "text":"RULE\nKEEPER",
                      "font":"ibm_plex_sans_medium",
                      "text_height":0.8, "text_style":style}
            response = client.post("/v1/print/primitives?format=3mf", headers=AUTH, json=recipe)
            job = wait_for(client, response.json()["id"], timeout_seconds=120)
            assert job["status"] == "completed", job["error"]
            fit = job["result"]["fit_report"]
            assert fit["theme_style"] == "rune"
            assert fit["theme_geometry"]["surface"] == "outer_walls"
            assert fit["theme_geometry"]["feature_count"] > 0
            assert 0 < fit["theme_geometry"]["relief_depth_mm"] <= 0.35
            overlay = job["result"]["text_overlay"]
            assert overlay["text"] == "RULE\nKEEPER" and overlay["font_id"] == "ibm_plex_sans_medium"
            assert overlay["text_line_count"] == 2
            assert overlay["font_license"] == "SIL Open Font License 1.1"
            assert overlay["manifold_union" if style == "raised" else "manifold_difference"]
            assert client.get("/v1/artifacts/" + job["result"]["sha256"],
                              headers=AUTH).content.startswith(b"PK")
        invalid = [
            {"shape":"dice_tray", "compartments_x":5},
            {"shape":"dice_tray", "width":60, "compartments_x":4, "compartments_y":4},
            {"shape":"dice_tray", "text":"A7", "compartments_x":2},
            {"shape":"dice_tray", "text":"", "compartments_x":1, "compartments_y":1},
            {"shape":"dice_tray", "text":"A7", "compartments_x":1, "compartments_y":1,
             "text_style":"recessed", "floor_mm":1.2, "text_height":0.8},
            {"shape":"dice_tray", "text":"RULE\n\nKEEPER", "compartments_x":1,
             "compartments_y":1},
            {"shape":"dice_tray", "text":"ONE\nTWO\nTHREE\nFOUR\nFIVE",
             "compartments_x":1, "compartments_y":1},
            {"shape":"dice_tray", "theme":"unsupported"},
            {"shape":"dice_tray", "theme_prompt":""},
            {"shape":"dice_tray", "theme_prompt":"a mysterious fantasy design"},
            {"shape":"dice_tray", "theme_prompt":"waves, dragon scales, runes and castle bricks"},
            {"shape":"dice_tray", "theme":"panel", "theme_prompt":"dragon scales"},
            {"shape":"dice_tray", "theme_prompt":"dragon\nscales"},
            {"shape":"dice_tray", "theme_prompt":"a" * 161},
        ]
        for recipe in invalid:
            assert client.post("/v1/print/primitives", headers=AUTH,
                               json=recipe).status_code == 422


def test_dice_tray_wall_themes_make_bounded_closed_geometry():
    from manifold3d import Error

    from meshory.print_primitives import DiceTray, dice_tray_triangles

    recipe = DiceTray(shape="dice_tray").model_dump(mode="json")
    plain_triangles, plain_solid, plain_report = dice_tray_triangles(recipe)
    assert plain_solid.status() == Error.NoError
    assert plain_report == {"style":"plain", "surface":"outer_walls",
                            "feature_count":0, "relief_depth_mm":0.0}
    expected_bounds = plain_solid.bounding_box()
    for theme in ("brick", "rune", "panel", "chevron", "scales", "wave", "rivets"):
        themed = {**recipe, "theme":theme}
        triangles, solid, report = dice_tray_triangles(themed)
        assert solid.status() == Error.NoError
        assert not solid.is_empty()
        assert solid.volume() < plain_solid.volume()
        assert len(triangles) > len(plain_triangles)
        assert solid.bounding_box() == pytest.approx(expected_bounds)
        assert report["style"] == theme and report["surface"] == "outer_walls"
        assert report["feature_count"] > 0
        assert 0 < report["relief_depth_mm"] <= 0.35

        minimum_recipe = DiceTray(
            shape="dice_tray", width=60, depth=60, height=8,
            floor_mm=1.2, wall_mm=1.2, compartments_x=1, compartments_y=1,
            theme=theme).model_dump(mode="json")
        _, minimum_solid, minimum_report = dice_tray_triangles(minimum_recipe)
        assert minimum_solid.status() == Error.NoError
        assert minimum_solid.bounding_box() == pytest.approx((-30, -30, 0, 30, 30, 8))
        assert minimum_report["relief_depth_mm"] == pytest.approx(0.2)
        assert minimum_solid.volume() > 0


def test_dice_tray_prompt_resolves_bounded_wall_motif_and_preserves_description(tmp_path):
    from meshory.print_primitives import DiceTray, dice_tray_triangles

    with TestClient(create_app(tmp_path, TOKEN)) as client:
        response = client.post("/v1/print/primitives?format=3mf", headers=AUTH, json={
            "shape":"dice_tray", "theme_prompt":"Dragon scale armor on the outside",
            "width":100, "depth":80, "height":16, "wall_mm":2,
            "compartments_x":1, "compartments_y":1,
        })
        job = wait_for(client, response.json()["id"])
        assert job["status"] == "completed", job.get("error")
        report = job["result"]["fit_report"]["theme_geometry"]
        assert report["style"] == "scales"
        assert report["theme_prompt"] == "Dragon scale armor on the outside"
        assert report["feature_count"] > 0
        assert client.get("/v1/artifacts/" + job["result"]["sha256"],
                          headers=AUTH).content.startswith(b"PK")

    recipe = DiceTray(shape="dice_tray", theme_prompt="wavy ocean current")
    _, solid, report = dice_tray_triangles(recipe.model_dump(mode="json"))
    assert solid.volume() > 0
    assert report["style"] == "wave" and report["theme_prompt"] == "wavy ocean current"


def test_dice_tray_prompt_rejects_unsupported_negative_motif_language():
    from meshory.print_primitives import DiceTray

    for prompt in ("No waves", "not dragon scales", "runes without rivets",
                   "avoid brickwork", "waves instead of runes"):
        with pytest.raises(ValueError, match="Negative theme wording is unsupported"):
            DiceTray(shape="dice_tray", theme_prompt=prompt)


def test_dice_tray_prompt_combines_three_bounded_motif_families_reproducibly(tmp_path):
    from meshory.print_primitives import DiceTray, create_primitive

    prompt = "Dragon scales with ocean waves and runic sigils"
    recipe = DiceTray(shape="dice_tray", width=100, depth=80, height=16,
                      wall_mm=2, compartments_x=1, compartments_y=1,
                      theme_prompt=prompt).model_dump(mode="json")
    first_path = tmp_path / "combined-dice-tray-a.stl"
    second_path = tmp_path / "combined-dice-tray-b.stl"
    first = create_primitive(recipe, first_path, lambda _: None, lambda: False)
    second = create_primitive(recipe, second_path, lambda _: None, lambda: False)
    geometry = first["fit_report"]["theme_geometry"]
    assert geometry["style"] == "rune+scales+wave"
    assert geometry["theme_prompt"] == prompt
    assert [motif["style"] for motif in geometry["motif_families"]] == [
        "rune", "scales", "wave"]
    assert geometry["feature_count"] == sum(
        motif["feature_count"] for motif in geometry["motif_families"])
    assert geometry["feature_count"] > 0
    assert first_path.read_bytes() == second_path.read_bytes()
    assert first["dimensions_mm"] == pytest.approx([100, 80, 16])
    assert second["dimensions_mm"] == pytest.approx(first["dimensions_mm"])

    with TestClient(create_app(tmp_path / "service", TOKEN)) as client:
        response = client.post("/v1/print/primitives?format=3mf", headers=AUTH,
                               json=recipe)
        job = wait_for(client, response.json()["id"], timeout_seconds=120)
        assert job["status"] == "completed", job["error"]
        report = job["result"]["fit_report"]["theme_geometry"]
        assert report["style"] == "rune+scales+wave"
        assert [motif["style"] for motif in report["motif_families"]] == [
            "rune", "scales", "wave"]
        assert client.get("/v1/artifacts/" + job["result"]["sha256"],
                          headers=AUTH).content.startswith(b"PK")


def test_dice_tray_cancel_before_geometry_leaves_no_partial_output(tmp_path):
    from meshory.mesh import Cancelled
    from meshory.print_primitives import DiceTray, create_primitive

    destination = tmp_path / "cancelled-dice-tray.stl"
    recipe = DiceTray(shape="dice_tray").model_dump(mode="json")
    with pytest.raises(Cancelled):
        create_primitive(recipe, destination, lambda _: None, lambda: True)
    assert not destination.exists()


def test_gridfinity_bin_exports_closed_3mf_with_fit_report(tmp_path):
    import io
    import zipfile
    from xml.etree import ElementTree as ET

    with TestClient(create_app(tmp_path, TOKEN)) as client:
        body = {
            "shape": "gridfinity",
            "cells_x": 2,
            "cells_y": 2,
            "height_units": 2,
            "compartments_x": 2,
            "compartments_y": 2,
            "wall_mm": 1.2,
            "floor_mm": 0.8,
            "include_stacking_lip": True,
        }
        response = client.post("/v1/print/primitives?format=3mf", headers=AUTH, json=body)
        assert response.status_code == 201, response.text
        job = wait_for(client, response.json()["id"])
        assert job["status"] == "completed", job["error"]
        assert job["result"]["template"] == "X11"
        assert job["result"]["format"] == "3mf"
        assert job["result"]["units"] == "mm"
        report = job["result"]["fit_report"]
        assert report["grid_pitch_mm"] == 42
        assert report["footprint_mm"] == [83.5, 83.5]
        assert report["height_mm"] == pytest.approx(18.4)
        assert report["floor_mm"] == 2.25
        assert report["requested_floor_mm"] == 0.8
        assert report["compartments"] == [2, 2]
        assert report["mating_feet"] is True
        assert report["foot_profile_mm"] == {
            "bottom_width": 35.6, "middle_width": 37.2, "top_width": 41.5,
            "lower_chamfer": 0.8, "vertical_band": 1.8,
            "upper_chamfer": 2.15, "height": 4.75, "center_spacing": 42.0,
        }
        socket = report["baseplate_socket_profile_mm"]
        assert socket == {"mouth_width": 42.0, "upper_chamfer_height": 0.7,
                          "middle_width": 37.7, "vertical_band_height": 1.8,
                          "bottom_width": 36.3, "lower_chamfer_height": 2.15,
                          "height": 4.65}
        assert report["nominal_fit_clearance_mm_per_side"] == 0.25
        assert [(socket_width - foot_width) / 2 for socket_width, foot_width in (
            (socket["bottom_width"], report["foot_profile_mm"]["bottom_width"]),
            (socket["middle_width"], report["foot_profile_mm"]["middle_width"]),
            (socket["mouth_width"], report["foot_profile_mm"]["top_width"]))] == pytest.approx(
                [0.35, 0.25, 0.25])
        assert report["stacking_lip"] is True
        assert report["stacking_lip_profile_mm"] == {
            "lower_chamfer": 0.7, "vertical_band": 1.8,
            "upper_chamfer": 1.9, "height": 4.4, "top_flat_mm": 0.6,
        }
        assert report["magnet_pockets_present"] is True
        assert report["screw_recesses"] is False
        assert report["screw_holes"] is None
        assert report["magnet_recesses"]["diameter_mm"] == 6.5
        assert report["magnet_recesses"]["depth_mm"] == 2.4
        assert report["magnet_recesses"]["nominal_magnet_mm"] == {
            "diameter": 6.0, "thickness": 2.0}
        assert report["magnet_recesses"]["pocket_allowance_mm"] == {
            "diameter": 0.5, "depth": 0.4}
        assert report["magnet_recesses"]["holes_per_cell"] == 4
        assert len(report["magnet_recesses"]["centers_mm"]) == 16
        assert set(map(tuple, report["magnet_recesses"]["centers_mm"])) == {
            (x, y) for x in (-34.0, -8.0, 8.0, 34.0)
            for y in (-34.0, -8.0, 8.0, 34.0)
        }
        assert report["boolean_backend"] == "manifold3d 3.5.4"
        assert report["closed_manifold_output"] is True
        assert job["result"]["solid_volume_mm3"] > 0
        assert job["result"]["boolean_triangles"] == job["result"]["triangles"]

        package = client.get("/v1/artifacts/" + job["result"]["sha256"], headers=AUTH)
        assert package.status_code == 200
        with zipfile.ZipFile(io.BytesIO(package.content)) as archive:
            model = ET.fromstring(archive.read("3D/3dmodel.model"))
        assert model.attrib["unit"] == "millimeter"
        mesh = model.find(".//{*}mesh")
        assert mesh is not None
        assert len(mesh.findall("{*}triangles/{*}triangle")) > 0
        repeated = client.post("/v1/print/primitives?format=3mf", headers=AUTH, json=body)
        repeated_job = wait_for(client, repeated.json()["id"])
        assert repeated_job["status"] == "completed", repeated_job["error"]
        assert repeated_job["result"]["sha256"] == job["result"]["sha256"]


def test_gridfinity_stacking_lip_is_closed_and_has_documented_height():
    from collections import Counter
    from meshory.gridfinity import _stacking_lip_triangles

    triangles = list(_stacking_lip_triangles(41.5, 41.5, 21))
    assert len(triangles) == 64
    edges = Counter()
    points = [point for triangle in triangles for point in triangle]
    for triangle in triangles:
        for start, end in zip(triangle, (triangle[1], triangle[2], triangle[0])):
            edges[tuple(sorted((start, end)))] += 1
    assert set(edges.values()) == {2}
    assert min(point[2] for point in points) == 21
    assert max(point[2] for point in points) == pytest.approx(25.4)
    assert min(point[0] for point in points) == pytest.approx(-20.75)
    top_inner = [point for point in points if point[2] == pytest.approx(25.4)]
    assert min(point[0] for point in top_inner if point[0] > 0) == pytest.approx(20.45)


def test_gridfinity_template_rejects_invalid_compartment_counts(tmp_path):
    with TestClient(create_app(tmp_path, TOKEN)) as client:
        for body in (
            {"shape": "gridfinity", "cells_x": 1, "cells_y": 1,
             "compartments_x": 2},
            {"shape": "gridfinity", "cells_x": 4, "cells_y": 1},
            {"shape": "gridfinity", "xy_clearance_mm": 0.05},
            {"shape": "gridfinity", "xy_clearance_mm": 0.75},
        ):
            response = client.post("/v1/print/primitives", headers=AUTH, json=body)
            assert response.status_code == 422


def test_gridfinity_supports_bounded_three_by_three_footprint(tmp_path):
    with TestClient(create_app(tmp_path, TOKEN)) as client:
        response = client.post("/v1/print/primitives", headers=AUTH, json={
            "shape":"gridfinity", "cells_x":3, "cells_y":3,
            "height_units":2, "compartments_x":3, "compartments_y":3,
            "wall_mm":1.2, "floor_mm":0.8,
        })
        assert response.status_code == 201, response.text
        job = wait_for(client, response.json()["id"])
        assert job["status"] == "completed", job["error"]
        report = job["result"]["fit_report"]
        assert report["cells"] == [3,3]
        assert report["footprint_mm"] == [125.5,125.5]
        assert report["compartments"] == [3,3]
        assert len(report["magnet_recesses"]["centers_mm"]) == 36
        assert job["result"]["bounds_max"][0] - job["result"]["bounds_min"][0] == pytest.approx(125.5)
        assert job["result"]["bounds_max"][1] - job["result"]["bounds_min"][1] == pytest.approx(125.5)
        assert job["result"]["triangles"] < 100_000
        topology = client.post("/v1/jobs", headers=AUTH, json={
            "operation":"inspect_print", "sha256":job["result"]["sha256"]})
        checked = wait_for(client, topology.json()["id"])
        assert checked["result"]["manifold_valid"] is True
        assert checked["result"]["closed_consistent_edges"] is True


def test_gridfinity_foot_profile_is_closed_and_has_documented_dimensions():
    from collections import Counter
    from meshory.gridfinity import _foot_triangles

    triangles = list(_foot_triangles(0, 0))
    assert len(triangles) == 60
    edges = Counter()
    points = [point for triangle in triangles for point in triangle]
    for triangle in triangles:
        for start, end in zip(triangle, (triangle[1], triangle[2], triangle[0])):
            edges[tuple(sorted((start, end)))] += 1
    assert set(edges.values()) == {2}
    bottom = [point for point in points if point[2] == 0]
    assert min(point[0] for point in bottom) == pytest.approx(-17.8)
    assert max(point[0] for point in bottom) == pytest.approx(17.8)
    assert min(point[2] for point in points) == 0
    assert max(point[2] for point in points) == pytest.approx(4.75)


def test_gridfinity_body_floor_closes_to_the_reported_cavity_floor():
    from meshory.gridfinity import GridfinityBin, _axes, _occupancy

    recipe = GridfinityBin(shape="gridfinity").model_dump(mode="json")
    xs, ys, zs = _axes(recipe)
    occupied = _occupancy(recipe, xs, ys, zs, lambda: False)
    center_x = next(i for i, (low, high) in enumerate(zip(xs, xs[1:])) if low < 0 < high)
    center_y = next(i for i, (low, high) in enumerate(zip(ys, ys[1:])) if low < 0 < high)
    nx, ny = len(xs)-1, len(ys)-1
    assert zs == [4.75, 7.0, 21.0]
    assert occupied[center_y * nx + center_x] == 1
    assert occupied[ny * nx + center_y * nx + center_x] == 0


def test_gridfinity_output_respects_total_height_and_repeats_identically(tmp_path):
    from meshory.gridfinity import GridfinityBin, create_gridfinity

    recipe = GridfinityBin(shape="gridfinity", cells_x=2, cells_y=1,
                           height_units=3).model_dump(mode="json")
    paths = [tmp_path / "first.stl", tmp_path / "second.stl"]
    results = [create_gridfinity(recipe, path, lambda _: None, lambda: False)
               for path in paths]
    assert paths[0].read_bytes() == paths[1].read_bytes()
    assert results[0]["bounds_min"][2] == pytest.approx(0)
    assert results[0]["bounds_max"][2] == pytest.approx(21)
    assert results[0]["bounds_max"][0] - results[0]["bounds_min"][0] == pytest.approx(83.5)

    adjusted = GridfinityBin(shape="gridfinity", cells_x=2, cells_y=1,
                             height_units=3, xy_clearance_mm=0.4).model_dump(mode="json")
    adjusted_result = create_gridfinity(adjusted, tmp_path / "adjusted.stl",
                                        lambda _: None, lambda: False)
    assert adjusted_result["fit_report"]["footprint_mm"] == [83.5, 41.5]
    assert adjusted_result["fit_report"]["mating_footprint_mm"] == [83.2, 41.2]
    assert adjusted_result["fit_report"]["overall_footprint_mm"] == [83.5, 41.5]
    assert adjusted_result["fit_report"]["inter_bin_gap_mm"] == 0.5
    assert adjusted_result["fit_report"]["xy_clearance_mm_per_side"] == pytest.approx(0.4)
    assert adjusted_result["fit_report"]["foot_profile_mm"]["bottom_width"] == pytest.approx(35.3)
    assert adjusted_result["fit_report"]["foot_profile_mm"]["top_width"] == pytest.approx(41.2)


def test_gridfinity_clearance_range_and_height_units_are_reported(tmp_path):
    from meshory.gridfinity import GridfinityBin, create_gridfinity
    from meshory.print_checks import inspect_print

    for clearance, expected_top_width in ((0.1, 41.8), (0.25, 41.5), (0.5, 41.0)):
        recipe = GridfinityBin(shape="gridfinity", xy_clearance_mm=clearance,
                               height_units=8).model_dump(mode="json")
        result = create_gridfinity(recipe, tmp_path / f"clearance-{clearance}.stl",
                                   lambda _: None, lambda: False)
        fit = result["fit_report"]
        assert fit["grid_pitch_mm"] == 42.0
        assert fit["footprint_mm"] == [41.5, 41.5]
        assert fit["mating_footprint_mm"] == pytest.approx([expected_top_width, expected_top_width])
        assert fit["overall_footprint_mm"] == pytest.approx(
            [max(41.5, expected_top_width)] * 2)
        assert result["bounds_max"][0] - result["bounds_min"][0] == pytest.approx(
            fit["overall_footprint_mm"][0])
        assert result["bounds_max"][1] - result["bounds_min"][1] == pytest.approx(
            fit["overall_footprint_mm"][1])
        assert fit["foot_profile_mm"]["center_spacing"] == 42.0
        assert fit["foot_profile_mm"]["top_width"] == pytest.approx(expected_top_width)
        assert fit["xy_clearance_mm_per_side"] == pytest.approx(clearance)
        assert fit["height_units"] == 8
        assert fit["height_mm"] == pytest.approx(56.0)
        topology = inspect_print(tmp_path / f"clearance-{clearance}.stl", 1,
                                 lambda _: None, lambda: False)
        assert topology["closed_consistent_edges"] is True
        assert topology["manifold_valid"] is True


def test_gridfinity_optional_m3_bores_are_reported_and_manifold(tmp_path):
    from meshory.gridfinity import GridfinityBin, create_gridfinity
    from meshory.print_checks import inspect_print

    recipe = GridfinityBin(shape="gridfinity", cells_x=2, cells_y=1,
                           include_screw_holes=True).model_dump(mode="json")
    output = tmp_path / "gridfinity-screw-holes.stl"
    result = create_gridfinity(recipe, output, lambda _: None, lambda: False)
    holes = result["fit_report"]["screw_holes"]
    assert result["fit_report"]["screw_recesses"] is True
    assert holes["nominal_fastener"] == "M3"
    assert holes["diameter_mm"] == 3.0
    assert holes["depth_mm"] == 6.0
    assert holes["count"] == 8
    assert set(map(tuple, holes["centers_mm"])) == {
        (x, y) for x in (-34.0, -8.0, 8.0, 34.0) for y in (-13.0, 13.0)
    }
    topology = inspect_print(output, 1, lambda _: None, lambda: False)
    assert topology["closed_consistent_edges"] is True
    assert topology["manifold_valid"] is True


def test_gridfinity_generator_honors_cancellation_before_publication(tmp_path):
    from meshory.gridfinity import GridfinityBin, create_gridfinity

    destination = tmp_path / "cancelled-gridfinity.stl"
    recipe = GridfinityBin(shape="gridfinity").model_dump(mode="json")
    with pytest.raises(Cancelled):
        create_gridfinity(recipe, destination, lambda _: None, lambda: True)
    assert not destination.exists()


def test_recessed_nameplate_inverts_text_and_preserves_base(tmp_path):
    from collections import Counter

    with TestClient(create_app(tmp_path, TOKEN)) as client:
        recipe = {"shape":"nameplate","text":"A","width":50,"depth":15,"base":2,"relief":1}
        counts = []
        for recessed in (False, True):
            response = client.post("/v1/print/primitives", headers=AUTH, json={**recipe,"recessed":recessed})
            job = wait_for(client, response.json()["id"])
            assert job["status"] == "completed" and job["result"]["recessed"] == recessed
            data = client.get("/v1/artifacts/" + job["result"]["sha256"], headers=AUTH).content
            heights = Counter(round(v, 4) for record in struct.iter_unpack("<12fH",data[84:])
                              for v in (record[5],record[8],record[11]) if v > 0)
            assert min(heights) == 2 and max(heights) == 3
            counts.append(heights)
        assert counts[0][2] > counts[0][3]
        assert counts[1][3] > counts[1][2]


def test_background_removal_provider_protocol_and_unavailable_state(tmp_path, monkeypatch):
    import io
    from PIL import Image
    import meshory.background_removal as removal

    image = Image.new("RGB", (8,8), "red")
    encoded = io.BytesIO()
    image.save(encoded, format="PNG")
    monkeypatch.setattr(removal.BackgroundRemover, "from_environment", lambda: None)
    with TestClient(create_app(tmp_path / "disabled", TOKEN)) as client:
        digest = upload(client, encoded.getvalue())
        body = {"sha256":digest,"recipe":{"operation":"remove_background"}}
        assert not client.get("/v1/health", headers=AUTH).json()["background_removal_available"]
        assert client.post("/v1/images/process", headers=AUTH, json=body).status_code == 503

    # Exercise the subprocess protocol without downloading or loading model weights.
    runner = tmp_path / "runner.py"
    runner.write_text(
        "import sys\nfrom PIL import Image\n"
        "im=Image.open(sys.argv[sys.argv.index('--input')+1]).convert('RGBA')\n"
        "im.putpixel((0,0),(255,0,0,0))\n"
        "with open(sys.argv[sys.argv.index('--output')+1],'xb') as out: im.save(out,format='PNG')\n",
        encoding="utf-8")
    monkeypatch.setattr(removal, "RUNNER", runner)
    adapter = removal.BackgroundRemover(sys.executable, tmp_path / "model", "a"*64)
    monkeypatch.setattr(removal.BackgroundRemover, "from_environment", lambda: adapter)
    with TestClient(create_app(tmp_path / "enabled", TOKEN)) as client:
        digest = upload(client, encoded.getvalue())
        response = client.post("/v1/images/process", headers=AUTH,
                               json={"sha256":digest,"recipe":{"operation":"remove_background"}})
        job = wait_for(client, response.json()["id"])
        assert job["status"] == "completed", job["error"]
        assert job["result"]["engine"] == "rembg-u2net"
        output = client.get("/v1/artifacts/" + job["result"]["sha256"], headers=AUTH).content
        with Image.open(io.BytesIO(output)) as result:
            assert result.mode == "RGBA" and result.getpixel((0,0))[3] == 0
        assert client.get("/v1/artifacts/" + digest, headers=AUTH).content == encoded.getvalue()


def test_rembg_runner_uses_only_verified_local_model(tmp_path, monkeypatch):
    import hashlib
    import importlib.metadata
    import types
    from PIL import Image
    import meshory.rembg_runner as runner

    model = tmp_path / "model.onnx"
    model.write_bytes(b"synthetic model")
    source, output = tmp_path / "source.png", tmp_path / "output.png"
    Image.new("RGBA", (4,4), (20,30,40,128)).save(source)
    digest = hashlib.sha256(model.read_bytes()).hexdigest()
    ort = types.SimpleNamespace(get_available_providers=lambda: ["CPUExecutionProvider"],
                                SessionOptions=lambda: types.SimpleNamespace())
    class FakeSession:
        def __init__(self, name, options, providers):
            assert self.download_models() == str(model)
            assert providers == ["CPUExecutionProvider"]

        def predict(self, image):
            return [Image.new("L", image.size, 128)]

    module = types.ModuleType("rembg.sessions.u2net")
    module.U2netSession = FakeSession
    monkeypatch.setitem(sys.modules, "onnxruntime", ort)
    monkeypatch.setitem(sys.modules, "rembg.sessions.u2net", module)
    monkeypatch.setattr(importlib.metadata, "version", lambda _: "2.0.88")
    monkeypatch.setattr(sys, "argv", ["runner","--model",str(model),"--sha256",digest,
                                      "--input",str(source),"--output",str(output)])
    assert runner.main() == 0
    with Image.open(output) as image:
        assert image.getpixel((0,0))[3] == 64
    monkeypatch.setattr(sys, "argv", ["runner","--model",str(model),"--sha256","0"*64,"--probe"])
    assert runner.main() == 2


def test_upscale_preserves_alpha_and_bounds_output(tmp_path):
    import io
    from PIL import Image

    image = Image.new("RGBA", (8,6), (30,60,90,100))
    data = io.BytesIO()
    image.save(data, format="PNG")
    with TestClient(create_app(tmp_path, TOKEN)) as client:
        digest = upload(client, data.getvalue())
        response = client.post("/v1/images/process", headers=AUTH,
                               json={"sha256":digest,"recipe":{"operation":"upscale","scale_factor":4}})
        job = wait_for(client, response.json()["id"])
        assert job["status"] == "completed" and job["result"]["dimensions_px"] == [32,24]
        output = client.get("/v1/artifacts/" + job["result"]["sha256"], headers=AUTH).content
        with Image.open(io.BytesIO(output)) as result:
            assert result.mode == "RGBA" and result.getchannel("A").getextrema() == (100,100)
        assert client.post("/v1/images/process", headers=AUTH,
                           json={"sha256":digest,"recipe":{"operation":"upscale","scale_factor":3}}).status_code == 422
        oversized = io.BytesIO()
        Image.new("RGB", (1025,1025)).save(oversized, format="PNG")
        digest = upload(client, oversized.getvalue())
        response = client.post("/v1/images/process", headers=AUTH,
                               json={"sha256":digest,"recipe":{"operation":"upscale","scale_factor":2}})
        assert wait_for(client, response.json()["id"])["status"] == "failed"


def test_saved_recipe_versions_validate_and_survive_restart(tmp_path):
    document = {"schema_version":1,"name":"Scale and inspect","steps":[
        {"id":"scale","operation":"transform_stl","scale":2},
        {"id":"inspect","operation":"analyze_stl","input":"scale"}]}
    with TestClient(create_app(tmp_path, TOKEN)) as client:
        assert client.post("/v1/recipes", json=document).status_code == 401
        response = client.post("/v1/recipes", headers=AUTH, json=document)
        assert response.status_code == 201 and response.json()["version"] == 1
        recipe_id = response.json()["id"]
        updated = {**document,"steps":[{"id":"inspect","operation":"analyze_stl"}]}
        assert client.post(f"/v1/recipes/{recipe_id}/versions", headers=AUTH,
                           json={**updated,"name":"Other"}).status_code == 409
        response = client.post(f"/v1/recipes/{recipe_id}/versions", headers=AUTH, json=updated)
        assert response.status_code == 201 and response.json()["version"] == 2
        assert client.post("/v1/recipes", headers=AUTH,
                           json={**document,"steps":[{"id":"bad","operation":"analyze_stl","input":"missing"}]}).status_code == 422
        assert client.post("/v1/recipes", headers=AUTH, json={**document,"schema_version":2}).status_code == 422
    with TestClient(create_app(tmp_path, TOKEN)) as client:
        assert client.get("/v1/recipes", headers=AUTH).json()["recipes"][0]["version"] == 2
        first = client.get(f"/v1/recipes/{recipe_id}?version=1", headers=AUTH).json()
        assert first["document"]["steps"][0]["scale"] == 2
        assert client.get(f"/v1/recipes/{recipe_id}", headers=AUTH).json()["version"] == 2
        assert client.get(f"/v1/recipes/{recipe_id}?version=3", headers=AUTH).status_code == 404


def test_segmentation_exports_edge_connected_parts(tmp_path):
    import io
    import json
    from zipfile import ZipFile
    from meshory.segmentation import split_stl

    triangles = [((0,0,0),(1,0,0),(0,1,0)), ((1,0,0),(1,1,0),(0,1,0)),
                 ((5,0,0),(6,0,0),(5,1,0))]
    records = [struct.pack("<12fH",0,0,1,*(v for p in tri for v in p),0) for tri in triangles]
    data = b"fixture".ljust(80,b"\0") + struct.pack("<I",len(records)) + b"".join(records)
    with TestClient(create_app(tmp_path, TOKEN)) as client:
        digest = upload(client, data)
        hashes = []
        for _ in range(2):
            response = client.post("/v1/jobs", headers=AUTH, json={"operation":"split_stl","sha256":digest})
            job = wait_for(client, response.json()["id"])
            assert job["status"] == "completed" and job["result"]["parts"] == 2
            hashes.append(job["result"]["sha256"])
        assert hashes[0] == hashes[1]
        package = client.get("/v1/artifacts/" + hashes[0], headers=AUTH).content
        with ZipFile(io.BytesIO(package)) as archive:
            manifest = json.loads(archive.read("manifest.json"))
            assert manifest["connectivity"] == "shared_exact_edge"
            assert manifest["source_sha256"] == digest
            assert manifest["source_triangles"] == manifest["output_triangles"] == 3
            assert job["result"]["source_sha256"] == digest
            assert [p["triangles"] for p in manifest["parts"]] == [2,1]
            assert archive.read("part-001.stl")[84:] == b"".join(records[:2])
            assert archive.read("part-002.stl")[84:] == records[2]
        assert client.post("/v1/jobs", headers=AUTH,
                           json={"operation":"split_stl","sha256":digest,"scale":2}).status_code == 422
    source = tmp_path / "source.stl"
    source.write_bytes(data)
    with pytest.raises(Cancelled):
        split_stl(source, tmp_path / "partial.zip", lambda _:None, lambda:True)
    calls = 0

    def cancel_while_writing():
        nonlocal calls
        calls += 1
        return calls >= 3

    interrupted = tmp_path / "interrupted.zip"
    with pytest.raises(Cancelled):
        split_stl(source, interrupted, lambda _:None, cancel_while_writing)
    assert not interrupted.exists()


def test_geometric_segmentation_splits_sharp_creases_and_preserves_exact_mode(tmp_path):
    import io
    import json
    from zipfile import ZipFile

    a, b, c = (0,0,0), (1,0,0), (0,1,0)
    d, e = (1,1,0), (1,0,1)
    triangles = ((a,b,c), (b,d,c), (d,b,e))
    source_data = b"crease fixture".ljust(80,b"\0") + struct.pack("<I",len(triangles)) + b"".join(
        struct.pack("<12fH", 0,0,1, *(value for point in triangle for value in point), 0)
        for triangle in triangles)
    with TestClient(create_app(tmp_path, TOKEN)) as client:
        digest = upload(client, source_data)
        segmented = client.post("/v1/jobs", headers=AUTH, json={
            "operation":"split_stl", "sha256":digest, "segmentation_angle_degrees":30}).json()
        result = wait_for(client, segmented["id"])
        assert result["status"] == "completed", result["error"]
        assert result["result"]["parts"] == 2
        assert result["result"]["segmentation_mode"] == "crease_angle_regions"
        assert result["result"]["segmentation_angle_degrees"] == 30
        package = client.get("/v1/artifacts/" + result["result"]["sha256"], headers=AUTH).content
        with ZipFile(io.BytesIO(package)) as archive:
            manifest = json.loads(archive.read("manifest.json"))
            assert manifest["connectivity"] == "crease_angle_regions"
            assert sorted(part["triangles"] for part in manifest["parts"]) == [1,2]
            assert manifest["source_triangles"] == manifest["output_triangles"] == 3
        exact = client.post("/v1/jobs", headers=AUTH,
                            json={"operation":"split_stl", "sha256":digest}).json()
        exact_result = wait_for(client, exact["id"])
        assert exact_result["status"] == "completed", exact_result["error"]
        assert exact_result["result"]["parts"] == 1
        assert client.get("/v1/artifacts/" + digest, headers=AUTH).content == source_data
        for angle in (0, 91):
            assert client.post("/v1/jobs", headers=AUTH, json={
                "operation":"split_stl", "sha256":digest,
                "segmentation_angle_degrees":angle}).status_code == 422
        assert client.post("/v1/jobs", headers=AUTH, json={
            "operation":"analyze_stl", "sha256":digest,
            "segmentation_angle_degrees":30}).status_code == 422


@pytest.mark.parametrize("source_format", ("obj", "ply"))
def test_geometric_segmentation_accepts_obj_and_ply_sources_with_lineage(tmp_path, source_format):
    import io
    import json
    from zipfile import ZipFile
    from meshory.mesh_convert import stl_to_obj, stl_to_ply

    a, b, c = (0,0,0), (1,0,0), (0,1,0)
    d, e = (1,1,0), (1,0,1)
    triangles = ((a,b,c), (b,d,c), (d,b,e))
    source_stl_bytes = b"crease fixture".ljust(80,b"\0") + struct.pack("<I",len(triangles)) + b"".join(
        struct.pack("<12fH", 0,0,1, *(value for point in triangle for value in point), 0)
        for triangle in triangles)
    source_stl = tmp_path / "crease.stl"
    source_path = tmp_path / ("crease." + source_format)
    source_stl.write_bytes(source_stl_bytes)
    converter = stl_to_obj if source_format == "obj" else stl_to_ply
    converter(source_stl, source_path, lambda _value: None, lambda: False)
    source_bytes = source_path.read_bytes()

    with TestClient(create_app(tmp_path / "service", TOKEN)) as client:
        digest = upload(client, source_bytes)
        response = client.post("/v1/jobs", headers=AUTH, json={
            "operation":"split_stl", "sha256":digest,
            "source_format":source_format, "segmentation_angle_degrees":30})
        assert response.status_code == 201
        job = wait_for(client, response.json()["id"])
        assert job["status"] == "completed", job.get("error")
        result = job["result"]
        assert result["parts"] == 2 and result["source_format"] == source_format
        assert result["source_sha256"] == digest
        assert result["source_conversion"]["input_sha256"] == digest
        assert result["source_conversion"]["triangles"] == 3
        package = client.get("/v1/artifacts/" + result["sha256"], headers=AUTH).content
        with ZipFile(io.BytesIO(package)) as archive:
            manifest = json.loads(archive.read("manifest.json"))
            assert manifest["source_format"] == source_format
            assert manifest["source_sha256"] == digest
            assert manifest["source_geometry_sha256"] == result["source_conversion"]["output_sha256"]
            assert manifest["source_conversion"]["input_sha256"] == digest
            assert manifest["source_triangles"] == manifest["output_triangles"] == 3
        assert client.get("/v1/artifacts/" + digest, headers=AUTH).content == source_bytes
        assert not list((tmp_path / "service" / "artifacts").glob("*.source.stl.partial"))
        assert client.post("/v1/jobs", headers=AUTH, json={
            "operation":"split_stl", "sha256":digest,
            "source_format":"glb"}).status_code == 422


def test_invalid_input_and_retry_are_durable(tmp_path):
    with TestClient(create_app(tmp_path, TOKEN)) as client:
        digest = upload(client, b"invalid")
        job_id = client.post("/v1/jobs", headers=AUTH, json={"operation": "analyze_stl", "sha256": digest}).json()["id"]
        assert wait_for(client, job_id)["status"] == "failed"
        retry_id = client.post("/v1/jobs/" + job_id + "/retry", headers=AUTH).json()["id"]
        assert wait_for(client, retry_id)["parent"] == job_id
    with TestClient(create_app(tmp_path, TOKEN)) as client:
        assert client.get("/v1/jobs/" + retry_id, headers=AUTH).json()["status"] == "failed"


def test_interrupted_jobs_resume_and_lock_is_exclusive(tmp_path):
    queue = Queue(tmp_path)
    queue.start()
    other = Queue(tmp_path)
    try:
        with pytest.raises(RuntimeError):
            other.start()
        job = queue.create({"operation": "analyze_stl", "sha256": "0" * 64, "scale": 1, "translation": [0, 0, 0]})
    finally:
        queue.close()
    with queue.connect() as db:
        db.execute("UPDATE jobs SET status='running' WHERE id=?", (job["id"],))
    with TestClient(create_app(tmp_path, TOKEN)) as client:
        assert client.get("/v1/jobs/" + job["id"], headers=AUTH).json()["status"] == "interrupted"
        assert client.post("/v1/jobs/" + job["id"] + "/resume", headers=AUTH).status_code == 200
        assert wait_for(client, job["id"])["status"] == "failed"


def test_mesh_bounds_degeneracy_and_cancel(tmp_path):
    source = tmp_path / "source"
    source.write_bytes(stl(2048))
    with pytest.raises(Cancelled):
        process_stl(source, tmp_path / "partial", 1, (0, 0, 0), lambda _: None, lambda: True)
    malformed = bytearray(stl())
    struct.pack_into("<f", malformed, 96, float("nan"))
    source.write_bytes(malformed)
    with pytest.raises(ValueError, match="non-finite"):
        process_stl(source, None, 1, (0, 0, 0), lambda _: None, lambda: False)
    source.write_bytes(b"\0" * 80 + struct.pack("<I", 1) + b"\0" * 50)
    result = process_stl(source, None, 1, (0, 0, 0), lambda _: None, lambda: False)
    assert result["degenerate_triangles"] == 1
