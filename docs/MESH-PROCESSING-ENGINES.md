# Mesh processing engine evaluation

Reviewed 2026-12-24. This evaluation informs optional B5 providers. External
engines remain optional; Model-Vault catalog, indexing and file-management
features do not depend on them. No engine was installed or run on this host.

## Candidate comparison

| Engine | Geometry and quad remeshing | Platforms and execution | License and distribution | Resource, operations and integration assessment |
|---|---|---|---|---|
| Blender + QuadriFlow | Blender's QuadriFlow operator creates quad topology with curvature-aware edge loops and relatively few poles. It is higher quality for final topology than the simple triangle decimators already in the service, but can be slow, changes topology and drops original mesh data layers. Reproducibility must be checked across Blender versions/seeds. | Windows and Linux; `--background --python script.py` supports headless jobs and remote shell workers. The operator is CPU geometry work; GPU is not required for this remesh path. | Blender is GPL-2.0-or-later. It can be an independently installed executable invoked as a process, but bundling it or distributing scripts/add-ons requires a separate license review. | Blender 5.2.5 LTS is currently listed as the latest LTS release; official download page also offers portable Windows ZIP packages. Broadest reuse: QuadriFlow, decimation, Boolean, smoothing, transforms, UVs, cleanup and file conversion. Process cancellation/timeout can be enforced by the worker, but detailed operator progress, memory limits and child-process cleanup need adapter/OS support. Medium integration complexity. |
| AutoRemesher | Direct quad remeshing with target quad count, edge scaling, sharp-edge, smooth-normal, adaptivity and anisotropy controls. Release notes report improved quad extraction, reporting, progress and resampling safety. It is the strongest focused headless candidate for T19. Output quality and failure cases still need our fixtures and DCC acceptance. | Windows ZIP, Linux AppImage and macOS DMG are documented. The project documents CLI input/output/report flags and a headless progress percentage. CPU/TBB based; no GPU requirement is documented. | Application repository states MIT. Its acknowledgements and bundled third-party components require a separate redistribution notice/license audit before bundling. | Release asset sizes are not stated in the README; measure before packaging. The released CLI avoids an in-process native binding and can run on a local or remote service worker. Low-to-medium integration cost; cancellation, output validation, timeout and quotas are provided by our process wrapper. Latest release visible in the reviewed release list is 1.2.0. |
| Instant Meshes | Field-aligned remeshing produces coherent quad-dominant topology and supports target faces/vertices, edge scale, crease, smoothing and deterministic mode. Quality is useful for organic retopology; compare hard edges, thin parts, open boundaries and volume drift against QuadriFlow/AutoRemesher. | Windows and Linux binaries are linked by the project. Source supports batch input/output and threaded processing. A Linux GUI dependency (`zenity`) is documented; batch behavior should be verified separately. CPU/multithreaded; GPU is not required by the CLI path. | BSD-style license; binary redistribution must include notices. The source license also contains enhancement terms. | The project README asks users to place a datasets folder beside the executable; binary and dataset size should be measured. The repository has no current release cadence established in its README, so maintenance/security risk is higher than Blender or AutoRemesher. Medium integration complexity. |
| OpenMesh | Maintained half-edge mesh data structures and low-level operations, but not a turnkey automatic quad-remesh engine. It could support future native topology algorithms, but would duplicate substantial work without itself satisfying T19. | C++ library, suitable for Windows/Linux native builds; no standard headless executable or remote protocol. | OpenMesh 4+ uses BSD-3-Clause; older 3.3 and earlier versions used LGPL-3 with an exception. Pin and review the exact version. | Small relative to a full DCC, but requires native bindings and maintenance. CPU library. No out-of-process cancellation or progress without an adapter. A recent library release does not make it a quad-remeshing provider. Not selected as the primary engine. |
| CGAL | Strong, robust computational geometry and mesh-processing algorithms. It has useful repair and remeshing packages, but it is not a one-command quad-retopology executable; a native integration and package-specific algorithm evaluation would be needed. | C++ library supports Windows/Linux builds; headless and remote execution would be application-owned. | Package-specific LGPL-3-or-later or GPL-3-or-later, with commercial licenses available. Exact package and transitive license review is mandatory. | Larger native build/integration burden, CPU-oriented. Not selected for the first provider because licensing and integration costs exceed the immediate B5 need. |
| Open3D | Strong triangle mesh, point-cloud, registration, cleanup and decimation utilities; it does not provide the quad remeshing target by itself. | Windows/Linux wheels and C++ binaries; Python/C++ headless and remote service use are practical. CPU package exists; GPU support depends on build and operation. | MIT. | Prebuilt packages are larger than a small Python module and package size varies by platform. Good future validation/point-cloud adapter, not the B5 quad provider. |
| Trimesh and existing Manifold3D | Trimesh is a maintained pure-Python triangle mesh library; Manifold3D already supplies validated Boolean operations. Neither is an automatic quad-remeshing engine. | Trimesh works on Windows/Linux and is headless. Manifold3D is already integrated in the service. | Trimesh is MIT; Manifold3D is pinned in the service with its existing license record. | Low integration cost for triangle validation and conversion; useful shared building blocks, not a T19 replacement. |

