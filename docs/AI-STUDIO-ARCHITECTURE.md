# Meshory AI Studio architecture

## Implementation state

The optional [Studio service](studio-service.md) provides a persistent CPU queue,
versioned STL workflows, print topology checks and an opt-in TripoSR adapter used by X08 photo busts and optional P22 full character tokens.
The desktop uses a fixed loopback bridge and stores imported model provenance
in catalog schema 25. Its authenticated model inventory reports the probed
PyTorch and CUDA runtime versions and lists CPU plus up to two CUDA devices as
separate entries. GPU entries include sanitized device name, compute
capability, and total VRAM. This is startup capability discovery rather than
live utilization telemetry. Synthetic tests cover the device metadata path,
but TripoSR inference and hardware compatibility remain unverified. Other
providers, remote transport and the remaining studios are planned in the
sections below.

Local ComfyUI text-to-image and text-to-3D requests can use reusable style
profiles saved in catalog settings. The Rust boundary validates and appends
profile suffixes to the positive and negative prompts, then stores the applied
profile with the resolved request recipe. This is prompt composition; generated
style quality and real inference remain unverified.

The print-template service includes the partial X11 organizer. It uses 42 mm
pitch and 7 mm height units, constructs per-cell feet and an optional stacking
lip, and uses the pinned Apache-2.0 `manifold3d==3.5.4` backend to union the
components and cut four 6.5 × 2.4 mm magnet recesses per cell. The fit report
includes dimensions and backend status. Screw holes, baseplate/slicer checks
and physical fit remain open, so physical compatibility is not claimed.

The same bounded Boolean wrapper is used by X12's SVG extrusion engine. It
turns nested closed contours into through-holes and restores depth-two islands
using even-odd containment. Users can request 0.6–10 mm bridges from nested
islands to enclosing stencil material; the result reports connected component
count. SVG quadratic and cubic paths flatten to eight segments per curve,
while elliptical arcs use at most 22.5-degree subdivisions; all contours have
a 256-vertex ceiling. The shared parser also supports bounded root/group/shape
affine transforms, rectangles, circles, ellipses and absolute numeric shape
lengths. Percentages use the viewBox or viewport extents; em/ex/rem use
documented deterministic CSS-pixel bases. The restricted local CSS subset only
accepts fill and fill-rule. Unit-bearing path coordinates and other SVG shape
types remain unsupported.
Imported meshes must already be closed and oriented for this kernel; broader
untrusted-mesh repair remains a separate B5 task.

The existing binary-STL print check also imports bounded inputs through this
backend. It reports manifold acceptance, component count and scaled volume in
addition to exact edge, winding and dimension metrics. Open or inconsistently
oriented input still returns a diagnostic result so users can review it; the
check does not silently repair or overwrite the source.

PNG/JPEG raster art can be thresholded and filtered into a bounded, deterministic
SVG made from polygon contours. The authenticated service job reports contour,
hole, size and simplification data, supports cancellation, and publishes only
after SVG validation. The desktop offers both a reviewable SVG and a one-step
X12 mesh job. The direct job passes traced contours through the existing nested
SVG Boolean/extrusion engine and can add the same optional island bridges before
STL or 3MF export. Its temporary SVG is removed after the job and is not
independently published. Diagonally touching boundaries and excessive
contour/vertex counts are rejected instead of silently emitting ambiguous
print geometry.

The T54 3D line-art flow consumes the same raster-to-vector and SVG
extrusion engines from either a source SVG or PNG/JPEG. It checks a declared
minimum outline width by offsetting the 2D filled cross-section inward by half
the requested width and restoring it; vanished/split components, changed hole
topology, or maximum sampled boundary deviation over 0.01 mm fail the job.
Generated island bridges must also meet the requested width. Users can retain
stencil output or compose a single connected body with a fused 5 mm keychain
hole, at least 3 mm ring/connector width, and explicit bounds and attachment
dimensions. The UI loads bounded UTF-8 SVG into an editable source panel; the
Tauri bridge sends edited bytes as a bounded derived copy and never writes over
the selected file. Every edit still passes through the same restricted SVG
parser. The durable result records the selected composition and width report
before optional 3MF conversion. A raised plaque variant adds a 2 mm rectangular
border around the line-art bounds and fuses the shapes into a backing plate,
so separated contours form one printable body. A mirrored hand stamp similarly
fuses raised contours onto a rectangular head with a centered handle. Its
report includes the mirror axis, face footprint, relief and total height.
Plaque and stamp requests reject island bridges because their backing already
joins the line art. Base/head thickness, relief and handle height are bounded.
The local worker exposes a bounded SVG contour preview that
returns parsed coordinates, nesting depth and parent links. In-app contour and
point controls write a new polygon-only SVG copy; users can recheck it through
the same restricted parser before extrusion. The selected input file remains
unchanged. Slicer and physical print acceptance remain open.

