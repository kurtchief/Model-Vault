"""Versioned, bounded workflows over the installed CPU mesh operations."""

import hashlib
import os
import shutil
import tempfile
import uuid
from collections.abc import Callable
from pathlib import Path
from typing import Annotated, Literal

from pydantic import BaseModel, ConfigDict, Field, model_validator

from .mesh import Cancelled, process_stl
from .mesh_base import add_base_stl
from .mesh_edit import edit_stl, simplify_stl
from .mesh_boolean import boolean_stl
from .mesh_convert import obj_to_stl, ply_to_stl, stl_to_obj
from .mesh_deviation import (evaluate_deviation_limit, sampled_silhouette_error,
                             sampled_surface_deviation)
from .mesh_engines import MeshEngine, run_autoremesher, run_instant_meshes
from .blender_adapter import blender_settings, run_blender_operation
from .print_checks import inspect_print
from .svg_extrude import extrude_svg

Sha256 = Annotated[str, Field(pattern=r"^[0-9a-f]{64}$")]
StepId = Annotated[str, Field(pattern=r"^[a-z][a-z0-9_]{0,31}$")]


class Condition(BaseModel):
    model_config = ConfigDict(extra="forbid")
    step: StepId
    metric: Literal["triangles", "degenerate_triangles"]
    operator: Literal["gt", "lt", "eq", "gte", "lte"]
    value: Annotated[int, Field(ge=0, le=2_000_000)]

    def matches(self, results):
        measured = results.get(self.step, {}).get(self.metric)
        if measured is None:
            return False
        return {"gt": measured > self.value, "lt": measured < self.value,
                "eq": measured == self.value, "gte": measured >= self.value,
                "lte": measured <= self.value}[self.operator]


class Step(BaseModel):
    model_config = ConfigDict(extra="forbid", allow_inf_nan=False)
    id: StepId
    operation: Literal["analyze_stl", "transform_stl", "simplify_stl", "generate_lods", "repair_stl", "add_base", "svg_extrude", "quad_remesh", "boolean_stl", "blender_mesh"]
    input: str = "$source"
    operand: str | None = None
    boolean_operation: Literal["union", "difference", "intersection"] | None = None
    scale: Annotated[float, Field(gt=0, le=1_000_000)] = 1.0
    translation: tuple[float, float, float] = (0.0, 0.0, 0.0)
    target_triangles: Annotated[int, Field(ge=1, le=49_999)] | None = None
    target_quads: Annotated[int, Field(ge=4, le=25_000)] | None = None
    max_surface_deviation: Annotated[float, Field(gt=0, le=100_000)] | None = None
    remesher: Literal["autoremesher", "instant_meshes", "blender"] = "autoremesher"
    engine_operation: Literal["decimate", "smooth", "transform", "uv_unwrap", "cleanup"] | None = None
    engine_settings: dict = Field(default_factory=dict)
    lod_targets: Annotated[list[Annotated[int, Field(ge=1, le=49_999)]], Field(min_length=2, max_length=8)] | None = None
    base_shape: Literal["rectangular", "circular"] | None = None
    base_margin: Annotated[float, Field(ge=0, le=100)] | None = None
    base_thickness: Annotated[float, Field(gt=0, le=50)] | None = None
    width_mm: Annotated[float, Field(ge=1, le=500)] | None = None
    height_mm: Annotated[float, Field(ge=0.1, le=100)] | None = None
    bridge_mm: Annotated[float, Field(ge=0, le=10)] | None = None
    condition: Condition | None = None

    @model_validator(mode="after")
    def validate_parameters(self):
        if any(abs(v) > 1_000_000 for v in self.translation):
            raise ValueError("Translation exceeds supported bounds")
        if self.operation == "analyze_stl" and (self.scale != 1 or any(self.translation)):
            raise ValueError("Analysis does not accept transforms")
        if self.operation in ("simplify_stl", "generate_lods", "repair_stl", "add_base", "svg_extrude", "quad_remesh", "boolean_stl", "blender_mesh") and (self.scale != 1 or any(self.translation)):
            raise ValueError("Mesh processing does not accept transforms")
        if (self.operation == "simplify_stl") != (self.target_triangles is not None):
            raise ValueError("Target triangle count requires simplification")
        if (self.operation == "quad_remesh") != (self.target_quads is not None):
            raise ValueError("Target quad count requires remeshing")
        if self.operation not in ("quad_remesh", "blender_mesh") and self.remesher != "autoremesher":
            raise ValueError("Remesher selection requires quad remeshing")
        if self.max_surface_deviation is not None and self.operation not in ("simplify_stl", "generate_lods", "quad_remesh", "blender_mesh"):
            raise ValueError("A sampled surface-deviation limit requires mesh simplification or an external mesh operation")
        if self.operation == "blender_mesh":
            if self.engine_operation is None:
                raise ValueError("Blender workflow steps require an operation")
            try:
                blender_settings(self.engine_operation, self.engine_settings)
            except ValueError as exc:
                raise ValueError(f"Invalid Blender workflow settings: {exc}") from exc
        elif self.engine_operation is not None or self.engine_settings:
            raise ValueError("Blender parameters require a blender_mesh step")
        if self.operation == "boolean_stl":
            if self.operand is None or self.boolean_operation is None:
                raise ValueError("Boolean steps require an operand and operation")
            if self.operand == self.input:
                raise ValueError("Boolean operands must refer to different meshes")
        elif self.operand is not None or self.boolean_operation is not None:
            raise ValueError("Boolean parameters require a boolean_stl step")
        if (self.operation == "generate_lods") != (self.lod_targets is not None):
            raise ValueError("LOD targets require a generate_lods step")
        if self.lod_targets is not None and any(a <= b for a, b in zip(self.lod_targets, self.lod_targets[1:])):
            raise ValueError("LOD targets must be strictly descending")
        base_values = (self.base_shape, self.base_margin, self.base_thickness)
        if ((self.operation == "add_base" and not all(value is not None for value in base_values))
                or (self.operation != "add_base" and any(value is not None for value in base_values))):
            raise ValueError("A base shape, margin and thickness are required only for add_base")
        svg_values = (self.width_mm, self.height_mm, self.bridge_mm)
        if ((self.operation == "svg_extrude" and not all(value is not None for value in svg_values))
                or (self.operation != "svg_extrude" and any(value is not None for value in svg_values))):
            raise ValueError("SVG extrusion dimensions are required only for svg_extrude")
        if self.operation == "svg_extrude" and self.condition is not None:
            raise ValueError("SVG source extrusion cannot be conditional")
        return self


