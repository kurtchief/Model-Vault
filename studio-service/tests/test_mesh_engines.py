import hashlib
import os
import shutil
import subprocess
import sys
import time
from pathlib import Path

import pytest

from meshory.mesh import Cancelled
from meshory.mesh_engines import (MeshEngine, _windows_blender_candidates,
                                  autoremesher_arguments, discover_mesh_engines,
                                  instant_meshes_arguments,
                                  run_mesh_engine, _terminate_engine_process)


def test_autoremesher_arguments_follow_documented_headless_cli(tmp_path):
    source = tmp_path / "input.obj"
    output = tmp_path / "remeshed.obj"
    report = tmp_path / "report.txt"
    args = autoremesher_arguments(source, output, report, 12000,
                                  edge_scaling=1.25, sharp_edge=75,
                                  smooth_normal=0.2, adaptivity=0.8, anisotropy=0.9)
    assert args == ["--input", str(source), "--output", str(output),
                    "--report", str(report), "--target-quads", "12000",
                    "--edge-scaling", "1.25", "--sharp-edge", "75",
                    "--smooth-normal", "0.2", "--adaptivity", "0.8",
                    "--anisotropy", "0.9"]


@pytest.mark.parametrize("kwargs", [
    {"target_quads": 3}, {"target_quads": 1_000_001},
    {"target_quads": 400, "edge_scaling": 0},
    {"target_quads": 400, "sharp_edge": 181},
    {"target_quads": 400, "smooth_normal": 1.1},
    {"target_quads": 400, "adaptivity": -0.1},
    {"target_quads": 400, "anisotropy": 1.1},
])
def test_autoremesher_arguments_reject_out_of_bounds_options(tmp_path, kwargs):
    with pytest.raises(ValueError):
        autoremesher_arguments(tmp_path / "a.obj", tmp_path / "b.obj",
                               tmp_path / "report.txt", **kwargs)


def test_instant_meshes_arguments_follow_deterministic_batch_cli(tmp_path):
    source, output = tmp_path / "input.obj", tmp_path / "output.obj"
    assert instant_meshes_arguments(source, output, 8000, 45, 3) == [
        "--output", str(output), "--faces", "8000", "--deterministic",
        "--crease", "45", "--smooth", "3", str(source)]


@pytest.mark.parametrize("target,crease,smooth", [
    (3, 90, 2), (25_001, 90, 2), (100, -1, 2), (100, 181, 2),
    (100, 90, -1), (100, 90, 11), (100, 90, True),
])
def test_instant_meshes_arguments_reject_out_of_bounds_settings(tmp_path, target, crease, smooth):
    with pytest.raises(ValueError):
        instant_meshes_arguments(tmp_path / "input.obj", tmp_path / "output.obj",
                                 target, crease, smooth)


def test_engine_discovery_uses_config_and_path_without_exposing_executable(tmp_path):
    configured = tmp_path / "portable" / "blender.exe"
    configured.parent.mkdir()
    configured.write_bytes(b"synthetic executable placeholder")
    calls = []

    def locate(name):
        calls.append(name)
        return None

    engines = discover_mesh_engines(
        configured_paths={"blender": str(configured)}, environ={}, which=locate,
        version_probe=lambda path, arguments: "Blender 5.3.0")
    blender = next(engine for engine in engines if engine.id == "blender")
    auto = next(engine for engine in engines if engine.id == "autoremesher")
    assert blender.available and blender.version == "Blender 5.3.0"
    assert blender.capabilities == ("quad_remesh", "decimate", "smooth", "transform", "uv_unwrap", "geometry_cleanup")
    assert not auto.available and auto.version is None
    assert blender.executable == configured.resolve()
    assert "executable" not in blender.public_record()
    assert "blender" not in calls


def test_blender_standard_locations_are_derived_from_environment(tmp_path):
    program_files = tmp_path / "program-files"
    local_data = tmp_path / "local-data"
    installed = program_files / "Blender Foundation" / "Blender 5.3" / "blender.exe"
    portable = local_data / "Programs" / "Blender Foundation" / "Blender 4.5" / "blender.exe"
    installed.parent.mkdir(parents=True)
    portable.parent.mkdir(parents=True)
    installed.write_bytes(b"synthetic")
    portable.write_bytes(b"synthetic")
    paths = _windows_blender_candidates({"PROGRAMFILES": str(program_files),
                                         "LOCALAPPDATA": str(local_data)})
    assert installed in paths and portable in paths


def test_models_endpoint_reports_optional_mesh_engine_capabilities(tmp_path, monkeypatch):
    from fastapi.testclient import TestClient
    import meshory.api as api

    monkeypatch.setattr(api, "discover_mesh_engines", lambda: [
        MeshEngine("blender", "Blender", None, None, ("quad_remesh", "uv_unwrap"))])
    with TestClient(api.create_app(tmp_path, "x" * 40)) as client:
        result = client.get("/v1/models", headers={"Authorization": "Bearer " + "x" * 40}).json()
    assert result["mesh_engines"] == [{
        "id": "blender", "name": "Blender", "status": "disabled", "version": None,
        "capabilities": ["quad_remesh", "uv_unwrap"], "optional": True}]


