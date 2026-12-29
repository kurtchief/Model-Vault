"""Authenticated versioned API for the isolated Studio worker."""

import hashlib
import hmac
import json
import os
from contextlib import asynccontextmanager
from pathlib import Path
from typing import Annotated, Literal

from fastapi import Depends, FastAPI, Header, HTTPException, Path as ApiPath, Query, Request
from fastapi.responses import FileResponse, JSONResponse
from pydantic import BaseModel, ConfigDict, Field, model_validator

from .mesh import MAX_BYTES
from .artifact_store import ArtifactDigestError, ArtifactQuotaError, ArtifactSizeError
from .generation import DEVICE_IDS, TripoAdapter
from .queue import Queue, QueueCapacityError
from .models import registry as provider_registry
from .workflows import (TEMPLATES, Step, StepId, TemplateParameters, Workflow,
                        template_workflow, workflow_step_rerun_request)
from .print_primitives import Coaster, Keychain, Primitive, Spacer, Token
from .svg_spacer import inspect_svg_spacer_profile
from .step_spacer import MAX_STEP_BYTES, step_import_status
from .image_tools import ImageRecipe
from .font_masks import font_catalog
from .raster_vector import RasterVectorRecipe
from .print_gallery import print_gallery
from .background_removal import BackgroundRemover
from .comfy_image import ComfyImageProvider
from .mesh_engines import discover_mesh_engines
from .blender_adapter import blender_settings
from .svg_extrude import inspect_svg_contours

Digest = Annotated[str, ApiPath(pattern=r"^[0-9a-f]{64}$")]
JobId = Annotated[str, ApiPath(pattern=r"^[0-9a-f]{32}$")]


class JobRequest(BaseModel):
    model_config = ConfigDict(extra="forbid", allow_inf_nan=False)
    operation: Literal["analyze_stl", "transform_stl", "inspect_print", "smooth_stl", "fill_triangle_holes", "cluster_stl", "orient_stl", "compress_stl", "compress_glb_batch", "stl_to_obj", "obj_to_stl", "stl_to_ply", "ply_to_stl", "obj_to_ply", "ply_to_obj", "simplify_stl", "split_stl", "quad_remesh", "blender_mesh"]
    sha256: Annotated[str, Field(pattern=r"^[0-9a-f]{64}$")]
    scale: Annotated[float, Field(gt=0, le=1_000_000)] = 1.0
    translation: tuple[float, float, float] = (0.0, 0.0, 0.0)
    iterations: Annotated[int, Field(ge=1, le=10)] = 1
    strength: Annotated[float, Field(gt=0, le=1)] = 0.25
    cell_size: Annotated[float, Field(ge=0, le=1_000_000)] = 0
    target_triangles: Annotated[int, Field(ge=1, le=49_999)] | None = None
    segmentation_angle_degrees: Annotated[float, Field(ge=1, le=90)] | None = None
    target_quads: Annotated[int, Field(ge=4, le=25_000)] | None = None
    max_surface_deviation: Annotated[float, Field(gt=0, le=1_000_000)] | None = None
    remesher: Literal["autoremesher", "instant_meshes"] = "autoremesher"
    engine_operation: Literal["quad_remesh", "decimate", "smooth", "transform", "uv_unwrap", "cleanup"] | None = None
    engine_parameters: dict = Field(default_factory=dict)
    source_format: Literal["glb", "zip", "obj", "ply"] | None = None
    compression_level: Annotated[int, Field(ge=1, le=9)] = 6
    compact_glb_json: bool = False
    optimize_geometry: bool = False
    simplify_geometry: bool = False

    @model_validator(mode="after")
    def validate_transform(self):
        if any(abs(v) > 1_000_000 for v in self.translation):
            raise ValueError("Translation exceeds supported bounds")
        if self.operation == "analyze_stl" and (self.scale != 1 or any(self.translation)):
            raise ValueError("Analysis does not accept transforms")
        if self.operation == "inspect_print" and any(self.translation):
            raise ValueError("Print checks do not accept translation")
        if self.operation in ("smooth_stl", "fill_triangle_holes", "cluster_stl", "orient_stl", "compress_stl", "compress_glb_batch", "stl_to_obj", "obj_to_stl", "stl_to_ply", "ply_to_stl", "obj_to_ply", "ply_to_obj", "simplify_stl", "split_stl", "quad_remesh", "blender_mesh") and (self.scale != 1 or any(self.translation)):
            raise ValueError("Mesh edits do not accept transforms")
        if (self.operation == "cluster_stl" and self.cell_size < 0.000001) or (self.operation != "cluster_stl" and self.cell_size != 0):
            raise ValueError("Cell size requires a clustering operation and must be at least 0.000001")
        if (self.operation == "simplify_stl") != (self.target_triangles is not None):
            raise ValueError("Target triangle count requires a simplify operation")
        if self.segmentation_angle_degrees is not None and self.operation != "split_stl":
            raise ValueError("Geometric segmentation angle requires split_stl")
        if (self.operation == "quad_remesh") != (self.target_quads is not None):
            raise ValueError("Target quad count requires a quad-remesh operation")
        if self.operation != "quad_remesh" and self.remesher != "autoremesher":
            raise ValueError("Remesher selection requires a quad-remesh operation")
        if self.max_surface_deviation is not None and self.operation not in (
                "quad_remesh", "blender_mesh", "compress_glb_batch"):
            raise ValueError("Surface-deviation limit requires mesh processing")
        if self.operation == "blender_mesh":
            if self.engine_operation is None:
                raise ValueError("A Blender mesh operation is required")
            blender_settings(self.engine_operation, self.engine_parameters)
        elif self.engine_operation is not None or self.engine_parameters:
            raise ValueError("Blender settings require a Blender mesh operation")
        if self.operation == "compress_glb_batch":
            if self.source_format not in ("glb", "zip"):
                raise ValueError("GLB batch compression requires a GLB or ZIP source format")
            if self.optimize_geometry and self.simplify_geometry:
                raise ValueError("Exact deduplication and lossy simplification must be run separately")
            if self.simplify_geometry != (self.max_surface_deviation is not None):
                raise ValueError("Lossy simplification requires a surface-deviation limit")
            if self.simplify_geometry and not 0.000001 <= self.max_surface_deviation <= 1000:
                raise ValueError("GLB surface deviation must be between 0.000001 and 1000 scene units")
        elif self.simplify_geometry or (self.max_surface_deviation is not None and self.operation not in (
                "quad_remesh", "blender_mesh")):
            raise ValueError("GLB simplification options require batch compression")
        elif self.operation == "split_stl":
            if self.source_format not in (None, "obj", "ply"):
                raise ValueError("Segmentation accepts binary STL, supported OBJ, or supported PLY")
        elif self.source_format is not None:
            raise ValueError("Source format is not used by this operation")
        if self.operation != "compress_glb_batch" and self.compression_level != 6:
            raise ValueError("Compression level requires GLB batch compression")
        if self.operation != "compress_glb_batch" and self.compact_glb_json:
            raise ValueError("GLB JSON compaction requires GLB batch compression")
        if self.operation != "compress_glb_batch" and self.optimize_geometry:
            raise ValueError("GLB geometry optimization requires GLB batch compression")
        if self.operation != "smooth_stl" and (self.iterations != 1 or self.strength != 0.25):
            raise ValueError("Smoothing parameters require a smoothing operation")
        return self


class GenerationRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")
    sha256: Annotated[str, Field(pattern=r"^[0-9a-f]{64}$")]
    device: Literal["cpu", "cuda:0", "cuda:1"] = "cpu"
    resolution: Literal[128, 256] = 128
    seed: Annotated[int, Field(ge=0, le=2**31 - 1)] = 0


class PhotoBustRequest(BaseModel):
    model_config = ConfigDict(extra="forbid", allow_inf_nan=False)
    sha256: Annotated[str, Field(pattern=r"^[0-9a-f]{64}$")]
    template_id: Literal["X08", "P22"] = "X08"
    device: Literal["cpu", "cuda:0", "cuda:1"] = "cpu"
    seed: Annotated[int, Field(ge=0, le=2**31 - 1)] = 0
    width_mm: Annotated[float, Field(ge=30, le=100)] = 60
    base_width_mm: Annotated[float, Field(ge=40, le=130)] = 72
    base_height_mm: Annotated[float, Field(ge=2, le=10)] = 4
    output_format: Literal["stl", "3mf"] = "stl"

    @model_validator(mode="after")
    def validate_base(self):
        if self.base_width_mm < self.width_mm * 1.05:
            raise ValueError("Photo-bust base must be at least 5% wider than the bust")
        if self.template_id == "P22" and self.base_width_mm > 100:
            raise ValueError("P22 token base diameter cannot exceed 100 mm")
        return self


class TextSettings(BaseModel):
    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)
    prompt: Annotated[str, Field(min_length=1, max_length=2048)]
    negative: Annotated[str, Field(max_length=1024)] = ""
    seed: Annotated[int, Field(ge=0, le=2**31-1)] = 0
    steps: Annotated[int, Field(ge=1, le=40)] = 20

    @model_validator(mode="after")
    def validate_text(self):
        if any(ord(c) < 32 and c not in "\n\t" for c in self.prompt+self.negative):
            raise ValueError("Prompt contains control characters")
        return self


class TextImageRequest(TextSettings):
    width: Annotated[int, Field(ge=256, le=1024, multiple_of=64)] = 512
    height: Annotated[int, Field(ge=256, le=1024, multiple_of=64)] = 512
    checkpoint: Annotated[str | None, Field(max_length=128)] = None


class InpaintRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")
    sha256: Annotated[str, Field(pattern=r"^[0-9a-f]{64}$")]
    mask_sha256: Annotated[str, Field(pattern=r"^[0-9a-f]{64}$")]
    settings: TextSettings
    checkpoint: Annotated[str | None, Field(max_length=128)] = None


class ImageTransformRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")
    sha256: Annotated[str, Field(pattern=r"^[0-9a-f]{64}$")]
    settings: TextSettings
    strength: Annotated[float, Field(ge=0.05, le=0.95)] = 0.65
    checkpoint: Annotated[str | None, Field(max_length=128)] = None


class TextMeshRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")
    image: TextImageRequest
    device: Literal["cpu", "cuda:0", "cuda:1"] = "cpu"
    resolution: Literal[128, 256] = 128
    seed: Annotated[int, Field(ge=0, le=2**31-1)] = 0
    checkpoint: Annotated[str | None, Field(max_length=128)] = None


class ImageRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")
    sha256: Annotated[str, Field(pattern=r"^[0-9a-f]{64}$")]
    recipe: ImageRecipe


class BatchWorkflow(BaseModel):
    model_config = ConfigDict(extra="forbid")
    sources: Annotated[list[Annotated[str, Field(pattern=r"^[0-9a-f]{64}$")]], Field(min_length=1, max_length=32)]
    source_formats: list[Literal["stl", "obj", "ply"]] | None = None
    steps: Annotated[list[Step], Field(min_length=1, max_length=16)]

    @model_validator(mode="after")
    def validate_steps(self):
        if self.source_formats is None:
            self.source_formats = ["stl"] * len(self.sources)
        if len(self.source_formats) != len(self.sources):
            raise ValueError("Each batch source requires one input format")
        for source_format in set(self.source_formats):
            Workflow(sha256=self.sources[0], source_format=source_format, steps=self.steps)
        return self


class ScheduleRequest(Workflow):
    interval_seconds: Annotated[int, Field(ge=60, le=86400)]


class RecipeDocument(BaseModel):
    model_config = ConfigDict(extra="forbid")
    schema_version: Literal[1]
    name: Annotated[str, Field(min_length=1, max_length=80, pattern=r"^[A-Za-z0-9][A-Za-z0-9 ._-]*$")]
    steps: Annotated[list[Step], Field(min_length=1, max_length=16)]

    @model_validator(mode="after")
    def validate_steps(self):
        Workflow(sha256="0"*64, steps=self.steps)
        return self


class SvgRequest(BaseModel):
    model_config = ConfigDict(extra="forbid", allow_inf_nan=False)
    sha256: Annotated[str, Field(pattern=r"^[0-9a-f]{64}$")]
    width_mm: Annotated[float, Field(ge=1, le=500)]
    height_mm: Annotated[float, Field(ge=0.1, le=100)]
    bridge_mm: Annotated[float, Field(ge=0, le=10)] = 0
    template_id: Literal["X12", "T27", "T54"] = "X12"
    minimum_feature_width_mm: Annotated[float, Field(ge=0.2, le=10)] | None = None
    composition: Literal["stencil", "keychain", "plaque", "stamp"] = "stencil"
    plaque_base_thickness_mm: Annotated[float, Field(ge=0.8, le=5)] = 1.6
    stamp_head_thickness_mm: Annotated[float, Field(ge=3, le=10)] = 4.0
    stamp_handle_height_mm: Annotated[float, Field(ge=8, le=40)] = 18.0

    @model_validator(mode="after")
    def validate_feature_width(self):
        if (self.template_id == "T54") != (self.minimum_feature_width_mm is not None):
            raise ValueError("T54 requires a minimum feature width; other SVG templates do not accept one")
        if self.composition != "stencil" and self.template_id != "T54":
            raise ValueError("Line-art composition is supported only by T54")
        if self.composition != "plaque" and self.plaque_base_thickness_mm != 1.6:
            raise ValueError("Plaque base thickness is only configurable for T54 plaques")
        if self.composition != "stamp" and (
                self.stamp_head_thickness_mm != 4.0 or self.stamp_handle_height_mm != 18.0):
            raise ValueError("Stamp dimensions are only configurable for T54 stamps")
        if self.composition in {"plaque", "stamp"} and self.bridge_mm != 0:
            raise ValueError("Island bridges cannot be combined with backed T54 compositions")
        if self.composition == "keychain":
            connector = max(3.0, self.minimum_feature_width_mm or 0.2)
            if self.width_mm < 2 * (2.5 + connector) + 2:
                raise ValueError("T54 keychain width must leave 1 mm clearance around its attachment loop")
        if self.composition == "plaque" and (
                not 0.2 <= self.height_mm <= 5
                or self.plaque_base_thickness_mm + self.height_mm > 10):
            raise ValueError("T54 plaque relief and base thickness exceed supported bounds")
        if self.composition == "stamp" and (
                not 10 <= self.width_mm <= 150 or not 0.2 <= self.height_mm <= 2):
            raise ValueError("T54 stamp width and relief are outside supported bounds")
        return self