The print gallery also exposes the partial X09 trophy template. It builds a
closed, dimensioned cup-and-base mesh in STL or 3MF with an opening and wall
report. Handles, engraving, structural strength and physical acceptance remain
unverified.

T55 adds a bounded image-to-relief path on the shared Pillow height-field
engine. Grayscale luminance sets the surface height while width, aspect-preserved
depth, base thickness, relief amplitude, maximum height, sample grid and pitch
are recorded in the job result. STL and 3MF outputs are checked by the existing
mesh pipeline and the uploaded source remains unchanged. This is deterministic
2.5D relief; it does not infer hidden depth from a photograph. Learned depth
estimation and representative slicer acceptance remain open.

Optional mesh-engine discovery and an isolated subprocess boundary are being
implemented for B5. See the [mesh processing engine evaluation](MESH-PROCESSING-ENGINES.md)
for candidate quality, licensing and packaging tradeoffs. Synthetic provider
tests verify only process plumbing; no external engine has run on this host.
Blender's headless decimation, smoothing, transform, UV unwrap and geometry
cleanup adapters can now be used as durable workflow steps, with bounded
settings, validation before publication and output conversion for subsequent
steps. UV unwrap is the exception: it returns a terminal OBJ with validated
texture-coordinate records, preserving the result rather than converting it
to STL. This remains optional and local; remote worker transport and real
Blender acceptance are not implemented.

The sections below describe the target architecture. Baseline Model-Vault remains
a local Tauri/React app with Rust commands and SQLite. It must remain useful when
Python, network, GPU and AI providers are unavailable.

## Boundaries

```mermaid
flowchart LR
  UI[React studios and library] -->|Tauri commands| CORE[Rust catalog and safety boundary]
  CORE --> DB[(SQLite catalog)]
  CORE -->|authenticated versioned API| API[FastAPI processing service]
  API --> QUEUE[(Durable job store)]
  API --> GPU1[Worker on T4 0]
  API --> GPU2[Worker on T4 1]
  API --> CPU[Optional bounded CPU worker]
  GPU1 --> STORE[Artifact staging and checksums]
  GPU2 --> STORE
  CPU --> STORE
  STORE -->|validated new outputs| CORE
  CORE -->|derived asset provenance| DB
```

- **Desktop app:** React routes or panels for Library, AI Studio, Model Workshop, Printing Studio, Automation Studio and Processing Center. Existing library features and viewers remain independent. UI communicates through typed Rust commands; React does not choose arbitrary service URLs or filesystem destinations.
- **Rust core:** owns catalog migrations, user-approved import of generated outputs, source/derived asset relationships, artifact checksum verification, safe staging, app availability states and local service lifecycle. Existing model files are never modified by a generation job.
- **Processing API:** independently installable FastAPI service with a versioned schema, health/capability endpoints, authenticated job APIs and persistent state. A local service binds only to loopback; a remote service requires TLS and explicit trusted endpoint configuration.
- **Queue/workers:** persist state before execution and after transitions. The current single-process service uses a configurable CPU pool, one serialized model-provider lane, and one single-job lane for each reported CUDA device. Jobs reserve all required lanes together. Image-to-3D reserves its selected device. Local ComfyUI device affinity is unknown, so provider work reserves all reported CUDA lanes as well as the provider lane. Health and diagnostics expose independent capacities. This synthetic scheduling behavior does not establish model compatibility, available memory, throughput, or T4 hardware performance. GPU memory is not pooled.
- **Adapters:** one interface per engine with declared input/output schema, capability/version/model/license, resource estimate, deterministic seed support when available, progress, cancellation and output validation. No paid provider may be selected silently.
- **Artifacts:** staged under service-managed random IDs, never under user-provided paths. Compute SHA-256 at creation and transfer, validate size/type, reject path traversal/symlink destinations, and import as new catalog assets only after user action or a clearly enabled template policy.

## Job and artifact state