class Workflow(BaseModel):
    model_config = ConfigDict(extra="forbid")
    sha256: Sha256
    operand_sha256: Sha256 | None = None
    source_format: Literal["stl", "obj", "ply"] = "stl"
    steps: Annotated[list[Step], Field(min_length=1, max_length=16)]

    @model_validator(mode="after")
    def validate_connections(self):
        if self.operand_sha256 is not None and (
                len(self.steps) != 1 or self.steps[0].operation != "boolean_stl"
                or self.steps[0].input != "$source"
                or self.steps[0].operand != "$operand"):
            raise ValueError("A secondary artifact is supported only by a standalone two-input Boolean step")
        if self.source_format != "stl" and (
                self.steps[0].operation not in ("transform_stl", "simplify_stl", "generate_lods",
                                                "repair_stl", "add_base", "quad_remesh",
                                                "boolean_stl", "blender_mesh") or
                self.steps[0].condition is not None):
            raise ValueError("OBJ and PLY workflow inputs require an unconditional mesh-producing first step")
        meshes = {"$source"}
        if self.operand_sha256 is not None:
            meshes.add("$operand")
        ids, analyses = set(), set()
        for step in self.steps:
            if step.id in ids or step.input not in meshes:
                raise ValueError("Steps require unique IDs and an earlier mesh input")
            if step.operation == "boolean_stl" and step.operand not in meshes:
                raise ValueError("Boolean operands require an earlier mesh input")
            if step.operation == "svg_extrude" and (ids or step.input != "$source"):
                raise ValueError("SVG extrusion must be the first step and use the source SVG")
            if step.condition and step.condition.step not in analyses:
                raise ValueError("Conditions require an earlier analysis step")
            if step.operation == "blender_mesh" and step.engine_operation == "uv_unwrap":
                if step.condition is not None or len(self.steps) != len(ids) + 1:
                    raise ValueError("UV unwrap must be an unconditional final workflow step")
            if any(previous.operation == "blender_mesh" and previous.engine_operation == "uv_unwrap"
                   for previous in self.steps[:len(ids)]):
                raise ValueError("No workflow step may follow UV unwrap")
            ids.add(step.id)
            if step.operation in ("transform_stl", "simplify_stl", "generate_lods", "repair_stl", "add_base", "svg_extrude", "quad_remesh", "boolean_stl", "blender_mesh"):
                meshes.add(step.id)
            else:
                analyses.add(step.id)
        return self


