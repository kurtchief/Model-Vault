# Studio processing service

Model Workshop can segment binary STL into edge-connected parts. The
download is a ZIP of unchanged triangle records and a JSON manifest with
per-part bounds and SHA-256. Segmentation supports 50,000 triangles and
128 parts. Vertices touching at a point alone do not connect parts.

Print primitives, SVG extrusion, cookie cutters and image relief can export
single-material 3MF as well as STL. The converter checks finite coordinates,
duplicate faces and closed, consistently wound edges. It supports up to
100,000 triangles. Slicer and physical print acceptance remain open.

The X03 nameplate template creates a closed STL or 3MF with raised or recessed text on a
dimensioned base. It uses a selectable bundled, licensed font catalog (Aileron
Regular by default and IBM Plex Sans weights) and supports up to
24 Latin letters, digits, spaces and `._-`. The lettering is sampled into a
height field, so edges depend on grid resolution. Font selection remains
open. See the [font terms](https://dotcolon.net/fonts/aileron/).

The optional [local MCP bridge](studio-mcp.md) provides authenticated access
to a limited set of Studio tools. See the [versioned API reference](studio-api.md)
for the local REST routes.

## Image Studio and relief

SVG extrusion accepts up to 16 filled polygon, polyline, path, rectangle,
circle or ellipse contours. Quadratic/cubic curves and elliptical arcs are
flattened within vertex bounds. Root, group and shape transforms, percentages
against the viewBox/viewport, em/ex/rem shape lengths, and restricted inline or
local-class fill/fill-rule declarations are supported. Nested contours create
through-holes and islands; optional bridges attach islands. Input is limited to
256 KiB, 256 vertices per contour and 512 total vertices. Unit-bearing path
coordinates, lines, text, external resources and unsupported CSS are rejected.
Review the generated mesh before printing.

T54 line-art mode accepts the same SVG input or a PNG/JPEG traced by the
bounded raster-to-vector engine. Its requested minimum feature width uses a
half-width 2D inward offset followed by restoration; collapsed or split
components, hole topology changes and maximum sampled boundary deviation above
0.01 mm fail the job. Any generated island bridge must meet the same width.
Results include the width-check report and closed STL or 3MF output. Keychain,
plaque and stamp composition remain unimplemented.

The P31 cookie cutter option requires a strictly convex SVG outline. Width
measures the inner opening. Wall and tip thickness control the tapered outer
surface. Concave outlines and sharp corners are rejected. Verify the dimensions
and material suitability before use. The P11 lithophane preset uses inverted
luminance to make dark regions thicker and exports a binary STL.

Texture preparation exports a ZIP containing square color, OpenGL normal and
roughness PNG maps and a manifest. Opposing color borders are blended for
tiling. Normal and roughness maps are derived from luminance and need artistic
review. These outputs can be saved to disk for use in a material editor.

Image Studio accepts a single PNG or JPEG, bounded to 4,194,304 pixels and
4096 pixels per side. It provides resizing, brightness/contrast/saturation
adjustment, and solid-color keying. PNG exports discard source metadata. Color
keying uses the maximum RGB channel difference and preserves existing alpha.
These tools run locally without a generation provider.

Upscaling uses Lanczos interpolation at 2× or 4× and preserves alpha.
The result is limited to 4,194,304 pixels and 4096 pixels per side.

## Optional semantic background removal

Image Studio can use a separately provisioned CPU rembg U²-Net provider. The
adapter loads only the specified local ONNX file and verifies its SHA-256
before loading. It preserves existing alpha and exports a new PNG. No model
download or cloud fallback occurs in the service.

From the repository root, with Python 3.12 and uv installed, provision the
locked environment:

```powershell
uv sync --locked --project studio-engines/rembg --python 3.12
$env:MESHORY_REMBG_ENABLED = '1'
$env:MESHORY_REMBG_PYTHON = (Resolve-Path 'studio-engines/rembg/.venv/Scripts/python.exe').Path
$env:MESHORY_REMBG_MODEL = (Resolve-Path '<trusted-local-u2net.onnx>').Path
$env:MESHORY_REMBG_MODEL_SHA256 = (Get-FileHash -Algorithm SHA256 $env:MESHORY_REMBG_MODEL).Hash.ToLowerInvariant()
```

Obtain the model from a trusted source and verify its provenance before setting
the hash. The [rembg U²-Net adapter](https://github.com/danielgatis/rembg/blob/v2.0.88/rembg/sessions/u2net.py)
identifies the [upstream ONNX artifact](https://github.com/danielgatis/rembg/releases/download/v0.0.0/u2net.onnx)
and its published checksum. Review the [U²-Net license](https://github.com/xuebinqin/U-2-Net)
and applicable model/data rights for your use. The pinned engine dependencies
are isolated from the service environment.

Start the Studio service in the same shell using the existing token and
startup instructions. Health reports availability after checking the local
model hash and importing the provider. Restart after changing configuration.
The worker limits inference to CPU, two threads and five minutes. Real model
inference and output quality require a separately provisioned model and
remain unverified in the automated synthetic tests.

The relief operation samples image luminance into a closed binary STL with a
flat base. Width, base thickness and relief height are in millimeters. Depth
follows the image aspect ratio and is limited to 500 mm. Alpha is ignored when
calculating luminance. Inspect the resulting model before printing.

## Material-layer 3MF output

The Printing Studio can create a two-layer plate or disc as a core 3MF
assembly. Each layer is a closed solid with its own base material and display
color. The assembly preserves the shared position of the layers. Colors are
material hints and require filament/extruder assignment in the slicer.
Representative slicer import and printing remain unverified. The feature does
not yet support arbitrary inlays, lettering or painted regions.

The optional service runs independently of ModelVault. The CPU worker analyzes
and transforms binary STL files. An optional TripoSR adapter supports single-image
GLB generation with a separately provisioned engine. The library works without
the service or Python. Enable the experimental
Meshory Studio workspace in Settings to connect to the local service. Enter the
session token in the connection form. ModelVault holds it in memory for the
current workspace session. The desktop bridge accepts only the fixed loopback
endpoint on port 8765. Provider adapters and remote connections remain in development.

The Model Workshop searches indexed STL models and submits a copy after
confirmation. The Processing Center displays job events and supports cancellation,
retry and resume. Completed transforms can be saved to a new STL file. Existing
destinations are rejected. Choose Save and import to library to place a result
inside an enabled library source. The destination must match its folder scope.
The catalog records the source asset, source checksum, operation, settings and
derived checksum. The relationship is visible in model details. If catalog
registration fails after writing, the saved file is retained for a source scan.
The Printing Studio opens the existing printing workspace. Generated GLB files
can also be saved and imported with their image checksum and generation settings.

## Local development

The job queue supports a bounded CPU worker lane and a separate serialized
provider lane. CPU jobs default to one worker. Set `MESHORY_CPU_WORKERS` to an
integer from 1 through 4 to change the CPU limit. Image or text generation,
inpainting, and background removal are serialized through the provider lane.
CPU processing can run at the same time as one provider job. `/v1/health` and
authenticated diagnostics report configured limits and active counts. This is
not per-GPU scheduling. Multi-device assignment and GPU-memory reservation
remain open work.

Install Python 3.12 and [uv](https://docs.astral.sh/uv/getting-started/installation/)
using your approved package manager. From the repository root, run the following
in PowerShell. The token stays in the current shell environment.

```powershell
uv --directory studio-service sync --locked
uv --directory studio-service run --locked pytest -q
Set-Location studio-service
$env:MESHORY_API_TOKEN = & .\.venv\Scripts\python.exe -c 'import secrets; print(secrets.token_urlsafe(48))'
$env:MESHORY_DATA_DIR = Join-Path (Get-Location) '.data'
uv run --locked uvicorn meshory.api:create_app --factory --host 127.0.0.1 --port 8765
```

On Linux, run the same `uv sync --locked` and `uv run --locked pytest -q` commands
inside `studio-service`. Generate a token with `.venv/bin/python -c 'import secrets;
print(secrets.token_urlsafe(48))'` and export it as `MESHORY_API_TOKEN`. Set
`MESHORY_DATA_DIR` to a private writable directory and start Uvicorn with the
same loopback address. Use one process per data directory. Stop with Ctrl+C.
The worker records interrupted jobs for explicit resume after a restart.
Artifact files use a total quota of 10 GiB by default. Set the positive integer
environment variable `MESHORY_ARTIFACT_QUOTA_BYTES` before starting Uvicorn to
choose a different byte limit. Uploads and worker output reserve quota before
writing, and the health response reports stored, reserved and available bytes.
When the quota is full, artifact uploads return HTTP 507 and output jobs fail
with a recorded quota error. Content already present can be uploaded again at
full capacity without consuming another copy. Worker admission reserves a
64 MiB output allowance per generated artifact, 128 MiB for 3MF conversion or
two-stage text-to-3D work, and one 64 MiB allowance per transform in a workflow.
These reservations are upper bounds and can exceed the eventual output size.
Terminal job history is retained for 90 days, up to 10,000 terminal rows by
default. Set `MESHORY_JOB_RETENTION_DAYS` and `MESHORY_MAX_JOB_HISTORY` to
positive integers to adjust the age and count limits. Each job keeps its latest
100 events. Cleanup runs at startup and hourly. Active and interrupted jobs
remain available, as do retry parents while a child job references them.
Artifacts, recipes and source/derived files are retained independently of job
history. Health reports the configured limits and the latest cleanup result.

For updates, stop the service, back up the data directory, check out the desired
revision and run `uv sync --locked` before testing and restarting. To uninstall,
stop the service and remove the virtual environment. Retain or securely remove
the data directory according to your retention policy. The local lifecycle
helpers do not register a Windows or Linux system service.

The repository includes `scripts/Studio-Service.ps1` and
`scripts/studio-service.sh`. Use `Install`, `Update`, `Test`, `Start` or
`Uninstall` in PowerShell, and the lowercase equivalents on Linux. Install and
update select Python 3.12 through uv. The scripts manage the project virtual
environment and bind the API to loopback. They can run in a VM or container
with Python and uv installed. They do not provision a host or configure a
reverse proxy. For a Linux systemd unit, use the separate
[deployment guide](meshory-linux-deployment.md). Its unit and lifecycle script
have static tests only and have not been installed or run on a Linux host.
Stop the process before updating or uninstalling.

Uninstall removes only `studio-service/.venv`. PowerShell supports `-WhatIf`
and uses confirmation. The Linux command requires typing `UNINSTALL`, while
`uninstall --dry-run` displays the target. Both preserve the service data and
artifacts. The user must decide separately whether to retain or remove those
data files. Host-level Python and uv installations are never removed.

## API

Every endpoint requires `Authorization: Bearer <token>`. Use a randomly generated
token of at least 32 characters. The service never accepts filesystem paths or
shell commands from callers. It stores content-addressed artifacts and job
provenance under the configured data directory.

| Method and path | Behavior |
|---|---|
| `GET /v1/health` | Worker readiness, CPU device, supported operations, per-file size and total artifact quota |
| `GET /v1/diagnostics` | Authenticated job counts, oldest queue wait and worker idle ages, storage capacity and retention status without exposing local paths |
| `GET /v1/models` | Read-only provider states and capabilities with discovered and selected checkpoint names filtered to safe filenames |
| `PUT /v1/artifacts/{sha256}` | Upload raw bytes, verifying the lowercase SHA-256 digest, up to 64 MiB |
| `GET /v1/artifacts/{sha256}` | Download bytes with the checksum in `X-Content-SHA256` |
| `POST /v1/jobs` | Submit `operation`, `sha256`, optional positive `scale` and three-value `translation` |
| `GET /v1/jobs` | List jobs with `limit` and `offset` |
| `GET /v1/jobs/{id}` | Read state, progress, events, request and result |
| `POST /v1/jobs/{id}/cancel` | Cancel queued or running work |
| `POST /v1/jobs/{id}/resume` | Requeue interrupted work from the beginning |
| `POST /v1/jobs/{id}/retry` | Create a linked new attempt for unsuccessful work |
| `GET /v1/templates` | List versioned STL recipes and parameter schemas |
| `POST /v1/templates/{id}/run` | Run a built-in recipe with a source checksum and parameters |
| `POST /v1/workflows/run` | Run a validated sequence of up to 16 typed mesh steps |
| `POST /v1/generation/triposr` | Queue an image checksum, device, resolution and seed when TripoSR is configured |
| `POST /v1/print/primitives` | Create a dimensioned plate or disc, optionally with a center hole |

`analyze_stl` reports bounds, triangle count and degeneracy. `transform_stl`
applies uniform scale and translation, recomputes normals and returns a new
artifact checksum. The original remains unchanged. Input must be a complete
binary STL with finite values. Only one CPU job runs at a time. Progress and
cancellation are checked between bounded blocks. Resume restarts processing.

`inspect_print` checks exact-coordinate edge topology and dimensions for up to
100,000 triangles. Set `scale` to millimeters per model unit. It does not check
wall thickness or self-intersections. `smooth_stl` and `fill_triangle_holes`
edit up to 50,000 triangles and produce new files. Smoothing pins boundary,
nonmanifold and inconsistently wound edges. Hole filling handles only isolated
three-edge boundary loops with consistent winding. Edits that create degenerate
or inverted triangles during smoothing are rejected. Review every output.

The print primitive endpoint accepts millimeter dimensions for a plate or disc.
Discs may include a center hole. The recipe is stored as a checksum-addressed
input and the output can be imported into the catalog. These shapes have no
lettering, texture or slicer settings. Validate them in your slicer before use.

Automation Studio exposes the three current recipes, search, favorites and a
JSON editor for custom steps. A step may consume `$source` or an earlier
transform step. Analysis reports cannot be used as mesh inputs. Intermediate
transforms are stored by checksum and included in job results. Visual editing,
batch scheduling and the reference generation templates remain in development.

The default loopback setup is intended for a trusted local machine. Remote use
requires a separately administered TLS reverse proxy, access controls and storage
quotas. Never expose plain HTTP or share the token in logs. GPU scheduling,
cloud providers and remote deployment remain unimplemented. Job and event
retention is active with configurable age/count limits and bounded events.

## Optional TripoSR engine

Provision the engine in a separate trusted Python environment following the
[upstream instructions](https://github.com/VAST-AI-Research/TripoSR). Review the
PyTorch, CUDA, native extension and model licenses before installation. The
evaluated upstream code revision is `107cefdc244c39106fa830359024f6a2f1c78871`
and the [model revision](https://huggingface.co/stabilityai/TripoSR) is
`5b521936b01fbe1890f6f9baed0254ab6351c04a`. Upstream publishes the model and
code under MIT. Install the engine and its dependencies in that environment,
and provision `config.yaml`, `model.ckpt` and any required encoder cache locally.
No weights or engine packages are downloaded by the service.

Before starting Uvicorn, set the following environment variables in its shell.
Use absolute paths to the separately provisioned interpreter and weights.

```powershell
$env:MESHORY_TRIPOSR_ENABLED = '1'
$env:MESHORY_TRIPOSR_PYTHON = 'C:\path\to\engine-venv\Scripts\python.exe'
$env:MESHORY_TRIPOSR_WEIGHTS = 'C:\path\to\local-model'
```

The service probes the engine on startup. It lists CPU and up to two CUDA
devices separately when detected. Select a device explicitly. Generation runs
in a subprocess with a 30 minute limit and can be cancelled. GPU memory errors
require an explicit retry with another device. The adapter uses offline model
loading and returns GLB with vertex colors. Input must be a prepared PNG or JPEG
within the service limits. Background removal and multi-view generation are not
implemented. The seed is recorded; identical output across hardware is not guaranteed.

Protocol tests use a synthetic subprocess. Real inference, CUDA compatibility,
T4 memory and speed, CPU fallback performance, and output quality remain unverified
until tested with the provisioned engine and weights. Measure each T4 separately.

## Optional local ComfyUI text-to-image

Run a separately provisioned, trusted [ComfyUI](https://github.com/comfyanonymous/ComfyUI)
server on `127.0.0.1:8188`. Install a compatible checkpoint in its local model
directory and review the checkpoint license. The Studio service uses only the
built-in checkpoint, text encoding, sampling, decoding and image-save nodes.
It does not install ComfyUI, download weights or accept arbitrary graphs.
Set these variables in the service shell before starting it.

```powershell
$env:MESHORY_COMFYUI_ENABLED = '1'
$env:MESHORY_COMFYUI_CHECKPOINT = 'your-checkpoint.safetensors'
```

The configured checkpoint must appear in ComfyUI's checkpoint list and have a
simple filename. Restart the service after changing it. Health reports the
available checkpoint filenames, and AI Studio lets the user choose among them.
The selected checkpoint is attached to the job and revalidated against that
local list before execution. AI Studio accepts bounded dimensions, steps and a seed;
save the generated PNG from Processing Center. It can then be selected for
TripoSR. The server may retain its own output file. Cancellation removes only
the matching queued prompt and discards the result. An already running GPU
task may continue on the shared server. Protocol tests use a synthetic server.
Real inference, checkpoint compatibility and T4 performance remain unverified.
The Image Studio masked-edit operation uploads normalized copies of a source
image and same-size grayscale mask. White areas are regenerated, gray areas
blend and black areas retain original pixels through local alpha compositing.
Input dimensions must match and range from 256 to 1024 on each side. ComfyUI
keeps uploaded inputs in its own input directory. The service does not delete
server-owned inputs. The original local image remains unchanged.

Image-to-image transformation uses the checkpoint's VAE and a bounded denoise
strength from 0.05 to 0.95. Inputs have the same 256–1024 pixel-side limit.
This is a seeded generative transformation. Preservation of details depends on
the configured checkpoint and remains subject to review.

When TripoSR is also enabled, AI Studio can generate a mesh through a local
text-to-image-to-3D sequence. Processing Center can save the intermediate PNG.
Both settings and the checkpoint are recorded. The intermediate artifact is
retained by checksum in service storage. The two generation stages run in
sequence and can be cancelled through the job controls.

## Offline database compaction

Stop the Studio service before compacting its SQLite job history. From the
`studio-service` directory, run the command below with the service's data
directory. The command acquires the same exclusive lock as the service and
refuses to proceed while the service is active.

```powershell
python -m meshory.maintenance compact --data-dir .data
```

Make and verify a backup before running this operation, and confirm adequate
free disk space for SQLite's temporary copy. The command checks integrity,
truncates the write-ahead log, vacuums the job database, and checks integrity
again. It reports before and after database sizes. Content-addressed artifacts
are stored separately and are not deleted or compacted. On failure, the command
prints a sanitized status message. Review database health and available space
before retrying. Network-file-system and low-disk behavior have not been
validated.

## B2 local service uninstall checkpoint, 2026-12-17

Source/test work adds guarded project virtual-environment removal to the Windows and Linux lifecycle scripts. It preserves `.data` and artifact files and refuses link/reparse-point targets. The Windows script offers `-WhatIf`; the shell script offers `--dry-run` and requires typed confirmation for removal. Install/update select Python 3.12. The Windows dry-run and parser passed. The Python service suite passed 52 tests using the repository-local short temporary root. Linux script parsing and dry-run remain unverified because the managed sandbox blocks Git Bash initialization. Actual Install, Update, Start and Uninstall were not run.

## B2 queue capacity checkpoint, 2026-12-17

The service health route now reports the active and maximum queue counts. `POST /v1/jobs`, workflow batches, retries and resume requests are constrained by an atomic limit of 100 active jobs, with batches capped at 32. A full queue returns HTTP 429. Scheduled work waits without losing its due time. The 56-test service suite passed, including four new capacity regressions. Historical rows and artifact storage remain unbounded.

## B2 artifact quota checkpoint, 2026-12-17

The content-addressed artifact store now has a configurable 10 GiB default quota. The service reports used, reserved, available and maximum storage in `/v1/health`. Uploads reserve bytes before writing each streamed chunk. Duplicate uploads verify their supplied checksum and reuse the existing stored copy. Generated jobs reserve capacity for output and intermediate artifacts, and atomic publication transfers reserved bytes into stored usage. Reservations use the 64 MiB per-file maximum, doubled for 3MF conversion and text-to-3D, and multiplied by transform steps in a workflow. Full upload requests return HTTP 507. Jobs that cannot reserve their output space finish with a recorded quota error and preserve their source request. A worker restart cleans only recognized UUID-named partial files after the data-directory lock is acquired. Five focused storage/API regressions passed. The full Python suite passed 61 tests and compileall passed. Artifact accounting assumes the service exclusively manages its artifact directory while running. Job and event history retention remain unbounded.

## B2 job-history retention checkpoint, 2026-12-17

Job history now uses configurable age and count targets. By default, terminal jobs older than 90 days are eligible for cleanup, and the oldest terminal jobs are also eligible when more than 10,000 remain. Active and interrupted jobs are kept. A retry parent remains while any child job references it. Every job keeps its latest 100 events. Cleanup runs during service startup and hourly. It removes a job's event rows together with the job and leaves content-addressed artifacts, recipes and catalog source/derived files untouched. Health reports the configured policy and latest cleanup counts or a sanitized maintenance error. Existing SQLite data is pruned in place without a schema migration. Three focused history tests and the full service suite passed. Current limits are targets because referenced parents and interrupted jobs may keep the total above the terminal count.