Candidate job states: `queued`, `running`, `cancel_requested`, `succeeded`, `failed`, `cancelled`. Retry creates a new attempt linked to the same request; it must not erase earlier logs/artifacts. Each attempt records submitter, template/version, engine/model revision, inputs by checksum, parameter schema/version, random seed when supported, progress, bounded structured logs, resource measurements, error class, output checksum and timestamps. Sensitive prompt/image data should not be copied into diagnostics unless required for the task and retention is explicit.

The API should expose capability discovery before submission. A queued job can be cancelled without starting; a running cancellation is cooperative and reports when the engine cannot interrupt immediately. Resume after restart is permitted only when the adapter can safely restore state; otherwise expose retry as a new attempt and retain the old result. Enforce per-request size, image dimensions, mesh size, duration, memory, CPU/GPU concurrency and disk quotas.

## Security and privacy

- Bind local service to loopback, authenticate local calls, rotate/revoke credentials, and do not accept browser-origin requests broadly. Remote API uses TLS, authentication, authorization, rate limits and audit records.
- Never place provider credentials in SQLite plaintext, process arguments, logs, templates, exports or artifacts. Evaluate Windows Credential Manager/keyring integration before remote/cloud keys are added.
- Do not pass arbitrary executable names, scripts, URLs or output paths from the API to workers. Resolve adapter IDs through a server-side registry and sandbox parsers/processes.
- Validate MIME and content signatures, decode within limits, isolate untrusted 3D/archives, and validate all artifacts before import. Add traversal, symlink/reparse, decompression, timeout and disk-full tests.
- Remote/cloud use requires a confirmation that names the provider, data being sent, estimated cost where available, and destination. No fallback from local to paid service.
- Track engine code, model-weight, generated-output and redistribution licenses separately. Disable adapters whose terms are incompatible or unresolved.

## Persistence and compatibility

Use additive SQLite migrations for job references, template versions and derived asset provenance only after schema design. Existing catalog backups and restores must retain the new tables. Keep large binary data out of the main catalog by default; store output files in a managed artifact directory and catalog their paths/checksums with safe deletion/retention rules. On service loss, the library remains fully operational and Processing Center displays “unavailable” with a diagnostic path rather than blocking app startup.

Feature availability should distinguish installed, reachable, compatible, licensed/configured, resource-available and disabled states. Do not label an adapter as available based only on a configured URL. Feature flags can hide unfinished workflows but must not change existing catalog semantics. The UI should expose resource use, provider and cost before a job begins, and retain complete provenance after import.

## Local text-generation style profiles

The desktop persists up to 16 named profiles as a versioned JSON value in the
existing `app_settings` table. A profile has a bounded identifier/name and
positive and negative prompt suffixes; controls, duplicate names and oversized
values are rejected. Existing catalog backup handling includes this setting,
so it does not introduce a separate profile database or binary artifact.

The user can create, select, edit or delete profiles while offline. Applying a
profile appends its suffixes to the current prompt and negative prompt for the
local ComfyUI text-to-image or text-to-3D chain. Rust validates the final
combined prompt against the generation limits before sending it. `studio_runs`
stores the applied profile and resolved recipe, and the worker's durable job
retains the actual prompt, checkpoint, dimensions, steps and seed. This does
not claim a style outcome or provider compatibility. Profiles do not yet cover
image inpainting, transformation, remote/cloud providers or per-model style
controls.

## Deployment and GPU validation

Provide reproducible install, update, health-check, backup, uninstall and rollback scripts for Windows local service and Linux VM/LXC as supported. Document firewall/TLS/auth and data retention. Do not deploy to live Proxmox from this repository task. For the two Tesla T4 cards, record driver/CUDA/PyTorch/model revisions and benchmark each device independently, then test concurrent queues without assuming shared VRAM. Exercise CPU fallback only when the adapter supports it, plus OOM recovery and service restart.

The current TripoSR probe retains CPU as an available device and reports at
most cuda:0 and cuda:1 independently. Device identity, compute capability,
total VRAM, PyTorch version, and CUDA runtime version are capability metadata.
They do not prove a model fits, report current free VRAM, or establish driver
compatibility. X08 requests a 128-resolution, width-scaled closed STL from this adapter and fuses a declared round base before STL/3MF publication. Synthetic tests cover request bounds, output topology, provenance and staging; model inference was not run here. The T4 matrix, actual driver version, inference benchmarks,
concurrency behavior, and OOM recovery remain external acceptance work.