class TemplateParameters(BaseModel):
    model_config = ConfigDict(extra="forbid", allow_inf_nan=False)
    sha256: Sha256
    scale: Annotated[float, Field(gt=0, le=1_000_000)] = 1.0
    translation: tuple[float, float, float] = (0.0, 0.0, 0.0)
    blender_cleanup: bool = False
    merge_distance: Annotated[float, Field(ge=0, le=50)] = 0.01
    max_surface_deviation: Annotated[float, Field(gt=0, le=100_000)] | None = None

    @model_validator(mode="after")
    def validate_cleanup_template(self):
        if not self.blender_cleanup and self.merge_distance != 0.01:
            raise ValueError("Merge distance requires Blender cleanup")
        if self.max_surface_deviation is not None and not self.blender_cleanup:
            raise ValueError("Sampled surface-deviation limit requires Blender cleanup")
        return self


TEMPLATES = {
    "inspect_stl": {"version": 1, "name": "Inspect binary STL", "transform": False},
    "transform_stl": {"version": 1, "name": "Transform binary STL", "transform": True},
    "transform_inspect": {"version": 1, "name": "Transform and inspect STL", "transform": True},
}


def template_workflow(name: str, parameters: TemplateParameters) -> Workflow:
    steps = []
    last_mesh = "$source"
    if TEMPLATES[name]["transform"]:
        steps.append(Step(id="transform", operation="transform_stl", scale=parameters.scale,
                          translation=parameters.translation))
        last_mesh = "transform"
    elif parameters.scale != 1 or any(parameters.translation):
        raise ValueError("Inspection does not accept transform parameters")
    if parameters.blender_cleanup:
        if name != "transform_inspect":
            raise ValueError("Blender cleanup is supported only by transform_inspect")
        steps.append(Step(id="cleanup", operation="blender_mesh",
                          input=last_mesh,
                          engine_operation="cleanup",
                          engine_settings={"merge_distance": parameters.merge_distance},
                          max_surface_deviation=parameters.max_surface_deviation))
        last_mesh = "cleanup"
    if name in ("inspect_stl", "transform_inspect"):
        steps.append(Step(id="inspect", operation="analyze_stl", input=last_mesh))
    return Workflow(sha256=parameters.sha256, steps=steps)


def workflow_step_rerun_request(job: dict, step_id: str) -> dict:
    """Build a durable single-step workflow from a completed workflow history."""
    if job.get("status") != "completed" or not isinstance(job.get("result"), dict):
        raise ValueError("Only completed workflows can rerun a step")
    request = job.get("request")
    if not isinstance(request, dict) or request.get("operation") != "workflow":
        raise ValueError("The selected job is not a workflow")
    try:
        workflow = Workflow.model_validate({
            "sha256": request.get("sha256"),
            "operand_sha256": request.get("operand_sha256"),
            "source_format": request.get("source_format", "stl"),
            "steps": request.get("steps"),
        })
    except ValueError:
        raise ValueError("The stored workflow request is invalid") from None
    results = job["result"].get("steps")
    if not isinstance(results, list) or len(results) != len(workflow.steps):
        raise ValueError("The completed workflow step history is incomplete")

    mesh_digests = {"$source": workflow.sha256}
    if workflow.operand_sha256 is not None:
        mesh_digests["$operand"] = workflow.operand_sha256
    mesh_operations = {"transform_stl", "simplify_stl", "generate_lods", "repair_stl",
                       "add_base", "svg_extrude", "quad_remesh", "boolean_stl",
                       "blender_mesh"}
    for step, recorded in zip(workflow.steps, results):
        if (not isinstance(recorded, dict) or recorded.get("id") != step.id
                or recorded.get("operation") != step.operation
                or not isinstance(recorded.get("result"), dict)):
            raise ValueError("The completed workflow step history does not match its request")
        result = recorded["result"]
        if step.id == step_id:
            if result.get("skipped") is True:
                raise ValueError("A skipped workflow step cannot be rerun")
            input_digest = mesh_digests.get(step.input)
            if input_digest is None:
                raise ValueError("The selected step's input artifact is unavailable")
            rerun_step = step.model_dump(mode="json")
            rerun_step["input"] = "$source"
            rerun_step["condition"] = None
            source_format = workflow.source_format if step.input == "$source" else "stl"
            operand_digest = None
            if step.operation == "boolean_stl":
                operand_digest = mesh_digests.get(step.operand)
                if operand_digest is None:
                    raise ValueError("The Boolean step's second input artifact is unavailable")
                rerun_step["operand"] = "$operand"
            try:
                rerun = Workflow(sha256=input_digest, operand_sha256=operand_digest,
                                 source_format=source_format,
                                 steps=[rerun_step])
            except ValueError:
                raise ValueError("The selected step cannot run independently") from None
            payload = {"operation": "workflow", **rerun.model_dump(mode="json"),
                       "rerun_of": {"job_id": job.get("id"), "step_id": step.id}}
            if isinstance(request.get("template"), dict):
                payload["template"] = request["template"]
            return payload
        if step.operation in mesh_operations:
            digest = result.get("sha256")
            if (not isinstance(digest, str) or len(digest) != 64
                    or any(character not in "0123456789abcdef" for character in digest)):
                raise ValueError("The completed workflow is missing a step artifact")
            mesh_digests[step.id] = digest
    raise ValueError("Workflow step not found")


