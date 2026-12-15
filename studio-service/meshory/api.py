"""Authenticated versioned API for the isolated Studio worker."""

import hashlib
import hmac
import os
import uuid
from contextlib import asynccontextmanager
from pathlib import Path
from typing import Annotated, Literal

from fastapi import Depends, FastAPI, Header, HTTPException, Path as ApiPath, Query, Request
from fastapi.responses import FileResponse
from pydantic import BaseModel, ConfigDict, Field, model_validator

from .mesh import MAX_BYTES
from .queue import Queue

Digest = Annotated[str, ApiPath(pattern=r"^[0-9a-f]{64}$")]
JobId = Annotated[str, ApiPath(pattern=r"^[0-9a-f]{32}$")]


class JobRequest(BaseModel):
    model_config = ConfigDict(extra="forbid", allow_inf_nan=False)
    operation: Literal["analyze_stl", "transform_stl"]
    sha256: Annotated[str, Field(pattern=r"^[0-9a-f]{64}$")]
    scale: Annotated[float, Field(gt=0, le=1_000_000)] = 1.0
    translation: tuple[float, float, float] = (0.0, 0.0, 0.0)

    @model_validator(mode="after")
    def validate_transform(self):
        if any(abs(v) > 1_000_000 for v in self.translation):
            raise ValueError("Translation exceeds supported bounds")
        if self.operation == "analyze_stl" and (self.scale != 1 or any(self.translation)):
            raise ValueError("Analysis does not accept transforms")
        return self


def create_app(root: Path | None = None, token: str | None = None) -> FastAPI:
    root = root or Path(os.environ.get("MESHORY_DATA_DIR", ".data"))
    token = token or os.environ.get("MESHORY_API_TOKEN", "")
    if len(token) < 32:
        raise RuntimeError("MESHORY_API_TOKEN must contain at least 32 characters")
    queue = Queue(root)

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
        return {"api_version": 1, "service_version": "0.1.0", "worker_ready": bool(queue.worker and queue.worker.is_alive()),
                "devices": [{"id": "cpu", "kind": "cpu", "concurrency": 1}],
                "operations": ["analyze_stl", "transform_stl"], "max_artifact_bytes": MAX_BYTES,
                "generation_available": False}

    @app.put("/v1/artifacts/{sha256}", status_code=201)
    async def upload(sha256: Digest, request: Request):
        length = request.headers.get("content-length")
        if length:
            try:
                if int(length) > MAX_BYTES or int(length) < 0:
                    raise HTTPException(413, "Artifact exceeds size limit")
            except ValueError:
                raise HTTPException(400, "Invalid content length") from None
        temporary = queue.artifacts / (uuid.uuid4().hex + ".partial")
        digest, size = hashlib.sha256(), 0
        try:
            with temporary.open("xb") as output:
                async for chunk in request.stream():
                    size += len(chunk)
                    if size > MAX_BYTES:
                        raise HTTPException(413, "Artifact exceeds size limit")
                    digest.update(chunk)
                    output.write(chunk)
            if not hmac.compare_digest(digest.hexdigest(), sha256):
                raise HTTPException(422, "Artifact checksum mismatch")
            os.replace(temporary, queue.artifacts / sha256)
            return {"sha256": sha256, "bytes": size}
        finally:
            temporary.unlink(missing_ok=True)

    @app.get("/v1/artifacts/{sha256}")
    def download(sha256: Digest):
        return FileResponse(require_artifact(sha256), media_type="application/octet-stream",
                            headers={"X-Content-SHA256": sha256})

    @app.post("/v1/jobs", status_code=201)
    def submit(body: JobRequest):
        require_artifact(body.sha256)
        return queue.create(body.model_dump(mode="json"))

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
        return queue.create(job["request"], parent=job_id)

    return app