AutoRemesher has the first CLI adapter because it has direct target-quad
controls under a permissive top-level license. Blender is the broader provider
for UV and general mesh workflows. Instant Meshes now has a deterministic
batch CLI adapter with target faces, crease and smoothing settings; its
distinct field-aligned behavior remains a benchmark candidate. No engine is bundled
until third-party notices, binary provenance, package size and security checks
are resolved.

The Blender adapter now generates a deterministic, whitelisted headless Python
job for OBJ QuadriFlow, decimation, smoothing, transforms and smart UV unwrap.
It uses Blender 4+ OBJ import/export operators and the documented QuadriFlow
target_faces operator. Values are validated before serialization; the common
runner still supplies timeouts, cooperative process cancellation, scratch
isolation and output validation. Provider tests compile the generated script
and check arguments only. The adapter is available through the authenticated
durable `blender_mesh` job operation when Blender is discovered. The local
environment has no Blender executable, so no Blender operation or mesh
acceptance is claimed.

These Blender operations can also be represented as durable workflow steps.
Each step validates operation-specific settings, uses the same isolated
process runner and converts the checked OBJ result back to STL before later
steps consume it. Queue quota reservation counts these outputs before
execution. A synthetic cleanup-workflow test verifies routing, output
validation, publication and source preservation; it does not verify Blender
execution. Remote transport remains a B2 worker task rather than part of this
local provider boundary.
The existing `transform_inspect` service template can opt into Blender cleanup
with a bounded merge distance. If Blender is not configured, the job fails
with an explicit optional-engine-unavailable result while leaving the source
artifact intact; cleanup is never silently substituted by another operation.
Blender UV unwrap remains a validated terminal OBJ workflow output so its
texture-coordinate records are preserved. The workflow rejects missing UV
records and disallows downstream STL nodes after unwrap. This contract is
covered with synthetic OBJ fixtures only; a real Blender export remains
unverified.

Before either external OBJ engine sees an input, the service validates its
bounded geometry and strips `mtllib` statements from an isolated copy. It
also strips such references from validated outputs before publication. This
prevents worker processing or later consumers from following paths embedded in
untrusted OBJ files; material sidecars are not preserved by these geometry-only
operations.

## Provider architecture

`studio-service/meshory/mesh_engines.py` declares engine identity and capability
metadata, discovers executables from an explicit per-engine environment
setting or `PATH`, and checks Blender's standard Windows install roots derived
from `ProgramFiles` and `LOCALAPPDATA`. It does not scan model libraries or
invent fixed machine-specific paths. The `/v1/models` response reports
optional engines without exposing executable paths. Blender's advertised
capabilities are limited to the operations wired through the current adapter:
QuadriFlow, decimation, smoothing, transforms, UV unwrap and geometry cleanup.
Cleanup merges vertices within a bounded distance in source units, then
recalculates normals. It does not fill holes or claim to repair arbitrary
topology. Native Boolean and broader conversion capabilities in the comparison
matrix are evaluated use cases, not available service operations today. The
adapter script and settings have synthetic coverage; Blender itself is not
installed or executed here.

