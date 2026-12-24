"""Whitelisted, headless Blender OBJ operations behind the mesh-engine runner."""

from __future__ import annotations

import json
import math
from pathlib import Path
from typing import Callable

from .mesh_engines import MeshEngine, run_mesh_engine

BLENDER_OPERATIONS = {"quad_remesh", "decimate", "smooth", "transform", "uv_unwrap", "cleanup"}
MAX_TARGET_FACES = 25_000

_SCRIPT = r'''
import bpy
import json
import sys
from math import isfinite

if bpy.app.version < (4, 0, 0):
    raise RuntimeError("Meshory Blender provider requires Blender 4.0 or newer")
args = sys.argv[sys.argv.index("--") + 1:]
source, destination, settings_json = args
settings = json.loads(settings_json)
bpy.ops.wm.read_factory_settings(use_empty=True)
bpy.ops.wm.obj_import(filepath=source, validate_meshes=True)
objects = [obj for obj in bpy.context.scene.objects if obj.type == "MESH"]
if not objects:
    raise RuntimeError("OBJ import produced no mesh objects")

def activate(obj):
    bpy.ops.object.select_all(action="DESELECT")
    obj.select_set(True)
    bpy.context.view_layer.objects.active = obj

operation = settings["operation"]
if operation == "quad_remesh" and len(objects) != 1:
    raise RuntimeError("QuadriFlow accepts one mesh object per job")
for obj in objects:
    activate(obj)
    if operation == "quad_remesh":
        result = bpy.ops.object.quadriflow_remesh(
            mode="FACES", target_faces=settings["target_faces"],
            seed=settings["seed"], use_preserve_sharp=settings["preserve_sharp"],
            use_preserve_boundary=settings["preserve_boundary"])
        if "FINISHED" not in result:
            raise RuntimeError("QuadriFlow did not finish")
    elif operation == "decimate":
        modifier = obj.modifiers.new("MeshoryDecimate", "DECIMATE")
        modifier.ratio = settings["ratio"]
        bpy.ops.object.modifier_apply(modifier=modifier.name)
    elif operation == "smooth":
        modifier = obj.modifiers.new("MeshorySmooth", "SMOOTH")
        modifier.factor = settings["factor"]
        modifier.iterations = settings["iterations"]
        bpy.ops.object.modifier_apply(modifier=modifier.name)
    elif operation == "transform":
        obj.location = settings["translation"]
        obj.rotation_euler = settings["rotation_radians"]
        obj.scale = settings["scale"]
        bpy.ops.object.transform_apply(location=True, rotation=True, scale=True)
    elif operation == "uv_unwrap":
        bpy.ops.object.mode_set(mode="EDIT")
        bpy.ops.mesh.select_all(action="SELECT")
        bpy.ops.uv.smart_project(island_margin=settings["island_margin"])
        bpy.ops.object.mode_set(mode="OBJECT")
    elif operation == "cleanup":
        bpy.ops.object.mode_set(mode="EDIT")
        bpy.ops.mesh.select_all(action="SELECT")
        bpy.ops.mesh.merge_by_distance(distance=settings["merge_distance"])
        bpy.ops.mesh.normals_make_consistent(inside=False)
        bpy.ops.object.mode_set(mode="OBJECT")
    obj.data.validate(verbose=False, clean_customdata=False)

bpy.ops.object.select_all(action="DESELECT")
for obj in objects:
    obj.select_set(True)
bpy.context.view_layer.objects.active = objects[0]
bpy.ops.wm.obj_export(filepath=destination, export_selected_objects=True,
                      export_triangulated_mesh=False, export_materials=False,
                      apply_modifiers=True)
'''