def run_workflow(root: Path, request: dict, progress: Callable[[float], None],
                 cancelled: Callable[[], bool], publish=None,
                 mesh_engines: tuple[MeshEngine, ...] = (), timeout_seconds: int = 1800) -> dict:
    source_format = request.get("source_format", "stl")
    if source_format == "stl":
        return _run_workflow(root, request, progress, cancelled, publish,
                             mesh_engines, timeout_seconds)
    if source_format not in ("obj", "ply"):
        raise ValueError("Workflow input format is unsupported")

    source = root / request["sha256"]
    with tempfile.TemporaryDirectory(prefix=".workflow-input-", dir=root) as staging:
        converted = Path(staging) / "source.stl.partial"
        converter = obj_to_stl if source_format == "obj" else ply_to_stl
        conversion = converter(source, converted,
                               lambda value: progress(value * 0.1), cancelled)
        if conversion.get("source_sha256") != request["sha256"]:
            raise ValueError("Workflow source changed during format conversion")
        result = _run_workflow(
            root, request, lambda value: progress(0.1 + value * 0.9), cancelled,
            publish, mesh_engines, timeout_seconds, source_path=converted,
            source_conversion={"source_format": source_format, "format": "stl",
                               "input_sha256": request["sha256"],
                               "triangles": conversion["triangles"],
                               "input_bytes": conversion["input_bytes"],
                               "output_bytes": conversion["output_bytes"]})
        return result