`run_mesh_engine` is the common local worker boundary. Engine adapters supply
their argument builder, output validator and publisher. It copies input into
a private temporary workspace; invokes argument arrays with `shell=False`;
uses isolated user/config directories; enforces input/output byte ceilings and
a timeout; cooperatively cancels the process; validates output before
publication; records engine/version, duration, checksum and validation
metadata; and removes scratch data on every exit. The existing authenticated
FastAPI service can run this same provider on a remote Linux worker; network
transport/authentication remains B2's responsibility. The first version
reports phase progress only, not fabricated percentages.

Current process limits are 256 MiB input, 256 MiB output and one hour per job.
The durable queue uses a configurable MESHORY_ENGINE_TIMEOUT_SECONDS
(default 1800, allowed range 1–3600); the AutoRemesher and Blender OBJ
adapters cap output at 64 MiB.
CPU/memory quotas are not yet enforced by this wrapper. Cancellation and
timeout terminate the process tree (`taskkill /T /F` via the Windows system
root on Windows; the isolated process group on POSIX), then remove the private
workspace. This is not a Windows Job Object resource quota or an untrusted-file
sandbox. Until OS resource quotas and sandboxing are implemented, adapters
must remain restricted to trusted local inputs or an appropriately isolated
worker. Synthetic command tests verify plumbing only;
they do not establish that Blender, AutoRemesher or Instant Meshes is installed
or that their geometry is accepted. Quad remeshing is also available as a
durable workflow step. Its validated STL artifact can feed later transforms,
simplification, repair, LOD, base, SVG or analysis steps; the initial source
artifact remains unchanged. Workflow progress, cancellation and timeout use
the same queue/provider boundaries as standalone jobs.

## Shared capability map

This map ties reusable processing engines to named consumers. “Implemented”
means local code exists; each test and external gate is still tracked
separately in the requirement and template registers.

