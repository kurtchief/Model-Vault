# Local Studio API v1

The optional Studio service listens on `127.0.0.1:8765` by default. Every route
requires `Authorization: Bearer <session-token>`. Keep the token in the local
process environment. The desktop bridge accepts the fixed loopback address.
Remote access needs a separately reviewed TLS and authentication configuration.

## Artifacts and jobs

| Method and path | Purpose |
| --- | --- |
| `GET /v1/health` | Worker readiness, devices and available operations |
| `GET /v1/diagnostics` | Authenticated queue counts, wait/idle ages, artifact usage and maintenance status without local paths |
| `GET /v1/models` | Read-only provider readiness, capabilities, installed checkpoint names and license-review state |
| `PUT /v1/artifacts/{sha256}` | Upload bytes matching the lowercase SHA-256, up to 64 MiB |
| `GET /v1/artifacts/{sha256}` | Download artifact bytes and checksum header |
| `POST /v1/jobs` | Queue STL analysis, transforms, print checks or edits |
| `GET /v1/jobs?limit=25&offset=0` | Page through persistent job history |
| `GET /v1/jobs/{id}` | Read request, status, progress, result and events |
| `POST /v1/jobs/{id}/cancel` | Cancel a queued or running job |
| `POST /v1/jobs/{id}/resume` | Resume an interrupted job |
| `POST /v1/jobs/{id}/retry` | Create a child of an unsuccessful job |

`GET /v1/models` is read-only. Provider state is `available`, `disabled` or
`unavailable`. Discovered and selected checkpoint names are limited to safe
filenames. Path-like names are omitted and excluded from the checkpoint count.
The response omits local model paths. License status is `unverified` until
catalog research is recorded. Model installation, updates and weight downloads
are not supported by this route.

Job IDs are 32 lowercase hexadecimal characters. Completed outputs identify
their artifact with `result.sha256` and `result.format`. Verify the downloaded
checksum before use. The worker retains jobs and artifacts in its configured
data directory. A cancellation or interruption may leave earlier completed
workflow artifacts available for inspection.

## Processing routes

`POST /v1/generation/text-image` accepts `prompt`, optional `negative`, `seed`,
`width`, `height` and `steps`. Dimensions must be multiples of 64 from 256 to
1024, and steps must be 1–40. The optional local ComfyUI provider returns 503
when unavailable. An optional `checkpoint` must match a filename in the local
health checkpoint list. The job records the selected checkpoint and produces PNG.

`POST /v1/generation/text-mesh` accepts an `image` object with the same text
settings plus `device`, `resolution` and a mesh `seed`. It requires both local
providers. The result contains a GLB checksum and `intermediate_image_sha256`.

`POST /v1/images/inpaint` accepts image and mask artifact checksums plus
`settings` containing prompt, optional negative prompt, seed and steps. Matching
256–1024 pixel dimensions are required. The local ComfyUI provider returns a
new PNG with pixels outside the mask preserved from the source.

`POST /v1/images/transform` accepts an image artifact checksum, the text
`settings` and `strength` from 0.05 to 0.95. It returns a new PNG at the input
dimensions and preserves the source artifact.

| Method and path | Request |
| --- | --- |
| `GET /v1/templates` | List executable workflow templates and parameter schemas |
| `POST /v1/templates/{id}/run` | `sha256`, optional `scale` and `translation` |
| `POST /v1/workflows/run` | `sha256` and 1–16 typed `steps` |
| `POST /v1/workflows/batch` | 1–32 `sources`, shared `steps`, and optional one-per-source `source_formats` (`stl`, `obj`, or `ply`; omitted means all STL) |
| `POST /v1/schedules` | Workflow `sha256`, `steps` and `interval_seconds` (60–86400) |
| `GET /v1/schedules` | List recurring workflows |
| `POST /v1/schedules/{id}/{action}` | Pause, resume or delete using `pause`, `resume` or `delete` |
| `GET /v1/recipes` | List saved workflow recipes and latest versions |
| `POST /v1/recipes` | Create a document with `schema_version`, `name` and `steps` |
| `GET /v1/recipes/{id}?version=1` | Read a specific version or omit the query for the latest |
| `POST /v1/recipes/{id}/versions` | Append a version with the same recipe name |
| `POST /v1/print/primitives` | A dimensioned plate, disc or phone stand recipe |
| `POST /v1/print/svg` | `sha256`, `width_mm`, `height_mm`, optional `bridge_mm` and `template_id` (`X12`, `T27` or `T54`); T54 requires `minimum_feature_width_mm` (0.2–10 mm) |
| `POST /v1/print/raster-stencil` | Raster recipe fields plus `width_mm`, `height_mm`, optional `bridge_mm`; T54 requires `minimum_feature_width_mm` (0.2–10 mm) |
| `POST /v1/print/cookie-cutter` | SVG `sha256`, `width_mm`, `height_mm`, `wall_mm` and `tip_mm` |
| `POST /v1/images/process` | `sha256` and an image `recipe` |
| `POST /v1/generation/triposr` | `sha256`, `device`, `resolution` and `seed` when the provider is available |