class SvgPreviewRequest(BaseModel):
    model_config = ConfigDict(extra="forbid", allow_inf_nan=False)
    sha256: Annotated[str, Field(pattern=r"^[0-9a-f]{64}$")]
    width_mm: Annotated[float, Field(ge=1, le=500)]


class RasterVectorRequest(RasterVectorRecipe):
    sha256: Annotated[str, Field(pattern=r"^[0-9a-f]{64}$")]


class RasterStencilRequest(RasterVectorRequest):
    width_mm: Annotated[float, Field(ge=1, le=500)]
    height_mm: Annotated[float, Field(ge=0.1, le=100)]
    bridge_mm: Annotated[float, Field(ge=0, le=10)] = 0
    template_id: Literal["X12", "T54"] = "X12"
    minimum_feature_width_mm: Annotated[float, Field(ge=0.2, le=10)] | None = None
    composition: Literal["stencil", "keychain", "plaque", "stamp"] = "stencil"
    plaque_base_thickness_mm: Annotated[float, Field(ge=0.8, le=5)] = 1.6
    stamp_head_thickness_mm: Annotated[float, Field(ge=3, le=10)] = 4.0
    stamp_handle_height_mm: Annotated[float, Field(ge=8, le=40)] = 18.0

    @model_validator(mode="after")
    def validate_feature_width(self):
        if (self.template_id == "T54") != (self.minimum_feature_width_mm is not None):
            raise ValueError("T54 requires a minimum feature width; X12 does not accept one")
        if self.composition != "stencil" and self.template_id != "T54":
            raise ValueError("Line-art composition is supported only by T54")
        if self.composition != "plaque" and self.plaque_base_thickness_mm != 1.6:
            raise ValueError("Plaque base thickness is only configurable for T54 plaques")
        if self.composition != "stamp" and (
                self.stamp_head_thickness_mm != 4.0 or self.stamp_handle_height_mm != 18.0):
            raise ValueError("Stamp dimensions are only configurable for T54 stamps")
        if self.composition in {"plaque", "stamp"} and self.bridge_mm != 0:
            raise ValueError("Island bridges cannot be combined with backed T54 compositions")
        if self.composition == "keychain":
            connector = max(3.0, self.minimum_feature_width_mm or 0.2)
            if self.width_mm < 2 * (2.5 + connector) + 2:
                raise ValueError("T54 keychain width must leave 1 mm clearance around its attachment loop")
        if self.composition == "plaque" and (
                not 0.2 <= self.height_mm <= 5
                or self.plaque_base_thickness_mm + self.height_mm > 10):
            raise ValueError("T54 plaque relief and base thickness exceed supported bounds")
        if self.composition == "stamp" and (
                not 10 <= self.width_mm <= 150 or not 0.2 <= self.height_mm <= 2):
            raise ValueError("T54 stamp width and relief are outside supported bounds")
        return self


class CutterRequest(BaseModel):
    model_config = ConfigDict(extra="forbid", allow_inf_nan=False)
    sha256: Annotated[str, Field(pattern=r"^[0-9a-f]{64}$")]
    width_mm: Annotated[float, Field(ge=1, le=490)]
    height_mm: Annotated[float, Field(ge=3, le=50)]
    wall_mm: Annotated[float, Field(ge=0.6, le=5)]
    tip_mm: Annotated[float, Field(ge=0.2, le=5)]

    @model_validator(mode="after")
    def validate_wall(self):
        if self.tip_mm > self.wall_mm:
            raise ValueError("Tip thickness cannot exceed wall thickness")
        return self