def _run_workflow(root: Path, request: dict, progress: Callable[[float], None],
                  cancelled: Callable[[], bool], publish=None,
                  mesh_engines: tuple[MeshEngine, ...] = (), timeout_seconds: int = 1800,
                  source_path: Path | None = None, source_conversion: dict | None = None) -> dict:
    workflow = Workflow.model_validate({"sha256": request["sha256"],
                                        "operand_sha256": request.get("operand_sha256"),
                                        "source_format": request.get("source_format", "stl"),
                                        "steps": request["steps"]})
    meshes = {"$source": workflow.sha256}
    mesh_paths = {"$source": source_path or root / workflow.sha256}
    if workflow.operand_sha256 is not None:
        meshes["$operand"] = workflow.operand_sha256
        mesh_paths["$operand"] = root / workflow.operand_sha256
    results = []
    measurements = {}
    count = len(workflow.steps)
    for index, step in enumerate(workflow.steps):
        if cancelled():
            raise Cancelled()
        if step.condition and not step.condition.matches(measurements):
            skipped = {"skipped": True}
            if step.operation in ("transform_stl", "simplify_stl", "generate_lods", "repair_stl", "add_base", "svg_extrude", "quad_remesh", "boolean_stl", "blender_mesh"):
                meshes[step.id] = meshes[step.input]
                mesh_paths[step.id] = mesh_paths[step.input]
                skipped.update({"sha256": meshes[step.input], "format": "stl"})
            results.append({"id": step.id, "operation": step.operation, "result": skipped})
            progress((index + 1) / count)
            continue
        temporary = root / (uuid.uuid4().hex + ".partial") if step.operation in ("transform_stl", "simplify_stl", "repair_stl", "add_base", "svg_extrude", "quad_remesh", "boolean_stl", "blender_mesh") else None
        try:
            step_progress = lambda value: progress((index + value) / count)
            if step.operation == "generate_lods":
                current = meshes[step.input]
                current_path = mesh_paths[step.input]
                original_path = mesh_paths["$source"]
                staged = []
                try:
                    for level, target in enumerate(step.lod_targets):
                        if cancelled():
                            raise Cancelled()
                        level_temp = root / (uuid.uuid4().hex + ".partial")
                        try:
                            level_result = simplify_stl(
                                current_path, level_temp, target,
                                lambda value: progress((index + (level + value * 0.8) /
                                                        len(step.lod_targets)) / count),
                                cancelled)
                            level_result["silhouette_error"] = sampled_silhouette_error(
                                original_path, level_temp, cancelled)
                            if step.max_surface_deviation is not None:
                                deviation = sampled_surface_deviation(original_path, level_temp, cancelled)
                                quality_gate = evaluate_deviation_limit(deviation, step.max_surface_deviation)
                                if not quality_gate["passed"]:
                                    message = ("LOD output could not be verified within the requested sampled deviation limit"
                                               if quality_gate["status"] == "unverified" else
                                               "LOD output exceeds the requested sampled deviation limit")
                                    raise ValueError(message)
                                level_result["surface_deviation"] = deviation
                                level_result["quality_gate"] = quality_gate
                            progress((index + (level + 0.9) / len(step.lod_targets)) / count)
                            digest = hashlib.sha256()
                            with level_temp.open("rb") as stream:
                                for chunk in iter(lambda: stream.read(1024 * 1024), b""):
                                    if cancelled():
                                        raise Cancelled()
                                    digest.update(chunk)
                            checksum = digest.hexdigest()
                            staged.append((level_temp, checksum, {**level_result, "sha256": checksum}))
                            progress((index + (level + 1) / len(step.lod_targets)) / count)
                            current = checksum
                            current_path = level_temp
                        except Exception:
                            level_temp.unlink(missing_ok=True)
                            raise
                    for level_temp, checksum, _ in staged:
                        if publish:
                            publish(level_temp, checksum)
                        else:
                            os.replace(level_temp, root / checksum)
                    meshes[step.id] = current
                    mesh_paths[step.id] = root / current
                    result = {"format": "stl", "sha256": current,
                              "lods": [item[2] for item in staged]}
                finally:
                    for level_temp, _, _ in staged:
                        level_temp.unlink(missing_ok=True)
            elif step.operation == "simplify_stl":
                input_path = mesh_paths[step.input]
                result = simplify_stl(input_path, temporary,
                                      step.target_triangles,
                                      lambda value: step_progress(value * 0.8), cancelled)
                result["silhouette_error"] = sampled_silhouette_error(input_path, temporary, cancelled)
                step_progress(0.9)
                if step.max_surface_deviation is not None:
                    deviation = sampled_surface_deviation(input_path, temporary, cancelled)
                    quality_gate = evaluate_deviation_limit(deviation, step.max_surface_deviation)
                    if not quality_gate["passed"]:
                        message = ("Simplified output could not be verified within the requested sampled deviation limit"
                                   if quality_gate["status"] == "unverified" else
                                   "Simplified output exceeds the requested sampled deviation limit")
                        raise ValueError(message)
                    result["surface_deviation"] = deviation
                    result["quality_gate"] = quality_gate
                step_progress(1.0)
            elif step.operation == "repair_stl":
                intermediate = root / (uuid.uuid4().hex + ".partial")
                try:
                    oriented = edit_stl(mesh_paths[step.input], intermediate, "orient_stl", 1, 0.25, 0,
                                        lambda value: step_progress(value * 0.5), cancelled)
                    filled = edit_stl(intermediate, temporary, "fill_triangle_holes", 1, 0.25, 0,
                                      lambda value: step_progress(0.5 + value * 0.5), cancelled)
                    result = {**filled, "repair_report": {
                        "reoriented_faces": oriented["reoriented_faces"],
                        "closed_components": oriented["closed_components"],
                        "added_triangles": filled["added_triangles"],
                        "unfilled_holes": filled["unfilled_holes"],
                        "source_preserved": True,
                    }}
                finally:
                    intermediate.unlink(missing_ok=True)
            elif step.operation == "quad_remesh":
                engine = next((item for item in mesh_engines
                               if item.id == step.remesher and item.available), None)
                if engine is None:
                    raise ValueError(f"Optional {step.remesher} mesh engine is unavailable")
                input_path = mesh_paths[step.input]
                obj_input = root / (uuid.uuid4().hex + ".obj.partial")
                try:
                    source_conversion = stl_to_obj(
                        input_path, obj_input,
                        lambda value: step_progress(value * 0.1), cancelled)

                    def validate_remesh(path):
                        validation_stl = path.with_name(path.name + ".validation.stl")
                        converted_obj = obj_to_stl(path, validation_stl,
                                                   lambda _value: None, cancelled)
                        topology = inspect_print(validation_stl, 1.0,
                                                 lambda _value: None, cancelled)
                        deviation = sampled_surface_deviation(input_path, validation_stl, cancelled)
                        quality_gate = evaluate_deviation_limit(deviation, step.max_surface_deviation)
                        return {"valid": converted_obj["triangles"] > 0 and converted_obj["quad_faces"] > 0 and quality_gate["passed"],
                                **({"error": "Remesh output could not be verified within the requested sampled deviation limit"}
                                   if not quality_gate["passed"] and quality_gate["status"] == "unverified" else
                                   {"error": "Remesh output exceeds the requested sampled deviation limit"}
                                   if not quality_gate["passed"] else {}),
                                "capability": "quad_remesh", "triangles": converted_obj["triangles"],
                                "quad_faces": converted_obj["quad_faces"], "target_quads": step.target_quads,
                                "quad_count_delta": converted_obj["quad_faces"] - step.target_quads,
                                "closed_consistent_edges": topology["closed_consistent_edges"],
                                "boundary_edges": topology["boundary_edges"],
                                "nonmanifold_edges": topology["nonmanifold_edges"],
                                "surface_deviation": deviation, "quality_gate": quality_gate}

                    def publish_remesh(path, _checksum, _metadata):
                        converted_obj = obj_to_stl(
                            path, temporary,
                            lambda value: step_progress(0.9 + value * 0.1), cancelled)
                        return {"format": "stl", "triangles": converted_obj["triangles"]}

                    if step.remesher == "blender":
                        result = run_blender_operation(
                            engine, obj_input, root, "quad_remesh",
                            {"target_faces": step.target_quads}, timeout_seconds,
                            step_progress, cancelled, validate_remesh, publish_remesh)
                    else:
                        runner = run_autoremesher if step.remesher == "autoremesher" else run_instant_meshes
                        result = runner(engine, obj_input, root, step.target_quads,
                                        timeout_seconds, step_progress, cancelled,
                                        validate_remesh, publish_remesh)
                finally:
                    obj_input.unlink(missing_ok=True)
            elif step.operation == "boolean_stl":
                result = boolean_stl(mesh_paths[step.input], mesh_paths[step.operand],
                                     temporary, step.boolean_operation,
                                     step_progress, cancelled)
            elif step.operation == "blender_mesh":
                engine = next((item for item in mesh_engines
                               if item.id == "blender" and item.available), None)
                if engine is None:
                    raise ValueError("Optional Blender mesh engine is unavailable")
                input_path = mesh_paths[step.input]
                obj_input = root / (uuid.uuid4().hex + ".obj.partial")
                try:
                    source_conversion = stl_to_obj(
                        input_path, obj_input,
                        lambda value: step_progress(value * 0.1), cancelled)

                    def validate_blender_output(path):
                        validation_stl = path.with_name(path.name + ".validation.stl")
                        converted = obj_to_stl(path, validation_stl,
                                               lambda _value: None, cancelled)
                        topology = inspect_print(validation_stl, 1.0,
                                                 lambda _value: None, cancelled)
                        uv_coordinates = 0
                        with path.open("rb") as stream:
                            while True:
                                if cancelled():
                                    raise Cancelled()
                                line = stream.readline(4097)
                                if not line:
                                    break
                                if len(line) > 4096 or not line.endswith(b"\n"):
                                    raise ValueError("Blender OBJ output contains an oversized line")
                                if line.startswith(b"vt "):
                                    uv_coordinates += 1
                        deviation = (sampled_surface_deviation(input_path, validation_stl, cancelled)
                                     if step.max_surface_deviation is not None else None)
                        quality_gate = evaluate_deviation_limit(deviation, step.max_surface_deviation)
                        valid = converted["triangles"] > 0 and (
                            step.engine_operation != "uv_unwrap" or uv_coordinates > 0
                        ) and quality_gate["passed"]
                        return {"valid": valid,
                                **({"error": "Blender output could not be verified within the requested sampled deviation limit"}
                                   if not quality_gate["passed"] and quality_gate["status"] == "unverified" else
                                   {"error": "Blender output exceeds the requested sampled deviation limit"}
                                   if not quality_gate["passed"] else {}),
                                "capability": step.engine_operation,
                                "triangles": converted["triangles"],
                                "source_triangles": source_conversion["triangles"],
                                "triangle_delta": converted["triangles"] - source_conversion["triangles"],
                                "uv_coordinates": uv_coordinates,
                                "bounds_min": topology["bounds_min"],
                                "bounds_max": topology["bounds_max"],
                                "dimensions_mm": topology["dimensions_mm"],
                                "degenerate_triangles": topology["degenerate_triangles"],
                                "manifold_valid": topology["manifold_valid"],
                                "manifold_components": topology.get("manifold_components"),
                                **({"surface_deviation": deviation, "quality_gate": quality_gate}
                                   if deviation is not None else {}),
                                "closed_consistent_edges": topology["closed_consistent_edges"],
                                "boundary_edges": topology["boundary_edges"],
                                "nonmanifold_edges": topology["nonmanifold_edges"]}

                    def publish_blender_output(path, _checksum, metadata):
                        if step.engine_operation == "uv_unwrap":
                            if cancelled():
                                raise Cancelled()
                            shutil.copyfile(path, temporary)
                            if cancelled():
                                raise Cancelled()
                            return {"format": "obj", "triangles": metadata["validation"]["triangles"],
                                    "uv_coordinates": metadata["validation"]["uv_coordinates"]}
                        converted = obj_to_stl(path, temporary,
                                               lambda value: step_progress(0.9 + value * 0.1), cancelled)
                        return {"format": "stl", "triangles": converted["triangles"]}

                    result = run_blender_operation(
                        engine, obj_input, root, step.engine_operation,
                        step.engine_settings, timeout_seconds, step_progress,
                        cancelled, validate_blender_output, publish_blender_output)
                finally:
                    obj_input.unlink(missing_ok=True)
            elif step.operation == "add_base":
                result = add_base_stl(mesh_paths[step.input], temporary, step.base_shape,
                                      step.base_margin, step.base_thickness, step_progress, cancelled)
            elif step.operation == "svg_extrude":
                result = extrude_svg(root / workflow.sha256, temporary, step.width_mm,
                                     step.height_mm, step_progress, cancelled, step.bridge_mm)
            else:
                result = process_stl(mesh_paths[step.input], temporary, step.scale, step.translation,
                                     step_progress, cancelled)
            if temporary:
                digest = hashlib.sha256()
                with temporary.open("rb") as stream:
                    for chunk in iter(lambda: stream.read(1024 * 1024), b""):
                        if cancelled():
                            raise Cancelled()
                        digest.update(chunk)
                checksum = digest.hexdigest()
                if publish:
                    publish(temporary, checksum)
                else:
                    os.replace(temporary, root / checksum)
                meshes[step.id] = checksum
                mesh_paths[step.id] = root / checksum
                result["sha256"] = checksum
            results.append({"id": step.id, "operation": step.operation, "result": result})
            if step.operation == "analyze_stl":
                measurements[step.id] = result
        finally:
            if temporary:
                temporary.unlink(missing_ok=True)
    final = dict(results[-1]["result"])
    last = workflow.steps[-1]
    if last.operation == "analyze_stl" and last.input != "$source":
        final["sha256"] = meshes[last.input]
    final["steps"] = results
    if source_conversion is not None:
        final["source_conversion"] = source_conversion
    return final