An STL job includes `operation` and `sha256`. Supported operations are listed
by the health endpoint. Mesh conversion includes bounded STL↔OBJ/PLY and OBJ↔PLY subsets. Cross-format jobs report dropped attributes and recomputed normals; the original uploaded artifact remains unchanged. Workflow steps reference `$source` or an earlier
transform by ID. An optional condition references an earlier analysis step and
compares `triangles` or `degenerate_triangles` using `gt`, `lt` or `eq`.
Skipped transforms pass their input through. Skipped analyses have no value.
For OBJ/PLY workflow inputs, the first step must produce a mesh without a
conditional skip. The service validates and converts each source through its
bounded converter into a temporary STL before executing the shared workflow;
conversion provenance is included in the result and the original artifact
remains unchanged.

The `add_base` workflow step accepts rectangular or circular bases for STL,
OBJ and PLY sources. Its report separates the original model footprint from
the base envelope; circular bases report the circumscribed diameter, radius,
margin, thickness and joined volume in source coordinates. A unit label of
`source coordinates` does not establish millimeters or physical fit.

The `split_stl` job accepts binary STL with no `source_format`, or supported
OBJ/PLY when `source_format` is set to `obj` or `ply`. Converted inputs use the
bounded T24 converter and record the original SHA-256, converted-geometry
SHA-256, conversion triangle count and byte sizes in the job result and ZIP
manifest. Segmentation reports geometric connectivity or crease regions; it
does not assign semantic object labels.

`compress_glb_batch` accepts `source_format` `glb` or `zip`, `compression_level`
1–9, and optional `compact_glb_json` and `optimize_geometry` booleans. Geometry
optimization defaults off. When enabled, it removes only byte-identical
vertices across every attribute and remaps triangle indices in bounded static,
untextured GLB meshes. Each optimized file reports source/output vertex counts,
removed vertices, index bytes, geometry bytes saved and `visual_error: 0`.
Animated, skinned, textured, extended, malformed or out-of-limit members are
reported as per-file failures while supported ZIP members continue. The
uploaded source artifact is unchanged. This operation does not perform lossy
simplification or accept a visual-tolerance setting.

Image recipes support resize, adjustment, color keying, relief and texture
packages. The service validates bounds and rejects unsupported inputs. HTTP 401
indicates missing or invalid authentication, 404 a missing artifact or job,
409 an invalid job transition, and 422 invalid input. Job processing failures
are recorded in the job status and error fields.

The print primitive, SVG, cookie cutter and image processing routes accept
`?format=stl` (default) or `?format=3mf`. Image processing accepts 3MF only
for relief. Multimaterial recipes always produce 3MF. Single-material 3MF
conversion requires a closed, consistently wound binary mesh of at most
100,000 triangles. Validate the output in the intended slicer.

Schedules run only while the service is active. At most 32 can be stored.
Missed intervals are coalesced into one run, and an active run prevents
another run of the same schedule. Pausing or deleting affects future runs
and leaves existing jobs available in history.

Recipe documents use schema version 1 and the same validated step connections
as workflows. The service stores up to 100 recipes and 32 immutable versions
per recipe. Automation Studio can copy documents as JSON and load them into
the editor for review before saving or running.

The service has two processing lanes. CPU jobs use one worker by default. Set `MESHORY_CPU_WORKERS` to an integer from 1 through 4 to configure that lane. Image-to-3D, text/image generation, inpainting, and background-removal operations use a separate serialized provider lane. A CPU job can run while a provider operation is active. The health and diagnostics responses report the configured lane limits and active counts as `worker_capacity`. This does not yet schedule provider jobs by individual GPU or reserve memory separately for multiple devices.

Queue admission is capped at 100 active jobs, where active includes queued, running and cancellation-requested work. Workflow batches admit up to 32 jobs. Capacity checks and insertions are serialized in SQLite, so concurrent requests cannot exceed the limit. Batches either enter as a whole or are rejected. Due schedules wait without advancing while full, and resume/retry use the same admission policy. Health reports `queue_capacity.active` and `queue_capacity.max_active`. An over-capacity submission returns HTTP 429. Artifact storage reports `artifact_capacity.used_bytes`, `reserved_bytes`, `available_bytes` and `max_bytes`. The default total artifact quota is 10 GiB and can be changed with `MESHORY_ARTIFACT_QUOTA_BYTES`. Uploads reserve capacity before streamed writes. Worker reservations use the 64 MiB per-file bound, doubled for 3MF conversion and text-to-3D, and one bound per workflow transform. These upper bounds can exceed actual output size. A full storage quota rejects uploads with HTTP 507, and output jobs retain their provenance with a quota failure. History cleanup targets terminal jobs older than 90 days and a 10,000-job terminal limit by default, configurable with `MESHORY_JOB_RETENTION_DAYS` and `MESHORY_MAX_JOB_HISTORY`. Active and interrupted jobs are retained, along with retry parents referenced by child jobs. Each job keeps its latest 100 events. Cleanup runs on startup and hourly. Artifacts and recipe records are independent and are not deleted with job history. Health reports `history_retention` limits, latest cleanup counts, parent rows retained and any sanitized maintenance error. The authenticated diagnostics route reports job counts, oldest queued wait and running idle ages, queue and artifact capacity, and retention status. It omits filesystem paths and credentials. The cleanup deletes rows for reuse but does not compact the database file.