def test_external_provider_executes_validates_publishes_and_cleans_scratch(tmp_path):
    source = tmp_path / "source.stl"
    source.write_bytes(b"synthetic input")
    scratch = tmp_path / "scratch"
    artifact = tmp_path / "published.stl"
    engine = MeshEngine("test", "Synthetic test command", Path(sys.executable),
                        "Python test runtime", ("test_mesh",))

    def arguments(input_path, output_path):
        code = "from pathlib import Path; import sys; Path(sys.argv[2]).write_bytes(Path(sys.argv[1]).read_bytes()+b'-processed')"
        return ["-c", code, str(input_path), str(output_path)]

    def validate(path):
        assert path.read_bytes() == b"synthetic input-processed"
        return {"valid": True, "capability": "test_mesh", "triangles": 12}

    def publish(path, digest, metadata):
        shutil.copyfile(path, artifact)
        assert digest == hashlib.sha256(artifact.read_bytes()).hexdigest()
        return {"format": "synthetic-test"}

    progress = []
    result = run_mesh_engine(engine, source, scratch, "result.stl", arguments,
                             timeout_seconds=5, max_output_bytes=1024,
                             progress=progress.append, cancelled=lambda: False,
                             validate_output=validate, publish_output=publish)
    assert artifact.read_bytes() == b"synthetic input-processed"
    assert result["engine_id"] == "test" and result["engine_version"] == "Python test runtime"
    assert result["validation"]["triangles"] == 12
    assert progress == [0.05, 0.1, 0.9, 1.0]
    assert list(scratch.iterdir()) == []
    assert source.read_bytes() == b"synthetic input"


def test_external_provider_rejects_invalid_geometry_and_cleans_scratch(tmp_path):
    source = tmp_path / "source.obj"
    source.write_text("synthetic input", encoding="ascii")
    scratch = tmp_path / "scratch"
    engine = MeshEngine("test", "Synthetic test command", Path(sys.executable), None, ())

    def arguments(_input_path, output_path):
        return ["-c", "from pathlib import Path; import sys; Path(sys.argv[1]).write_bytes(b'bad')",
                str(output_path)]

    with pytest.raises(ValueError, match="geometry validation"):
        run_mesh_engine(engine, source, scratch, "result.obj", arguments, 5, 1024,
                        lambda _: None, lambda: False,
                        lambda _path: {"valid": False}, lambda *_: pytest.fail("invalid output published"))
    assert list(scratch.iterdir()) == []


def test_external_provider_cancellation_and_timeout_clean_temporary_artifacts(tmp_path):
    source = tmp_path / "source.obj"
    source.write_text("synthetic input", encoding="ascii")
    engine = MeshEngine("test", "Synthetic test command", Path(sys.executable), None, ())

    def sleeping_arguments(_input_path, _output_path):
        return ["-c", "import time; time.sleep(5)"]

    scratch_cancel = tmp_path / "cancelled"
    checks = 0

    def cancel():
        nonlocal checks
        checks += 1
        return checks >= 2

    with pytest.raises(Cancelled):
        run_mesh_engine(engine, source, scratch_cancel, "result.obj", sleeping_arguments, 5, 1024,
                        lambda _: None, cancel, lambda _: {"valid": True}, lambda *_: {})
    assert list(scratch_cancel.iterdir()) == []

    scratch_timeout = tmp_path / "timeout"
    started = time.monotonic()
    with pytest.raises(ValueError, match="time limit"):
        run_mesh_engine(engine, source, scratch_timeout, "result.obj", sleeping_arguments, 1, 1024,
                        lambda _: None, lambda: False, lambda _: {"valid": True}, lambda *_: {})
    assert time.monotonic() - started < 4
    assert list(scratch_timeout.iterdir()) == []


@pytest.mark.skipif(os.name != "nt", reason="verifies Windows taskkill process-tree behavior")
def test_engine_cancellation_terminates_descendant_processes_on_windows(tmp_path):
    child_pid_path = tmp_path / "child.pid"
    child_script = "import os,pathlib,sys,time; pathlib.Path(sys.argv[1]).write_text(str(os.getpid())); time.sleep(30)"
    parent_script = ("import subprocess,sys,time; "
                     f"subprocess.Popen([sys.executable, '-c', {child_script!r}, sys.argv[1]]); "
                     "time.sleep(30)")
    process = subprocess.Popen([sys.executable, "-c", parent_script, str(child_pid_path)],
                               creationflags=getattr(subprocess, "CREATE_NEW_PROCESS_GROUP", 0) |
                               getattr(subprocess, "CREATE_NO_WINDOW", 0))
    try:
        deadline = time.monotonic() + 5
        while not child_pid_path.exists() and time.monotonic() < deadline:
            time.sleep(0.01)
        assert child_pid_path.exists()
        child_pid = int(child_pid_path.read_text(encoding="ascii"))
        _terminate_engine_process(process)
        assert process.poll() is not None
        with pytest.raises(OSError):
            os.kill(child_pid, 0)
    finally:
        if process.poll() is None:
            _terminate_engine_process(process)


@pytest.mark.parametrize("output_name", ("..\\escape.obj", "../escape.obj", ""))
def test_external_provider_rejects_output_path_escape(tmp_path, output_name):
    source = tmp_path / "source.obj"
    source.write_text("synthetic input", encoding="ascii")
    engine = MeshEngine("test", "Synthetic test command", Path(sys.executable), None, ())
    with pytest.raises(ValueError, match="output name"):
        run_mesh_engine(engine, source, tmp_path / "scratch", output_name,
                        lambda *_: [], 5, 1024, lambda _: None, lambda: False,
                        lambda _: {"valid": True}, lambda *_: {})