def create_app(root: Path | None = None, token: str | None = None,
               artifact_quota_bytes: int | None = None) -> FastAPI:
    root = root or Path(os.environ.get("MESHORY_DATA_DIR", ".data"))
    token = token or os.environ.get("MESHORY_API_TOKEN", "")
    if len(token) < 32:
        raise RuntimeError("MESHORY_API_TOKEN must contain at least 32 characters")
    generator = TripoAdapter.from_environment()
    background_remover = BackgroundRemover.from_environment()
    text_provider = ComfyImageProvider.from_environment()
    mesh_engines = discover_mesh_engines()
    queue = Queue(root, generator=generator, background_remover=background_remover, text_provider=text_provider,
                  mesh_engines=mesh_engines,
                  artifact_quota_bytes=artifact_quota_bytes)

    @asynccontextmanager
    async def lifespan(_app):
        queue.start()
        try:
            yield
        finally:
            queue.close()

    def authenticate(authorization: Annotated[str | None, Header()] = None):
        provided = authorization.removeprefix("Bearer ") if authorization and authorization.startswith("Bearer ") else ""
        if not hmac.compare_digest(provided.encode(), token.encode()):
            raise HTTPException(401, "Authentication required", headers={"WWW-Authenticate": "Bearer"})

    app = FastAPI(title="Meshory Studio Service", version="0.1.0", lifespan=lifespan,
                  dependencies=[Depends(authenticate)], docs_url=None, redoc_url=None, openapi_url=None)

    @app.exception_handler(QueueCapacityError)
    def queue_capacity_error(_request, error):
        return JSONResponse(status_code=429, content={"detail": str(error)})

    @app.exception_handler(ArtifactQuotaError)
    def artifact_quota_error(_request, error):
        return JSONResponse(status_code=507, content={"detail": str(error)})

    def require_artifact(sha256):
        path = queue.artifacts / sha256
        if not path.is_file():
            raise HTTPException(404, "Artifact not found")
        return path

    def require_job(job_id):
        job = queue.get(job_id)
        if job is None:
            raise HTTPException(404, "Job not found")
        return job

    @app.get("/v1/health")
    def health():
        step_importer = step_import_status()
        return {"api_version": 1, "service_version": "0.1.0", "worker_ready": queue.worker_ready(),
                "devices": [{"id": "cpu", "kind": "cpu", "concurrency": queue.cpu_workers}] +
                           ([{**d, "concurrency": queue.resource_limits.get(d["id"], 0)}
                             for d in generator.devices if d["id"] != "cpu"] if generator else []),
                "operations": ["analyze_stl", "transform_stl", "inspect_print", "smooth_stl", "fill_triangle_holes", "cluster_stl", "orient_stl", "compress_stl", "compress_glb_batch", "stl_to_obj", "obj_to_stl", "stl_to_ply", "ply_to_stl", "obj_to_ply", "ply_to_obj", "simplify_stl", "split_stl", "quad_remesh", "blender_mesh", "image_edit", "image_relief", "svg_extrude", "cookie_cutter", "raster_vectorize", "raster_stencil", "photo_bust"], "max_artifact_bytes": MAX_BYTES,
                "generation_available": generator is not None,
                "step_import_available": step_importer["available"],
                "step_import_engine": step_importer["engine"],
                "step_import_reason": step_importer.get("reason"),
                "background_removal_available": background_remover is not None,
                "text_image_available": text_provider is not None,
                "text_image_checkpoint": text_provider.checkpoint if text_provider else None,
                "text_image_checkpoints": list(text_provider.checkpoint_names) if text_provider else [],
                "generation_devices": generator.devices if generator else [],
                "mesh_engines": [engine.public_record() for engine in mesh_engines],
                "queue_capacity": queue.capacity(),
                "worker_capacity": queue.worker_capacity(),
                "artifact_capacity": queue.artifact_store.capacity(),
                "history_retention": queue.history_status()}

    @app.get("/v1/diagnostics")
    def diagnostics():
        return {"api_version": 1, "service_version": "0.1.0", **queue.diagnostics()}

    @app.get("/v1/models")
    def models():
        result = provider_registry(generator, background_remover, text_provider)
        result["mesh_engines"] = [engine.public_record() for engine in mesh_engines]
        return result

    @app.put("/v1/artifacts/{sha256}", status_code=201)
    async def upload(sha256: Digest, request: Request):
        length = request.headers.get("content-length")
        if length:
            try:
                if int(length) > MAX_BYTES or int(length) < 0:
                    raise HTTPException(413, "Artifact exceeds size limit")
            except ValueError:
                raise HTTPException(400, "Invalid content length") from None
        try:
            size = await queue.artifact_store.upload(sha256, request.stream(), MAX_BYTES)
        except ArtifactQuotaError as exc:
            raise HTTPException(507, str(exc)) from None
        except ArtifactSizeError as exc:
            raise HTTPException(413, str(exc)) from None
        except ArtifactDigestError as exc:
            raise HTTPException(422, str(exc)) from None
        return {"sha256": sha256, "bytes": size}

    @app.get("/v1/artifacts/{sha256}")
    def download(sha256: Digest):
        return FileResponse(require_artifact(sha256), media_type="application/octet-stream",
                            headers={"X-Content-SHA256": sha256})

    @app.post("/v1/jobs", status_code=201)
    def submit(body: JobRequest):
        require_artifact(body.sha256)
        return queue.create(body.model_dump(mode="json"))

    @app.get("/v1/templates")
    def templates():
        return {"templates": [{"id": key, **value, "parameter_schema": TemplateParameters.model_json_schema()}
                              for key, value in TEMPLATES.items()],
                "print_templates": print_gallery(CutterRequest.model_json_schema(), SvgRequest.model_json_schema()),
                "fonts": font_catalog()}

    @app.post("/v1/templates/{template_id}/run", status_code=201)
    def run_template(template_id: str, body: TemplateParameters):
        if template_id not in TEMPLATES:
            raise HTTPException(404, "Template not found")
        try:
            workflow = template_workflow(template_id, body)
        except ValueError:
            raise HTTPException(422, "Invalid template parameters") from None
        require_artifact(workflow.sha256)
        request = {"operation": "workflow", **workflow.model_dump(mode="json"),
                   "template": {"id": template_id, "version": TEMPLATES[template_id]["version"]}}
        return queue.create(request)

    @app.post("/v1/workflows/run", status_code=201)
    def run_custom(body: Workflow):
        source = require_artifact(body.sha256)
        if body.operand_sha256 is not None:
            require_artifact(body.operand_sha256)
        if body.steps[0].operation == "svg_extrude" and source.stat().st_size > 256 * 1024:
            raise HTTPException(413, "SVG exceeds 256 KiB")
        return queue.create({"operation": "workflow", **body.model_dump(mode="json")})

    @app.post("/v1/workflows/{job_id}/steps/{step_id}/rerun", status_code=201)
    def rerun_workflow_step(job_id: JobId, step_id: StepId):
        job = queue.get(job_id)
        if job is None:
            raise HTTPException(404, "Workflow job not found")
        try:
            rerun = workflow_step_rerun_request(job, step_id)
        except ValueError as exc:
            raise HTTPException(409, str(exc)) from None
        source = require_artifact(rerun["sha256"])
        if rerun.get("operand_sha256") is not None:
            require_artifact(rerun["operand_sha256"])
        if rerun["steps"][0]["operation"] == "svg_extrude" and source.stat().st_size > 256 * 1024:
            raise HTTPException(413, "SVG exceeds 256 KiB")
        return queue.create(rerun)

    @app.post("/v1/workflows/batch", status_code=201)
    def run_batch(body: BatchWorkflow):
        requests = []
        for source, source_format in zip(body.sources, body.source_formats):
            artifact = require_artifact(source)
            workflow = Workflow(sha256=source, source_format=source_format, steps=body.steps)
            if workflow.steps[0].operation == "svg_extrude" and artifact.stat().st_size > 256 * 1024:
                raise HTTPException(413, "SVG exceeds 256 KiB")
            requests.append({"operation":"workflow", **workflow.model_dump(mode="json")})
        return queue.create_batch(requests)

    @app.post("/v1/schedules", status_code=201)
    def create_schedule(body: ScheduleRequest):
        require_artifact(body.sha256)
        request = {"operation":"workflow", **body.model_dump(mode="json", exclude={"interval_seconds"})}
        try:
            return queue.create_schedule(request, body.interval_seconds)
        except ValueError as exc:
            raise HTTPException(409, str(exc)) from None

    @app.get("/v1/recipes")
    def list_recipes():
        return {"recipes":queue.list_recipes()}

    @app.post("/v1/recipes", status_code=201)
    def create_recipe(body: RecipeDocument):
        try:
            return queue.save_recipe(body.model_dump(mode="json"))
        except ValueError as exc:
            raise HTTPException(409, str(exc)) from None

    @app.get("/v1/recipes/{recipe_id}")
    def get_recipe(recipe_id: JobId, version: Annotated[int | None, Query(ge=1, le=32)] = None):
        recipe = queue.recipe(recipe_id, version)
        if recipe is None:
            raise HTTPException(404, "Recipe version not found")
        return recipe

    @app.post("/v1/recipes/{recipe_id}/versions", status_code=201)
    def version_recipe(recipe_id: JobId, body: RecipeDocument):
        try:
            return queue.save_recipe(body.model_dump(mode="json"), recipe_id)
        except KeyError:
            raise HTTPException(404, "Recipe not found") from None
        except ValueError as exc:
            raise HTTPException(409, str(exc)) from None

    @app.get("/v1/schedules")
    def list_schedules():
        return {"schedules": queue.list_schedules()}

    @app.post("/v1/schedules/{schedule_id}/{action}")
    def change_schedule(schedule_id: JobId, action: Literal["pause", "resume", "delete"]):
        if not queue.change_schedule(schedule_id, action):
            raise HTTPException(404, "Schedule not found")
        return {"ok":True}

    @app.post("/v1/generation/triposr", status_code=201)
    def generate_image(body: GenerationRequest):
        if generator is None:
            raise HTTPException(503, "TripoSR is unavailable")
        if body.device not in {d["id"] for d in generator.devices}:
            raise HTTPException(422, "Requested device is unavailable")
        require_artifact(body.sha256)
        return queue.create({"operation": "image_to_3d", **body.model_dump(mode="json")})

    @app.post("/v1/print/photo-bust", status_code=201)
    def create_photo_bust(body: PhotoBustRequest):
        if generator is None:
            raise HTTPException(503, "TripoSR is unavailable")
        if body.device not in {device["id"] for device in generator.devices}:
            raise HTTPException(422, "Requested device is unavailable")
        require_artifact(body.sha256)
        return queue.create({"operation": "photo_bust", **body.model_dump(mode="json")})

    @app.post("/v1/generation/text-image", status_code=201)
    def generate_text_image(body: TextImageRequest):
        if text_provider is None:
            raise HTTPException(503, "Local text-to-image provider is unavailable")
        checkpoint = body.checkpoint or text_provider.checkpoint
        if checkpoint not in text_provider.checkpoint_names:
            raise HTTPException(422, "Requested local checkpoint is unavailable")
        recipe = {**body.model_dump(mode="json"), "checkpoint":checkpoint}
        encoded = json.dumps(recipe, sort_keys=True, separators=(",", ":")).encode()
        checksum = hashlib.sha256(encoded).hexdigest()
        queue.artifact_store.put_bytes(encoded)
        return queue.create({"operation":"text_to_image","sha256":checksum,"recipe":recipe})

    @app.post("/v1/generation/text-mesh", status_code=201)
    def generate_text_mesh(body: TextMeshRequest):
        if text_provider is None or generator is None:
            raise HTTPException(503, "Local text-to-image and image-to-3D providers are required")
        if body.device not in {device["id"] for device in generator.devices}:
            raise HTTPException(422, "Requested generation device is unavailable")
        checkpoint = body.checkpoint or text_provider.checkpoint
        if checkpoint not in text_provider.checkpoint_names:
            raise HTTPException(422, "Requested local checkpoint is unavailable")
        recipe = {**body.model_dump(mode="json"), "checkpoint":checkpoint}
        encoded = json.dumps(recipe, sort_keys=True, separators=(",", ":")).encode()
        checksum = hashlib.sha256(encoded).hexdigest()
        queue.artifact_store.put_bytes(encoded)
        return queue.create({"operation":"text_to_3d","sha256":checksum,"recipe":recipe})

    @app.post("/v1/images/inpaint", status_code=201)
    def inpaint_image(body: InpaintRequest):
        if text_provider is None:
            raise HTTPException(503, "Local image generation provider is unavailable")
        checkpoint = body.checkpoint or text_provider.checkpoint
        if checkpoint not in text_provider.checkpoint_names:
            raise HTTPException(422, "Requested local checkpoint is unavailable")
        require_artifact(body.sha256)
        require_artifact(body.mask_sha256)
        return queue.create({"operation":"image_inpaint", **body.model_dump(mode="json"),
                             "checkpoint":checkpoint})

    @app.post("/v1/images/transform", status_code=201)
    def transform_image(body: ImageTransformRequest):
        if text_provider is None:
            raise HTTPException(503, "Local image generation provider is unavailable")
        checkpoint = body.checkpoint or text_provider.checkpoint
        if checkpoint not in text_provider.checkpoint_names:
            raise HTTPException(422, "Requested local checkpoint is unavailable")
        require_artifact(body.sha256)
        return queue.create({"operation":"image_transform", **body.model_dump(mode="json"),
                             "checkpoint":checkpoint})

    @app.post("/v1/print/primitives", status_code=201)
    def create_print_primitive(body: Primitive, output_format: Annotated[Literal["stl", "3mf"], Query(alias="format")] = "stl"):
        if body.shape == "multicolor_sign" and output_format != "3mf":
            raise HTTPException(422, "Multicolor signs require 3MF output")
        if isinstance(body, (Coaster, Keychain, Token)) and body.image_sha256 is not None:
            require_artifact(body.image_sha256)
        if isinstance(body, Spacer) and body.profile_svg_sha256 is not None:
            profile = require_artifact(body.profile_svg_sha256)
            if profile.stat().st_size > 256 * 1024:
                raise HTTPException(413, "SVG spacer profile exceeds 256 KiB")
            try:
                inspect_svg_spacer_profile(profile, body.outer_diameter,
                                           body.nominal_bore, body.clearance)
            except ValueError as error:
                raise HTTPException(422, str(error)) from None
        if isinstance(body, Spacer) and body.profile_step_sha256 is not None:
            if not step_import_status()["available"]:
                raise HTTPException(503, "STEP conversion requires Node.js and the configured occt-import-js module")
            profile = require_artifact(body.profile_step_sha256)
            if profile.stat().st_size > MAX_STEP_BYTES:
                raise HTTPException(413, "STEP spacer profile exceeds 64 MiB")
            if profile.stat().st_size < 128:
                raise HTTPException(422, "STEP spacer profile is too short to parse")
        recipe = body.model_dump(mode="json")
        encoded = json.dumps(recipe, sort_keys=True, separators=(",", ":")).encode()
        checksum = hashlib.sha256(encoded).hexdigest()
        queue.artifact_store.put_bytes(encoded)
        return queue.create({"operation": "create_print", "sha256": checksum, "recipe": recipe, "output_format":output_format})

    @app.post("/v1/images/process", status_code=201)
    def process_image(body: ImageRequest, output_format: Annotated[Literal["stl", "3mf"], Query(alias="format")] = "stl"):
        require_artifact(body.sha256)
        if body.recipe.logo_sha256 is not None:
            require_artifact(body.recipe.logo_sha256)
        if body.recipe.operation == "remove_background" and background_remover is None:
            raise HTTPException(503, "Background removal provider is unavailable")
        if body.recipe.template_id == "X07" and output_format != "3mf":
            raise HTTPException(422, "Layered filament relief requires 3MF output")
        if body.recipe.template_id == "X13" and output_format != "3mf":
            raise HTTPException(422, "Multicolor logo requires 3MF output")
        if output_format == "3mf" and body.recipe.operation != "relief":
            raise HTTPException(422, "3MF requires a relief operation")
        operation = "image_relief" if body.recipe.operation == "relief" else "image_edit"
        return queue.create({"operation":operation, "sha256":body.sha256, "recipe":body.recipe.model_dump(mode="json"),
                             "output_format":output_format})

    @app.post("/v1/print/svg", status_code=201)
    def extrude(body: SvgRequest, output_format: Annotated[Literal["stl", "3mf"], Query(alias="format")] = "stl"):
        if require_artifact(body.sha256).stat().st_size > 256 * 1024:
            raise HTTPException(413, "SVG exceeds 256 KiB")
        return queue.create({"operation":"svg_extrude", **body.model_dump(mode="json"), "output_format":output_format})

    @app.post("/v1/print/svg/preview")
    def preview_svg(body: SvgPreviewRequest):
        source = require_artifact(body.sha256)
        if source.stat().st_size > 256 * 1024:
            raise HTTPException(413, "SVG exceeds 256 KiB")
        try:
            return inspect_svg_contours(source, body.width_mm)
        except ValueError as error:
            raise HTTPException(422, str(error)) from None

    @app.post("/v1/print/raster-vectorize", status_code=201)
    def raster_vectorize(body: RasterVectorRequest):
        if require_artifact(body.sha256).stat().st_size > 64 * 1024 * 1024:
            raise HTTPException(413, "Raster image exceeds 64 MiB")
        request = body.model_dump(mode="json")
        return queue.create({"operation":"raster_vectorize", **request})

    @app.post("/v1/print/raster-stencil", status_code=201)
    def raster_stencil(body: RasterStencilRequest,
                       output_format: Annotated[Literal["stl", "3mf"], Query(alias="format")] = "stl"):
        if require_artifact(body.sha256).stat().st_size > 64 * 1024 * 1024:
            raise HTTPException(413, "Raster image exceeds 64 MiB")
        return queue.create({"operation":"raster_stencil", **body.model_dump(mode="json"),
                             "output_format":output_format})

    @app.post("/v1/print/cookie-cutter", status_code=201)
    def cookie_cutter(body: CutterRequest, output_format: Annotated[Literal["stl", "3mf"], Query(alias="format")] = "stl"):
        if require_artifact(body.sha256).stat().st_size > 256 * 1024:
            raise HTTPException(413, "SVG exceeds 256 KiB")
        return queue.create({"operation":"cookie_cutter", **body.model_dump(mode="json"), "output_format":output_format})

    @app.get("/v1/jobs")
    def list_jobs(limit: Annotated[int, Query(ge=1, le=100)] = 25,
                  offset: Annotated[int, Query(ge=0, le=1_000_000)] = 0):
        return {"jobs": queue.list_jobs(limit, offset)}

    @app.get("/v1/jobs/{job_id}")
    def get_job(job_id: JobId):
        return require_job(job_id)

    @app.post("/v1/jobs/{job_id}/cancel")
    def cancel(job_id: JobId):
        require_job(job_id)
        if not queue.change(job_id, "cancel"):
            raise HTTPException(409, "Job cannot be cancelled in its current state")
        return require_job(job_id)

    @app.post("/v1/jobs/{job_id}/resume")
    def resume(job_id: JobId):
        require_job(job_id)
        if not queue.change(job_id, "resume"):
            raise HTTPException(409, "Only interrupted jobs can be resumed")
        return require_job(job_id)

    @app.post("/v1/jobs/{job_id}/retry", status_code=201)
    def retry(job_id: JobId):
        job = require_job(job_id)
        if job["status"] not in ("failed", "cancelled", "interrupted"):
            raise HTTPException(409, "Only unsuccessful jobs can be retried")
        require_artifact(job["request"]["sha256"])
        return queue.create(job["request"], parent=job_id, batch_id=job["batch_id"], schedule_id=job["schedule_id"])

    return app