def blender_settings(operation: str, values: dict) -> dict:
    """Validate and normalize a small set of reproducible Blender job options."""
    if operation not in BLENDER_OPERATIONS or not isinstance(values, dict):
        raise ValueError("Blender operation is unsupported")
    if operation == "quad_remesh":
        allowed = {"target_faces", "seed", "preserve_sharp", "preserve_boundary"}
        target = values.get("target_faces")
        if (values.keys() - allowed or not isinstance(target, int) or isinstance(target, bool)
                or not 4 <= target <= MAX_TARGET_FACES):
            raise ValueError("QuadriFlow settings are outside supported bounds")
        seed = values.get("seed", 0)
        if not isinstance(seed, int) or isinstance(seed, bool) or not 0 <= seed <= 2**31 - 1:
            raise ValueError("QuadriFlow seed is outside supported bounds")
        if any(not isinstance(values.get(key, False), bool)
               for key in ("preserve_sharp", "preserve_boundary")):
            raise ValueError("QuadriFlow preservation flags must be boolean")
        return {"operation": operation, "target_faces": values["target_faces"],
                "seed": seed, "preserve_sharp": values.get("preserve_sharp", False),
                "preserve_boundary": values.get("preserve_boundary", False)}
    if operation == "decimate":
        ratio = values.get("ratio")
        if (values.keys() != {"ratio"} or not isinstance(ratio, (int, float)) or
                isinstance(ratio, bool) or not 0.01 <= ratio <= 1):
            raise ValueError("Decimation ratio must be between 0.01 and 1")
        return {"operation": operation, "ratio": float(ratio)}
    if operation == "smooth":
        factor, iterations = values.get("factor"), values.get("iterations")
        if (values.keys() != {"factor", "iterations"} or
                not isinstance(factor, (int, float)) or isinstance(factor, bool) or not -1 <= factor <= 1 or
                not isinstance(iterations, int) or isinstance(iterations, bool) or
                not 1 <= iterations <= 10):
            raise ValueError("Smoothing settings are outside supported bounds")
        return {"operation": operation, "factor": float(factor), "iterations": iterations}
    if operation == "transform":
        if values.keys() != {"translation", "rotation_radians", "scale"}:
            raise ValueError("Transform settings are incomplete")
        vectors = [values[key] for key in ("translation", "rotation_radians", "scale")]
        if any(not isinstance(vector, (list, tuple)) or len(vector) != 3 for vector in vectors):
            raise ValueError("Transform vectors must contain three values")
        if any(not isinstance(value, (int, float)) or isinstance(value, bool) or
               not math.isfinite(value) or abs(value) > 1_000_000
               for vector in vectors for value in vector):
            raise ValueError("Transform values are outside supported bounds")
        if any(value == 0 for value in vectors[2]):
            raise ValueError("Transform scale values must be nonzero")
        return {"operation": operation, **{key: [float(x) for x in values[key]]
                for key in ("translation", "rotation_radians", "scale")}}
    if operation == "cleanup":
        distance = values.get("merge_distance")
        if (values.keys() != {"merge_distance"} or
                not isinstance(distance, (int, float)) or isinstance(distance, bool) or
                not math.isfinite(distance) or not 0 <= distance <= 50):
            raise ValueError("Merge distance is outside supported bounds")
        return {"operation": operation, "merge_distance": float(distance)}
    margin = values.get("island_margin")
    if (values.keys() != {"island_margin"} or not isinstance(margin, (int, float)) or
            isinstance(margin, bool) or not math.isfinite(margin) or not 0 <= margin <= 0.5):
        raise ValueError("UV island margin is outside supported bounds")
    return {"operation": operation, "island_margin": float(margin)}


def run_blender_operation(engine: MeshEngine, input_path: Path, scratch_root: Path,
                          operation: str, values: dict, timeout_seconds: int,
                          progress: Callable[[float], None],
                          cancelled: Callable[[], bool],
                          validate_output: Callable[[Path], dict],
                          publish_output: Callable[[Path, str, dict], dict]) -> dict:
    """Run one deterministic, whitelisted Blender operation through the provider boundary."""
    settings_json = json.dumps(blender_settings(operation, values), separators=(",", ":"),
                               allow_nan=False)

    def build_arguments(source: Path, output: Path) -> list[str]:
        script = output.parent / "meshory_blender_job.py"
        script.write_text(_SCRIPT, encoding="utf-8", newline="\n")
        return ["--background", "--factory-startup", "--python", str(script),
                "--", str(source), str(output), settings_json]

    return run_mesh_engine(engine, input_path, scratch_root, "blender-output.obj",
                           build_arguments, timeout_seconds, 64 * 1024 * 1024,
                           progress, cancelled, validate_output, publish_output)
