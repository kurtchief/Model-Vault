import json
import sys
from pathlib import Path

import pytest

import meshory.blender_adapter as adapter
from meshory.mesh_engines import MeshEngine


def test_blender_settings_are_bounded_and_normalized():
    assert adapter.blender_settings("quad_remesh", {"target_faces": 4000}) == {
        "operation": "quad_remesh", "target_faces": 4000, "seed": 0,
        "preserve_sharp": False, "preserve_boundary": False}
    assert adapter.blender_settings("decimate", {"ratio": 0.5})["ratio"] == 0.5
    assert adapter.blender_settings("cleanup", {"merge_distance": 0.001}) == {
        "operation": "cleanup", "merge_distance": 0.001}
    assert adapter.blender_settings(
        "transform", {"translation": (0, 0, 1), "rotation_radians": (0, 0, 0),
                      "scale": (1, 1, 1)})["translation"] == [0.0, 0.0, 1.0]
    with pytest.raises(ValueError):
        adapter.blender_settings("quad_remesh", {"target_faces": 3})
    with pytest.raises(ValueError):
        adapter.blender_settings("decimate", {"ratio": 0, "script": "bad"})
    with pytest.raises(ValueError):
        adapter.blender_settings("cleanup", {"merge_distance": float("inf")})
    with pytest.raises(ValueError):
        adapter.blender_settings("transform", {
            "translation": (0, 0, 0), "rotation_radians": (0, 0, 0),
            "scale": (1, float("nan"), 1)})


def test_blender_headless_script_compiles_and_command_isolated(tmp_path, monkeypatch):
    compile(adapter._SCRIPT, "meshory_blender_job.py", "exec")
    source = tmp_path / "input.obj"
    source.write_text("v 0 0 0\n", encoding="ascii")
    engine = MeshEngine("blender", "Blender", Path(sys.executable), "synthetic", ())
    captured = {}

    def fake_runner(received_engine, input_path, scratch_root, output_name,
                    build_arguments, timeout_seconds, max_output_bytes, *callbacks):
        scratch_root.mkdir(parents=True)
        output = scratch_root / output_name
        arguments = build_arguments(input_path, output)
        script_index = arguments.index("--python") + 1
        script = Path(arguments[script_index])
        compile(script.read_text(encoding="utf-8"), str(script), "exec")
        settings = json.loads(arguments[-1])
        captured.update(engine=received_engine.id, arguments=arguments,
                        settings=settings, script=script.read_text(encoding="utf-8"),
                        timeout=timeout_seconds, output_limit=max_output_bytes)
        return {"synthetic": True}

    monkeypatch.setattr(adapter, "run_mesh_engine", fake_runner)
    result = adapter.run_blender_operation(
        engine, source, tmp_path / "scratch", "quad_remesh",
        {"target_faces": 2400, "seed": 19, "preserve_sharp": True},
        60, lambda _value: None, lambda: False,
        lambda _path: {"valid": True}, lambda *_args: {})
    assert result == {"synthetic": True}
    assert captured["engine"] == "blender"
    assert captured["arguments"][:3] == ["--background", "--factory-startup", "--python"]
    assert captured["settings"]["target_faces"] == 2400
    assert captured["timeout"] == 60 and captured["output_limit"] == 64 * 1024 * 1024
    assert "bpy.ops.object.quadriflow_remesh" in captured["script"]


@pytest.mark.parametrize("operation,settings", [
    ("smooth", {"factor": 0.2, "iterations": 4}),
    ("uv_unwrap", {"island_margin": 0.02}),
    ("decimate", {"ratio": 0.35}),
    ("cleanup", {"merge_distance": 0.0001}),
])
def test_blender_script_contains_shared_operations(operation, settings):
    normalized = adapter.blender_settings(operation, settings)
    assert normalized["operation"] == operation
    assert f'operation == "{operation}"' in adapter._SCRIPT


def test_blender_cleanup_merges_close_vertices_and_recalculates_normals():
    assert "bpy.ops.mesh.merge_by_distance" in adapter._SCRIPT
    assert "bpy.ops.mesh.normals_make_consistent(inside=False)" in adapter._SCRIPT