| Capability | Current implementation | Named consumers | Remaining gate |
|---|---|---|---|
| SVG parsing and extrusion | Bounded SVG geometry parser with absolute and relative path commands and unit-bearing x/y coordinates (px/in/cm/mm/pt/pc/q, percentages, em/ex/rem), plus unit-aware shape lengths, restricted fill/fill-rule CSS, direct/inline/class-CSS visible line strokes with bounded width, butt/square/round caps, limited positive dash arrays and bounded signed dash offsets on lines and open polylines, plus solid closed-shape outlines using bounded miter/bevel/round 2D offsets, solid fill-and-stroke union, and one-line or up to four tspan lines rasterized from the shared licensed-font catalog into closed contours with font/license provenance; tspan lines use paired explicit x/y or automatic parent-position flow at 1.2× font-size baseline spacing, with mixed positioning rejected; Manifold booleans and closed STL/3MF export. T54 checks a requested width, previews parser-derived contour points and nesting, accepts bounded point/contour edits as a revalidated SVG copy, fuses a connected keychain loop, raises line art over a rectangular plaque backing, or creates a mirrored stamp with fused head and centered handle. Plaque/stamp reject island bridges. | P31, X10, X12, T27, T54 | Filled-plus-dashed-stroke composition and other SVG support; T54 slicer and physical stamp acceptance |
| Raster-to-vector | Thresholding, component filtering, simplification and deterministic polygon SVG | X12, T54 | More image formats and external print acceptance |
| STEP tessellation | Optional Node.js `occt-import-js==0.0.23` child process converts bounded STEP/STP input to millimeter STL; 64 MiB source, 120 second timeout, 512 MiB Node heap and 250,000 triangle limits; Python validates closed oriented Manifold geometry, scales and exports STL/3MF with source hash and measured bounds. It uniquely detects circular through-bores aligned with source X, Y or Z, or ranks up to eight oblique candidates from at most 50,000 bounded face-normal clusters; each is section-tested and only a unique result is reoriented to print Z. Circular openings are checked at two near-end and five interior sections for up to four bores, including axis drift, diameter spread and sampled minimum wall; a detected bore mismatch rejects. Stable non-circular and mixed circular/polygon openings report typed geometry and drift at five interior sections, but make no circular fit claim | X10 | Multiple section-verified candidates, low-confidence axes, changing openings, and section contours over 512 points remain unverified; approximate tessellation limits, actual-part conversion, slicer interoperability and physical fit |
| Parametric geometry | CPU primitives and dimensioned profile builders; T26 attaches rectangular or circumscribed circular bases through the shared Boolean engine and reports actual bounds; P21 builds a bounded 1–4 by 1–4 closed dice tray with shallow brick-groove, rune-mark, inset-panel, chevron, scale, wave or rivet exterior relief, and bounded descriptions that resolve and compose up to three recognized motif families; unsupported negative motif wording rejects rather than activating a disallowed motif; optional licensed-font labels remain supported | P21, P22, X02, X05, X09, X10, X11, X14, X15, T26 | Unrestricted prompt-to-sculpted geometry, remaining template shapes and physical fit |
| Mesh format conversion | Bounded deterministic STL ↔ OBJ/PLY plus validated OBJ ↔ PLY through a temporary STL; cross-format reports identify dropped attributes and recomputed normals | T22, T24, T25 | Additional schemas, richer attribute preservation, broader interoperability and external DCC checks |
| Mesh segmentation | Exact-edge component export or optional 1–90° winding-corrected dihedral regions, with deterministic per-part STL ZIP and original/converted source lineage | T22 | Semantic object labels, other formats and external viewer acceptance |
| GLB static geometry optimization | Opt-in byte-identical vertex deduplication across all attributes, plus a separate Manifold3D simplifier for bounded closed, static, untextured POSITION-only GLB solids. Simplification accepts 0.000001–1000 mesh-local scene units and reports the backend's maximum surface movement bound, triangle reduction and geometry bytes saved; finite rigid node matrices are preserved, while scaled or projective matrices reject; unsupported ZIP members fail independently. | T23 | Material/texture/animation support, non-manifold and scaled-node geometry, broader GLB interoperability and external viewer acceptance |
| Text and font processing | Shared Aileron CC0 and IBM Plex Sans OFL font masks with selected-font glyph checks, fitted 1–4-line composition for P21/X03/X04/X09/T28, raised/recessed relief and line-count provenance | P21, P22, X01, X02, X03, X04, X05, X09, T28 | Vector font outlines, more fonts/languages and curved-surface text |
| Image relief | Bounded grayscale and quantized height fields; T55 reports aspect-preserving dimensions, base thickness, relief amplitude, maximum height and grid pitch | P11, T55, X01, X05, X06, X07, X13 | T55 learned depth-map inference and representative slicer checks |
| Boolean operations | Pinned Manifold3D union, subtraction and offset operations | P31, X01, X05, X06, X10, X11, X12, X14, X15, T54 | Broader repair/boolean inputs and external geometry acceptance |
| Surface wrapping | Not implemented | Planned for T28, X03 and X04; T54 plaque/stamp outputs are planar and do not currently consume this engine | Select and validate a supported engine and define distortion/UV limits |
| Material assignment and multicolor 3MF | Closed mesh shells and per-facet material assignment | X04, X07, X13 | Representative slicer interoperability and physical prints |
| Provider APIs | Authenticated versioned FastAPI with durable jobs, capability discovery and local adapters | T01, T02, T16, T51, T52 | Remote transport, additional licensed providers and real inference |
| CPU/GPU scheduling | Bounded CPU pool plus independently reserved CUDA device lanes | T01, T02, T16, T51, T52 | Tesla T4 compatibility, memory/throughput benchmarks and remote worker scheduling |

## Optional installation and configuration

Host discovery on 2026-12-24 found no Blender executable on `PATH` or in the
standard Windows user/system locations checked by the adapter. Blender was not
installed or downloaded in this session, so no real Blender output gate has
been exercised. Blender's official Windows Portable ZIP is available from its
 download page; the current LTS line is 5.2. The ZIP route needs no administrator
 rights when extracted to a user-writable directory. To install without changing
 system configuration, download the **Windows Portable (.zip)** package from
 [Blender's official download page](https://www.blender.org/download/), extract
 it to a user-selected tools directory, and identify the contained
 `blender.exe`. Then use these exact commands, replacing only the selected
 directory with the extraction location:

```powershell
$env:MESHORY_BLENDER_PATH = Join-Path $env:USERPROFILE 'Tools\Blender\blender.exe'
$env:MESHORY_BLENDER_PATH
& $env:MESHORY_BLENDER_PATH --background --factory-startup --python-expr "import bpy; print('MESHORY_BLENDER_VERSION', bpy.app.version_string)" --quit
$env:MESHORY_AUTOREMESHER_PATH = 'D:\Tools\AutoRemesher\autoremesher.exe'
$env:MESHORY_INSTANT_MESHES_PATH = 'D:\Tools\Instant Meshes\Instant Meshes.exe'
$env:MESHORY_ENGINE_TIMEOUT_SECONDS = '1800'
```

Pinned no-admin download and extraction commands for the 5.2.5 LTS Windows x64
portable ZIP (405,726,688 bytes in Blender's archive index):

```powershell
$blenderZip = Join-Path $env:TEMP 'blender-5.2.5-windows-x64.zip'
$blenderRoot = Join-Path $env:USERPROFILE 'Tools\Blender\5.2.5'
if (Test-Path -LiteralPath $blenderRoot) { throw "Choose a new empty path: $blenderRoot" }
New-Item -ItemType Directory -Path $blenderRoot | Out-Null
Invoke-WebRequest 'https://download.blender.org/release/Blender5.2/blender-5.2.5-windows-x64.zip' -OutFile $blenderZip
Expand-Archive -LiteralPath $blenderZip -DestinationPath $blenderRoot
$env:MESHORY_BLENDER_PATH = Join-Path $blenderRoot 'blender-5.2.5-windows-x64\blender.exe'
if (-not (Test-Path -LiteralPath $env:MESHORY_BLENDER_PATH)) { throw 'blender.exe was not found after extraction' }
& $env:MESHORY_BLENDER_PATH --background --factory-startup --python-expr "import bpy; print('MESHORY_BLENDER_VERSION', bpy.app.version_string)" --quit
```

See Blender's [official archive index](https://download.blender.org/release/Blender5.2/).

Set `MESHORY_BLENDER_PATH` in the service launch environment (or the
user-scoped environment for future launches) and restart the service. Do not
put this path in a checked-in config or API request. For a remote Linux worker,
install Blender using its official portable archive in that worker's isolated
tools directory and set the same variable there. No Blender download,
system-wide install, or remote-worker change was performed here.

Blender may also be discovered from conventional Windows install directories
and all engines from `PATH`. AutoRemesher and Instant Meshes have no assumed
fixed installation folder; use their environment setting or add the portable
directory to the service's `PATH`. Restart the service after changing
environment settings. On Linux, set the same variables in the user service
environment. Do not put executable paths into API requests.

For source builds, use each project's official instructions. AutoRemesher's
Windows source build requires Visual Studio 2022 C++, Qt 5.15.2 and TBB; its
Linux source build requires C++14, Qt 5, TBB, CMake and OpenGL development
libraries. Its official Windows release ZIP/AppImage is simpler. Blender
offers Windows and Linux portable releases. Instant Meshes documents Windows,
Linux and macOS prebuilt binaries and a separate datasets archive. This repo
does not install or update any of these tools.

## Validation required before functional acceptance

For every real engine/version: run a license-cleared synthetic corpus covering
closed/open meshes, sharp edges, thin parts, disconnected components,
non-manifold input, target count, deterministic rerun, cancellation, timeout,
oversized output and malformed output. Measure geometric deviation, manifold
status, quad count and processing time. Reopen output in a second mesh tool;
record the engine binary checksum/version and host resources. User acceptance
must separately cover Blender and slicer/DCC behavior. No current tests in this
repository claim real external-engine execution.

The AutoRemesher argument builder maps the documented input/output/report,
target-quad, edge-scaling, sharp-edge, normal-smoothing, adaptivity and
anisotropy flags and bounds their numeric settings. An opt-in durable job path
now accepts OBJ input, validates the bounded source OBJ through the existing
OBJ-to-STL parser, runs only when AutoRemesher is discovered, validates bounded
OBJ output through the same parser and topology checker,
and publishes an independent OBJ artifact with provenance. Synthetic queue
tests cover schema bounds, source preservation and validation/publication
plumbing, cancellation cleanup and clear unavailable-engine failure. Geometric
deviation and requested-versus-actual quad-count checks,
real-engine execution and external acceptance remain outstanding. The result
reports actual quad face count and its signed delta from the requested target;
an accepted tolerance has not been set or verified. The current
OBJ validator is limited to 50,000 triangles; the API target is capped at
25,000 quads, and it reports closure/topology rather than requiring every
retopology input to be closed.

## Sources

- [Blender download and current package sizes](https://www.blender.org/download/)
- [Blender 5.2 LTS release downloads](https://www.blender.org/releases/5-2/)
- [Blender supported systems and portable installs](https://www.blender.org/download/requirements/)
- [Blender license](https://www.blender.org/about/license/)
- [Blender QuadriFlow documentation](https://docs.blender.org/manual/en/4.2/modeling/meshes/retopology.html)
- [Blender current Python object operators](https://docs.blender.org/api/current/bpy.ops.object.html)
- [Blender current OBJ import/export operators](https://docs.blender.org/api/current/bpy.ops.wm.html)
- [AutoRemesher CLI, build and license documentation](https://github.com/huxingyi/autoremesher)
- [AutoRemesher releases](https://github.com/huxingyi/autoremesher/releases)
- [Instant Meshes source, binaries and CLI implementation](https://github.com/wjakob/instant-meshes)
- [Instant Meshes batch CLI source](https://github.com/wjakob/instant-meshes/blob/master/src/main.cpp)
- [OpenMesh licenses](https://www.graphics.rwth-aachen.de/software/openmesh/license/)
- [OpenMesh downloads](https://www.graphics.rwth-aachen.de/software/openmesh/download/)
- [CGAL license choices](https://www.cgal.org/license.html)
- [Open3D license](https://github.com/isl-org/Open3D/blob/main/LICENSE)
- [Trimesh project and license](https://github.com/mikedh/trimesh)

The workflow editor may attach a positive maximum sampled surface deviation
to a quad-remesh or non-UV Blender step. This is opt-in: there is no default
tolerance because acceptable error depends on model scale and use. The service
compares bounded bidirectional samples against the source and fails publication
when the sample exceeds the requested value or cannot be computed. The report
is not a certified Hausdorff bound and does not establish physical suitability.
Synthetic tests cover pass, exceed and unavailable cases; no real external
engine was available for acceptance.

The opt-in sampled-deviation gate also applies to the built-in triangle
simplifier. It runs before artifact publication, reports the sampled distance,
and preserves fail-closed behavior when sampling is unavailable. This supports
B5 low-poly workflows without requiring an external mesh engine; it is not a
certified Hausdorff bound.

The sampled deviation gate applies to each generated LOD when requested. Every
LOD is checked against the original input to the LOD workflow step, and the
entire output set remains staged until all quality checks pass.

## T49 sampled silhouette report

Every completed built-in triangle simplification and generated LOD now gets a
bounded silhouette comparison. The service projects both meshes onto the three
principal orthographic planes, rasterizes their masks at 96×96 on shared
source/output bounds, and reports one-minus-IoU per valid view plus maximum and
mean mismatch. Degenerate views are omitted; an input above 50,000 triangles
or no valid projected area returns an explicit not-computed reason. The UI
shows direct simplification and batch reports and adds each LOD's maximum
mismatch beside its retained artifact. This is a finite raster estimate and
does not establish continuous silhouette preservation or physical suitability.
Identical cube and narrowed-cube fixtures verify zero and nonzero reports;
external DCC comparisons and quad generation remain unvalidated.

## T20 mixed-format batch inputs

Automation Studio batches accept up to 32 standalone STL, OBJ or PLY sources
with a common workflow. The desktop sends each model's indexed format with its
content hash; the service rejects unsupported or mismatched format lists before
queue insertion. OBJ and PLY are validated and converted into a private,
short-lived STL workspace through the same bounded conversion routines used by
T24. The source artifact and source hash remain unchanged, and conversion
provenance is included in each successful job result. Existing per-item queue
failure, output retention and retry behavior applies to conversion and
simplification failures. The common bounded T49 simplifier remains the batch
triangle-remesh engine; custom single and batch workflows can also select an
optional quad-remesh step when a configured provider is available. The same
bounded source conversion serves single LOD workflows. The Processing Center
groups visible batch items into a comparison table with source format, status,
target/result triangle counts and retained output hash, alongside each item's
existing export and retry controls. It also lists every retained LOD level and
provides individual save/import actions. Tauri verifies each requested LOD hash
against the completed job record before download. Service tests verify mixed
batch and single-workflow formats, malformed item isolation, LOD bounds, output
availability, source preservation and schema rejection; UI and Rust tests
cover comparison and export scoping. These are local synthetic/automated
results; no external DCC or slicer acceptance is claimed.
