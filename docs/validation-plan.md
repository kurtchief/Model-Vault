# Post-implementation validation plan

## Cargo build artifact cleanup and compact validation, 2026-12-18

The initial Cargo target consumed 19.02 GiB. `target/debug` accounted for
16.52 GiB, including 13.43 GiB in `debug/build` and 2.85 GiB in
`debug/incremental`. The `debug/build/modelvault` subtree alone used 8.41 GiB
across multiple fingerprints. `target/release` used 2.50 GiB, with 2.24 GiB
in `release/build`. Debug/release `deps`, release incremental, and release
bundle directories were absent or empty. There was one repository Cargo target
directory and no `CARGO_TARGET_DIR` override.

Before cleanup, the process check found no Cargo, rustc, pytest or Python test
process. Cargo's dry run reported 16,522 files and 16.5 GiB for the dev profile.
`cargo clean --profile dev --manifest-path src-tauri/Cargo.toml` removed only
that generated profile. The target fell from 19.02 GiB to 2.50 GiB, recovering
16.56 GiB of disk space. The release executable and preview remained present;
the cleanup policy's checksum check confirmed both files. No Cargo release
bundle directory existed. Separate local installer artifacts are described
below.

Routine Rust validation is now available through `npm.cmd run cargo:test`,
`cargo:check`, `cargo:build`, `cargo:clippy`, and `cargo:fmt` npm scripts. The
PowerShell wrapper measures target profiles, reviews cleanup above a
configurable 15 GiB threshold, runs Cargo's dry run, checks for active Cargo or
rustc processes, and cleans only profile `dev`. Cargo metadata supplies the
effective target path, which must stay inside this repository before cleanup
is allowed. The default target is 10 GiB.
Routine test/check/clippy commands set debug symbols to zero and disable
incremental compilation for their child Cargo process. The separate
`npm.cmd run cargo:test:debug` command retains full symbols and incremental
compilation. No Cargo.toml profile defaults or dependency versions changed.

Validation through the wrapper passed the locked all-target Rust suite with
199 library tests, eight optional diagnostics ignored, and one MockRuntime
event test. A clean compact-profile compile took 3 minutes 27 seconds, and the
tests took 112.67 seconds. The compact debug target used 1.89 GiB with no
incremental directory. `cargo fmt --all -- --check` passed. The optimized
locked Windows Rust build completed in 1 minute 31 seconds. Clippy completed
in 1 minute 25 seconds with six existing warnings. After Clippy, `target/debug`
used 2.13 GiB and `target/release` used 2.50 GiB. The tree scan measured about
4.62 GiB total, below the 10 GiB target. The current unsigned `modelvault.exe` is 20,805,632
bytes with SHA-256
`290761337E352B7FE71E3396185DE4FC65C4711AD65DDA1882CABD208B2AE2C6`.
The isolated preview remains 24,492,544 bytes with SHA-256
`A991C6269421465DE7216139AA5DEDA50A3B2213C3ADFD83FD6F90EFD8EEB122`.
The MSI/NSIS installer was not generated.

The clean build comparison combines removal of stale profile fingerprints and
the reduced-symbol/no-incremental profile, so it does not isolate each setting's
individual savings. The full-debug wrapper path was exercised with formatting
only. A full-symbol compilation was not run. Its command remains available for
diagnosis. Compare cold and warm edit-build times
at a later milestone before changing the default policy.

## A2 content-addressed filesystem sidecar thumbnails, 2026-12-18

Visible OBJ, glTF, GLB and FBX previews now compute a stable SHA-256 manifest
from the exact primary and companion bytes read by the existing parser. The
manifest sorts companion path, byte length and digest records. It is included
in a `filesystem-content-v1` cache key with asset/location identity and the
current thumbnail revision. The Rust cache writer accepts this key only when
the digest is valid and the source location remains enabled, available and at
the same revision. This permits persistent thumbnail reuse without relying on
file size or timestamps for companion content. It avoids rerendering on an
identical-content cache hit; it still reads and parses the geometry and
sidecars on each reopen. Large-file memory behavior and real network/WebView2
latency require runtime measurement.

Focused fingerprint, OBJ sidecar, cache-key and render-policy tests passed 17
tests across four files. Full Vitest passed 144 tests across 41 files. The
production frontend build passed with the existing OpenCascade externalization
and large-chunk warnings. IPC/CSP and typed payload checks passed (172
commands, 202 payloads, 26 typed-helper payloads, zero unresolved dynamic
calls); STEP/IGES smoke tests each loaded one mesh; offline npm audit reported
zero vulnerabilities using cached advisory data. The locked offline Rust
suite passed 200 tests, with eight optional diagnostics ignored, plus one
MockRuntime event test. Cargo check, formatting, Clippy, optimized release
build and Tauri no-bundle build passed; Clippy retains six existing warnings.
The generated executable is unsigned, 24,818,176 bytes, SHA-256
`D95B95721E9A318BDCCF3334AED549538C3E5A684207F73DEA183879CCDC1B3C`.
No installer was generated from this source.
The final `npm.cmd run cargo:fmt` rerun measured the target at 4.96 GiB
before and after formatting (debug 2.13 GiB, release 2.83 GiB); no cleanup was
needed because it remained below the 10 GiB target. It reported zero for the
listed incremental, deps, bundle, examples and temporary subdirectories; the
larger profile space is in build outputs.

## A2 durable resumable scan work, 2026-12-18

Migration 029 adds a per-scan work queue for discovered directories and model
files. Discovery writes are committed in batches of 256. A resumed scan
re-enumerates completed directories so additions made during interruption are
found, retries failed work, and delays availability changes until a complete
pass. The library exposes Resume and Start over actions. Completed bounded
geometry is rechecked for stale content fingerprints, and completed ZIP/7z/RAR
archives are streamed through the existing SHA-256 validator; unchanged archives
reuse indexed members without extraction. This intentionally reads every saved
archive when resuming so same-size/same-timestamp replacement remains detectable.
The archive read is cancellable. Unavailable roots produce a partial job and do
not mark prior locations missing.

Six Rust regressions cover same-size/same-timestamp archive member replacement
after database reopen, stale geometry fingerprints and thumbnails, interrupted
queue persistence across catalog reopen, unavailable-source preservation and
reconnect, 16 MiB archive revalidation, and 10,000 discovered files across
bounded queue batches. The 16 MiB local synthetic archive revalidation took
0.990 seconds in the current Windows environment; this is not a network-share
latency or throughput result.

Validation commands and results:

~~~powershell
npm.cmd test -- --reporter=dot
npm.cmd run build
npm.cmd run check:ipc
npm.cmd run cargo:test
npm.cmd run cargo:check
npm.cmd run cargo:clippy
npm.cmd run cargo:fmt
npm.cmd run tauri -- build --no-bundle
~~~

Vitest passed 144 tests across 41 files. The frontend production build passed
with existing OpenCascade externalization and large-chunk warnings. IPC/CSP
checks found 173 registered commands, verified 207 literal and 26 typed-helper
payloads, and reported zero unresolved dynamic calls. The locked offline
all-target Rust suite passed 206 unit tests, with eight optional diagnostics
ignored, plus one MockRuntime event integration test. All-target Cargo check and
formatting passed. Clippy completed with six existing warnings. The Windows
no-bundle Tauri build passed and produced an unsigned 24,686,592-byte
`modelvault.exe`, SHA-256
`7917EDAE288183B7FFF314EEF96DE3521D65C13A613A982F34A04C2A9C5F5EA8`.
No installer was generated by the no-bundle build. Cargo target usage was 4.96
GiB before and after the final format validation (debug 2.13 GiB, release 2.83
GiB); the 10 GiB target was not exceeded, so no cleanup ran. Measured
incremental, dependency, bundle and temporary subdirectories were zero; build
script outputs dominate the profiles.

## B12 X07 layered filament relief, 2026-12-17

Source/test commit `663c8df4afea9c445f645bb744685dcb73231910` adds the X07
editor and authenticated service route.

The X07 editor and authenticated service route create a deterministic, bounded
3MF from a PNG or JPEG. Brightness maps to a zero-to-four-layer height field.
The exported mesh is closed and consistently wound, with actual 3MF facet
material assignments for the base and visible relief colors. Cancellation
cleans staged output, and publication preserves an existing destination.

Validation commands run from their respective repository directories:

~~~powershell
npm.cmd test
npm.cmd run build
cargo test --locked --manifest-path src-tauri/Cargo.toml --all-targets -- --test-threads=2
cargo fmt --manifest-path src-tauri/Cargo.toml -- --check
cargo check --locked --manifest-path src-tauri/Cargo.toml --all-targets
cargo clippy --locked --manifest-path src-tauri/Cargo.toml --all-targets
.\.venv\Scripts\python.exe -m pytest --basetemp .pytest-tmp-x07-full -q
.\.venv\Scripts\python.exe -m compileall -q meshory tests
~~~

Results were eight focused X07 tests, 86 full Studio service tests, 139 Vitest
tests across 40 files, 194 Rust unit tests with eight opt-in diagnostics
ignored, and one MockRuntime event test. Formatting, all-target checking and
the frontend build passed. Clippy completed with six existing warnings. The
Windows preview was rebuilt. Slicer material handling and physical printing
remain external acceptance checks.

## A4 bounded 3MF XML and DTD validation, 2026-12-17

Source/test commit `1a6d10c94af84f39f7cffbc6a8db695e54020f89` inspects model
and relationship XML parts before the interactive ThreeMFLoader parses them.
Each model part is capped at 64 MiB and relationship part at 1 MiB. DTD
declarations are rejected in the canonical model, root relationships and
model relationships. The same check is used by 3MF package metadata inspection,
which retains its tighter 8 MiB canonical model limit. Package-wide ZIP input,
entry-count and expanded-size limits remain in effect.

Focused `ThreeMfLoader`, `ThreeMfMetadata` and `ThreeMfGeometry` suites passed
12/12. The complete frontend suite passed 125/125 across 36 files. The
production frontend build and `npm.cmd run tauri -- build --no-bundle` passed.
Existing OpenCascade browser-externalization and large-chunk warnings remain.
The unsigned executable is 24,414,720 bytes with SHA-256
`F7D45AAE0E5FD7DFB798809ABF3EF111E327F5DB3C2AA4CF6B521FBD7AE907CA` and
Authenticode status `NotSigned`.

`cargo.exe test --locked --offline --manifest-path src-tauri/Cargo.toml
--profile test --all-targets -- --test-threads=2` passed 174 tests, with eight
opt-in diagnostics ignored, plus one Tauri MockRuntime event test. Cargo
formatting, all-target check and Clippy correctness checks passed. Clippy still
reports six existing non-correctness warnings. Network-share cases were not
run because the approved share is unavailable in this shell.

## A2 bounded 3MF metadata inspection, 2026-12-17

Source/test commit `0da46ed2fde4994f2700efd521249ad8484943dc` runs the shared
`validate3mfArchive` checks before metadata inspection. The metadata path then
extracts only the canonical `3D/3dmodel.model` part, rejects duplicate
canonical entries and refuses model XML larger than 8 MiB. Other `.model`
entries are not expanded by the metadata reader.

The focused `ThreeMfMetadata` and `ThreeMfLoader` suites passed 5/5. Full
Vitest passed 122 tests across 36 files. `npm.cmd run build` passed with
existing OpenCascade externalization and large-chunk warnings. The malformed,
canonical-selection and expanded-size cases use synthetic ZIP archives. Rust
and Studio-service checks were not rerun for this frontend-only increment.

## A2 filesystem OBJ sidecar freshness, 2026-12-17

Test commits `69724b7` and `a64ba2d` cover changed companions for unchanged OBJ,
glTF/GLB and FBX models. OBJ reopens its MTL and applies the changed material.
The glTF regression uses same-length binary buffer revisions and checks the
resulting geometry changes. The FBX regression verifies each reopen rereads
same-length texture bytes and creates a fresh texture blob. Its Three.js FBX
parser is mocked so this test covers the resource handoff, not runtime texture
decoding. The thumbnail policy verifies visible filesystem OBJ, glTF, GLB and
FBX previews bypass persistent thumbnail reuse, while archive members and
geometry-only background jobs retain their content-addressed paths. This
avoids size/timestamp-only sidecar reuse.

The focused OBJ sidecar and thumbnail policy suites passed 10/10. Focused
`GltfLoader` and `FbxResources` suites passed 5/5. Full Vitest passed 119/119
across 35 files. `npm.cmd run build` passed with existing OpenCascade
externalization and large-chunk warnings. Rust tests, the Studio service suite
and Tauri packaging were not rerun for this test-only increment.

## B12 X05 valid rim boundary, 2026-12-17

Source/test commit `2e918c53a14e4d2ad681d4f87ee1ea44fc5d8761` removes an
unreachable rim-width validator condition. The schema already bounds coaster
diameter to at least 50 mm and rim width to at most 12 mm, so the previous
`rim_width * 2 >= diameter` rejection could never be true. The new regression
generates a 50 mm coaster with a 12 mm raised rim and checks the closed mesh
and reported dimensions. The existing total-height rejection remains.

The focused coaster tests passed 2/2. The complete Studio service suite passed
49/49 using `--basetemp .pytest-x05-full`, and `compileall` passed. The
repository-local pytest directories created for this run were removed after
verification. The default sandbox temporary path was not used because its
Windows path-length issue is already recorded in `PROGRESS.md`. Ruff and Black
are unavailable. This increment changes only the Python Studio service and
tests, so frontend, Rust and Tauri gates were not rerun.

## A4 dynamic IPC helper validation, 2026-12-17

The five dynamic-call warnings were reviewed against the UI call sites and
registered Rust handlers. `scripts/check-ipc-arguments.mjs` now uses the
TypeScript program to resolve closed command unions at helper call sites and
checks each object payload against the parsed Rust signature. A helper that
cannot be fully resolved remains a manual-review warning. No helper accepts a
command from user data, persisted configuration, or a network response.

- `PortabilityCommand` maps `export_portable` to `{path}` and
  `import_portable` to `{path, apply, fromPrefix, toPrefix}`. Restore staging
  receives `{path}` and cancellation receives `{}`. Rust bounds portable
  documents at 64 MiB, requires a new output path for export, parses imports
  before applying changes, validates a restore database read-only, blocks
  staging while scans are active, and creates a safety copy before staging.
- `ExportCommand` maps both catalog export commands to `{path}`. Backup
  requires an absolute new `.db` path. Metadata export uses the shared
  create-new file writer.
- `ModelExtrasCommand` maps companion add/remove/rename, custom thumbnail
  set/clear, and version link/unlink to their explicit payloads at each button.
  Companion file types and labels are bounded, companion changes are scoped to
  the selected asset, thumbnails are signature-checked and limited to 4 MiB,
  and version labels are bounded with self-links rejected.
- `PrintHistoryCommand` maps low-stock thresholds and print estimates to
  finite bounded numbers. Estimate updates require an active print. Reconcile
  calls carry the selected job, final status, minutes, material rows, and
  correction reason to the transaction-backed Rust routine.
- `PrintingAction` maps profile saves to `{printer}` or `{spool}`, profile
  removal to a UI-selected `printer` or `spool` kind and ID, print creation to
  a typed `job`, updates to the job fields, settings saves to asset ID and
  settings, and slicer launches to the selected asset/archive member and
  printer. Rust validates profile values, print quantities/statuses, settings
  ranges, and the configured executable before launching. Archive member
  extraction is performed by the registered archive handler.

The latest `npm.cmd run check:ipc` passed with 172 registered commands, 145
literal frontend commands, 200 literal IPC payloads and 26 typed-helper
payloads. It reported no unresolved dynamic calls. A negative regression
temporarily changed the portable-export helper payload to an incorrect key.
The checker rejected it with both an unexpected-key and missing-key error,
after which the fixture edit was restored. This check covers command/payload
correspondence. It does not replace Tauri runtime integration tests or broader
IPC, filesystem and capability validation.

## B12 X05 raised-rim coaster, 2026-12-17

Source/test commit `72a5315b81c8659706021db7792e2ad3fd587f63` was validated with:

~~~powershell
# From studio-service
.\.venv\Scripts\python.exe -m pytest -q tests/test_service.py::test_coaster_template_has_bounded_rim_and_closed_mesh tests/test_service.py::test_single_material_3mf_exports_are_closed_and_reproducible --basetemp .pytest-coaster-focus
.\.venv\Scripts\python.exe -m pytest -q --basetemp .pytest-coaster-full
.\.venv\Scripts\python.exe -m compileall -q meshory tests

# From the repository root
npm.cmd test -- src/StudioWorkspace.test.tsx
npm.cmd test
npm.cmd run build
npm.cmd run check:ipc
npm.cmd run test:cad
npm.cmd run tauri -- build --no-bundle
~~~

The focused Python tests passed 2/2. The complete service suite passed 48/48 using a short repository-local pytest base directory, and `compileall` passed. The first complete run with the default sandbox temp directory passed 43 tests and failed four artifact renames because Windows rejected paths under that long environment temp root. This is an execution-path limitation. Ruff and Black are not installed. The focused workspace test passed 3/3 and full Vitest passed 116 tests across 35 files. The frontend build, IPC/CSP and argument checks, STEP/IGES smoke tests and no-bundle Tauri build passed. The Windows executable is 24,410,624 bytes, SHA-256 `1F1CD3B0310D1EB5E35661692CDE2ABD8E1682AF5571137A325A4951DD952846`, and Authenticode reports `NotSigned`. No installer was produced. Existing OpenCascade externalization and large-chunk warnings remain.

The X05 API schema bounds coaster dimensions and the raised rim. STL tests verify the artifact reports X05 provenance, expected dimensions, closed consistently oriented edges and positive volume. The 3MF export is checked for closed edge topology. This preset currently produces a blank coaster with an optional raised rim. Text/art relief, slicer validation and physical fit acceptance remain open.

## A1/A2 worker-safe AMF and 3MF geometry, 2026-12-17

Source/test commit `836a19b431bd58274250d7b1de6d7eb67df5d80d` was validated with:

~~~powershell
npm.cmd test -- src/ThreeMfGeometry.test.ts src/AmfGeometry.test.ts src/ThreeMfLoader.test.ts src/AmfLoader.test.ts src/ThumbnailGeometry.test.ts src/GeometryFingerprint.test.ts
npm.cmd test
npm.cmd run build
npm.cmd run check:ipc
npm.cmd run test:cad
npm.cmd audit --offline --audit-level=high
npm.cmd ls --depth=0 --offline
cargo fmt --manifest-path src-tauri/Cargo.toml -- --check
cargo test --locked --offline --manifest-path src-tauri/Cargo.toml --profile test --all-targets -- --test-threads=2
cargo check --locked --offline --manifest-path src-tauri/Cargo.toml --profile test --all-targets
cargo clippy --locked --offline --manifest-path src-tauri/Cargo.toml --profile test --all-targets -- -D clippy::correctness
npm.cmd run tauri -- build --no-bundle
~~~

The focused frontend suite passed 27 tests across six files. Full Vitest passed 116 tests across 35 files. The build, IPC/CSP and argument checks, STEP/IGES smoke tests, and cached offline npm audit passed. IPC covered 172 registered commands, 145 literal commands, 200 literal payloads and five dynamic helper groups for manual review. Rust tests passed 174 cases with eight opt-in diagnostics ignored and one Tauri MockRuntime event integration test. Formatting, all-target Cargo check and the Clippy correctness gate passed. Six existing non-correctness Clippy warnings remain. The Windows no-bundle build produced unsigned v1.2.0 `modelvault.exe`, 24,410,624 bytes, SHA-256 `E9625B00AD86E8263265EA6AE59E4D3E2F57EB7570A4DD9B0ABE66609558C6BA`; Authenticode is `NotSigned`. OpenCascade externalization and large-chunk warnings remain. No installer was generated.

AMF and 3MF worker parsers use Saxes with bounds on compressed input, expanded XML, element depth/count, vertices, triangles, component instances and output geometry. Regression tests cover plain and ZIP AMF, 3MF relationships, transforms, cross-format fingerprints, DTD and malformed XML rejection, invalid indexes, cycles, missing references and memory limits. Worker previews use default materials and do not apply embedded material or texture colors. Saxes 6.0.0 (ISC) and xmlchars 2.2.0 (MIT) were already locked as transitive jsdom dependencies and are now direct production dependencies. The offline npm cache lacked metadata for a fresh registry install (`ENOTCACHED`), so no package was fetched.


## A2 shared 3MF package validation, 2026-12-17

Source/test commit `6387b8fd374b0222ac11f727630c4bbada0e9f19` was validated with:

~~~powershell
npm.cmd test -- src/ThreeMfLoader.test.ts src/GeometryFingerprint.test.ts
npm.cmd test
npm.cmd run build
npm.cmd run check:ipc
npm.cmd run test:cad
npm.cmd audit --offline --audit-level=high
npm.cmd run tauri -- build --no-bundle
~~~

The focused tests passed 15/15. The full frontend suite passed 109 tests across 33 files. The build, IPC/CSP and argument checks, STEP/IGES smoke tests and cached offline npm audit passed. IPC checks reported 172 registered commands, 145 literal calls, 200 literal payloads and five dynamic helper groups for manual review. The no-bundle Windows build produced unsigned v1.2.0 `modelvault.exe`, 24,373,760 bytes, SHA-256 `2A46E689367D08D65094DE4036BC47692CE2DE6E8D35CB0EFC99701B50C456F3`; Authenticode is `NotSigned`. Rust source did not change; the latest verified locked offline suite at `e41af46` passed 174 tests with eight ignored diagnostics and one MockRuntime event test. Formatting, all-target check and Clippy correctness checks passed there with six existing warnings. Existing OpenCascade externalization and large-chunk warnings remain. No installer was generated.

`validate3mfArchive` now runs from the shared `parseModel` path, covering interactive preview as well as geometry analysis. The regression confirms a package missing required parts is rejected before ThreeMFLoader parsing. The authorized network fixture directory is unavailable in this execution shell, so network-root tests remain unrun here.


Revision: 2026-12-16. This remains an open acceptance plan. The Windows tools
are available in the development environment. See the execution record below
and [implementation audit](IMPLEMENTATION-AUDIT.md). Earlier launch failures
are retained as historical evidence. Record exact commands, environment,
output and commit in [progress](PROGRESS.md).

## Execution record

### A2 reconnect cache invalidation, 2026-12-16

At source/test commit `8ed0a9eed89b6b27e83613c58f17229a7f482eab`, scanner
content verification no longer excludes same-metadata model locations solely
because the catalog marks them unavailable. Reconnected known models are
rehashed, so byte changes with identical size and modification time invalidate
geometry fingerprints, analysis failures, thumbnails and thumbnail failures.
For unchanged content, a successful scan clears prior thumbnail failures when
the catalog had marked that location unavailable, so background generation
can retry.

The focused regressions passed with
`cargo test --locked --offline --manifest-path src-tauri/Cargo.toml --lib same_metadata_content_replacement_after_unavailability_invalidates_derived_caches -- --nocapture`
and
`cargo test --locked --offline --manifest-path src-tauri/Cargo.toml --lib unchanged_reconnected_model_clears_transient_thumbnail_failure -- --nocapture`.
The full
`cargo test --locked --offline --manifest-path src-tauri/Cargo.toml --lib -- --test-threads=1`
passed 143 tests with five opt-in diagnostics ignored. All-target Cargo check,
all-target Clippy, `cargo fmt --manifest-path src-tauri/Cargo.toml -- --check`,
and `git diff --check` passed. Clippy retained seven existing warnings.

The user-approved network fixture location was not mapped in this shell. Only
the local system volume was visible, and the network path availability check
returned false. No network fixtures were created or accessed. These local
tests do not replace a reachable network-share acceptance run. The change is
Rust-only, so frontend and Studio service tests were not rerun. The current
unsigned no-bundle executable remains the build from `f5c232d`.

### A2 unreadable scan and thumbnail restart recovery, 2026-12-16

At test commits `647996f` and `5c18a52`, injecting a permission-denied result
for a nested source directory records a scan error, marks the job partial and
preserves the previously indexed model's available state. A Windows ACL probe
did not enforce unreadability for the elevated test process, so it was
discarded as evidence and the deterministic injected failure was used. Real
filesystem ACL behavior remains unverified.

A thumbnail candidate with no persisted cache or failure result remains
eligible after the SQLite catalog is closed and reopened. The desktop mounts
the background thumbnail service on startup and begins a new sweep. This
database test does not simulate abrupt process termination or a WebView2
worker restart.

The following checks passed on Windows with Rust/Cargo 1.100.1, locked
dependencies and offline Cargo mode.

- `cargo test --locked --offline --manifest-path src-tauri/Cargo.toml --all-targets -- --test-threads=1` passed 145 tests, with five opt-in diagnostics ignored. The binary target contained no tests.
- `cargo check --locked --offline --manifest-path src-tauri/Cargo.toml --all-targets` passed.
- `cargo clippy --locked --offline --manifest-path src-tauri/Cargo.toml --all-targets` passed with seven existing warnings.
- `cargo fmt --manifest-path src-tauri/Cargo.toml -- --check` passed.
- `git diff --check` passed.

The user-approved network fixture location was not mapped into this execution
environment, so no network fixture was created or read. Frontend and Studio
service suites were not rerun because the increment changed Rust tests only.

At test commit `5c18a52`,
`npm.cmd run tauri -- build --no-bundle` passed. The command ran TypeScript and
Vite production builds, then completed the optimized Windows Rust build. Node
26.15.0 and Rust/Cargo 1.100.1 were used. The artifact is
`src-tauri/target/release/modelvault.exe`, version 1.2.0, 24,446,464 bytes,
SHA-256 `1825eebe68a53859164a2f57da6f4cfef774c227a34314b4f0fe299c7a8ee9dc`.
ProductVersion and FileVersion both read 1.2.0. Authenticode is `NotSigned`.
The build emitted the known OpenCascade `path`/`crypto` externalization and
large-chunk warnings. No installer was produced, and this does not verify
runtime or installation behavior.

### Frontend gate rerun, 2026-12-16

At documentation HEAD `7e0ccbc`, with Node.js 26.15.0 and npm 11.21.3,
`npm.cmd test -- --reporter=dot` passed 57 tests across 19 files and
`npm.cmd run build` exited 0. The build emitted existing OpenCascade `path`
and `crypto` externalization warnings and a chunk-size warning above 500 kB.
`npm.cmd run check:ipc` passed CSP/capability checks with 167 registered
commands, 138 literal frontend commands and 191 literal IPC payloads. Seven
dynamic IPC calls remain for manual review. `npm.cmd run test:cad` loaded one
mesh through each of the STEP and IGES smoke checks. No frontend source
changed in this run. Repository CI remains pinned to Node 22, so that
compatibility gate is still required.

### Current local gates, 2026-12-16

On branch `codex/meshory-development` at implementation commit `6ff096b`,
`cargo test --locked --manifest-path src-tauri/Cargo.toml --lib --
--test-threads=2` passed 94 tests with no failures. The run used
`CARGO_PROFILE_TEST_DEBUG=0`, `CARGO_INCREMENTAL=0` and two build jobs.
Four monitor regressions cover quiet-period debounce, the maximum delay under
continuous activity, source due ordering and events arriving during a scan.
Archive tests cover preverified digest reuse, stale digest fallback, same-size
and same-timestamp edits, cache invalidation and the 32 MiB streaming fixture.

`cargo check --locked --manifest-path src-tauri/Cargo.toml --all-targets`
passed in 4m29s, and `cargo clippy --locked --manifest-path
src-tauri/Cargo.toml --all-targets` passed with the same eight existing
warnings. Both used `CARGO_PROFILE_DEV_DEBUG=0`, `CARGO_INCREMENTAL=0` and
two build jobs. `cargo fmt --manifest-path src-tauri/Cargo.toml -- --check`
and `git diff --check` passed. Cargo removed only the workspace-local target
cache before these clean runs because C: had limited space.

The Python 3.12.16 service suite passed 46 tests with
`studio-service/.venv/Scripts/python.exe -m pytest -q --basetemp=studio-service/.pytest-tmp
studio-service/tests`. Using pytest's default sandbox temp path caused four
artifact-upload failures because a checksum destination exceeded the Windows
path limit, while the temporary upload path still fit. The short-path rerun
passed without service code changes. The temporary directory was removed.

The current frontend has no source changes from the earlier 2026-12-16 run above.
Vitest passed 57 tests across 19 files, the build and IPC/CSP checks passed,
and both STEP/IGES smoke fixtures loaded one mesh. Node 22 CI, the no-bundle
Tauri link, installer generation, junction-capable Windows validation,
network-share acceptance and other manual release gates remain open.

### Stage B12 X01 and current frontend gates, 2026-12-16

On implementation commit `beb6669`, `npm.cmd test -- --reporter=dot` passed
57 tests across 19 files, `npm.cmd run build` exited 0, and
`npm.cmd run check:ipc` passed with 167 registered commands, 138 literal
frontend commands, 191 literal payloads and seven dynamic calls left for
manual review. The build retains the existing OpenCascade `path`/`crypto`
externalization and chunk-size warnings. No IPC commands were added.

After test follow-up commit `5d25c37`, the complete Python 3.12.16 Studio
suite passed 47 tests with
`studio-service/.venv/Scripts/python.exe -m pytest -q
--basetemp=studio-service/.pytest-tmp studio-service/tests`. Regression
coverage for X01 checks STL and 3MF generation, closed STL edges, dimensions,
the size/thickness bounds, rejected inverted relief and preservation of source
images. `compileall` passed for the changed modules and tests. Ruff is not
installed in the project environment and is not listed in the project
dependencies, so no Ruff lint result is claimed. An initial authoring run
exposed a test-local import and expected-height mistake, both corrected before
the final full-suite pass.

Rust source was unchanged by `beb6669`. The 94-test, format, all-target check
and Clippy results above remain those verified on `6ff096b`. Node 22 CI,
installer, Tauri link, WebView2, junction-permission and network-share gates
remain open.

### Prior local Rust gate result, 2026-12-16

On `codex/meshory-development` at `91d2288`,
`cargo test --locked --manifest-path src-tauri/Cargo.toml --lib --
--test-threads=2` passed 86 tests with no failures on Windows. The run used
`CARGO_PROFILE_TEST_DEBUG=0`, `CARGO_INCREMENTAL=0` and two build jobs. The
new thumbnail-job regression covers the persisted three-attempt limit,
retry eligibility, attempt reset after a cache-key change, stale worker
success rejection, current-key success and manual retry clearing.

Scheduler tests cover earliest due-source selection, disabled-source
exclusion, deferral during running or cancelling scans, and advancement by
the configured interval. Both tests use an in-memory database and exercise
the selector/update helpers used by the scheduler loop.

The accepted schedule endpoints of 15 and 10,080 minutes and both adjacent
rejections are covered. The background pause setting was paused, persisted
through catalog close and reopen, then resumed successfully.

`cargo check --locked --manifest-path src-tauri/Cargo.toml --all-targets`
and `cargo clippy --locked --manifest-path src-tauri/Cargo.toml --all-targets`
both exited 0 with `CARGO_PROFILE_DEV_DEBUG=0`, `CARGO_INCREMENTAL=0` and two
build jobs. Clippy reported the same eight existing warnings and no warning
from the new code. `cargo fmt --manifest-path src-tauri/Cargo.toml -- --check`
and `git diff --check` passed. The check and Clippy rebuild followed a
workspace-local Cargo target cleanup because only 0.19 GiB remained free.
Frontend source was unchanged, and the current Node 26 frontend rerun is
recorded above. The 86-test result does not verify WebView2 worker
execution or actual scheduled runtime.

### Current local gate result, 2026-12-15

On branch `codex/meshory-development`, the frontend at `8a96d0f` passed
`npm test -- --reporter=dot` (57 tests across 19 files), `npm run build`,
`npm run check:ipc`, `npm run test:cad`, and `git diff --check` with Node
26.15.0/npm 11.21.3. No frontend source changed in implementation commit
`2e35e34`. The production build emitted existing Vite warnings for externalized
Node `path`/`crypto` imports in the OpenCascade package and chunks larger than
500 kB. Static IPC checks found 166 registered commands, 137 literal frontend
commands and seven dynamic calls requiring manual review. STEP and IGES CAD
smoke tests passed.
The in-memory geometry fingerprint path processed synthetic 120,000- and
480,000-triangle boxes in 236 ms and 912 ms under Node 26.15.0. This omits
source I/O, parser cost, Web Worker transfer and broader memory measurement.

The Windows Rust suite passed 68 tests on `2e35e34` with
`cargo test --locked --manifest-path src-tauri/Cargo.toml --lib -- --test-threads=2`,
using `CARGO_PROFILE_TEST_DEBUG=0`, `CARGO_INCREMENTAL=0`, and two build jobs.
This run used the original `Cargo.toml`. Rust formatting passed with
`cargo fmt --manifest-path src-tauri/Cargo.toml -- --check`. The all-target
command `cargo check --locked --manifest-path src-tauri/Cargo.toml --all-targets`
passed on the same source with `CARGO_PROFILE_DEV_DEBUG=0`,
`CARGO_INCREMENTAL=0`, and two build jobs. A fresh default-profile retry had
stopped with OS error 112 and MSVC PDB limit error 1318 while rebuilding
dependencies. After cleaning generated outputs, the constrained retry passed.
`cargo clippy --locked --manifest-path src-tauri/Cargo.toml --all-targets`
also exited 0 on `2e35e34` with nine existing warnings,
which are enumerated below. The Unicode print-history change introduced no
Clippy warning. Tests include deterministic cancellation between
streamed hash chunks, external archive-process termination, and
accented/Cyrillic archive-member search and Unicode print-history matching.
The junction fixture was skipped
because this isolated environment denied creating it. A clean Rust rebuild
previously failed with OS error 112 while writing a Windows dependency import
library. Full default static-library linking and installer packaging remain
open.

### A2 cancellable archive extraction gate, 2026-12-15

Commit `893536878800843d9a4e9c49c1044a90f777133f` registers
`cancel_archive_extraction`, keyed by archive asset ID, and exposes a cancel
control in the archive inspector. ZIP members are copied in 64 KiB chunks
with cancellation checks and RAII cleanup. External archive listing and
7-Zip extraction receive the same token so the process can be terminated.
Tests verify command cancellation state and removal of a partially written
cache file.

`cargo test --locked --manifest-path src-tauri/Cargo.toml --lib --
--test-threads=2` passed 76 tests, 0 failed, with
`CARGO_PROFILE_TEST_DEBUG=0`, `CARGO_INCREMENTAL=0` and two build jobs.
`cargo fmt --manifest-path src-tauri/Cargo.toml -- --check` passed.
All-target Clippy exited 0 with eight existing warnings and no warnings from
this change. `npm.cmd test -- --reporter=dot` passed 57 tests across 19 files.
`npm.cmd run build` passed with the existing OpenCascade externalization and
large-chunk warnings. `npm.cmd run check:ipc` passed with 167 registered
commands, 138 literal frontend commands, and seven dynamic calls still needing
manual review.

`npm.cmd run tauri -- build --debug --no-bundle` ran the frontend build, then
failed while creating `modelvault_lib.lib` with OS error 112. The only
available filesystem volume is C:. The repository-local Cargo target was
cleaned afterward. `makensis.exe`, `candle.exe`, `light.exe` and `wix.exe` were
not found in PATH or checked standard installation locations. No installer
was produced. The build used Node 26.15.0, while the repository's supported
Node 22 workflow remains the CI target. A blocked operating-system read on an
unavailable network path remains uninterruptible until it returns.

### A2 post-extraction revalidation cleanup, 2026-12-15

Commit `393114eb1a816685284a2384aa20dc6328bf21d1` ensures that an extracted
copy is removed if post-write archive metadata or content verification fails.
This also covers a root that becomes unavailable after the member bytes are
written. The regression injects a failed revalidation and confirms removal of
the completed but unverified cache file.

The full Windows Rust library suite passed 77 tests, 0 failed, with the locked
manifest and low-debug test settings. Rust formatting and all-target Clippy
passed. Clippy reported eight existing warnings and no warning from this fix.
The Tauri no-bundle build was last attempted on the preceding extraction
commit `8935368`; it failed at Windows static-library archiving with OS error
112. This cleanup follow-up did not change the packaging environment.

### A2 malformed archive cache publication, 2026-12-15

Commit `8068bbc8be389e60e025ff3c8ed39247b7057eeb` adds malformed and
truncated ZIP regressions. Both fixtures confirm that archive indexes, member
rows, member hashes, and thumbnail cache entries are absent after parsing
fails. The locked Windows Rust library suite passed 78 tests, 0 failed, with
`CARGO_PROFILE_TEST_DEBUG=0` and `CARGO_INCREMENTAL=0`. Rust formatting and
all-target Clippy also passed, with eight existing Clippy warnings. Broader
decompression-bomb, time-limit, external-tool, and network-share validation
remains open.

### A3 destination-junction swap gate, 2026-12-15

Commit `413cfdb` adds a regression that changes an approved destination into
a Windows junction before execution. The full locked Windows Rust library
suite passed 79 tests, 0 failed. The focused test reported an access-denied
skip while creating the disposable junction, so the rejection assertion did
not execute in this environment. All-target Clippy and all-target
`cargo check` passed with `CARGO_PROFILE_DEV_DEBUG=0`, `CARGO_INCREMENTAL=0`,
and two build jobs. Clippy reported eight existing warnings. Run the fixture
on a Windows runner that permits junction creation before treating this
reparse-point race as verified.

### A2 offline archive reconnect, 2026-12-16

Commit `6d7aeeade16205f539588f745c8e9dcd7b5bf19c` adds a regression around an
indexed archive becoming unavailable and reconnecting with changed ZIP
members while preserving size and modification time. During unavailability,
the last verified archive index, members, member hashes and thumbnails remain
intact. On reconnect, the full content hash detects the change, member rows
are refreshed, and stale member hashes, thumbnails and thumbnail retry
failures are cleared. The full locked Windows Rust library suite passed 80
tests, 0 failed, with low-debug test settings. This local fixture does not
represent a live UNC/network share. Live network throughput and outage
validation remain open.

### A2 scheduled scan restart recovery, 2026-12-16

Commit `b27e86974576ce5e0ce16427e9d5b25499920163` adds a startup recovery
regression for cataloged scan jobs left `running` or `cancelling`. Reopening
the catalog marks them `interrupted`, sets their schedules due immediately,
removes the active-scan lockout, and preserves the previously indexed file
location for an unavailable source. The focused test and full locked Windows
Rust library suite passed, with 81 tests and 0 failures. All-target Clippy
passed with eight existing warnings. This test exercises database reopen and
recovery logic, not abrupt process termination or native Windows background
runtime behavior. Those remain manual gates.

### Incremental A2 search gate, 2026-12-15

Commit `0eb701821b0451ad1d19ca2c5c7294e9d654e0f6` changes version lookup in
`portability.rs` to use the registered Unicode lowercase function. The test
`portability::version_search_tests::version_search_matches_unicode_case`
passed in the full Windows library suite, which reported 69 passed, 0 failed.
The exact command was
`cargo test --locked --manifest-path src-tauri/Cargo.toml --lib -- --test-threads=2`
with `CARGO_PROFILE_TEST_DEBUG=0`, `CARGO_INCREMENTAL=0`, and two build jobs.
All-target Clippy passed on this source with nine existing warnings and no new
warning. Rust formatting, `git diff --check` and
`cargo check --locked --manifest-path src-tauri/Cargo.toml --all-targets`
passed on the same source with `CARGO_PROFILE_DEV_DEBUG=0`,
`CARGO_INCREMENTAL=0`, and two build jobs. The archive hashing, cancellation,
cache publication and network-read limitations documented above are
unchanged.

### Unicode analysis and folder matching gate, 2026-12-15

Commit `2e97f7442f147d4505e9ac84b5d6417d8b9ede21` changed geometry-reference
search and archive-folder prefix matching to the registered Unicode lowercase
function. Regression cases cover mixed-case accented Latin and Greek queries,
an unrelated geometry query, and a Unicode path where a sibling directory
named `Étage2` must not match a prefix for `Étage`.

The complete Windows library suite passed 71 tests, 0 failed, with the original
manifest. The command was
`cargo test --locked --manifest-path src-tauri/Cargo.toml --lib -- --test-threads=2`
with `CARGO_PROFILE_TEST_DEBUG=0`, `CARGO_INCREMENTAL=0`, and two build jobs.
An initial run failed while creating the existing 32 MiB archive fixture
because only 8 MB was free. Removing 1.6 GiB of generated files under the
repository's Cargo target directory restored 1.75 GiB, and a clean rerun passed.
All-target Clippy and `cargo check --locked --manifest-path
src-tauri/Cargo.toml --all-targets` passed on the same source with
`CARGO_PROFILE_DEV_DEBUG=0`, `CARGO_INCREMENTAL=0`, and two build jobs. Clippy
reported the same nine existing warnings and none from this change. Formatting
and `git diff --check` passed.

### Archive hashing throughput diagnostic, 2026-12-15

The read-only `scripts/benchmark_archive_hash.py` tool was tested with
`& .\studio-service\.venv\Scripts\python.exe scripts/test_benchmark_archive_hash.py`.
Both unit tests passed. A generated 33,554,548-byte ZIP_STORED fixture was
measured with
`& .\studio-service\.venv\Scripts\python.exe scripts/benchmark_archive_hash.py --repeats 5 src-tauri/target/archive-hash-fixture.zip`.
The 64 KiB buffer measured 351.25 MiB/s median, 1 MiB measured 317.11 MiB/s,
and 4 MiB measured 318.62 MiB/s. All repetitions produced the same SHA-256.
This is a local Python streaming diagnostic. It does not measure the Rust
archive pipeline, confirm cold disk reads, or represent UNC throughput. No
network model-library root was available for a representative test.

`cargo clippy --locked --manifest-path src-tauri/Cargo.toml --all-targets`
completed after the algorithm-2 geometry increment with nine warnings and exit
code 0.
Six are style findings in `duplicates.rs`, `local_ai.rs`, `archives.rs`,
`background.rs`, `monitor.rs` and `print_details.rs`. Three report argument
counts in existing geometry and Studio functions. The archive cancellation
changes produced no Clippy warning. These findings remain unsuppressed and
should be reviewed during the A4 cleanup pass.

The Studio service suite passed 46 tests with Python 3.12.16 using
`Push-Location studio-service; .\.venv\Scripts\python.exe -m pytest -q --basetemp=.pytest-tmp; Pop-Location`.
The shell has no `uv` command, so the checked-in venv was invoked directly. An
initial run with the sandbox's long default temp path produced four
`FileNotFoundError` failures during Windows `os.replace`; the short-base rerun
passed. The temporary directory was removed after the run. `npm run test:cad`
passed its STEP and IGES fixtures. Synthetic ComfyUI
protocol tests do not verify model inference. A clean Windows installer,
upgrade, rollback, slicer, GPU, UNC and performance gates remain open. Earlier
baseline records below are retained as historical results.

### Windows development validation, 2026-12-15

The local development branch at `56a338c3e3a3ea3bbf24830defa0be3137ea8ae4`
passed `npm ci`, `npm run build`, 38 Vitest tests, `cargo check --locked`,
45 Cargo tests and `cargo fmt --check`. Node 26.15.0, npm 11.21.3 and
Rust/Cargo 1.100.1 were used. An earlier Clippy run completed with seven
warnings. `npm audit --audit-level=high` reported zero vulnerabilities.

An unsigned `tauri build --debug --bundles nsis,msi` at
`31289cb97efe799d3fa39baca1b0f68bf7c515ee` produced both installers.
The verified copies are in `artifacts/validation/`. They omit bundled
7-Zip and have not been installed or upgraded. The release packaging
script requires the 7-Zip redistribution files. Production signing and
update verification remain open.

`node scripts/benchmark_catalog.mjs <count>` ran the same synthetic SQL
workload as the Python benchmark because Python was unavailable. Results
were measured on Windows x64, Xeon Gold 6248R, 6 logical CPUs and 32 GiB RAM.
The database is temporary and contains synthetic records only.

| Models | Insert | Size | Count | First page | Last page | Substring | Quick check |
|---|---|---|---|---|---|---|---|
| 10,000 | 0.377s | 2.6 MiB | 0.001s | <0.001s | 0.001s | 0.002s | 0.011s |
| 100,000 | 4.545s | 24.4 MiB | 0.006s | <0.001s | 0.006s | 0.022s | 0.096s |
| 500,000 | 25.350s | 124.4 MiB | 0.029s | <0.001s | 0.025s | 0.107s | 0.467s |

The Python repeat on 2026-12-15 used Python 3.12.16 and SQLite 3.55.0 on
Windows x64 with an Intel Xeon Gold 6248R and six visible logical processors.
The restricted environment denied CIM access, so physical memory was not
captured for this repeat.

| Models | Insert | Size | Count | First page | Last page | Substring | Quick check |
|---|---|---|---|---|---|---|---|
| 10,000 | 0.341s | 2.6 MiB | 0.001s | 0.001s | 0.001s | 0.003s | 0.010s |
| 100,000 | 4.974s | 24.4 MiB | 0.007s | 0.001s | 0.006s | 0.026s | 0.099s |
| 500,000 | 28.653s | 124.4 MiB | 0.032s | 0.001s | 0.025s | 0.133s | 0.494s |

These measurements cover SQLite queries only. Application startup, rendering,
network scanning, memory use and installation remain separate runtime gates.
`npm run check:ipc` checks literal command registration, argument names and
static CSP and capability settings. Dynamic calls, spread payloads and
argument types require manual review.

The A4 follow-up passed 50 Cargo tests, including injected restore rollback,
invalid restore quarantine, archive traversal and entry-count limits.
`cargo fmt --check` and `cargo clippy --locked --all-targets` completed.
Clippy reported seven warnings. A DOM-backed 3MF/OFF comparison passed with
39 total Vitest tests. The frontend build and static IPC check passed.

Later Windows validation passed 57 Cargo tests, including the schema 1–24
upgrade matrix, junction rejection, scan pause/cancel and injected copy
failures. `npm run test:cad` passed STEP and IGES smoke tests using fixtures
shipped with the locked OpenCascade dependency. Actual WebView2 rendering,
Basis GPU transcoding and physical network/disk failure tests remain open.

Project-local `cargo-audit 0.23.0 audit --file src-tauri/Cargo.lock`
reported no vulnerabilities and six warnings. The Windows dependency tree
includes chrono (RUSTSEC-2026-0543, unmaintained). Other targets also
include proc-macro-error (RUSTSEC-2024-0370), zbus_names
(RUSTSEC-2026-0371), zvariant (RUSTSEC-2026-0370), zvariant_derive
(RUSTSEC-2026-0372) and glib (RUSTSEC-2024-0429, unsound). Review
upstream replacements and Linux applicability before release. No advisory
was suppressed. The affected Windows dependency paths were checked with
`cargo tree --target x86_64-pc-windows-msvc --invert`.

| Gate / command | Environment and revision | Result |
|---|---|---|
| `npm install --no-audit --no-fund`; `npm run build`; `npm test` | GitHub Actions `windows-latest`, Node 22, PR head `beb21ca0ded1e99951225e97080851b2c167c492`, run [49325456422](https://github.com/kurtchief/Model-Vault/actions/runs/49325456422) | Passed; build completed; Vitest: 28 tests across 8 files, including 9 geometry tests. Six known negative shapes yielded 0 candidates at the 80% threshold; this is not a corpus false-match rate. This does not replace installer/runtime validation. |
| `cargo test --manifest-path src-tauri/Cargo.toml` | GitHub Actions `windows-latest`, stable Rust, same PR head and run | Passed: 26 tests, 0 failed. `cargo fmt -- --check` was not part of this run. |
| `npm audit --audit-level=high` | GitHub Actions Ubuntu 26.04, PR head `beb21ca0ded1e99951225e97080851b2c167c492`, run [49325456374](https://github.com/kurtchief/Model-Vault/actions/runs/49325456374) | Passed at the configured high-severity threshold. No npm lockfile is tracked; workflow used `npm install`. |
| `cargo generate-lockfile`; `cargo tree --target x86_64-unknown-linux-gnu --invert <crate>` for all six warnings; `cargo audit --file src-tauri/Cargo.lock` | GitHub Actions Ubuntu 26.04, same PR head and audit run | Dependency trace step and audit command passed. Trace found direct `chrono`, GTK/Tauri paths for `glib` and `proc-macro-error`, and `tauri-plugin-single-instance` paths for zbus/zvariant warnings. Audit still emitted six warnings; generated lock was not committed. |
| Expanded OFF/STL/OBJ/PLY geometry fixture; algorithm-version cache plumbing plus size-change invalidation/reindex Rust fixture; worker cancellation, deadline and unreadable-message lifecycle tests | Local commits `bb99cd6`, `7e876b5`, `d503e7e` and `8b8a853`; no npm, Cargo, or installed package dependencies are available | Not run. Latest successful CI predates these changes. `npm test`, `npm run build`, `cargo test --manifest-path src-tauri/Cargo.toml`, and `cargo fmt --manifest-path src-tauri/Cargo.toml -- --check` could not start because their executables are absent. Run them in a provisioned environment before counting these changes as evidence. |
| Migration 022, source-content SHA-256 verification, same-size/same-timestamp geometry and exact-hash cache invalidation, worker failure-hash propagation, subdivision levels 2/4/8, and source-hash unit tests | Local commits `028c6282fd1d8a1c9e5793d12d8aecfe143bf2bd`, `36c7bb065cedd98862d057365aa373ea1c00f145`, `15b7b18` and `bcbe7ec662a59299588d546d901ec6e746543a1a`; local environment | Not run: Vitest did not run because npm is unavailable. Direct Node WebCrypto known-answer command returned the expected SHA-256 for `abc`; this is not the Vitest suite result. `cargo test --manifest-path src-tauri/Cargo.toml` and `cargo fmt --manifest-path src-tauri/Cargo.toml -- --check` stopped before execution because Cargo is unavailable. `git diff --check` passed before commit. Verify migration upgrades and rehash behavior in Windows CI; measure scan-time cost. |
| Geometry failure cache requires exact source identity and remains retryable without it | Local commit `cf15f95`; Node 24 `node:sqlite` and `--experimental-transform-types` smoke checks | All 22 migration SQL files executed in sequence and produced schema columns for source identity. An in-memory catalog accepted the current failure-insert SQL and persisted the supplied hash. Four direct helper checks passed (valid lowercase SHA-256; uppercase, empty, and missing values rejected). These checks do not replace the suites. Rust helper and Vitest tests were added but not run: npm and Cargo are unavailable. `git diff --check` passed before commit. |
| Exact geometry/duplicate SHA-256 hashing revalidates regular paths before and after reading | Local commit `6fb7ea2`; local environment | `git diff --check` passed. `cargo test --manifest-path src-tauri/Cargo.toml` and `cargo fmt --manifest-path src-tauri/Cargo.toml -- --check` could not start because Cargo is unavailable. Run scanner and exact-hash Rust tests in Windows CI; exercise symlink and reparse-point rejection. |
| Exact duplicate hashing responds to cancellation during large-file reads | Local commit `bcf0303`; local environment | A focused Rust test verifies cancellation before the first read; the implementation checks between 64 KiB chunks. `git diff --check` passed. `cargo test --manifest-path src-tauri/Cargo.toml` and `cargo fmt --manifest-path src-tauri/Cargo.toml -- --check` could not start because Cargo is unavailable. Run the Rust test in Windows CI and measure responsiveness on large/network files. |
| Archive extraction and preview reads verify the indexed archive snapshot | Local commit `1065a8e`; local environment | ZIP and external archive paths check indexed size/timestamp and regular-file metadata before/after reading; failed ZIP extraction removes its partial cache file. `git diff --check` passed. `cargo test` and `cargo fmt --manifest-path src-tauri/Cargo.toml -- --check` could not start because Cargo is unavailable. Run archive mutation, reparse-point, interruption and output-limit fixtures in Windows CI. |
| Archive extraction and exports remove partial files on failure | Local commit `0bd11b4`; local environment | Existing RAII cleanup guard now covers ZIP/external extraction and model export writes. `git diff --check` passed. Rust tests and formatting were not run because Cargo is unavailable; exercise interrupted writes in Windows CI. |
| Archive member index/hash caches invalidate same-size/same-timestamp replacement | Implemented and locally verified | Migration 023 binds the index, member hashes and archive thumbnails to the full source SHA-256. The 71-test Windows Rust suite passed same-size/same-timestamp replacement, changed-member, stale-hash/thumbnail, cancellation/interruption and unavailable-root coverage at `2e97f74`. UNC throughput and additional malformed-input/runtime checks remain open. |
| Scheduled backup staging, validation failure cleanup, thumbnail exclusion and retention | Implemented and locally verified | `cargo test --locked --manifest-path src-tauri/Cargo.toml --lib -- --test-threads=2` passed 74 tests on commit `468b25f`. Injected validation failure removes the staged snapshot. Excluding thumbnails preserves settings while removing generated previews and failure records. Retention removes expired snapshots after preserving the newest two and leaves unrelated recovery copies intact. Manual disk-full and interrupted-I/O validation remain open. |
| Same-size, same-timestamp mesh content replacement invalidates all derived caches | Implemented and locally verified on `34b5bf2` | The full Windows library suite passed 74 tests. The regression verifies stale geometry fingerprints, geometry failure state, asset thumbnails and location retry failures are cleared. `cargo fmt --manifest-path src-tauri/Cargo.toml -- --check` passed. All-target Clippy passed with nine existing warnings and no new findings. All-target `cargo check` predates this scanner change. |
| User-triggered archive extraction cancellation and partial-output cleanup | Implemented and locally verified on `8935368` | Full Windows Rust suite passed 76 tests. Cancellation is tested by archive ID and during a chunked member write. The cleanup guard removes the partial cache file. Frontend suite/build/IPC checks passed. All-target Clippy passed with eight existing warnings. Tauri no-bundle build failed with OS error 112 during static library generation. Installer tools are absent. |
| Post-extraction archive revalidation cleanup | Implemented and locally verified on `393114e` | Full Windows Rust suite passed 77 tests. An injected archive revalidation error removes the completed extracted copy. Formatting and all-target Clippy passed with eight existing warnings and no findings from this fix. |
| Malformed/truncated ZIP cannot publish archive-derived caches | Implemented and locally verified on `8068bbc` | Full locked Windows Rust library suite passed 78 tests. Plain malformed bytes and a truncated ZIP leave archive index, member, member-hash and thumbnail tables empty. Formatting and all-target Clippy passed with eight existing warnings. |
| Destination junction swap after review | Implemented, test fixture present, behavior not locally verified | The full locked Windows Rust suite passed 79 tests. The focused test reported an access-denied skip before it could create the junction. All-target Clippy, formatting and all-target `cargo check` passed on `413cfdb`. A junction-capable Windows runtime check remains open. |
| Offline archive reconnect revalidates same-size/same-time changes | Implemented and locally verified on `6d7aeea` | The 80-test locked Windows Rust library suite passed. The local fixture preserves cache while unavailable, then reconnects with different members but identical size and timestamp and verifies member/hash/thumbnail invalidation. Live UNC validation remains open. |
| Startup recovers abandoned scans and requeues scheduled sources | Implemented and locally verified on `b27e869` | The 81-test locked Windows Rust library suite passed. Reopening a database marks stale running/cancelling scans interrupted, makes affected schedules due, releases the active-scan guard, and preserves prior locations. A later synthetic subprocess test verifies scan-queue recovery after process termination at a committed checkpoint. Tauri-host termination and Windows background runtime remain manual gates. |
| Read-only A3 file organization planner and its three Windows path/collision unit tests | Local commit `c673bd1ce0da7b27321fff8e6148a98a7da07fc6`; local environment | All three planner unit tests passed in the 74-test Windows Rust library suite at `468b25f`. The tests cover safe components, long-name bounds and destination collisions. Current-branch CI and disposable-library runtime acceptance remain open. |
| Installer build/install/upgrade/rollback, catalog migrations, archive abuse, restore failure injection, formats, performance benchmarks and runtime checks | Not run | Open; see gate list below and [progress](PROGRESS.md). |

### A2 scheduled-scan retry and transactional recovery, 2026-12-16

Migration 026 adds a bounded retry counter to `scan_schedules` and a marker
table for scheduler-created jobs. Partial, failed, or interrupted scheduled
scans retry after 30, 60, and 120 seconds, up to three times. Success or
cancellation clears the retry counter. Manual scans do not consume this retry
budget. Schedule advancement, job creation, startup recovery, scan completion,
retry updates, and marker cleanup are transactional. The startup regression
checks an interrupted manual scan beside interrupted scheduled scans and
confirms that prior indexed locations remain intact. Migration coverage
upgrades every supported schema through version 27.

On the final source, `cargo test --locked --manifest-path
src-tauri/Cargo.toml --profile test --lib` passed all 96 tests with
`CARGO_PROFILE_TEST_DEBUG=0`, `CARGO_INCREMENTAL=0`, and two build jobs.
`cargo check --locked --manifest-path src-tauri/Cargo.toml --profile test
--all-targets` passed. `cargo clippy --locked --manifest-path
src-tauri/Cargo.toml --profile test --all-targets` passed with eight existing
warnings and no new findings. `cargo fmt --manifest-path src-tauri/Cargo.toml
-- --check` and `git diff --check` passed.

The default dev-profile all-target check exhausted the available C: space while
writing `.rmeta` files. After cleaning only the repository-local Cargo target,
the all-target test-profile check completed. A subsequent clean test-profile
build passed, and generated outputs were cleaned afterward. The full migration
and test gate passed, but the source has not run in GitHub Actions since the
local branch divergence. See [progress](PROGRESS.md) for remaining runtime,
installer, network, and synchronization gates.

### A2 offline library root and reconnect, 2026-12-16

A deterministic local-filesystem fixture indexes a model, renames the library
root to simulate an outage, scans while the configured root is absent, then
restores the root and scans again. The partial outage scan preserves the
existing location, availability value, and asset identity. The reconnect scan
completes, associates the location with the new scan job, and does not create a
duplicate asset. The full locked Windows Rust library suite passed 97 tests,
including this regression. Formatting and `git diff --check` passed. This
simulation does not exercise a live UNC share or a blocked operating-system
network read. Live network throughput and outage behavior remain open.

### A2 schedule reconfiguration and retry reset, 2026-12-16

Schedule edits use a shared validation path that resets prior retry state and
sets the next due time from the newly selected interval. Invalid intervals
leave the existing schedule unchanged, and removing a schedule deletes the
retry state. The full locked Windows Rust library suite passed 98 tests,
including these cases. On this source, the low-debug test-profile all-target
`cargo check` and Clippy passed. Clippy reported eight existing warnings and no
new findings. Formatting and `git diff --check` passed. Generated Cargo
outputs were cleaned after verification.

### A2 print accounting and slicer argument validation, 2026-12-16

Two Rust regressions cover multi-spool history correction and transactional
inventory behavior. Correction restores the original amounts, applies the new
amounts, preserves the historical cost rate for each spool, and requires an
audited reason. When a later spool has insufficient stock, earlier balance
changes and all history rows roll back. A slicer command-construction test
checks absolute `.exe` validation, missing-model rejection, and passes a model
path containing spaces and `&` as one process argument. It inspects the
constructed command and does not start an external slicer. The full locked
Windows Rust library suite passed 101 tests. A fresh low-debug test-profile
all-target `cargo check`, all-target Clippy, and formatting check passed.
Clippy reported the same eight existing warnings. The Node 26.15.0/npm 11.21.3
frontend gate passed 57 Vitest tests, the production build, CAD STEP/IGES
smoke checks, and IPC/CSP checks. The build retains OpenCascade externalization
and large-chunk warnings. The Studio service suite passed 47 tests and Python
compileall passed. Node 22 CI, actual Windows slicer process startup, slicer
compatibility, printer behavior, installer packaging, and WebView2 runtime
remain open.

### A2 portable metadata path and export failure safety, 2026-12-16

Portable metadata import now requires absolute source/destination prefixes as
a pair and rejects parent, root, or prefix components in a remapped suffix.
Records outside the chosen source prefix retain their original path and are
handled by the existing missing-path count. Shared JSON export writing keeps
create-new semantics, synchronizes successful output, and removes partial
files after write or sync errors. Tests cover successful remapping, path
escape, relative/unpaired prefix rejection, injected partial-write cleanup,
and preservation of an existing output. The full locked Windows Rust library
suite passed 107 tests. A fresh low-debug test-profile all-target `cargo check`,
all-target Clippy, formatting, and `git diff --check` passed. Clippy reported
the same eight existing warnings. Generated Cargo output was cleaned after
verification. At this checkpoint, portable import/apply integration and
relationship restoration remained untested. The follow-up below records the
integration coverage added afterward. Process-termination injection and
disk-full behavior remain open.

### A2 portable metadata integration and relationship restore, 2026-12-16

The import command now shares a transactional record-application helper with
the database integration tests. Preview against the migrated schema leaves
metadata unchanged. Apply replaces description, notes and favorite state while
merging tags and collections. Paths outside a selected prefix are reported as
missing, and a later invalid escaping record rolls back prior updates. Portable
JSON intentionally contains descriptive metadata only. A full SQLite catalog
backup/restore test confirms companion and model-version relationship rows are
retained by catalog restore.

The full locked Windows Rust library suite passed 107 tests. A fresh low-debug
test-profile all-target `cargo check`, all-target Clippy, `cargo fmt --check`,
and `git diff --check` passed. Clippy retained eight existing warnings with no
new findings. The first suite run exposed an existing archive fixture temp-name
collision at Windows clock resolution. The fixture now includes an atomic
process-wide sequence, and the full rerun passed. Cargo output was cleaned after
validation. Windows case-insensitive import matching, companion editing
lifecycle, process-termination restore injection and disk-full behavior remain
open.

### A2 semantic index cancellation and provider failures, 2026-12-16

Semantic index batches now use an async HTTP request. The cancellation command
drops the in-flight request future and returns without waiting for the
provider's 90-second timeout. Completed earlier batches remain committed
transactionally, and the current batch is written only after a complete,
validated response and a fresh metadata fingerprint check. Streaming response
bodies retain the 4 MiB limit. Requests remain serialized with metadata
suggestions and semantic search. The change adds direct locked `futures-util`
and Tokio time dependencies and enables the existing Reqwest stream feature.

A local TCP mock-provider regression held a response open for 700 ms.
Cancellation returned under the 400 ms assertion while the provider was still
waiting, and the shared request guard was released. Mock 503 responses are
covered on both the synchronous AI request and async indexing request paths.
The full locked Windows Rust library suite passed 108 tests. Fresh low-debug
test-profile all-target `cargo check` and all-target Clippy passed. Clippy
reported seven existing warnings and no new findings. `cargo fmt --check` and
`git diff --check` passed. The check and Clippy commands used offline locked
resolution, debug info and incremental compilation disabled, and one build job
due to C: disk limits. No live provider call was made. Large-catalog
performance, stored-vector corruption recovery, endpoint-consent review and
desktop progress visibility remain open.

## Build gates
- Install dependencies, TypeScript build, Vitest, cargo test, Tauri Windows installer build.
- Review npm and cargo audit results; resolve high/critical issues or document exceptions.
- Check every registered IPC command against frontend arguments and return types.
- Check format/lint commands supported by the repository; do not add a linter or suppress diagnostics just to produce a pass.
- Review the absence/presence of package and Rust lockfiles. Resolve dependency versions and licenses in a provisioned environment before release.

## Functional gates
- Fresh catalog and upgrades from every migration-supported schema; preserve asset IDs, metadata, relationships, favorites, collections, print history, companions, thumbnails, geometry review and backup data. Verify future-schema rejection.
- Local and UNC source scans; offline/reconnected roots; incomplete scans; cancellation during normal work; overlapping roots; hidden/reparse/symlink paths; changed, empty and malformed archives; monitoring storms; schedule and pause/restart behavior.
- Every advertised model format plus malformed/truncated fixtures; self-contained and missing sidecars; unsupported external resources; thumbnail invalidation; worker deadlines; CSP compatibility for PDF, WebAssembly, workers and WebGL/WebView2.
- Search, tags, favorites, collections, saved searches, folder navigation, exact duplicates and approximate geometry. Ensure approximate matches never trigger automatic merge. Test transformed, uniformly scaled, rotated, mirrored, retessellated, degenerate and unrelated meshes; report candidate precision and false-match counts.
- Duplicate review decisions persist; metadata copy/undo is reversible; conflicting text/quantities are retained; later edits prevent unsafe undo; archive/member/folder comparisons clearly identify evidence and limitations.
- Printer profiles, six orientation checks, slicer invocation without shell interpolation, spool reconciliation/corrections, print history, companions, versions and custom thumbnail paths.
- ZIP/7Z/RAR traversal, absolute paths, links/reparse points, oversized entries and aggregate expansion, process timeouts/output caps, changed files, duplicate names, interruption, concurrent extraction/cache clearing, missing 7-Zip and network roots.
- Restore valid, invalid, corrupt and older backups; inject copy/validation failure and disk-full; verify the original catalog, safety snapshot, quarantine/recovery steps and retained applied backup.
- Physical organization: read-only flat/project plan, source metadata changes, path-rule/collision review, symlink/reparse rejection, and proof that planning creates no files. Before enabling copy: explicit approval, copy-only operation, cross-volume checksum/metadata verification before any approved removal, network loss, permission denial, disk-full, interruption at every journal boundary, recovery and undo using disposable libraries only.
- Existing local AI metadata features: explicit user initiation, metadata-only scope, local/remote endpoint validation, HTTPS credential rule, request limits, cancellation and failure reporting.

## Performance gates
Run scripts/benchmark_catalog.py for 10000, 100000 and 500000 models. Record hardware, timings and database size. Separately measure actual app startup, scanning, search latency, thumbnail generation, memory and CPU with representative files and network shares. Check idle/background resource use and repeated viewer open/close. Establish acceptance thresholds from measurements before release.

Benchmark command examples: `python scripts/benchmark_catalog.py --models 10000`, `--models 100000`, and `--models 500000`. Run only against this synthetic script, never the user's live catalog. The synthetic SQL benchmark does not substitute for real app timings.

## Release gate
Do not declare production readiness until build, security, migration, recovery and runtime checks pass. Record failures and fixes with reproducible steps.

- Build EXE and MSI on a clean Windows runner; install fresh and upgrade from the latest supported version. Verify app-data/database identity, settings, all relationships, preservation of originals, shortcuts, uninstall behavior and rollback.
- Exercise WebView2 worker/WASM/WebGL/PDF paths on supported Windows versions. Verify signed update manifest, updater signature validation, backup-before-update and failure rollback. Record Authenticode status separately; do not include private keys in the repository or client.
- Retain candidate installers/checksums as CI artifacts; do not publish a production release without approval.
- Before Meshory release, add per-tool and per-template acceptance, local and remote service authentication, resource limits, artifact checksums, license notices, accessibility, offline library behavior, provider/hardware compatibility and GPU/OOM/restart results.

### A2 semantic-index progress and cache validation, 2026-12-16

The semantic-index progress command and accessible React status view were added.
The view polls every 500 ms and reports running state, processed and total
items, indexed and skipped counts, cancellation request and completion state.
The cancellation command shares a guard with index startup to cover the race
between a progress poll and a new run.

Stored embedding JSON is bounded to 256 KiB before parsing, dimensions are
limited to 8192, and malformed or unusable vectors are excluded from search.
Index runs include missing or invalid vectors for re-embedding. Cache cleanup
is conditional on the exact asset, provider profile and fingerprint observed,
so a concurrent fresh row is not deleted. Tests cover vector profile and
fingerprint mismatch, malformed and zero-norm vectors, and the progress view.

Validation passed with 109 locked Rust library tests, 60 Vitest tests across
20 files, `npm.cmd run build`, `npm.cmd run check:ipc`, CAD STEP/IGES smoke
tests, test-profile all-target Cargo check and Clippy, `cargo fmt --check`, and
`git diff --check`. IPC/CSP reported 168 registered commands, 139 literal
frontend command calls, 192 literal payloads and seven dynamic calls requiring
manual review. Clippy retained seven existing warnings. Large-catalog
semantic-index timing, a database-level stale-vector purge/rebuild integration
test, and endpoint-consent review remain open. The test profile used offline
locked dependencies, one build job and reduced debug output due to the limited
C: volume. No live provider request was made.
### A2 semantic cache database recovery, 2026-12-16

The indexing and search paths now call shared database helpers for bounded
batch reads, stale/corrupt cache classification, transactional embedding
replacement and conditional invalid-row removal. The full locked Rust library
suite passed 112 tests, including three database-level regressions. A stale
fingerprint and malformed vector are selected for re-embedding while a valid
cache row is skipped. An invalid vector midway through a write batch rolls back
all earlier writes in that transaction. Invalid-row cleanup deletes the row
observed by search while preserving a newer vector written concurrently for
the same asset.

`cargo check --offline --locked --manifest-path src-tauri/Cargo.toml --profile
test --all-targets` passed after cleaning generated Cargo output. The initial
check with test artifacts present failed with OS error 112, so only the
repository's generated Cargo target was cleared before the successful retry.
`cargo clippy --offline --locked --manifest-path src-tauri/Cargo.toml --profile
test --all-targets` passed with seven existing warnings. Rust formatting and
`git diff --check` passed. No frontend, Studio service, or dependency inputs
changed in this increment. Large-catalog semantic-index timing and provider
consent review remain open.
### A2 byte-bounded semantic cache reads, 2026-12-16

Semantic index candidate selection and search now test the stored vector's
SQLite BLOB byte length before returning it to Rust. Values over 256 KiB are
classified as missing or invalid for indexing, so they can be rebuilt without
allocating the oversized string in Rust. Search treats the same oversized row
as invalid and conditionally removes only the observed profile/fingerprint.
The database regression inserts an oversized stored vector, verifies the
index query returns no vector payload, and verifies normal re-embedding replaces
it. The 112-test locked Rust library suite passed on the exact source. Test-
profile all-target Cargo check and Clippy passed after clearing only generated
Cargo output. Clippy retained seven existing warnings. Formatting and
`git diff --check` passed. The initial check attempted alongside test artifacts
was stopped before disk exhaustion; the clean-target check is the passing
result. No frontend or Studio files changed.
### A2 synthetic large-archive hash throughput, 2026-12-16

The existing read-only hashing diagnostic was run against a generated 256 MiB
ZIP containing one stored payload. Each buffer size was repeated three times.
Median throughput was 343.27 MiB/s with 64 KiB reads, 311.43 MiB/s with 1 MiB
reads, and 320.12 MiB/s with 4 MiB reads. Every run produced the same SHA-256
`9455be3cf1654d653c3d236d74842848d482dc5150cb37c1225f630c3ddf1842`. The
benchmark unit suite passed two tests. The fixture lived in a temporary
directory and was removed automatically. An earlier attempt to create a 1 GiB
fixture exceeded the available C: capacity, so the benchmark was reduced to
256 MiB. These are local warm-cache Python hash measurements and do not measure
archive indexing, application overhead, cold-cache reads or network shares.
UNC throughput remains unmeasured.
### A2 AMF XML and package preview, 2026-12-16

Added a browser-environment regression that parses a plain XML AMF triangle
and a ZIP-packaged `.amf` with the Three.js loader through the application
format dispatcher. Both produce one triangle and a geometry fingerprint.
`npm.cmd test -- --reporter=dot` passed 61 tests across 21 files. The first
production build caught an unsafe TypeScript type check in test geometry
cleanup. After replacing it with explicit Three.js object type guards,
`npm.cmd run build` passed. Existing OpenCascade `path` and `crypto`
externalization notices and the over-500-kB chunk warning remain. `git diff
--check` passed. AMF is one verified format fixture; the broader format and
sidecar/runtime matrix remains open.
### A2 semantic cache large-catalog diagnostic

The ignored Rust test `local_ai::tests::benchmark_cached_semantic_index_scan_sizes`
uses the production batch-read and cache-validation functions on synthetic,
fully cached in-memory SQLite data. On 2026-12-16 it processed 10,000 rows in
0.181 seconds, 100,000 in 1.855 seconds and 500,000 in 9.135 seconds. The
single run excludes fixture insertion, cold storage, full application runtime,
uncached embeddings and provider latency. It is not an endpoint or disk-backed
catalog acceptance result.

The normal static-library Cargo test build was blocked by OS error 112 on the
C: volume. The library suite and diagnostic were run with a temporary `rlib`
only test configuration, and the original `Cargo.toml` was restored. The
normal-manifest all-target test check, frontend tests and build, IPC/CSP, CAD
smoke checks and Studio service tests passed. Static-library linking and
installer validation remain open.
### A2 remote AI endpoint consent regression, 2026-12-16

The AI UI now asks before every non-loopback metadata suggestion, indexing or
search operation, names the destination host and describes the data sent.
Remote endpoints must use HTTPS. The request body includes an explicit
per-operation consent flag, which the Rust endpoint validator requires for
non-loopback hosts. Loopback endpoints remain available over HTTP. Consent and
API tokens are not persisted in local storage.

Validation passed with six frontend consent helper tests, 67 Vitest tests
across 22 files, production build, IPC/CSP checks, CAD STEP/IGES smoke checks,
114 locked Rust tests and all-target Clippy with seven existing warnings.
Cargo unit tests used a temporary rlib-only crate type because the standard
static-library test link exceeded available C: disk space. The original
manifest was restored. Real provider billing, TLS service interoperability
and runtime consent usability remain manual gates.

### A2 archive companions and mapped-share revalidation, 2026-12-16

Commits `320e9a2` and `39db613` add safe companion-resource reads for
archive-backed OBJ, glTF/GLB and FBX previews. The new IPC method normalizes
member-relative paths, rejects missing or ambiguous members, bounds each
resource to 64 MiB and each batch to 128 MiB, and rechecks the archive's full
SHA-256 identity before returning the framed binary response. Archived OBJ
thumbnails use the material-aware path. The thumbnail description distinguishes
archive members from ordinary filesystem OBJ cards, whose geometry worker still
omits MTL sidecars.

The full frontend run passed 73 tests across 24 files. The production build,
IPC/CSP checks and STEP/IGES CAD smoke checks passed. The production bundle
retains existing OpenCascade `path`/`crypto` externalization notices and the
large-chunk warning. IPC validation found 169 registered commands, 140 literal
frontend commands, 193 literal payloads and seven dynamic calls for manual
review.

With `CARGO_PROFILE_DEV_DEBUG=0`, `CARGO_PROFILE_TEST_DEBUG=0`,
`CARGO_PROFILE_BUILD_OVERRIDE_DEBUG=0`, `CARGO_INCREMENTAL=0` and two Cargo
build jobs, the original-manifest test command
`cargo test --manifest-path src-tauri/Cargo.toml --locked --offline --lib --
--test-threads=1` passed 116 tests with 0 failures and 2 ignored diagnostics.
All-target Clippy passed with seven existing warnings. Rust formatting and
`git diff --check` passed. An all-target `cargo check` also passed under the
reduced-debug settings. Two earlier attempts made while the isolated shell
reported less than 1.5 GiB free were stopped after disk-space errors. Only
generated files beneath the repository Cargo target were removed. The
application manifest and source history were preserved.

The opt-in ignored test
`archive_catalog::content_tests::network_share_archive_index_rechecks_content_and_recovers_from_unavailable_paths`
was run with `MODELVAULT_TEST_NETWORK_ROOT` set to the user-authorized test
folder. It created and removed a uniquely named fixture subfolder. The
production archive index rechecked a 32 MiB replacement with identical size
and modification time, observed a changed member name and digest, cleared stale
member-hash and thumbnail rows, recovered after temporarily renaming the
fixture archive, and rejected pre-cancelled work. The replacement and reindex
sequence took 4.17 seconds in one run. This did not simulate a disconnected
share or interrupt a blocked operating-system network read.

A separate synthetic 32 MiB ZIP on the authorized mapped share preserved its
size and timestamp across replacement while both content and member name
changed. The SHA-256 changed as expected. A two-repeat warm-cache diagnostic
measured 348.51 MiB/s with 64 KiB reads, 311.88 MiB/s with 1 MiB reads and
317.46 MiB/s with 4 MiB reads. These measurements do not establish cold-read
throughput or application indexing performance.

`npm.cmd run tauri -- build --no-bundle` completed successfully at source
commit `320e9a2` and produced a 23.2 MiB release executable. The latest
follow-up commit only changes thumbnail accessibility text and passed the
frontend suite and build. `makensis.exe`, `candle.exe` and `light.exe` are not
available on the current PATH, so no installer was generated. The focused
destination-junction test prints `SKIPPED` because Windows denied creation of
its disposable junction. The reparse-point race remains an external validation
gate.

### A3 mapped-share copy recovery, 2026-12-16

The ignored opt-in test
`file_operations::copy::tests::network_share_copy_journal_recovers_interrupted_operations_and_undoes_safely`
was run with `MODELVAULT_TEST_NETWORK_ROOT` pointed to the explicitly
authorized synthetic-test location. It created and removed a uniquely named
fixture folder without examining neighboring files. The regression prepared a
reviewed 16 MiB file-copy plan, made its source temporarily unavailable and
verified the journal marked the copy failed without creating a destination.
After restoring the source, an injected 1 KiB partial output was classified for
review and rejected by content verification. Removing that test-created
partial output allowed a normal retry to complete. The test verified the full
destination bytes and checksum while retaining the original, then used undo to
remove only the destination. The copy and verification sequence took 3.77
seconds in this run. This is not a whole-share outage, interrupted OS read,
multi-writer, real permission denial or disk-full test.

The full locked offline Windows Cargo library suite passed 116 tests with 0
failures and 4 ignored diagnostics. The focused opt-in network copy test passed
separately. `destination_junction_swap_after_review_is_rejected` passed in the
full run. The earlier skip recorded under the 2026-12-15 gate has since been
superseded by this successful run. All-target Cargo check and Clippy passed
with seven existing warnings and none added by the regression. Rust formatting
and `git diff --check` passed.

The copy regression was then changed to place its destination under the local
repository target folder, making the approved share-to-local copy a cross-
volume transfer. The focused run passed again. Copy and checksum verification
for the same 16 MiB synthetic payload took 2.79 seconds in the latest rerun.
The test cleaned both unique fixture locations. The full locked offline Windows
suite passed 116 tests with 0 failures and 4 ignored diagnostics after this
adjustment. A later cleanup-order hardening was followed by passing focused
network-copy and durable-journal regressions. All-target check, Clippy, Rust
formatting and `git diff --check` passed. Clippy reported seven existing
warnings and none from this change.

Frontend validation passed 79 tests across 26 files, the production build,
IPC/CSP checks and STEP/IGES CAD smoke checks. Existing OpenCascade browser
externalization and large-chunk warnings remain. No installer was generated.

### A2 mapped-share source scan recovery, 2026-12-16

The opt-in ignored test
`scanner::tests::network_share_source_scan_preserves_catalog_during_unavailability_and_reconnects`
ran with `MODELVAULT_TEST_NETWORK_ROOT` set to the authorized synthetic-test
location. It created and removed one uniquely named fixture folder. The
scanner indexed an 8 MiB synthetic STL in 0.47 seconds, recording its asset
identity and SHA-256. Renaming only that fixture's library folder simulated an
unavailable source root. The resulting scan was partial with one error, and
the prior available file location, asset ID and scan marker were preserved.
After restoring the fixture folder, a completed scan reused the same asset ID
and content hash. This verifies production scanner behavior on a mapped path
and local catalog but does not simulate server disconnection or a blocked
operating-system read.

The full locked offline Windows Rust suite after adding the opt-in test passed
116 tests with 0 failures and 4 ignored diagnostics. All-target Cargo check,
all-target Clippy, rustfmt and `git diff --check` passed. Clippy reported seven
existing warnings and no new test warning.

### Stage B service suite rerun, 2026-12-16

The first full service run using pytest's default sandbox temp root reported
four `FileNotFoundError` failures inside FastAPI artifact publication at
`os.replace`; 43 tests passed. The failing synthetic artifact directories
were under the execution environment's long temporary path. Rerunning the
same suite with
`studio-service/.venv/Scripts/python.exe -m pytest -q --basetemp=<short repository-local temp> -o cache_dir=.pytest-tmp tests`
from the `studio-service` working directory passed all 47 tests in 94.20
seconds. The temporary test root was created specifically for this run and
removed afterward. This reproduces the existing short-path workaround and
does not claim that the default sandbox temp path is fixed.

### A2 filesystem OBJ card companions, 2026-12-16

Visible filesystem OBJ cards now bypass previously cached geometry-only
thumbnails and use the existing main-thread preview parser, which retrieves
safe referenced MTL and image files through the native companion IPC. This
visible path does not persist its result. Background off-screen jobs continue
using the geometry worker and may omit OBJ sidecars. A policy regression
checks visible filesystem OBJ selection, unchanged background-worker behavior,
archive handling and non-OBJ handling. A loader regression verifies that the
production filesystem model path reads a referenced MTL through
`model_companion` and applies its material color.

The focused preview run passed 13 tests across four files. The complete
`npm.cmd test -- --reporter=dot` run passed 79 tests across 26 files.
`npm.cmd run build`, `npm.cmd run check:ipc` and `npm.cmd run test:cad` passed.
The checks retained the existing OpenCascade `path`/`crypto` externalization
notices and large-chunk warning. IPC validation reported 169 registered
commands, 140 literal frontend commands, 193 literal payloads and seven
dynamic calls for manual review. The STEP and IGES CAD smoke checks each
loaded one mesh.

`npm.cmd run tauri -- build --no-bundle` completed successfully and produced
`src-tauri/target/release/modelvault.exe` at 24,331,776 bytes. No installer was
generated because NSIS and WiX tools are unavailable. WebView2 visual review,
image texture decode behavior, persistent companion-aware caching and repeat
open profiling remain manual or implementation gates.

### A3 durable copy-journal recovery after catalog reopen, 2026-12-16

`file_operations::copy::tests::interrupted_output_requires_explicit_verified_review`
now creates a destination file and persists the journal item as `copying`,
closes the original SQLite connection, and reopens the catalog before running
recovery. Retrying first classifies the existing output as requiring review.
Explicit hash verification completes the copy record, and undo removes only
that verified destination while retaining the original source. The focused
test passed, and it also passed in the full locked offline Windows library
suite. The latest full suite passed 116 tests with 0 failures and 4 ignored
diagnostics. All-target Cargo check, all-target Clippy, rustfmt and
`git diff --check` passed. Clippy reported seven existing warnings and no new
warning from this test.

### A4 dynamic IPC helper review, 2026-12-16

The IPC argument checker now builds a TypeScript program, resolves closed
string-literal command unions and verifies that every union member has a
registered Rust command signature. It reports each remaining dynamic call
site and the reason it needs manual review. Background thumbnail lookup was
split into literal commands. The geometry-save IPC payload now enumerates its
Rust-signature fields rather than spreading a worker result. Five helper calls
remain dynamic at the `invoke` line, but their command names are constrained to
registered unions. Their call-site payloads were manually compared with the
corresponding Rust signatures. This does not substitute for the full A4
security source review.

The first build after narrowing command types identified three callback prop
variance errors. The `JobEditor` and `HistoryRow` callback contracts were
updated, and the final `npm.cmd run build` passed. Vitest passed 79 tests
across 26 files. `npm.cmd run check:ipc` passed with 169 registered commands,
142 literal frontend calls, 195 literal payloads and five dynamic helper
calls reported for manual payload review. Existing OpenCascade externalization
notices and the large-chunk warning remain.

### A4 current Windows no-bundle build, 2026-12-16

`npm.cmd run tauri -- build --no-bundle` passed on the current branch. It ran
the TypeScript check and frontend production build, then completed optimized
Rust release compilation in 1 minute 23 seconds. The executable is
`src-tauri/target/release/modelvault.exe`, 24,331,776 bytes, ProductVersion
and FileVersion `1.2.0`, SHA-256
`221f333e6be95bb2d2fc1a30fb8fe64856174e4687cf57ff669ba7c250c607ea`. Existing
OpenCascade externalization and Vite chunk-size warnings remain. This was a
no-bundle build. It did not run the GUI, installer, install/upgrade/rollback,
WebView2 or signature gates. NSIS and WiX executables remain unavailable.

### A3 real destination permission denial, 2026-12-16

The opt-in Windows test
`file_operations::copy::tests::network_destination_permission_denial_is_journaled_and_retryable`
creates a unique destination under the authorized synthetic share. It uses
`icacls` to temporarily deny write access only to that destination directory,
then runs the production copy/journal path from a local fixture source. The
operation is journaled as failed, no destination is created and the source
remains intact. The test restores inherited ACLs, retries successfully,
verifies the output, undoes the destination and removes its unique folder.

The focused test passed twice. The full locked offline Windows suite passed
116 tests with 0 failures and 5 ignored diagnostics. All-target check and
Clippy passed, rustfmt and `git diff --check` passed, and Clippy retained seven
existing warnings without a warning from this test. Whole-share loss, blocked
OS reads, concurrent remote writers and real disk-full behavior remain open.

### A3 competing-writer race and current Rust build, 2026-12-16

Commit `2e8b928` adds a deterministic race-boundary injection immediately
before the production exclusive destination create. Another writer creates
the destination after catalog validation. The local regression passed and
verified that the competing bytes remain unchanged, the journal enters review,
review rejects unrelated bytes, retry succeeds after the conflict is
explicitly removed, and undo leaves the source intact.

`cargo test --locked --offline --manifest-path src-tauri/Cargo.toml
--all-targets -- --test-threads=2` passed 117 tests, 0 failed, with five
opt-in diagnostics ignored. `cargo fmt --manifest-path src-tauri/Cargo.toml
-- --check`, `cargo check --locked --offline --manifest-path
src-tauri/Cargo.toml --all-targets`, and `cargo clippy --locked --offline
--manifest-path src-tauri/Cargo.toml --all-targets` passed. Clippy reported
the same seven existing warnings.

The expanded mapped-share ACL test could not create its unique disposable
fixture because Windows returned network access denied. The attempt stopped
before fixture creation. The earlier permission-denial, retry and undo test
had passed twice at `33e831e`; the new network-writer extension remains
unverified.

## B2 Linux systemd deployment contract, 2026-12-17

Commit `0d72f60289db300bb113bc3dc559b872c6a39a1a` adds a systemd unit bound
to `127.0.0.1:8765`, a non-login service identity, a root-only token file, and
a fixed writable data directory. The lifecycle script checks required tools
before creating the account, rejects linked deployment targets, and requires
typed confirmation before removal. Uninstall preserves the data directory and
source checkout.

The full Studio service suite command
`studio-service/.venv/Scripts/python.exe -m pytest -q studio-service/tests --basetemp=.pytest-tmp-b2-confirm`
passed 91 tests in 133.34 seconds. Python byte-compilation passed for
`studio-service/meshory` and `studio-service/tests`. Four deployment tests
check the unit directives, preflight order, account policy, secret-file mode,
confirmation, and data preservation. These are static contract tests. The
Windows runner has no shell parser or Linux `systemd-analyze`, so systemd
installation, update, status, and uninstall were not executed. No host was
deployed to or modified. Linux VM/LXC, TLS proxy, NVIDIA/CUDA, and T4 acceptance
remain external gates.

`npm.cmd run tauri -- build --no-bundle` passed after this source increment.
The version 1.2.0 executable is 24,332,288 bytes with SHA-256
`b416ca786fb0fec6a4dfce888e563505720938a810e20a689c1a139b054226bd` and is
unsigned. Installer, install/upgrade/rollback, WebView2 runtime and Authenticode
gates remain open.


### A2 Windows portable path-prefix casing, 2026-12-16

Commit 9ec72d8 updates portable metadata remapping to compare Windows drive and directory components without case sensitivity. The mapped suffix retains the casing supplied in the portable record. The focused command cargo test --locked --offline --manifest-path src-tauri/Cargo.toml --lib portability::path_remapping_tests -- --test-threads=1 --nocapture passed four tests covering drive/directory case differences, Unicode case, sibling path boundaries, parent escapes, and invalid prefix pairs.

The complete command cargo test --locked --offline --manifest-path src-tauri/Cargo.toml --all-targets -- --test-threads=2 passed 119 tests with five opt-in diagnostics ignored and zero failures. All-target cargo check, Clippy, cargo fmt --check, and git diff --check passed. Clippy retained seven existing warnings. npm.cmd run tauri -- build --no-bundle passed and ran the TypeScript check and production frontend build. It produced a version 1.2.0 Windows executable, 24,281,600 bytes, SHA-256 5df9f586101d50e64b2df28be0e4bc8552ae2e03edb515bc3fff8db92a956c44. Authenticode reports NotSigned. Installer and GUI runtime validation remain open.


### A2 companion relationship access, 2026-12-16

At source commit `48fa580`, companion view, unlink and label-edit IPC now include the owning asset ID. Rust helper tests confirm a companion ID associated with one asset cannot be read, unlinked or renamed through another asset. Valid owner-scoped operations pass, and rename enforces the existing 200-byte label bound. Unlink only deletes the catalog link and never deletes the associated source file.

Executed on Windows with Node.js 26.15.0 and Rust/Cargo 1.100.1:

- `npm.cmd test` passed, 79 tests across 26 files.
- `npm.cmd run build` passed. Vite emitted the existing OpenCascade `path`/`crypto` externalization messages and a large-chunk warning.
- `npm.cmd run check:ipc` passed. It reported 170 registered commands, 142 literal frontend commands, 195 checked payloads and five dynamic helper call groups for manual review.
- `cargo test --locked --offline --manifest-path src-tauri/Cargo.toml --all-targets -- --test-threads=2` passed 122 tests with 0 failures and five opt-in tests ignored.
- `cargo check --locked --offline --manifest-path src-tauri/Cargo.toml --all-targets` passed.
- `cargo fmt --check --manifest-path src-tauri/Cargo.toml` passed.
- `cargo clippy --locked --offline --manifest-path src-tauri/Cargo.toml --all-targets` passed with seven existing warnings.
- `git diff --check` passed.
- `npm.cmd run tauri -- build --no-bundle` passed and produced `src-tauri/target/release/modelvault.exe`, 24,323,072 bytes, version 1.2.0, SHA-256 `ee857b17d7554455533c309ad954023e0fcddb253d26447f69dd64886f11ba07`. Authenticode reports `NotSigned`. No NSIS/WiX installer was produced.

The five ignored Rust tests are opt-in diagnostics. The prior mapped-share race extension could not start because the test environment denied network-folder creation before writing any fixture. No network test result is claimed for this source increment.


### A2 Windows portable-import path reconciliation, 2026-12-16

At source commit `4b5dd20`, import preserves the indexed exact-path fast path. If an exact lookup misses on Windows, it streams file-location paths once and resolves the unresolved absolute paths using component-wise simple lowercase keys. This supports case differences throughout stored catalog paths and normalizes Windows separators through path components. Multiple distinct asset IDs with the same case-insensitive path cause the import to fail before changing metadata. Duplicate import records that differ only by case are also rejected. Other platforms retain exact path matching.

The focused `portability::portable_import_tests` command passed five tests. The full command `cargo test --locked --offline --manifest-path src-tauri/Cargo.toml --all-targets -- --test-threads=2` passed 125 tests with 0 failures and five opt-in diagnostics ignored. All-target Cargo check, Clippy, `cargo fmt --check` and `git diff --check` passed. Clippy retained the same seven warnings in unrelated code. `npm.cmd test -- --reporter=dot` passed 79 tests across 26 files. IPC/CSP validation passed with 170 registered commands, 142 literal frontend commands, 195 checked payloads and five helper-call groups left for manual review. The Tauri no-bundle build passed and produced version 1.2.0 `modelvault.exe`, 24,433,152 bytes, SHA-256 `bb24804e983c62030940a2efc4ccc5ff57b4cd1d7b62917d83225a9f556bd598`; Authenticode reports `NotSigned`. The build includes the TypeScript/Vite production build, which retains OpenCascade externalization and large-chunk warnings. No installer was generated.


### A2 relocation metadata merge and undo, 2026-12-16

At source commit `aee71dd`, relocation metadata copying calls the same snapshot-and-merge helper used by duplicate review and records each operation in the existing durable history table. The relocation UI exposes the shared history and asks for confirmation before undo. Undo restores the before snapshot only if the current target still equals the recorded after snapshot and there is no newer un-undone operation for that target. Source metadata remains untouched. The tests pass for history roundtrip and preservation of later target edits.

Executed on Windows with Node.js 26.15.0 and Rust/Cargo 1.100.1:

- Focused `duplicate_review::integration_tests` passed three tests.
- The full locked offline all-target Cargo suite passed 127 tests with 0 failures and five opt-in diagnostics ignored.
- All-target Cargo check, Clippy, `cargo fmt --check`, and `git diff --check` passed. Clippy reported seven existing warnings.
- `npm.cmd test -- --reporter=dot` passed 79 tests across 26 files.
- `npm.cmd run build` passed. Vite retained OpenCascade `path`/`crypto` externalization and large-chunk warnings.
- `npm.cmd run check:ipc` passed with 170 registered commands, 142 literal frontend commands, 197 checked payloads and five helper-call groups left for manual review.
- `npm.cmd run tauri -- build --no-bundle` passed and produced `src-tauri/target/release/modelvault.exe`, version 1.2.0, 24,414,720 bytes, SHA-256 `8f3e81ee3f3e342bd34cfbc938ea17d79112f611cdcd7733f3b313ff7d9c98ef`. Authenticode reports `NotSigned`. Installer packaging was not run.


### A2 conservative relocation eligibility regressions, 2026-12-16

Test-only commit `7a6fa95` exercises the database eligibility helper used by manual reconnect. The focused `relocation::eligibility_tests` suite passed three tests for a valid same-hash/same-size model pair across enabled sources and rejection for hash mismatch, size mismatch, unsupported format, disabled source, active scan and an asset with multiple locations.

The full `cargo test --locked --offline --manifest-path src-tauri/Cargo.toml --all-targets -- --test-threads=2` command passed 130 tests with 0 failures and five opt-in diagnostics ignored. All-target Cargo check, Clippy, `cargo fmt --check` and `git diff --check` passed. Clippy retained seven existing warnings. No frontend or production source changed in this test-only commit. The last frontend tests/build and Tauri no-bundle Windows build were run at implementation commit `aee71dd` and remain applicable to the unchanged application source.


### A2 visible filesystem OBJ cache policy, 2026-12-16

Commit `0abc566a6e346a599f457a84871cfb61953a2e01` centralizes and tests
thumbnail-cache reuse eligibility. The visible filesystem OBJ card route does
not read geometry-only cache entries and continues through the existing
bounded MTL and image companion loader. The companion-aware render is not
persisted. Background OBJ jobs remain geometry-only. Their old cache entries
may be stale after sidecar changes but cannot be reused by visible filesystem
OBJ cards. Archive-member and non-OBJ cache behavior remains unchanged.

On Windows with Node.js 26.15.0, `npm.cmd test -- --reporter=dot` passed 80
tests across 26 files. `npm.cmd run tauri -- build --no-bundle` passed and
reran the TypeScript/Vite production build. `npm.cmd run check:ipc` passed with
170 registered commands, 142 literal frontend commands, 197 checked payloads
and five helper-call groups left for manual review. `npm.cmd run test:cad`
loaded one mesh in each of the STEP and IGES checks. The locked offline
all-target Rust suite passed 130 tests, with five opt-in network and benchmark
diagnostics ignored. All-target Cargo check, Clippy, `cargo fmt --check` and
`git diff --check` passed. Clippy retained seven existing warnings. The local
Python 3.12 Studio service suite passed 47 tests.

The no-bundle build produced version 1.2.0 `modelvault.exe`, 24,414,720 bytes,
SHA-256 `961b1b36b16aa7ce6e28e9081e4c353137852c67c97b110e8147b8fd44d27c9e`.
Authenticode reports `NotSigned`; no installer was generated. At this earlier
validation checkpoint, the five ignored diagnostics included network-share
tests that could not be run in the isolated environment. Subsequent authorized
synthetic-share results are recorded in the later A2 section below.


### A2 model-version relationship lifecycle, 2026-12-16

Commit `8dcb37079ac45cba15fbc0e80778f7c284468df4` factors model-version
linking and unlinking through database helpers and tests the relationship
lifecycle. The two focused regressions cover self-link, missing-model and
oversized-label rejection, label upsert without duplicate rows, directional
unlink, and cascading cleanup when an asset is deleted.

`cargo test --locked --offline --manifest-path src-tauri/Cargo.toml --lib
power::version_relationship_tests -- --test-threads=1` passed two tests. The
full locked offline all-target Rust suite passed 133 tests with five opt-in
diagnostics ignored. All-target Cargo check, Clippy, `cargo fmt --check` and
`git diff --check` passed. Clippy retained seven existing warnings. The
82-test frontend suite and 47-test Studio service suite were not rerun because
this increment changes Rust database handlers only. The Tauri no-bundle build
reran the TypeScript/Vite production build and produced the unsigned v1.2.0
Windows executable, 24,422,400 bytes, SHA-256
`432721ec5995a906243d415ae9bfa56e7080c51e2ec079b5337d63fb558121a2`.


### A2 OBJ background job eligibility, 2026-12-16

Commit `0e5a33ab164715c7f8f3716ee0dafb040b8f2c7b` excludes filesystem OBJ
locations from the database background thumbnail candidate query and removes
OBJ from the shared thumbnail worker format list. Archive OBJ members are
filtered from background archive sweeps. Visible filesystem and archive OBJ
cards continue to render through their supported companion readers on demand.
This avoids generating geometry-only cache entries that cannot serve those
cards and avoids recording archive OBJ worker deferrals as failures. Existing
OBJ cache rows are retained but cannot be consumed by visible filesystem OBJ
cards.

The Rust regression verifies the candidate query returns STL but not OBJ. The
frontend suite passed 82 tests across 27 files, including worker eligibility
checks for OBJ, STL, PLY and OFF. The full locked offline all-target Rust suite
passed 131 tests with five opt-in diagnostics ignored. Cargo check, Clippy,
rustfmt and `git diff --check` passed. Clippy retained seven existing warnings.
The production frontend build, IPC/CSP checks and STEP/IGES smoke checks passed.
The no-bundle Windows Tauri build produced version 1.2.0 `modelvault.exe`,
24,414,720 bytes, SHA-256
`996af382b8b2752da071e673e686a5f306468d6199fe76fc3822569cad999303`.
Authenticode reports `NotSigned`. The Python 3.12 service suite was not rerun
for this desktop-only increment; its preceding run passed 47 tests.


### A2 companion unlink and scale/network checks, 2026-12-16

The focused Rust companion relationship group passed three tests, including
cross-owner unlink rejection and a valid unlink that leaves the synthetic
companion file unchanged. The fixture guard removed the exact temporary file.
The full locked offline all-target Rust suite passed 134 tests, with five
opt-in diagnostics ignored. Cargo check, Clippy, rustfmt and `git diff --check`
passed. Clippy retained seven existing warnings. This was test-only source
work, so the 82-test frontend suite, 47-test Python service suite, and latest
no-bundle Tauri build at `8dcb370` were not rerun for this increment.

After explicit authorization for generated fixtures in a dedicated test
folder, these existing ignored diagnostics passed:

- `cargo test --locked --offline --manifest-path src-tauri/Cargo.toml --lib network_share_archive_index_rechecks_content_and_recovers_from_unavailable_paths -- --ignored --nocapture --test-threads=1` passed with a 32 MiB replacement archive preserving size and timestamp, changed member content/name, stale member-hash and thumbnail invalidation, unavailable-path recovery, and cancellation assertions. Replacement plus reindex took 4.290 seconds.
- `cargo test --locked --offline --manifest-path src-tauri/Cargo.toml --lib network_share_source_scan_preserves_catalog_during_unavailability_and_reconnects -- --ignored --nocapture --test-threads=1` passed with an 8 MiB synthetic model. Scan time was 0.489 seconds.
- `cargo test --locked --offline --manifest-path src-tauri/Cargo.toml --lib network_share_copy_journal_recovers_interrupted_operations_and_undoes_safely -- --ignored --nocapture --test-threads=1` passed a 16 MiB synthetic copy, unavailable-source handling, interrupted partial-output review, verified retry, source preservation, and undo. Copy and verification took 2.654 seconds.

Each test used its generated fixture directory and cleaned it on completion.
Results are sanitized and omit the private network path. The timings include
setup and filesystem operations and are not representative general network
benchmarks.

The Node 26.15.0 `scripts/benchmark_catalog.mjs` run used repository schema
migrations and isolated synthetic databases. Commands and measurements were:

| Models | Insert | DB size | Count | First page | Last page | Substring | `quick_check` |
|---:|---:|---:|---:|---:|---:|---:|---:|
| 10,000 | 0.445 s | 2.6 MiB | 0.001 s | 0.001 s | 0.001 s | 0.002 s | 0.010 s |
| 100,000 | 5.690 s | 24.4 MiB | 0.007 s | 0.001 s | 0.006 s | 0.022 s | 0.097 s |
| 500,000 | 29.576 s | 124.4 MiB | 0.035 s | 0.001 s | 0.032 s | 0.117 s | 0.560 s |

The commands were `node scripts/benchmark_catalog.mjs 10000`, `100000`, and
`500000`. The script removed the synthetic database in its `finally` block.
These measurements describe Node SQLite, not application UI, memory, startup,
rendering, or real library performance.


### A2 same-metadata thumbnail invalidation and sidecar preview policy, 2026-12-16

Source commit `13aef584aea9dbf4b93dd610cd165ee4e59c3a81` extends scanner
invalidation to compare the stored source digest even when no geometry
fingerprint or analysis failure exists. The new
`scanner::tests::same_metadata_replacement_invalidates_thumbnail_without_geometry_cache`
regression verifies equal size and modification time, changed SHA-256, and
removal of the old generated thumbnail and retry failure. The existing scanner
regression continues to cover stale geometry fingerprints.

Visible filesystem OBJ, glTF, GLB and FBX previews now load supported sidecars
on demand without reusing or persisting a thumbnail cache entry. Archive
members remain on their content-addressed archive cache. The thumbnail job
query returns only STL, PLY and OFF, matching the actual worker allowlist. The
frontend policy tests cover visible sidecar formats, cache bypass, archive
behavior and unaffected formats. The Rust query test covers exclusions and
retains all three worker-supported formats.

On Windows with Node.js 26.15.0, `npm.cmd test -- --reporter=dot` passed 82
tests across 27 files. The no-bundle Tauri build reran TypeScript and Vite.
`npm.cmd run check:ipc` passed with 170 registered commands, 142 literal
frontend commands, 197 checked payloads and five dynamic groups left for
manual review. `npm.cmd run test:cad` loaded one mesh in each of the STEP and
IGES checks. The locked offline all-target Rust command
`cargo test --locked --offline --manifest-path src-tauri/Cargo.toml --all-targets -- --test-threads=2`
passed 137 tests with five opt-in diagnostics ignored. All-target Cargo
check, Clippy, `cargo fmt --check` and `git diff --check` passed. Clippy
retained seven existing warnings. The 47-test Python Studio service suite
passed using a repository-local disposable pytest base. Its initial run using
the sandbox system temporary path had four `FileNotFoundError` failures during
artifact uploads. The local-base rerun passed all 47 tests and removed its
fixtures afterward.

`npm.cmd run tauri -- build --no-bundle` succeeded in release mode and produced
version 1.2.0 `src-tauri/target/release/modelvault.exe`, 24,448,512 bytes,
SHA-256 `dec9df1eb66ddd46c1cdbb2671ba15411dc0ec61a950321419896ce438488a86`.
Authenticode reports `NotSigned`. No installer was generated.

Four authorized network-root tests passed. Archive indexing verified a 32 MiB
same-size/same-timestamp replacement and invalidated old members, member
hashes and thumbnails. The 8 MiB source scan test passed temporary
unavailability and reconnect while preserving catalog identity. The 16 MiB
copy-journal test passed interruption review, recovery, source preservation
and undo. The permission-denial test applied a temporary ACL to its own
fixture, verified journal failure, restored inherited permissions, retried
successfully and undid the output. Copy, verification and archive timings are
recorded in [PROGRESS.md](PROGRESS.md). Generated fixture folders were cleaned.

The mapped-folder command was
`python scripts/benchmark_archive_hash.py <synthetic-test-archive> --repeats 3 --chunk-sizes 65536 1048576 4194304`.
It used three reads per buffer size on a generated 33,554,572-byte ZIP. The
64 KiB median was
0.087384 seconds, 366.20 MiB/s, with one initial 0.440748-second run followed
by 0.086487 and 0.087384 seconds. The 1 MiB median was 0.099624 seconds and
the 4 MiB median was 0.097512 seconds. These repeated reads appear warm-cache
or variable-latency affected and do not establish cold SMB throughput. The
Rust 32 MiB unchanged-archive verification fixture took 1.483 seconds in the
test profile. The production hash buffer remains 64 KiB.

### Same-metadata background thumbnail worker result rejection, 2026-12-16

Source commits `9fd7842` and `0223d8a` add a per-location thumbnail revision
through schema migration 027. Background filesystem thumbnail candidate keys
include that revision. When source-content comparison detects a change, the
scanner increments the revision before invalidating geometry, thumbnail and
retry state. Thumbnail writes and failure recording must match the current
key. A deterministic Windows regression captures a candidate, replaces model
bytes with identical size and timestamp, rescans, then verifies a late render
and failure record are rejected while the new candidate remains usable. The
migration matrix and v18 upgrade regression pass through schema 27, and
restore validation accepts version 27.

Archive retry tracking retains its distinct metadata-key behavior, with a
focused regression covering error recording, retry suppression and success
cleanup. The full locked offline all-target Rust suite passed 137 tests with
five opt-in diagnostics ignored. All-target Cargo check, Clippy, rustfmt and
whitespace checks passed. Clippy retains seven existing warnings. Frontend
tests passed 82 tests across 27 files. The TypeScript/Vite build, IPC/CSP,
CAD smoke checks and 47-test Studio service suite passed. Studio tests
required a repository-local pytest temp base because the sandbox system temp
path disappeared during artifact uploads. The no-bundle Windows build passed
and its unsigned executable details appear above.

The race test covers the background thumbnail service. Interactive visible
worker previews still use a separate metadata-based key, so a late interactive
render after same-metadata invalidation remains a distinct A2 follow-up. No
installer or runtime acceptance was performed.

### Visible filesystem thumbnail revision propagation, 2026-12-16

Source commit `bd14448deb1718545b9b390f91bc1a3690601b82` carries
`location_id` and `thumbnail_revision` through library search and duplicate
review responses. Frontend filesystem thumbnail keys now match the backend
`filesystem-v3` shape and include the location revision. A visible thumbnail
reruns when the revision changes, and the cache writer rejects a result when
the database revision has advanced. Tests cover frontend/backend key shape,
revision changes and the search-library API response.

On Windows with Node.js 26.15.0 and npm 11.21.3, `npm.cmd test --
--reporter=dot` passed 84 tests across 27 files, `npm.cmd run build` passed,
`npm.cmd run check:ipc` passed with 170 commands and 197 payloads checked,
and `npm.cmd run test:cad` loaded one mesh each for STEP and IGES. The build
still reports existing OpenCascade `path` and `crypto` externalization notices
and a chunk larger than 500 kB. The locked offline all-target Windows Rust
suite passed 138 tests with five opt-in diagnostics ignored. All-target Cargo
check, Clippy, rustfmt and `git diff --check` passed. Clippy retains seven
existing warnings. `studio-service/.venv/Scripts/python.exe -m pytest -q`
passed 47 tests when run with a disposable repository-local temp base. The
first system-temp invocation had four transient `FileNotFoundError` failures
during artifact uploads. The no-bundle Tauri build passed and produced an
unsigned v1.2.0 executable of 24,449,536 bytes with SHA-256
`b3e4ae60925ac72725424896110472a8a22cc7cce26f1d5ce5e60b5714650d5a`.

The next unverified code task is archive-index source-hash propagation through
library results and every archive-inspector thumbnail or viewer model. Add
regressions for a changed archive member and a late archive worker result,
then rerun frontend and Rust validation. No installer, WebView2 runtime test,
or production signing check was performed. Node 22 CI validation remains open.

### Archive preview and retry content identity, 2026-12-16

Source commit `3538a6415342d67bc138ac0c43657dddd3ca9d9e` adds the indexed
archive source hash to `search_library` responses and every archive preview
route used by the library, inspector and direct single-model open. The visible
viewer reloads on content-hash changes. Matching hashes already processed in
the component do not trigger a redundant content read.

Background archive thumbnail retry keys now include the location, asset,
format and verified archive digest. Candidate selection, retry recording and
failure display compare that key with the current index. A stale archive
thumbnail write and a late failure after same-size/same-timestamp content
replacement are rejected. Tests also verify member-preview cache identity and
that library results return only an index digest matching the file metadata.

On Windows with Node.js 26.15.0 and npm 11.21.3, the final `npm.cmd test --
--reporter=dot` run passed 87 tests across 28 files. The TypeScript/Vite
production build passed as part of `npm.cmd run tauri -- build --no-bundle`.
The build retains OpenCascade `path` and `crypto` externalization notices and
the large-chunk warning. `npm.cmd run check:ipc` passed with 170 registered
commands, 142 literal frontend commands, 197 literal payloads and five dynamic
groups left for manual review. `npm.cmd run test:cad` loaded one mesh in each
of the STEP and IGES checks. The locked offline all-target Windows Rust suite
passed 140 tests with five opt-in diagnostics ignored. All-target Cargo check,
Clippy and rustfmt passed. Clippy retains seven existing warnings. The 47-test
Python service result is from the prior increment and was not rerun. The
no-bundle build produced `src-tauri/target/release/modelvault.exe`, version
1.2.0, 24,454,144 bytes, SHA-256
`629adf31a49eaae7b3d61a355222fb008b7d56c29c015314cb4cf3ec7c408d66`.
Authenticode reports `NotSigned`. No installer was generated.

The approved synthetic network fixture folder was unavailable from this
execution shell, so no network-root test ran in this increment. Earlier
synthetic network archive invalidation, scan reconnect and copy recovery tests
remain documented evidence. No WebView2 runtime, clean install, upgrade,
rollback, installer packaging or production signing validation was performed.
Node 22 CI validation remains open. Next validate remaining format/sidecar
gaps and malformed/offline library trees under A2.

### Archive inspector format coverage, 2026-12-16

Source commit `f5c232d7a16514cfed0e7a74a49195c54d87cd5f` extends archive
preview coverage. Archive gallery thumbnails now select glTF and FBX models so
they use the existing bounded companion readers and content-addressed archive
identity. A single safe model within the 64 MiB viewer limit opens directly
from an archive for any viewer-supported format. The inspector exposes an
on-demand preview action for the remaining supported formats, including STEP
and IGES. CAD formats are excluded from automatic archive thumbnails to avoid
starting multiple CAD workers while browsing an archive. Automatic thumbnails
remain limited to four entries.

`npm.cmd test -- --reporter=dot` passed 89 tests across 28 files. One initial
build found a missing frontend import, which was corrected before the passing
build. `npm.cmd run build` passed TypeScript and Vite production output.
`npm.cmd run check:ipc` passed static CSP and capability checks with 170
registered commands, 142 literal frontend commands, 197 literal payloads and
five dynamic helper groups left for manual review. `npm.cmd run test:cad`
loaded one mesh for STEP and one for IGES. `npm.cmd run tauri -- build
--no-bundle` passed and produced the 1.2.0 Windows executable at 24,454,144
bytes, SHA-256
`254868616d50af4a88bc2b0b051d3c972c00224776cae06674fe99bc71bab10b`.
Authenticode reports `NotSigned`; no installer was generated.

No Rust source changed, so Cargo tests were not rerun in this increment. The
latest full locked offline all-target run remains 140 passed with five opt-in
diagnostics ignored. Studio service tests were also not rerun. The approved
network test folder was unavailable from this shell, so no network fixture
checks ran. Next acceptance covers malformed/offline library roots, worker
recovery, broader format fixtures and actual application behavior.
### Archive glTF companion integration regression, 2026-12-16

Test commit `1c4161b7b9469e5eaa49087b3b8d5a9b68b2fad1` adds an end-to-end
archive glTF fixture with a triangle buffer fetched through the bounded archive
companion batch. The viewer produced one Three.js mesh and the test confirmed
the backend request carries the selected member index and verified archive
SHA-256. A small `ProgressEvent` shim is installed only for this Vitest test
file because Node does not provide the browser event class used by Three.js
resource loading.

`npm.cmd test -- --reporter=dot` passed 90 tests across 28 files. The
TypeScript/Vite production build also passed. No application code changed
since the preceding verified no-bundle Tauri build. IPC/CSP, CAD smoke checks,
and Windows no-bundle build results remain recorded in the preceding archive
preview format section. Rust and Studio service tests were not rerun because
this increment changed only a frontend test. The next A2 task is malformed
and offline library acceptance plus background worker recovery.

### Malformed archive scan behavior, 2026-12-16

Test commit `f8b4876585e0287cee2acfe70fa6fb4a33fa50fe` adds a synthetic
source directory containing a valid STL and a truncated ZIP. Scanning completes
and keeps the valid model available. The malformed ZIP remains a catalog file,
its archive index state is not published, and a warning is recorded. This
confirms a malformed archive does not conceal valid neighboring library items.

The final validation sequence reported these results.

- `cargo fmt --manifest-path src-tauri/Cargo.toml` completed successfully.
- `cargo fmt --manifest-path src-tauri/Cargo.toml -- --check` passed.
- `cargo test --locked --offline --manifest-path src-tauri/Cargo.toml --all-targets -- --test-threads=2` passed 141 tests, with five opt-in diagnostics ignored.
- `cargo check --locked --offline --manifest-path src-tauri/Cargo.toml --all-targets` passed.
- `cargo clippy --locked --offline --manifest-path src-tauri/Cargo.toml --all-targets` passed with seven pre-existing warnings.
- `git diff --check` passed before commit.

The first formatting check found one layout issue in the new test. Rustfmt
corrected it before the final passing sequence. The frontend suite remains at
90 passing tests. No production Rust code changed, so the unsigned no-bundle
application remains the binary built at source commit `f5c232d`. Network-root
and Studio service tests were not run in this increment.
### Cancelled scan catalog retention, 2026-12-16

Test commit `4e440bbaea6520b4f0e8e7514f311f68a8e232b0` seeds an unvisited
available catalog row and a new file, then starts a scan job already marked
cancelling. The scan records a cancelled outcome, preserves the existing
location as available and does not index the new file. This directly exercises
the guard that prevents cancelled or partial scans from marking unseen assets
missing.

The focused scanner test passed. The full locked offline all-target Windows
suite passed 142 tests with five opt-in diagnostics ignored. These exact
commands passed after rustfmt had run.

- `cargo fmt --manifest-path src-tauri/Cargo.toml -- --check`
- `cargo test --locked --offline --manifest-path src-tauri/Cargo.toml --all-targets -- --test-threads=2`
- `cargo check --locked --offline --manifest-path src-tauri/Cargo.toml --all-targets`
- `cargo clippy --locked --offline --manifest-path src-tauri/Cargo.toml --all-targets`

Clippy retained seven pre-existing warnings. No application code changed, so
the no-bundle binary remains the unsigned v1.2.0 build from `f5c232d`. The
network-root folder and Studio service were unavailable or not exercised in
this increment. Continue with offline/unreadable roots and worker recovery.
### Current frontend dependency audit, 2026-12-16

`npm.cmd audit --offline --audit-level=high` completed against the repository
lock and local advisory cache and returned `found 0 vulnerabilities`. No package
or lockfile changes were needed. The Windows workflow still pins Node.js 22,
so its current-branch install, audit, build and test jobs remain a CI gate.


### Frontend and Studio service verification, 2026-12-16

At test commit `5c18a52`, `npm.cmd test -- --reporter=dot` passed 90 tests across 28 files. The Tauri no-bundle command in the preceding record also passed TypeScript and Vite production builds.

The system `python.exe` resolved to an inaccessible Windows Store launcher. The project virtual environment was available and required no installation.

- `studio-service/.venv/Scripts/python.exe --version` reported Python 3.12.16.
- `studio-service/.venv/Scripts/python.exe -m pytest studio-service/tests -q --basetemp=studio-service/.pytest-tmp` passed 47 tests in 89.69 seconds.
- The pytest temporary directory created for this run was removed after verification.

### A3 copy mutation and persistent interruption regressions, 2026-12-16

At source/test commit `ee797e1c8be5a51923b325c628a4eba113c80dbb`, the copy journal regressions cover content replacement after approval while preserving file size and modification time, plus an interrupted partial destination that is reviewed after SQLite catalog reopen and safely retried only after explicit removal. Focused tests passed for both cases.

With `CARGO_PROFILE_TEST_DEBUG=0` and `CARGO_INCREMENTAL=0`, the following commands passed:

- `cargo test --locked --offline --manifest-path src-tauri/Cargo.toml --profile test --all-targets -- --test-threads=1` passed 147 tests, with five opt-in diagnostics ignored and no binary tests.
- `cargo check --locked --offline --manifest-path src-tauri/Cargo.toml --profile test --all-targets` passed.
- `cargo clippy --locked --offline --manifest-path src-tauri/Cargo.toml --profile test --all-targets` passed with seven pre-existing warnings.
- `cargo fmt --manifest-path src-tauri/Cargo.toml -- --check` and `git diff --check` passed.
- `npm.cmd run tauri -- build --no-bundle` passed the TypeScript and Vite build and optimized Windows Tauri link. It produced a 24,446,464-byte version 1.2.0 executable with SHA-256 `0C2685811196E0814B496E68325865BC0765A4A381CE918BBEC53D3C7FA37FC2`. Authenticode reports `NotSigned`, and no installer was produced.

Known Vite warnings about OpenCascade browser externalization and large chunks remain. The network fixture directory was unavailable in this execution shell, so opt-in share tests were not run. Node 22 CI, installer, runtime, actual disk-full and real share-outage gates remain open.

### Bounded exact-duplicate hash candidate processing, 2026-12-16

At source/test commit `a1a1d8c9f8ca2ab68cbdc9929298dfda1ffcf2be`, `hash_duplicates` captures the maximum location ID before starting, builds a temporary indexed snapshot of duplicate file sizes once, and pages eligible catalog locations in ordered batches of at most 256. Candidate memory is bounded, later rows wait for the next invocation, and a hash is only saved when the original catalog path, size, timestamp and availability are unchanged. Tests verify 520 eligible candidates span pages of 256, 256 and 6, exclude a previously hashed row and an unavailable row, exclude a newly inserted row above the captured ceiling, and reject a result after the catalog path changes.

With `CARGO_PROFILE_TEST_DEBUG=0` and `CARGO_INCREMENTAL=0`, the full locked offline all-target Windows Rust suite passed 149 tests with five opt-in diagnostics ignored. All-target Cargo check, Clippy, Rust formatting and `git diff --check` passed. Clippy reported six existing warnings, with the prior style warning in the edited hashing function resolved.

`npm.cmd run tauri -- build --no-bundle` passed and produced the current-source version 1.2.0 Windows executable, 24,445,952 bytes with SHA-256 `BEC0BA9DAEEDC5525CB0812C870A9E8A19BEEE64FF8DA61AC944492824DA0CDD`. Authenticode reports `NotSigned`. No installer or current-run large-library hashing benchmark was produced. Frontend and Studio service source did not change. The approved network test directory remained unavailable from this shell.

Test-only commit `e236c98d2fe58dfaafd79edc2408d5f4b5bef0fb` adds a cleanup-scope regression for the temporary duplicate-size snapshot. The full locked offline all-target Windows Rust suite passed 150 tests with five opt-in diagnostics ignored. All-target Clippy, formatting and whitespace checks passed with six pre-existing warnings. Application source did not change after the no-bundle build recorded above.

### Exact-hash completion contract and archive timing, 2026-12-16

At source/test commit `bb83d37dc522b26d4dae694dfdf79c735eeaa1c8`, progress events now carry `complete` alongside the start-time candidate denominator, processed, hashed, failed and cancelled fields. The UI explicitly says the candidate total was counted at run start because concurrent catalog changes can make the final processed count lower. The Rust serialization contract regression and all three frontend progress-view regressions passed.

With `CARGO_PROFILE_TEST_DEBUG=0` and `CARGO_INCREMENTAL=0`, the full locked offline all-target Windows test run passed 151 tests with five opt-in diagnostics ignored. The matching Cargo check and Clippy passed. Rust formatting, frontend build, 93 Vitest tests across 29 files, IPC/CSP, CAD smoke checks, offline npm audit and whitespace checks passed. Clippy retained six existing warnings.

The focused command `cargo test --locked --offline --manifest-path src-tauri/Cargo.toml --profile test --all-targets archive_catalog::content_tests::large_archive_is_streamed_and_unchanged_index_is_reused -- --exact --nocapture` passed. It printed `32 MiB archive verification took 1.5431914s`. This measures the fixture verification phase in the Windows test profile. It is not a release build benchmark, app UI timing or network throughput measurement.

`npm.cmd run tauri -- build --no-bundle` passed and produced the version 1.2.0 executable, 24,363,520 bytes with SHA-256 `72B8B05AD096AE7A7D9B2571207B7A894EDD703B39894796BC2259B69BF88C17`. Authenticode reports `NotSigned`; no installer was generated. Node 22 CI, large-library exact-hash timing and active-cancellation runtime checks, network-root acceptance, WebView2 runtime, hardware and release signing remain open.

### Exact duplicate hashing progress, 2026-12-16

At source/test commit `456f8a83d5e472ef18423fc3502432b301016653`, exact duplicate hashing reports a stable candidate count and throttled progress through the Tauri event `duplicate-hash-progress`. The React panel shows processed, saved, failed and cancelled counts with accessible status text and a bounded progress element. The database regression confirms the count uses the same available, unhashed duplicate-size candidates as page reads and respects the captured ID ceiling. Three Vitest regressions cover labeling, accessible rendering, cancellation state and progress clamping.

`npm.cmd test -- --reporter=dot` passed 93 tests across 29 files. `npm.cmd run build` passed the TypeScript and Vite production build. A first focused Rust invocation used `--exact` with an incomplete test name and selected zero tests. The corrected command `cargo test --locked --offline --manifest-path src-tauri/Cargo.toml --profile test --all-targets duplicate_hash_candidates_are_paged_with_a_stable_id_ceiling -- --nocapture` passed one focused test.

With `CARGO_PROFILE_TEST_DEBUG=0` and `CARGO_INCREMENTAL=0`, `cargo test --locked --offline --manifest-path src-tauri/Cargo.toml --profile test --all-targets -- --test-threads=1` passed 150 tests with five opt-in diagnostics ignored. The corresponding all-target Cargo check and Clippy passed, with six existing Clippy warnings. `cargo fmt --manifest-path src-tauri/Cargo.toml -- --check`, `npm.cmd run check:ipc`, `npm.cmd run test:cad` and `git diff --check` passed. The IPC check found 170 registered commands and 197 literal payloads, with five existing dynamic call groups retained for manual review. The CAD check loaded STEP and IGES fixtures.

`npm.cmd run tauri -- build --no-bundle` passed with Node.js 26.15.0 and Rust/Cargo 1.100.1. It produced version 1.2.0 `modelvault.exe`, 24,363,520 bytes, SHA-256 `820D21A60ACD1D743CF770ABA5148EC7CC9028F411E285BD3DDC2BF6E3E6DB05`. Authenticode reports `NotSigned`; no installer was generated. The production build retains OpenCascade browser-externalization and large-chunk warnings. The Studio service source was unchanged, so its latest recorded 47-test result remains the prior verification. The approved disposable network location was not accessible in this shell. Node 22 CI, active exact-hash cancellation timing, installer/runtime, whole-share outage, WebView2, hardware and production signing checks remain open.

### Duplicate-hash worker cancellation integration, 2026-12-16

Source/test commit `bc7e8ebc5fddf9bfb6da303c1c06490fd3064621` extracts the exact-hash candidate loop behind injectable hash and progress callbacks. The new regression requests cancellation from within the active candidate hash callback, checks that the partial candidate is not counted as processed or failed, and verifies the final progress event is cancelled and complete. The focused test passed.

With `CARGO_PROFILE_TEST_DEBUG=0` and `CARGO_INCREMENTAL=0`, the full locked offline all-target Windows Rust suite passed 152 tests with five opt-in diagnostics ignored. The matching Cargo check and Clippy passed, with six existing warnings. Rust formatting, `npm.cmd test -- --reporter=dot` (93 tests across 29 files), the Tauri-triggered TypeScript/Vite build, IPC/CSP checks, CAD smoke checks and `git diff --check` passed. The IPC checker reports 170 registered commands and 197 literal payloads, with five existing dynamic groups retained for review.

`npm.cmd run tauri -- build --no-bundle` produced an unsigned 1.2.0 Windows executable, 24,416,768 bytes, SHA-256 `951C8EB1743AB091C5611804A7A662AB4F7367C178E615928BADBE023A9A7481`. The build retains OpenCascade externalization and large-chunk warnings. No installer was generated. The desktop event-bus cancellation path still requires runtime validation. The authorized network test location remains unavailable in this shell.

### A2 exact-hash candidate paging benchmark, 2026-12-16

At local test commit 2f166a3, an opt-in Rust diagnostic populated an in-memory
SQLite fixture with 500,000 synthetic file-location records. It exercised the
production duplicate-size snapshot, candidate count and ordered 256-row page
helpers. Of the fixture, 425,000 rows were eligible. Measured time was 356 ms
for duplicate-size snapshot creation, 136 ms for the candidate count query
and 750 ms to retrieve all 1,661 pages. Fixture insertion took 877 ms.
These timings use the Windows Rust test profile and are catalog-helper
measurements only. They exclude reading or hashing model files, a disk-backed
catalog, UI/event-bus processing, network storage and concurrent desktop
activity. No existing model-library data was accessed.

The explicitly selected diagnostic passed with:

- CARGO_PROFILE_TEST_DEBUG=0 and CARGO_INCREMENTAL=0.
- cargo test --locked --offline --manifest-path src-tauri/Cargo.toml --profile test --all-targets benchmark_duplicate_candidate_snapshot_and_paging_500k -- --ignored --nocapture --test-threads=1

The regular all-target suite then passed 152 tests with six opt-in diagnostics
ignored using:

- cargo fmt --manifest-path src-tauri/Cargo.toml -- --check
- git diff --check
- cargo test --locked --offline --manifest-path src-tauri/Cargo.toml --profile test --all-targets -- --test-threads=2

The first formatting check identified one layout adjustment in the new test.
Rustfmt applied it, then the final formatting and test run passed. Node.js
26.15.0, npm 11.21.3, Rust/Cargo 1.100.1 and Windows MSVC tools resolve in
this shell. The user-approved network fixture drive was not mapped, so no
network paths were read or modified. Continue with the live desktop event-bus
check and other feasible A2/A3 validation. The regular npm, Studio service,
Cargo check, Clippy and Tauri build results remain those recorded for the
preceding source increment because this commit adds only an ignored test.

### A2 Tauri mock-runtime event delivery, 2026-12-16

At test commit f3534c8, the new integration test
cargo test --locked --offline --manifest-path src-tauri/Cargo.toml --profile test --test event_bus_harness -- --nocapture --test-threads=1
passed. It registered a Tauri event listener, emitted a serializable payload
through MockRuntime and received the payload. The all-target run also passed
152 unit tests with six opt-in diagnostics ignored and one integration test.
Cargo check and Clippy passed with the test profile and all targets. Clippy
reported six pre-existing warnings. Rust formatting and git diff --check
passed.

The first mock-runtime unit-test attempt exited before the test runner with
STATUS_ENTRYPOINT_NOT_FOUND. Import inspection identified the linked
Common Controls TaskDialog entrypoint requiring a version 6 activation
context. The test moved to a separate integration target, and a Common
Controls v6 manifest is embedded only in Windows test targets. The focused
integration test and regular unit tests then passed. This does not simulate
WebView2 or the actual application window.

npm.cmd run tauri -- build --no-bundle passed. Its beforeBuildCommand ran
TypeScript and Vite production builds. The executable is version 1.2.0,
24,416,768 bytes, unsigned, with SHA-256
BE9500C0A9D30605DF691B5EF18F38FB5D75672408B2E10E39318B4D002E01A0. Vite
reported the existing OpenCascade path/crypto externalization and large-chunk
warnings. No installer was produced. The frontend Vitest suite and Studio
service suite were not rerun because their source did not change.

### A2 exact-hash worker throughput, 2026-12-16

At test commit bd89e8a, an opt-in regression created 256 synthetic local
files, each 256 KiB, then ran the production duplicate-candidate worker and
cancellable SHA-256 path over 64 MiB. No existing model data was read. The
test verified 256 saved hashes, no failures, and completed progress.

The unoptimized Windows test-profile diagnostic passed with:
cargo test --locked --offline --manifest-path src-tauri/Cargo.toml --profile test --lib benchmark_duplicate_hash_worker_on_64_mib_of_synthetic_files -- --ignored --nocapture --test-threads=1
It recorded fixture setup at 641 ms and worker hashing at 6.198 seconds,
about 10.33 MiB/s.

The optimized diagnostic passed with:
cargo test --locked --offline --manifest-path src-tauri/Cargo.toml --release --lib benchmark_duplicate_hash_worker_on_64_mib_of_synthetic_files -- --ignored --nocapture --test-threads=1
It recorded fixture setup at 862 ms and worker hashing at 3.878 seconds,
about 16.50 MiB/s. This was a single local-file run. The OS file cache may
affect reads. No cold-disk, network-share, WebView2 or production-binary
throughput claim is made.

With CARGO_PROFILE_TEST_DEBUG=0 and CARGO_INCREMENTAL=0, the locked offline
all-target Windows suite passed 152 unit tests with seven opt-in diagnostics
ignored and one integration test. Cargo Clippy passed with six existing
warnings. Rust formatting and git diff --check passed. This increment adds
only test code, so the previous no-bundle production build remains valid.
Next, validate cold local and authorized network performance if the fixture
location is visible, and continue remaining A2/A3 acceptance.

### A2 exact-hash worker metadata and throughput checkpoint, 2026-12-16

At source/test commit `2a6b90e5e5a78fef454bdc37de5e6e33e2539916`, the
production worker passes its catalog-validated metadata baseline into the
stable file hasher. This removes two duplicate path-safety metadata walks per
candidate while retaining checks before read, on the opened handle, and after
read. A regression verifies stale baseline rejection after a size change.

The optimized worker diagnostic was run twice with:

`cargo test --locked --offline --manifest-path src-tauri/Cargo.toml --release --lib benchmark_duplicate_hash_worker -- --ignored --nocapture --test-threads=1`

The 256-file, 64 MiB fixture measured 27.98 MiB/s and 26.89 MiB/s. The
two-file, 64 MiB fixture measured 187.18 MiB/s and 182.50 MiB/s. The files
were generated locally and could be served from the OS cache. These are
diagnostic timings rather than network or cold-disk performance claims.

`cargo test --locked --offline --manifest-path src-tauri/Cargo.toml --profile test --all-targets -- --test-threads=2`
passed 153 unit tests with eight ignored opt-in diagnostics and one
integration test. `cargo fmt --manifest-path src-tauri/Cargo.toml -- --check`,
all-target `cargo check`, and all-target Clippy passed. Clippy retained six
existing warnings. `npm.cmd run tauri -- build --no-bundle` passed its
TypeScript/Vite production build and optimized Windows Rust build. The
unsigned v1.2.0 executable is 24,428,544 bytes with SHA-256
`51E9E9EB47E360DF912E14B2064031452CE2847870044AFA1745B27B97CDCF72`.
OpenCascade externalization and large-chunk warnings remain. Vitest and Studio
service tests were not rerun because those sources did not change. The
approved network fixture location was inaccessible in this shell, so no
network paths were read or modified. Next, run actual approved network-root
and live desktop progress/cancellation checks when reachable, then continue
A2/A3/A4 implementation.

### A2 stable source handle during hashing, 2026-12-16

At source/test commit `0b29a0644de860752a8491449ccd89f25c65ffbc`, the
Windows stable hasher opens source files with read sharing and denies
write/delete sharing until the hash completes. This blocks concurrent source
mutation or replacement during the byte read. The focused Windows regression
passed and confirmed both a write open and file removal are denied while the
reader is active, then allowed after it closes. The same-metadata archive
reconnection regression passed through the stable read path.

The locked offline all-target Windows suite passed 154 unit tests, with eight
opt-in diagnostics ignored, plus one Tauri MockRuntime integration test.
`cargo fmt --manifest-path src-tauri/Cargo.toml -- --check`, all-target
`cargo check` and all-target Clippy passed. Clippy retained six existing
warnings. `npm.cmd run tauri -- build --no-bundle` passed and produced an
unsigned 24,424,960-byte v1.2.0 executable with SHA-256
`F557860C2E265F40BB4A5363EAE0576D59B45B03CEC6EC4551B5E6662A7A59C8`.
TypeScript and Vite passed within the Tauri build. Existing OpenCascade and
large-chunk warnings remain. Frontend Vitest and Studio service tests were
not rerun because those sources did not change. The approved network fixture
folder is not available in this shell. Next, run network-root mutation and
offline/reconnect acceptance when reachable, then continue remaining A2/A3/A4
work.

### A2 batch metadata validation and rollback, 2026-12-16

At source/test commit `8fdcd44a1b2f939906b1b5aad625e345af119427`, the
`batch_metadata` command validates a unique 1–1000 asset selection, at least
one requested change, and all selected assets and referenced tags/collections
inside its transaction. Stale selections now fail without partially applying
favorite, tag or collection changes. The three focused tests passed for a
successful multi-model update, missing-asset rollback, and stale-group or
duplicate-selection rejection.

The locked offline all-target Windows suite passed 157 unit tests with eight
opt-in diagnostics ignored and one integration test. `cargo fmt --manifest-path
src-tauri/Cargo.toml -- --check`, all-target `cargo check` and Clippy passed.
Clippy retained six existing warnings. The Tauri no-bundle build passed
TypeScript/Vite and optimized Windows Rust compilation. It produced an
unsigned v1.2.0 executable of 24,416,768 bytes with SHA-256
`BAE214622B554220813540FCFA4813387BC05876D21743088691F708F96929AF`.
OpenCascade externalization and large-chunk warnings remain. Frontend Vitest
and Studio service tests were not rerun because their sources did not change.
The approved network fixture location was inaccessible in this shell. Next,
run the archive mutation/offline-reconnect acceptance there when reachable,
then continue the remaining A2/A3/A4 work.

### A2 batch text validation and rollback, 2026-12-16

Source/test commit 06a4889d96afb624de319a14a2a792ca0263018f added batch_text transactional validation for description and notes. The command rejects empty or oversized selections, no-op edits, non-positive and repeated IDs, missing assets and resulting metadata over the per-field limits. It validates all selected models before changing any row and relies on transaction rollback if a later resulting value is too large. Focused verification passed three tests:

    cargo test --locked --offline --manifest-path src-tauri/Cargo.toml --profile test --lib batch_text_tests -- --test-threads=1

The locked offline all-target Windows suite passed 160 unit tests, with eight opt-in diagnostics ignored, plus one Tauri MockRuntime integration test:

    cargo test --locked --offline --manifest-path src-tauri/Cargo.toml --profile test --all-targets -- --test-threads=2
    cargo fmt --manifest-path src-tauri/Cargo.toml -- --check
    cargo check --locked --offline --manifest-path src-tauri/Cargo.toml --profile test --all-targets
    cargo clippy --locked --offline --manifest-path src-tauri/Cargo.toml --profile test --all-targets

Formatting and Cargo check passed. Clippy passed with six existing warnings. npm.cmd run tauri -- build --no-bundle passed TypeScript/Vite and optimized Windows Rust compilation. The artifact was unsigned v1.2.0 modelvault.exe, 24,304,128 bytes, SHA-256 0183D30A91D53574F9334C9E0C5E0D9040E3EF9D31F6131AD4B7842F41B4A53A. Vitest and Studio service tests were not rerun because those sources did not change. The approved disposable network test drive was unavailable in this shell, so network-root tests were not performed here.

### A2 batch text UI feedback and single-flight requests, 2026-12-16

Frontend source commit 7273d499a4971b58dc2ea8275c88bdf19eedd655 extracts the batch text editor, prevents concurrent duplicate submissions, preserves explicit confirmation, and reports operation success or backend failure through accessible status and alert regions. Four component tests passed:

    npm.cmd test -- src/BatchText.test.tsx

The full frontend suite passed 97 tests across 30 files:

    npm.cmd test

The production TypeScript/Vite build, IPC/CSP and argument checks, CAD smoke test, and offline dependency audit also passed:

    npm.cmd run build
    npm.cmd run check:ipc
    npm.cmd run test:cad
    npm.cmd audit --offline --audit-level=high

Offline audit reported zero vulnerabilities from its local advisory cache. The Windows no-bundle Tauri build passed at commit 7273d499a4971b58dc2ea8275c88bdf19eedd655. It produced an unsigned v1.2.0 executable of 24,304,128 bytes with SHA-256 ED169E503055D611D4144A6B0ADCB612866F08BC9C0203CB74785F5E15708FE1. OpenCascade externalization and large-chunk warnings remain. The locked offline all-target Rust suite also passed on 7273d49 with 160 tests passed, eight opt-in diagnostics ignored, and one Tauri MockRuntime integration test. Formatting, all-target Cargo check and Clippy passed with six existing warnings. The initial UI integration build found a stale Library import after component extraction. The import was corrected and the full build then passed.

### A2 request-scoped archive indexing cancellation, 2026-12-16

Source/test commit `21fc438f7288775c06f3268449952731d94cc4d8` adds request
registry state and `cancel_archive_index`. Cancellation checks cover archive
content hashing, archive member enumeration, external process work and the
transactional cache publication boundary. UI cleanup cancels abandoned work.
The frontend regression verifies cancellation when an archive thumbnail
component unmounts. Rust regressions cover request-ID validation and lifecycle,
plus preservation of the prior archive index if cancellation is observed.

Environment was Node.js 26.15.0/npm 11.21.3 and Rust/Cargo 1.100.1 with the
Windows MSVC toolchain. Commands and results were:

    npm.cmd run check:ipc
    npm.cmd test -- src/ArchivePreview.test.tsx src/BatchText.test.tsx
    npm.cmd test
    npm.cmd run build
    npm.cmd run test:cad
    npm.cmd audit --offline --audit-level=high
    cargo fmt --manifest-path src-tauri/Cargo.toml -- --check
    cargo test --locked --offline --manifest-path src-tauri/Cargo.toml --profile test --all-targets -- --test-threads=2
    cargo check --locked --offline --manifest-path src-tauri/Cargo.toml --profile test --all-targets
    cargo clippy --locked --offline --manifest-path src-tauri/Cargo.toml --profile test --all-targets -- -D clippy::correctness
    npm.cmd run tauri -- build --no-bundle

Focused frontend tests passed 5/5. The complete frontend suite passed 98 tests
across 31 files. TypeScript/Vite build, IPC/CSP and argument checks, STEP/IGES
CAD smoke tests and the offline npm audit passed. IPC checks reported 171
registered commands, 143 literal frontend commands and 202 literal payloads;
five dynamic helper groups remain for manual review. The CAD engine loaded one
mesh from each smoke fixture. The cached npm advisory database reported zero
vulnerabilities. Rust passed 163 tests with eight opt-in diagnostics ignored
and one integration test. Formatting and all-target check passed. Clippy had
the same six pre-existing warnings and no correctness findings. Tauri no-bundle
build passed and emitted a 24,414,720-byte unsigned v1.2.0 executable with
SHA-256 `886A5D77F1EDEA6DA202E279D9A499254840A66ED6073580659D66B36196E699`.
The build still emits OpenCascade `path`/`crypto` browser externalization and
large-chunk warnings. Authenticode reports `NotSigned`. NSIS and WiX compiler
tools are unavailable.

The approved disposable network fixture share is not mapped in this execution
environment. No access to the approved network share was possible. Therefore
live network indexing, outage and throughput cases were not rerun. Eight opt-in
Rust diagnostics remain ignored, including network-share, ACL and synthetic
performance checks. No files in the approved share or other user libraries
were accessed. Live WebView2 behavior, Node 22 CI, installer packaging,
clean install/upgrade/rollback, signing, and external hardware/provider gates
remain open.

### A2 bounded on-demand archive indexing, 2026-12-16

Source commit `93a1dc1aebcd8c5420f8297bc2af65fae19962f4` adds a shared
two-slot semaphore for direct archive-index and cached-member Tauri commands.
The queue wait checks cancellation every 50 ms while keeping one pinned
semaphore acquisition future, preserving its queue position.

Commands and results:

    cargo fmt --manifest-path src-tauri/Cargo.toml -- --check
    cargo test --locked --offline --manifest-path src-tauri/Cargo.toml --profile test --all-targets -- --test-threads=2
    cargo check --locked --offline --manifest-path src-tauri/Cargo.toml --profile test --all-targets
    cargo clippy --locked --offline --manifest-path src-tauri/Cargo.toml --profile test --all-targets -- -D clippy::correctness
    npm.cmd run tauri -- build --no-bundle

Four focused archive request tests passed. The complete Rust suite passed 165
tests with eight opt-in diagnostics ignored and one Tauri MockRuntime
integration test. Formatting and all-target Cargo check passed. Clippy passed
with six pre-existing warnings and no correctness findings. The Tauri build
reran the frontend TypeScript/Vite build and passed optimized Windows Rust
compilation. It produced an unsigned 24,430,592-byte v1.2.0 executable with
SHA-256 `ED1A459767512180EB841C2AF3AEAC5F61113E284CC6633359E792371B47A061`.
OpenCascade browser externalization and large-chunk warnings remain. Vitest,
IPC/CSP, CAD and npm audit were not rerun because frontend sources did not
change. Those gates passed at the preceding source checkpoint with 98 Vitest
tests and 171 registered IPC commands. The share-based diagnostics remained
ignored because the approved fixture location was not mounted. No installer
was generated. Node 22 CI, WebView2 runtime, installer, upgrade/rollback and
signing checks remain open.

### A2 archive inspector content-verified cache reuse

Source commit `31a5b6f8d7c62c3dff4c421f834677184e787ee8` unified direct
archive inspection with the content-verified cached-member path. Validation
commands and results were:

    cargo test --locked --offline --manifest-path src-tauri/Cargo.toml --profile test --lib archive_catalog:: -- --test-threads=2
    cargo test --locked --offline --manifest-path src-tauri/Cargo.toml --profile test --lib archive_index_request:: -- --test-threads=2
    cargo fmt --manifest-path src-tauri/Cargo.toml -- --check
    cargo test --locked --offline --manifest-path src-tauri/Cargo.toml --profile test --all-targets -- --test-threads=2
    cargo check --locked --offline --manifest-path src-tauri/Cargo.toml --profile test --all-targets
    cargo clippy --locked --offline --manifest-path src-tauri/Cargo.toml --profile test --all-targets -- -D clippy::correctness
    npm.cmd run tauri -- build --no-bundle

The focused archive content suite passed 16 tests with one ignored, and the
four archive-index request tests passed. The complete Rust suite passed 166
tests with eight opt-in diagnostics ignored and one Tauri MockRuntime
integration test. Formatting and all-target Cargo check passed. Clippy passed
with six pre-existing warnings and no correctness findings. The Tauri build
reran the production TypeScript/Vite build and compiled the optimized Windows
application. It produced an unsigned v1.2.0 executable of 24,421,888 bytes
with SHA-256
`051C7F13F920098A7FA06936E6ACFA993E0A5616BC39DCEE106CEBB88098F2D2`.
OpenCascade externalization and large-chunk warnings remain. Vitest, IPC/CSP,
CAD and npm audit were not rerun for this Rust-only increment. The network
fixture was not mounted, and installer generation remains blocked by missing
NSIS/WiX tools.

### A2 cancellable archive duplicate hashing

Source/test commit `6934a58945ba15ae7c5a1135a678a5875efd9843` adds request IDs
to archive-member hashing, a cancellation command, streamed ZIP cancellation,
and cancellation of external 7-Zip operations. Validation commands were:

    npm.cmd test -- src/ArchiveDuplicateReview.test.tsx
    npm.cmd test
    npm.cmd run build
    npm.cmd run check:ipc
    npm.cmd run test:cad
    npm.cmd audit --offline --audit-level=high
    cargo fmt --manifest-path src-tauri/Cargo.toml -- --check
    cargo test --locked --offline --manifest-path src-tauri/Cargo.toml --profile test --lib archive_duplicates::archive_duplicate_cancellation_tests -- --test-threads=2
    cargo test --locked --offline --manifest-path src-tauri/Cargo.toml --profile test --all-targets -- --test-threads=2
    cargo check --locked --offline --manifest-path src-tauri/Cargo.toml --profile test --all-targets
    cargo clippy --locked --offline --manifest-path src-tauri/Cargo.toml --profile test --all-targets -- -D clippy::correctness
    npm.cmd run tauri -- build --no-bundle

The focused UI suite passed one test. The full frontend suite passed 99 tests
across 32 files. TypeScript/Vite production build, static CSP/capability and
IPC argument checks passed. IPC checks reported 172 registered commands, 145
literal frontend commands, 204 literal payloads and five dynamic helper groups
for manual review. The CAD smoke script loaded one STEP mesh and one IGES mesh.
The offline npm audit reported zero vulnerabilities in its local advisory
cache. Rust passed 169 unit tests with eight opt-in diagnostics ignored and one
Tauri MockRuntime integration test. Formatting, all-target check and Clippy
passed. Clippy retained six pre-existing warnings and no correctness findings.
The optimized Windows no-bundle build passed and produced an unsigned v1.2.0
executable of 24,479,232 bytes with SHA-256
`B45FC1D65F3087AB76C8A1784915B00842EEBEBBACE00A983DD551FA60298E13`.
OpenCascade externalization and large-chunk warnings remain. The approved
network fixture share was unavailable in this shell. The Tauri no-bundle build
does not generate an installer. Authenticode reports `NotSigned`.

### A2 bounded duplicate-hash work and interrupted ZIP processing, 2026-12-17

Source commits `3e55350` and `f93960d` bound archive duplicate work to two
concurrent jobs and exercise cancellation between ZIP members plus rollback
at the database publication boundary. Validation commands were:

    cargo test --locked --offline --manifest-path src-tauri/Cargo.toml --profile test --lib archive_duplicates::archive_duplicate_cancellation_tests -- --test-threads=2
    cargo fmt --manifest-path src-tauri/Cargo.toml -- --check
    cargo test --locked --offline --manifest-path src-tauri/Cargo.toml --profile test --all-targets -- --test-threads=2
    cargo check --locked --offline --manifest-path src-tauri/Cargo.toml --profile test --all-targets
    cargo clippy --locked --offline --manifest-path src-tauri/Cargo.toml --profile test --all-targets -- -D clippy::correctness
    npm.cmd run tauri -- build --no-bundle

All seven focused archive cancellation tests passed. The full Rust suite passed
173 tests, with eight opt-in diagnostics ignored, and one Tauri MockRuntime
integration test. Formatting, all-target Cargo check and Clippy passed.
Clippy retained six pre-existing warnings and no correctness findings. The
Tauri build reran TypeScript/Vite and produced an unsigned v1.2.0 executable of
24,342,016 bytes with SHA-256
`542219A56D549507B0F98644B165E36FDCA7419734E9741F1ABA437111270D73`.
OpenCascade externalization and large-chunk warnings remain. Vitest, IPC/CSP,
CAD and npm audit were not rerun because this was a Rust-only increment. The
previous frontend checkpoint passed 99 tests across 32 files and all those
gates. The network fixture share remains unavailable. No installer was
generated; Authenticode reports `NotSigned`.

## Archive duplicate progress checkpoint, 2026-12-17

Commands executed for this checkpoint included `npm.cmd test`, `npm.cmd run build`, `npm.cmd run check:ipc`, `npm.cmd run test:cad`, `npm.cmd audit --offline --audit-level=high`, `cargo fmt --manifest-path src-tauri/Cargo.toml -- --check`, `cargo test --locked --offline --manifest-path src-tauri/Cargo.toml --profile test --all-targets -- --test-threads=2`, `cargo check --locked --offline --manifest-path src-tauri/Cargo.toml --profile test --all-targets`, `cargo clippy --locked --offline --manifest-path src-tauri/Cargo.toml --profile test --all-targets -- -D clippy::correctness`, and `npm.cmd run tauri -- build --no-bundle`.

At source commit `3394808`, the full frontend suite passed 100 tests across 32 files. Production build, IPC/CSP and argument checks, STEP/IGES CAD smoke checks, and offline npm audit passed. The locked offline all-target Rust suite passed 173 tests, with eight opt-in diagnostics ignored, plus one Tauri MockRuntime event test. Rust formatting and all-target check passed. Clippy passed with six pre-existing warnings and no correctness findings. The Windows Tauri no-bundle build produced unsigned v1.2.0 `modelvault.exe`, 24,434,688 bytes, SHA-256 `88AD0FB01DD2E8044D45925E486A24940651163903928B1B4BE3B3F767649E0D`. Authenticode reports `NotSigned`. OpenCascade browser externalization and large-chunk warnings remain. The progress payload distinguishes bytes read from a member verified after EOF and size validation. The approved network fixture location does not resolve in this shell, and installer, WebView2 runtime, Node 22 CI and signing gates remain open.


## A1 geometry moment stability, 2026-12-17

`npm.cmd test -- src/GeometryFingerprint.test.ts` initially reproduced a failure for a 1e9-unit translation with `Invalid geometry moments`. After centering transformed vertices on a fixed local origin before covariance accumulation, the focused geometry suite passed 11 tests. `npm.cmd test` passed 100 tests across 32 files. `npm.cmd run build`, `npm.cmd run check:ipc`, `npm.cmd run test:cad`, and `npm.cmd audit --offline --audit-level=high` passed. IPC checks reported 172 registered commands, 145 literal frontend calls, 204 payloads and five dynamic helper groups for manual review. STEP and IGES smoke tests loaded one mesh each. The Tauri no-bundle build succeeded with existing OpenCascade externalization and large-chunk warnings. It produced unsigned v1.2.0 `modelvault.exe`, 24,434,688 bytes, SHA-256 `F6BBCCB82F0D916A310C599B0E919CFE3AA01F1428AD413B8BB5B29B3B6D3DC4`, Authenticode `NotSigned`. Rust source was unchanged in this increment.


## A1 repeated-component hard-negative measurement, 2026-12-17

`npm.cmd test -- src/GeometryFingerprint.test.ts --reporter=verbose` passed 12 tests. The new repeated-component fixture reported similarity 0.921808658495187 for two box assemblies with 5% spacing difference, above the 80% review threshold. The full `npm.cmd test` run passed 101 tests across 32 files. Production build, IPC/CSP and argument checks, STEP/IGES smoke tests, and offline npm audit passed. Five dynamic IPC helper groups remain for manual source review. This commit changes only a test, so the no-bundle build from production source `417900f` remains applicable and produced the unsigned 24,434,688-byte executable recorded in the preceding A1 checkpoint.

## A2 selected-location preview checkpoint, 2026-12-17

Source/test commit `a7c7bcffd598bc0fe472db0b9f66fac3ffdebc3a` was validated with:

```powershell
npm.cmd test -- src/FilesystemObjThumbnail.test.ts src/GltfLoader.test.ts
npm.cmd test
npm.cmd run build
npm.cmd run check:ipc
npm.cmd run test:cad
npm.cmd audit --offline --audit-level=high
cargo fmt --manifest-path src-tauri/Cargo.toml --check
cargo test --locked --offline --manifest-path src-tauri/Cargo.toml --all-targets -- --test-threads=2
cargo check --locked --offline --manifest-path src-tauri/Cargo.toml --all-targets
cargo clippy --locked --offline --manifest-path src-tauri/Cargo.toml --all-targets -- -D clippy::correctness
npm.cmd run tauri -- build --no-bundle
```

Focused frontend tests passed 2/2 and the full frontend suite passed 101 tests across 32 files. The production build passed with existing OpenCascade browser externalization and large-chunk warnings. IPC checks reported 172 registered commands, 145 literal frontend calls, 200 literal payloads and five dynamic helper groups requiring manual review. STEP and IGES smoke checks each loaded one mesh. Offline npm audit reported zero vulnerabilities in its cached advisory data. The Rust suite passed 174 tests with eight opt-in diagnostics ignored and one MockRuntime event integration test. Rust formatting, all-target check and Clippy passed with six existing warnings and no correctness findings. The Windows no-bundle build produced unsigned v1.2.0 `modelvault.exe` (24,391,680 bytes, SHA-256 `7378013739A1559A67C39497C1CD83574CC70AECA7BC538868CB565906D5E493`). Authenticode reports `NotSigned`. The approved disposable network fixture folder is unavailable in this shell. Installer generation, upgrade/rollback, live WebView2 and signing were not verified.
## A1 geometry algorithm 3 checkpoint, 2026-12-17

Source/test commit 36483598c5462b2f11d044498307552129d025b4 was validated with:

~~~powershell
npm.cmd test -- src/GeometryFingerprint.test.ts
npm.cmd test
npm.cmd run build
npm.cmd run check:ipc
npm.cmd run test:cad
npm.cmd audit --offline --audit-level=high
cargo fmt --manifest-path src-tauri/Cargo.toml --check
cargo test --locked --offline --manifest-path src-tauri/Cargo.toml --all-targets -- --test-threads=2
cargo check --locked --offline --manifest-path src-tauri/Cargo.toml --all-targets
cargo clippy --locked --offline --manifest-path src-tauri/Cargo.toml --all-targets -- -D clippy::correctness
npm.cmd run tauri -- build --no-bundle
~~~

The focused geometry suite passed 13 tests, including transform, mirror, scale, large translation, retessellation and repeated-component spacing cases. The full Vitest suite passed 102 tests across 32 files. The full locked offline Rust suite passed 174 tests with eight opt-in diagnostics ignored and one Tauri MockRuntime event integration test. Formatting, all-target Cargo check and Clippy passed with six existing warnings and no correctness findings. The frontend build, 172-command IPC/CSP and argument checks, STEP/IGES smoke checks, and offline npm audit passed. IPC reported 145 literal calls, 200 payloads and five dynamic helper groups for manual review. The synthetic 199,692-triangle fingerprint measurement increased from 400 ms on algorithm 2 to 482 ms on algorithm 3 in one test process. The unsigned v1.2.0 Windows no-bundle executable is 24,391,680 bytes, SHA-256 633E8461088D4B2B9D6B23614F320E952F3CA747AAB16EF49B702BD13B2CC094, Authenticode NotSigned. Build warnings include OpenCascade browser externalization and large chunks. No installer was generated.

## A1 Rust similarity and AMF geometry verification, 2026-12-17

Source/test commit `e41af461b41be582dd0525a2b353a3ec1f867df0` was validated using:

~~~powershell
npm.cmd test -- src/GeometryFingerprint.test.ts src/AmfLoader.test.ts
npm.cmd test
npm.cmd run build
npm.cmd run check:ipc
npm.cmd run test:cad
npm.cmd audit --offline --audit-level=high
cargo fmt --manifest-path src-tauri/Cargo.toml --check
cargo test --locked --offline --manifest-path src-tauri/Cargo.toml --all-targets -- --test-threads=2
cargo check --locked --offline --manifest-path src-tauri/Cargo.toml --all-targets
cargo clippy --locked --offline --manifest-path src-tauri/Cargo.toml --all-targets -- -D clippy::correctness
npm.cmd run tauri -- build --no-bundle
~~~

The focused geometry and AMF tests passed 15/15. The full frontend suite passed 103 tests across 32 files. The frontend build passed with existing OpenCascade externalization and large-chunk warnings. IPC/CSP and argument checks passed with 172 registered commands, 145 literal frontend commands, 200 payloads, and five dynamic helper groups left for manual mapping review. STEP and IGES each loaded one mesh. The offline npm audit reported zero vulnerabilities from cached advisory data. The all-target Rust suite passed 174 tests, eight opt-in diagnostics were ignored, and the MockRuntime integration test passed. Formatting, all-target Cargo check and Clippy's correctness gate passed. Six existing non-correctness Clippy warnings remain. The no-bundle Windows build produced the unsigned v1.2.0 executable at 24,369,664 bytes with SHA-256 `A1C2DBCBB69CF56593E070F97F827C3846B0AD42A5F6295D027B6C5DA73F31CA`; Authenticode is `NotSigned`. No installer was generated.

The authorized disposable network share is not mapped into this execution shell. Its opt-in archive, scanner and file-copy tests did not run. No files were created or read there. The next implementation task is the A2 background-thumbnail format audit. Node 22 CI and live WebView2 validation remain open.


## A2 bounded AMF preview verification, 2026-12-17

Source/test commit `b9dcbe11b09ac4d81c780e94db6bcb9b210af084` was validated with:

~~~powershell
npm.cmd test -- src/SafeAmf.test.ts src/AmfLoader.test.ts src/ThumbnailGeometry.test.ts
npm.cmd test
npm.cmd run build
npm.cmd run check:ipc
npm.cmd run test:cad
npm.cmd audit --offline --audit-level=high
npm.cmd run tauri -- build --no-bundle
~~~

The focused AMF and thumbnail test set passed 9/9. The full frontend suite passed 108 tests across 33 files. The frontend production build, IPC/CSP and argument checks, STEP/IGES smoke tests, and offline npm audit passed. IPC still leaves five dynamic helper groups for manual mapping review. The no-bundle build produced unsigned v1.2.0 `modelvault.exe`, 24,373,760 bytes, SHA-256 `6E6EBC914755B611B8AD1564959986F13BD615E6A64A73FC99DF98AAC28903EE`; Authenticode is `NotSigned`. Build warnings include the existing OpenCascade externalization and oversized chunks. No installer was generated. Rust source was unchanged and its latest full tests, formatting, check and Clippy gates passed at `e41af46`.

The AMF ZIP preparer bounds input size, entry count and aggregate expanded content, accepts exactly one model member and rejects document-type declarations. Network share tests were not run because the authorized fixture root does not resolve in this shell. The registry DNS failure prevented installing an XML ponyfill, so background AMF thumbnail generation remains explicitly deferred.


## A2 self-contained GLB background thumbnail verification, 2026-12-17

Source/test commit `5b9103000941da67fcdfb4472a8109c0134e5d45` enables worker-backed thumbnail generation for standalone GLB containers. The background path inspects GLB JSON and defers external buffer/image URIs and `KHR_texture_basisu` containers to visible rendering. Malformed containers continue to the regular parser and failure path. The deferral cache is capped at 512 entries. Preloaded archive bytes retain the indexed source digest, and worker transfers clone only preloaded data needed for fallback.

Commands and results were as follows.

~~~powershell
npm.cmd test -- src/GltfResources.test.ts src/GltfLoader.test.ts src/ThumbnailGeometry.test.ts
npm.cmd test
npm.cmd run build
npm.cmd run check:ipc
npm.cmd run test:cad
npm.cmd audit --offline --audit-level=moderate
~~~

The focused suite passed 8 tests across 3 files. The full frontend suite passed 127 tests across 36 files. The production build passed with the existing OpenCascade browser externalization and oversized-chunk warnings. IPC/CSP and payload checks passed with 172 registered commands, 145 literal frontend commands, 201 literal payloads, 26 typed-helper payloads and no unresolved dynamic calls. STEP and IGES smoke tests each loaded one mesh. Offline npm audit found zero vulnerabilities using cached advisory data. The approved synthetic network folder was unavailable in this shell, so live share reads and WebView2 behavior were not tested. Rust code was unchanged. Its latest full gate at `1a6d10c` passed 174 tests, with eight ignored diagnostics and one MockRuntime event test. Formatting, all-target check and Clippy correctness checks passed there, with six pre-existing non-correctness warnings.

## A2 worker-side GLB and glTF deferral, 2026-12-17

Source/test commit `8f10f7fb21965dca5890c74b6188da870d10ac50` extends background thumbnail support to self-contained GLB and data-embedded glTF geometry. The worker detects external buffer/image URIs and BasisU texture-transcoding requirements before parsing. It returns a typed deferral outcome, which the background service caches by the revision-aware filesystem key or verified archive digest. This avoids parsing untrusted model JSON on the UI thread and avoids adding deferred formats to retry-failure records. The set is capped at 8,192 identities. Visible filesystem and archive previews retain their companion-aware paths.

~~~powershell
npm.cmd test -- src/GltfResources.test.ts src/GltfLoader.test.ts src/ThumbnailGeometry.test.ts
npm.cmd test
npm.cmd run build
npm.cmd run check:ipc
~~~

The focused suite passed 11 tests across three files. The complete frontend suite passed 130 tests across 36 files. The production build passed with existing OpenCascade browser-externalization and oversized-chunk warnings. IPC/CSP checks passed with 172 registered commands, 145 literal frontend commands, 200 literal payloads, 26 typed-helper payloads, and no unresolved dynamic calls. The user-approved network location was unavailable in this execution environment. No network files were accessed. Rust source was unchanged. This validation does not verify live worker behavior in WebView2 or measure network throughput or memory pressure.

## A2 FBX background thumbnail worker verification, 2026-12-17

Source/test commit `6ed09c4e124874abfbf20a55728fe6de9d0ecd9c` adds worker thumbnail parsing for FBX files with embedded or no image dependencies. The parser scans the bounded FBX input for video references before geometry parsing. External image references produce a typed deferral response and are omitted from failure retry records. Visible filesystem and archive previews retain their selected-location or archive companion handling.

~~~powershell
npm.cmd test -- src/FbxResources.test.ts src/GltfLoader.test.ts src/ThumbnailGeometry.test.ts
npm.cmd test
npm.cmd run build
npm.cmd run check:ipc
~~~

The focused suite passed 12 tests across three files, including a synthetic FBX triangle, external-image deferral and embedded-content classification. The full frontend suite passed 132 tests across 36 files. The frontend production build passed with existing OpenCascade browser-externalization and oversized-chunk warnings. IPC/CSP checks passed with 172 registered commands, 145 literal frontend commands, 200 literal payloads, 26 typed-helper payloads, and no unresolved dynamic calls. This did not exercise a live WebView2 worker or network source. Rust source was unchanged, and the latest Rust suite remains at commit `1a6d10c`.

## 2026-12-17 resumed local validation and release attempt

The working tree was clean at `c6c794f371a1491b0e2ed53c052d5bf6e045ab21` before this documentation checkpoint on `codex/meshory-development`. The authorized synthetic network folder is not mapped in this shell. No files were accessed or created there, and the two network-share tests in the focused copy run were skipped by their explicit environment-variable gate.

Commands and results on the current application source follow.

~~~powershell
npm.cmd test
npm.cmd run build
npm.cmd run check:ipc
npm.cmd run test:cad
npm.cmd audit --offline --audit-level=high
cargo.exe fmt --manifest-path src-tauri/Cargo.toml --check
cargo.exe test --locked --offline --manifest-path src-tauri/Cargo.toml --all-targets -- --test-threads=2
cargo.exe check --locked --offline --manifest-path src-tauri/Cargo.toml --all-targets
cargo.exe clippy --locked --offline --manifest-path src-tauri/Cargo.toml --all-targets -- -D clippy::correctness
cargo.exe test --locked --offline --manifest-path src-tauri/Cargo.toml --profile test --all-targets file_operations::copy:: -- --test-threads=2
cargo.exe test --locked --offline --manifest-path src-tauri/Cargo.toml --profile test --all-targets file_operations:: -- --test-threads=2
cargo.exe test --locked --offline --manifest-path src-tauri/Cargo.toml --profile test --all-targets relocation:: -- --test-threads=2
Push-Location studio-service
.\.venv\Scripts\python.exe -m pytest --basetemp .pytest-meshory-resume
.\.venv\Scripts\python.exe -m compileall -q meshory tests
Pop-Location
npm.cmd run tauri -- build
~~~

Vitest passed 132 tests across 36 files. The production frontend build passed with existing OpenCascade browser externalization and large-chunk warnings. IPC/CSP and typed payload checks passed with 172 registered commands, 145 literal calls, 200 literal payloads, 26 typed-helper payloads and zero unresolved dynamic calls. STEP and IGES smoke tests each loaded one mesh. Offline npm audit reported zero vulnerabilities from cached advisory data.

The locked offline Rust suite passed 174 unit tests, with eight opt-in diagnostics ignored, plus one Tauri MockRuntime event-delivery test. Formatting, all-target Cargo check and the Clippy correctness gate passed. Clippy retained six existing warnings without correctness findings. Focused A3 runs passed 11 copy tests with two network tests ignored, 14 total file-operation tests with the same two ignored, and three relocation tests.

The Studio service environment reported Python 3.12.16. Pytest passed 49 tests and compileall passed. The short repository-local pytest temporary directory was removed after the run.

`npm.cmd run tauri -- build` completed the optimized Windows executable build but returned failure during NSIS bundling. Tauri could not resolve the GitHub host to download the NSIS bundle tool. The produced unsigned `modelvault.exe` is 24,414,720 bytes with SHA-256 `39B289695885522BF9FABE08500783DF82CF4FE46C983C54285B434C29C9B424`. Authenticode reports `NotSigned`. No installer was generated. NSIS and WiX commands were absent from the shell command lookup. No retry or alternate download route was used.

This verifies local automated gates on Node 26.15.0/npm 11.21.3 and Rust/Cargo 1.100.1. Node 22 CI, live WebView2 events, network-root outage/ACL/throughput behavior, installer generation/install/upgrade/rollback, representative-corpus geometry precision and signing remain open. GitHub synchronization remains paused under the previous Auto-review denial.

## X06 diffuser panel and authorized network regression rerun, 2026-12-17

Source/test commit `c0158e2` implements the X06 grayscale diffuser panel through the optional Studio service. Its output has a closed mesh with bounded resolution, deterministic STL/3MF bytes, source preservation, dimensions and perimeter-border fit report. The UI and job result disclose the separate enclosure and lighting hardware. Housing, electrical, mounting and slicer fit are not claimed.

~~~powershell
npm.cmd test -- --run
npm.cmd run build
npm.cmd run check:ipc
Push-Location studio-service
.\.venv\Scripts\python.exe -m pytest --basetemp .pytest-x06-full -q
.\.venv\Scripts\python.exe -m compileall -q meshory tests
Pop-Location
~~~

Vitest passed 132 tests across 36 files. The production build passed with the existing OpenCascade browser externalization and oversized-chunk warnings. IPC/CSP and argument checks passed with 172 registered commands, 145 literal calls, 200 literal payloads, 26 typed-helper payloads and zero unresolved dynamic calls. The full Python 3.12.16 service suite passed 52 tests in 141.15 seconds. Python compileall and `git diff --check` passed. The repository-local pytest base directory was removed after the run. No Rust source changed for X06.

The user-approved synthetic network test root was reachable. These ignored Windows tests each created and removed their own uniquely named fixture folder, without listing or reading existing model-library files:

- `cargo.exe test --locked --offline --manifest-path src-tauri/Cargo.toml --lib network_share_archive_index_rechecks_content_and_recovers_from_unavailable_paths -- --ignored --nocapture --test-threads=1` passed. It replaced a 32 MiB archive while preserving size and timestamp, changed both member content and name, verified stale member-hash and thumbnail invalidation, tested unavailable-path recovery, and confirmed interrupted publication remained unpublished. The test printed 7.629 seconds, but its timer includes replacement ZIP construction and writing as well as reindexing. This is not a pure indexing duration.
- `cargo.exe test --locked --offline --manifest-path src-tauri/Cargo.toml --lib network_share_source_scan_preserves_catalog_during_unavailability_and_reconnects -- --ignored --nocapture --test-threads=1` passed with an 8 MiB synthetic model. Its scan portion took 0.881 seconds.
- `cargo.exe test --locked --offline --manifest-path src-tauri/Cargo.toml --lib network_share_copy_journal_recovers_interrupted_operations_and_undoes_safely -- --ignored --nocapture --test-threads=1` passed a 16 MiB copy with unavailable-source handling, interrupted partial output, verified retry, source preservation and undo. Copy and verification took 5.065 seconds.

A separate disposable 33,554,552-byte ZIP was read three times at each SHA-256 buffer size. Warm medians were 359.31 MiB/s at 64 KiB, 361.06 MiB/s at 256 KiB, 311.28 MiB/s at 1 MiB and 317.04 MiB/s at 4 MiB. The first 64 KiB read took 0.556 seconds and the next two were about 0.09 seconds. This supports retaining the 64 KiB buffer but does not characterize cold server performance. A4 still needs current-source full Rust validation, cold/warm release-profile timing and genuine server-disconnect behavior.

## A2 archive-cache timing correction, 2026-12-17

Test-only commit `f53c550` separates synthetic archive creation from replacement writing and cache processing. The network test rerun used only a new fixture folder under the user-authorized test root. No existing library files were accessed.

~~~powershell
cargo.exe fmt --manifest-path src-tauri/Cargo.toml --check
cargo.exe test --locked --offline --manifest-path src-tauri/Cargo.toml --all-targets -- --test-threads=2
$env:MODELVAULT_TEST_NETWORK_ROOT='<authorized disposable test root>'
cargo.exe test --locked --offline --manifest-path src-tauri/Cargo.toml --lib network_share_archive_index_rechecks_content_and_recovers_from_unavailable_paths -- --ignored --nocapture --test-threads=1
cargo.exe test --release --locked --offline --manifest-path src-tauri/Cargo.toml --lib network_share_archive_index_rechecks_content_and_recovers_from_unavailable_paths -- --ignored --nocapture --test-threads=1
cargo.exe test --release --locked --offline --manifest-path src-tauri/Cargo.toml --lib network_destination_permission_denial_is_journaled_and_retryable -- --ignored --nocapture --test-threads=1
~~~

Rust formatting passed. The complete locked offline all-target suite passed 174 tests, with eight ignored diagnostics, plus one Tauri MockRuntime event test. In the debug test profile, the 32 MiB replacement write took 0.533 seconds, changed-content reindex took 6.829 seconds, and unchanged-content verification/cache reuse took 3.124 seconds. In the optimized release test profile, the same steps took 0.570 seconds, 1.691 seconds and 0.228 seconds. The release-profile archive regression preserved same-size/same-timestamp replacement, changed-member detection, stale cache invalidation, unavailable-path recovery and cancellation checks. The network destination permission-denial test passed and restored permissions on its own synthetic folder before cleanup.

The repeat-buffer SHA-256 sample did not support raising the 64 KiB buffer: the 64 KiB and 256 KiB warm medians were effectively tied, while 1 MiB and 4 MiB were slower. The first 64 KiB pass was a 0.556-second cold-ish read, followed by warm passes near 0.09 seconds. These timings came from synthetic network fixtures and optimized unit-test code. They do not characterize cold physical-server latency or a blocked operating-system read. No hash algorithm or application read buffer was changed.

## A2 stale thumbnail result after rescan, 2026-12-17

Frontend test commit `949a98e` verifies the thumbnail card lifecycle when a worker remains pending across a same-size/same-timestamp rescan and the catalog advances its thumbnail revision.

~~~powershell
npm.cmd test -- src/ThumbnailStaleResult.test.tsx --reporter=verbose
npm.cmd test -- --run
npm.cmd run build
npm.cmd run check:ipc
~~~

The focused race regression passed. The full Vitest suite passed 133 tests across 37 files. The TypeScript/Vite build passed with existing OpenCascade browser-externalization and oversized-chunk warnings. IPC/CSP and argument checks passed with 172 registered commands, 145 literal frontend calls, 200 literal payloads, 26 typed-helper payloads and zero unresolved dynamic calls. The test mocks a backend stale-write rejection and verifies the old image is not displayed while the current revision is. The separate Rust regression `scanner::tests::late_thumbnail_worker_result_cannot_restore_cache_after_content_invalidation` covers persisted cache-write rejection. Rust and Python source were unchanged.

## A2 geometry-only OBJ background thumbnails, 2026-12-17

~~~powershell
npm.cmd test -- src/ObjWorker.test.ts src/ArchiveFormat.test.ts src/ThumbnailGeometry.test.ts src/ThumbnailRenderPolicy.test.ts --reporter=dot
npm.cmd test -- --run
npm.cmd run build
npm.cmd run check:ipc
git diff --check
~~~

The first focused run exposed a regular-expression issue where `\s` consumed line breaks and treated a following OBJ vertex as a material-library path. The matcher now limits indentation and directive separation to horizontal whitespace. The rerun passed 13 tests across four files. Tests cover geometry-only OBJ parsing, comment/blank-line classification, typed deferral for raw and archived `mtllib` references, archive companion loading and visible archive worker selection. The complete frontend suite passed 137 tests across 38 files on Node.js 26.15.0/npm 11.21.3. The production build passed with the existing OpenCascade browser-externalization and oversized-chunk warnings. IPC/CSP and payload checks passed with 172 registered commands, 145 literal frontend calls, 200 literal payloads, 26 typed-helper payloads and no unresolved dynamic calls. `git diff --check` passed. Rust and Python sources did not change, so no Cargo or Studio service commands were run for this frontend-only increment.

Follow-up test commit `951804b` adds an actual background-sweep regression for an OBJ that references an MTL file.

~~~powershell
npm.cmd test -- src/BackgroundObjDeferral.test.tsx --reporter=verbose
npm.cmd test -- --run
npm.cmd run build
npm.cmd run check:ipc
git diff --check
~~~

The focused sweep regression passed. It verifies no thumbnail cache write, no failed-result write, the zero-failure count and the visible-preview deferral message. The complete frontend suite passed 138 tests across 39 files. TypeScript/Vite production build passed with the same externalization and large-chunk warnings. IPC/CSP and typed payload checks passed with 172 registered commands, 145 literal calls, 200 literal payloads, 26 typed-helper payloads and no unresolved dynamic calls. Formatting whitespace validation passed. Rust and Python remained unchanged.

The current branch's Rust validation was refreshed after the OBJ commits.

~~~powershell
cargo.exe fmt --manifest-path src-tauri/Cargo.toml --check
cargo.exe test --locked --offline --manifest-path src-tauri/Cargo.toml --all-targets -- --test-threads=2
cargo.exe check --locked --offline --manifest-path src-tauri/Cargo.toml --all-targets
cargo.exe clippy --locked --offline --manifest-path src-tauri/Cargo.toml --all-targets
~~~

Cargo and rustc were both 1.100.1. Formatting passed. The all-target Rust suite passed 174 tests with eight ignored opt-in diagnostics, plus the Tauri MockRuntime event test. All-target check passed. Clippy completed with six existing warnings and no errors. Studio Python tests were not rerun because no Python sources changed. The current Tauri Windows executable has not yet been rebuilt from the OBJ source commits.

## A2 activity-center active scan reporting, 2026-12-17

~~~powershell
npm.cmd test -- src/BackgroundActivity.test.tsx --reporter=verbose
npm.cmd test -- --run
npm.cmd run build
npm.cmd run check:ipc
cargo.exe fmt --manifest-path src-tauri/Cargo.toml --check
cargo.exe test --locked --offline --manifest-path src-tauri/Cargo.toml --lib scheduler::tests::activity_ -- --test-threads=1
cargo.exe test --locked --offline --manifest-path src-tauri/Cargo.toml --all-targets -- --test-threads=2
cargo.exe check --locked --offline --manifest-path src-tauri/Cargo.toml --all-targets
cargo.exe clippy --locked --offline --manifest-path src-tauri/Cargo.toml --all-targets
npm.cmd run tauri -- build --no-bundle
~~~

The focused scheduler and React tests passed. The backend tests cover an active scan older than 20 newer jobs, and confirm that the active row list is capped at 100 while the total count remains exact. The full Vitest suite passed 139 tests across 40 files. Build passed with the existing OpenCascade externalization and large-chunk warnings. IPC/CSP and payload checks passed with 172 registered commands, 145 literal calls, 200 literal payloads, 26 typed-helper payloads and zero unresolved dynamic calls. The locked all-target Cargo suite passed 176 tests, with eight ignored diagnostics and one MockRuntime event test. Formatting and all-target check passed. Clippy reported the same six pre-existing warnings and no new warning. The no-bundle Windows Tauri release build passed. Its unsigned executable is 24,443,392 bytes with SHA-256 `42B70E6FD494F0BEC18E3BB38E7153EBAAD120F2D44BA049E2B79FB77175C302`. No installer was generated. Rust runtime, WebView2 and system-tray interaction were not exercised by these automated checks.

## A3 copy-loop storage exhaustion, 2026-12-17

~~~powershell
cargo.exe test --locked --offline --manifest-path src-tauri/Cargo.toml --lib file_operations::copy::tests::storage_exhaustion_during_copy_preserves_partial_output_for_review_and_retry -- --exact --test-threads=1
cargo.exe test --locked --offline --manifest-path src-tauri/Cargo.toml --lib file_operations::copy::tests -- --test-threads=1
cargo.exe fmt --manifest-path src-tauri/Cargo.toml --check
cargo.exe check --locked --offline --manifest-path src-tauri/Cargo.toml --all-targets
cargo.exe test --locked --offline --manifest-path src-tauri/Cargo.toml --all-targets -- --test-threads=2
cargo.exe clippy --locked --offline --manifest-path src-tauri/Cargo.toml --all-targets
npm.cmd run tauri -- build --no-bundle
~~~

The focused regression passed. The copy test module passed 11 tests with two network-share tests ignored by default. The full Rust suite passed 176 tests with eight opt-in diagnostics ignored and one MockRuntime event integration test. Formatting and all-target check passed. Clippy completed with six existing warnings and no errors. The Tauri build passed, including the production frontend build with existing OpenCascade externalization and large-chunk warnings. The unsigned executable is 24,436,224 bytes with SHA-256 `B7C784D7F216AB26A182BEA84E3CA65ADD588B06C5660087FF3FFABF5503DC7A`. No installer was produced. This injected test exercises an error path within the copy loop. It does not simulate an actual full volume.

## B2 local service lifecycle scripts, 2026-12-17

~~~powershell
$tokens = $null
$parseErrors = $null
[System.Management.Automation.Language.Parser]::ParseFile((Resolve-Path scripts/Studio-Service.ps1), [ref]$tokens, [ref]$parseErrors) | Out-Null
powershell.exe -NoProfile -NonInteractive -File scripts/Studio-Service.ps1 -Action Uninstall -WhatIf
Set-Location studio-service
.\.venv\Scripts\python.exe -m pytest -q --basetemp=.pytest-tmp -o cache_dir=.pytest-tmp
~~~

PowerShell parsing and the uninstall dry-run passed. The Python service suite passed 52 tests in 108.20 seconds with the repository-local short temp root. The temporary directory was removed after the run. A default pytest temp root produced four path-related artifact replacement failures after 48 passed. The first invocation from the repository root also had an incorrect import root. Running from `studio-service` with the short base resolved both collection and long-path limitations. The script's real uninstall action was not run. The shell `bash -n` and `uninstall --dry-run` checks could not run because Git Bash was blocked while initializing under the managed sandbox. `uv` is absent here, leaving Install, Update and Start unverified in this shell. No service data was modified.

## B2 durable queue-capacity validation, 2026-12-17

~~~powershell
Set-Location studio-service
.\.venv\Scripts\python.exe -m pytest -q tests/test_service.py -k 'durable_queue_capacity or resume_checks_capacity or due_schedules_wait or queue_capacity_is_reported' --basetemp=.pytest-tmp -o cache_dir=.pytest-tmp
.\.venv\Scripts\python.exe -m pytest -q --basetemp=.pytest-tmp -o cache_dir=.pytest-tmp
.\.venv\Scripts\python.exe -m compileall -q meshory tests
~~~

The focused capacity tests passed 4 tests. They verify atomic batch admission, queue saturation, a retryable resume after capacity opens, scheduled-job deferral and 429 API responses. The full service suite passed 56 tests in 111.17 seconds with Python 3.12.16. Byte-compilation passed. The repository-local temporary directory was removed after validation. No provider or GPU inference was run.

## B2 artifact-quota validation, 2026-12-17

~~~powershell
Set-Location studio-service
.\.venv\Scripts\python.exe -m pytest -q tests/test_artifact_store.py tests/test_service.py -k 'artifact_quota or upload_duplicate or concurrent_upload_reservations or interrupted_upload_releases or restart_removes' --basetemp=.pytest-tmp -o cache_dir=.pytest-tmp
.\.venv\Scripts\python.exe -m pytest -q --basetemp=.pytest-tmp -o cache_dir=.pytest-tmp
.\.venv\Scripts\python.exe -m compileall -q meshory tests
~~~

The focused quota/API run passed five tests. It covers full storage and duplicate uploads, two concurrent unique uploads at a one-file limit, interrupted-stream cleanup, restart cleanup of service-owned partials, and failed-job provenance. Seven quota/accounting and adjacent API checks passed after the final source assertions. The complete suite passed 61 tests in 116.24 seconds, with Python 3.12.16. Byte-compilation passed. The short repository-local temporary directory was removed after testing. No GPU/provider inference or real network-share test was performed in this increment.

## B2 job-history retention validation, 2026-12-17

~~~powershell
Set-Location studio-service
.\.venv\Scripts\python.exe -m pytest -q tests/test_queue_history.py tests/test_service.py -k 'retention or history or authentication_and_validation' --basetemp=.pytest-tmp -o cache_dir=.pytest-tmp
.\.venv\Scripts\python.exe -m pytest -q --basetemp=.pytest-tmp -o cache_dir=.pytest-tmp
.\.venv\Scripts\python.exe -m compileall -q meshory tests
~~~

The focused run passed four tests. It checked age and count cleanup, preservation of queued/running/cancellation-requested/interrupted jobs, retry-parent preservation, removal of events with deleted jobs, the 100-event cap and published health settings. The full Python 3.12.16 service suite passed 64 tests in 118.43 seconds. `compileall` passed. The repository-local temporary directory was removed. These checks did not involve GPU inference, native builds or external network fixtures.

## B2 authenticated diagnostics validation, 2026-12-17

~~~powershell
Set-Location studio-service
.\.venv\Scripts\python.exe -m pytest -q tests/test_queue_history.py tests/test_service.py -k 'diagnostics' --basetemp=.pytest-tmp -o cache_dir=.pytest-tmp
.\.venv\Scripts\python.exe -m pytest -q --basetemp=.pytest-tmp -o cache_dir=.pytest-tmp
.\.venv\Scripts\python.exe -m compileall -q meshory tests
~~~

Two focused diagnostics tests passed. They cover authentication, omission of data-directory paths and tokens, aggregate queue/storage state, and accurate queued-wait and worker-idle timings. The full Python 3.12.16 suite passed 66 tests in 121.77 seconds. Byte-compilation and `git diff --check` passed. The short temporary directory was removed. No remote or GPU worker was available for live telemetry checks.

## B2 local provider registry validation, 2026-12-17

~~~powershell
Set-Location studio-service
.\.venv\Scripts\python.exe -m pytest -q tests/test_model_registry.py --basetemp=.pytest-tmp -o cache_dir=.pytest-tmp
.\.venv\Scripts\python.exe -m pytest -q --basetemp=.pytest-tmp -o cache_dir=.pytest-tmp
.\.venv\Scripts\python.exe -m compileall -q meshory tests
~~~

Three synthetic-provider tests passed. They verify disabled states, configured-but-unavailable states, ready provider capabilities, device and runtime metadata, selected/discovered checkpoint reporting and filtering unsafe names. The full Python 3.12.16 suite passed 69 tests in 126.88 seconds. `compileall` and `git diff --check` passed. The repository-local test temp folder was removed. No weights were downloaded and no model inference ran.

## B2 offline database compaction validation, 2026-12-17

~~~powershell
Set-Location studio-service
.\.venv\Scripts\python.exe -m pytest -q tests/test_maintenance.py --basetemp=.pytest-tmp -o cache_dir=.pytest-tmp
.\.venv\Scripts\python.exe -m pytest -q --basetemp=.pytest-tmp -o cache_dir=.pytest-tmp
.\.venv\Scripts\python.exe -m compileall -q meshory tests
~~~

Four focused tests passed. They verify database size reduction on a 4.9 MB synthetic database, retained artifacts, active-service refusal, lock release after an injected VACUUM failure, and refusal when no database exists. The complete Python 3.12.16 suite passed 73 tests in 120.33 seconds. The focused suite was rerun after the final WAL checkpoint assertion and passed four tests in 2.74 seconds. Byte-compilation and `git diff --check` passed. The repository-local pytest temporary directory was removed. No production database or network-mounted data directory was used.
The direct CLI smoke check created and compacted a disposable SQLite database, then verified a missing-database failure response did not reveal the supplied directory path. Both checks passed. The first smoke harness left its setup connection open and failed its own temporary-folder cleanup. After closing that connection, both checks passed and no fixture remained.

## B2 model inventory checkpoint-name filtering, 2026-12-17

~~~powershell
Set-Location studio-service
.\.venv\Scripts\python.exe -m pytest -q tests/test_model_registry.py --basetemp=.pytest-tmp -o cache_dir=.pytest-tmp
.\.venv\Scripts\python.exe -m pytest -q --basetemp=.pytest-tmp -o cache_dir=.pytest-tmp
.\.venv\Scripts\python.exe -m compileall -q meshory tests
~~~

The new synthetic regression passed. It supplies a path-like selected checkpoint and a mixed safe/path-like discovered list. The API omitted the selected value, excluded the unsafe row, and counted only the safe filename. The focused provider-registry and compaction suites passed eight tests in 4.90 seconds. The complete Python 3.12.16 service suite passed 74 tests in 122.68 seconds. `compileall` and `git diff --check` passed. No provider engine or weights were installed or downloaded.

## A3 source junction replacement validation, 2026-12-17

~~~powershell
cargo.exe test --locked --offline --manifest-path src-tauri/Cargo.toml --lib file_operations::copy::tests::source_directory_junction_swap_after_review_is_rejected -- --exact --nocapture
cargo.exe test --locked --offline --manifest-path src-tauri/Cargo.toml --lib file_operations::copy::tests -- --test-threads=1 --nocapture
cargo.exe test --locked --offline --manifest-path src-tauri/Cargo.toml --all-targets -- --test-threads=2
cargo.exe fmt --manifest-path src-tauri/Cargo.toml --check
cargo.exe check --locked --offline --manifest-path src-tauri/Cargo.toml --all-targets
cargo.exe clippy --locked --offline --manifest-path src-tauri/Cargo.toml --all-targets
~~~

The focused source-junction invocation returned successfully but logged `SKIPPED` because the runner denied creation of the disposable junction. Its assertions did not execute. The existing destination-junction test also logged `SKIPPED` for the same restriction. The copy module reported 12 successful test functions and two ignored network-share tests. Two of the 12 self-skipped before their reparse assertions, so ten copy-module tests actually exercised their assertions in that focused run. The complete locked Rust suite reported 177 successful test functions, eight ignored diagnostics, and one passing MockRuntime event test. The full suite included the same two self-skipped junction cases. Formatting, all-target check and Clippy passed. Clippy retained six existing warnings after the touched test's explicit auto-deref warning was removed. Junction behavior remains unverified here. The mapped test share was unavailable, and its two ACL/network cases remained ignored.

## A3 source junction swap validation, 2026-12-17

~~~powershell
cargo.exe test --locked --offline --manifest-path src-tauri/Cargo.toml --lib file_operations::copy::tests::source_directory_junction_swap_after_review_is_rejected -- --exact --nocapture
cargo.exe test --locked --offline --manifest-path src-tauri/Cargo.toml --lib file_operations::copy::tests -- --test-threads=1 --nocapture
cargo.exe test --locked --offline --manifest-path src-tauri/Cargo.toml --all-targets -- --test-threads=2
cargo.exe fmt --manifest-path src-tauri/Cargo.toml --check
cargo.exe check --locked --offline --manifest-path src-tauri/Cargo.toml --all-targets
cargo.exe clippy --locked --offline --manifest-path src-tauri/Cargo.toml --all-targets
~~~

The full Rust suite reported 177 successful test functions, eight ignored diagnostics and one passing MockRuntime event test. The copy module reported 12 successful test functions and two ignored network-share tests. Its new source-junction test and existing destination-junction test both logged `SKIPPED` when the runner denied fixture creation, then returned successfully. Their reparse assertions did not execute. Ten other copy-module tests exercised their assertions in the focused run. Formatting, all-target check and Clippy passed. Clippy retained six existing warnings after the touched test's explicit auto-deref warning was fixed. The full suite completed before that one-line test-only cleanup. The focused copy tests, check and Clippy completed after it. Reparse-point and mapped-share validation remain open.

## A3 durable copy-undo recovery, 2026-12-17

Source commit `6a76a5de195ebec6b951bb0a8fab7d74bb8942f1` adds migration 028 and the journaled recovery path for undo.

Commands executed in the Windows development environment:

```powershell
cargo.exe fmt --check
cargo.exe test --locked --offline --all-targets
cargo.exe check --locked --offline --all-targets
cargo.exe clippy --locked --offline --all-targets
npm.cmd test -- --run
npm.cmd run build
npm.cmd run check:ipc
npm.cmd run test:cad
npm.cmd audit --offline --audit-level=high
npm.cmd run tauri -- build --bundles msi
```

The Rust suite passed 181 unit tests, ignored eight opt-in diagnostics, passed zero binary tests, and passed one MockRuntime event test. Formatting, all-target check and Clippy passed. Clippy retained six existing warnings. The Vitest suite passed 139 tests across 40 files. Frontend build passed with existing OpenCascade externalization and large-chunk warnings. IPC/CSP validation reported 172 registered commands, 145 literal frontend calls, 200 literal payloads, 26 typed-helper payloads and no dynamic calls requiring review. CAD smoke checks loaded one STEP and one IGES mesh. Cached offline npm audit reported zero vulnerabilities. Node 26.15.0 and npm 11.21.3 were used. CI remains pinned to Node 22, so its exact version gate was not locally reproduced.

The Tauri command built an unsigned version 1.2.0 executable at 24,475,136 bytes with SHA-256 `68924BFB24BF3187B97B9A1C3A7DC43535EBAA0A15C36118565A013CD610AD7E`. MSI bundling failed when DNS could not resolve GitHub to download WiX. No installer artifact was created. `Test-Path` for the user-approved mapped synthetic network folder returned false, so no network fixtures were accessed. Reparse-point tests that cannot create junction fixtures remain unverified. The approved path itself is omitted from this public-safe record.


## A3 persistent journal discoverability, 2026-12-17

Source commit 794f74d79960206deec0f69900da29b88d6460c8 changes the history query to include unresolved plans outside the 20 most recent plans.

Commands run in the Windows development environment:

    cargo.exe test --locked --offline --manifest-path src-tauri/Cargo.toml --lib file_operations::copy::tests::unresolved_undo_journal_remains_visible_after_recent_history_limit
    cargo.exe fmt --check
    cargo.exe test --locked --offline --all-targets
    cargo.exe check --locked --offline --all-targets
    cargo.exe clippy --locked --offline --all-targets
    npm.cmd run tauri -- build --no-bundle

The focused regression passed. It creates 21 newer completed plans after an older interrupted undo and verifies the unresolved journal remains discoverable and resumable. The full all-target suite passed 182 unit tests, with eight ignored diagnostics, zero main-binary tests and one MockRuntime event test. Formatting and all-target check passed. Clippy passed with six existing warnings. The no-bundle release build completed. It produced unsigned version 1.2.0 modelvault.exe, 24,474,624 bytes, SHA-256 F97B82AE4AA4560C22296627D0F92C44D8B4BABEEA04AC10A2DB3C09CC4328E6.

## A3 destination review and undo pinning, 2026-12-17

Source commit `34cb1632ec2adaf3c869677cf0cb26b8ca6a4054` holds Windows destination ancestor handles through
copy review and durable undo. This prevents ancestor rename/replacement during
path verification, journal completion, undo quarantine and removal. Recovery
also refuses a persisted undo path whose parent differs from the reviewed
destination folder.

Commands run:

```powershell
cargo test --locked --offline --manifest-path src-tauri/Cargo.toml --all-targets
cargo test --locked --offline --manifest-path src-tauri/Cargo.toml --lib file_operations::copy::tests:: -- --nocapture --test-threads=1
cargo test --locked --offline --manifest-path src-tauri/Cargo.toml --lib junction -- --nocapture --test-threads=1
cargo fmt --manifest-path src-tauri/Cargo.toml -- --check
cargo check --locked --offline --manifest-path src-tauri/Cargo.toml --all-targets
cargo clippy --locked --offline --manifest-path src-tauri/Cargo.toml --all-targets
npm.cmd test -- --run
npm.cmd run tauri -- build --no-bundle
```

The all-target suite passed 187 unit tests, with eight ignored diagnostics,
zero main-binary tests and one MockRuntime event test. The focused copy suite
passed 21 tests, with two network-share diagnostics ignored. The junction
command reported four test functions successful, but all three disposable
junction fixture cases self-skipped because Windows denied fixture creation.
Those reparse-point safety assertions remain unverified. Formatting and
all-target check passed. Clippy passed with six existing warnings. Vitest
passed 139 tests across 40 files. The Tauri build passed and produced
unsigned v1.2.0 `modelvault.exe`, 24,566,272 bytes, SHA-256
`AD4385F7A0374B0FA32CAF78793F243C01F53EA68966EAA534AB999F536F99BF`.
Authenticode reports `NotSigned`. Existing OpenCascade browser-externalization
and large-chunk notices remain.

The ignored synthetic 500k duplicate-candidate benchmark passed. It inserted
500,000 rows in 1.071 seconds, created the size snapshot in 366 ms, counted
candidates in 144 ms, and paged 425,000 candidates in 771 ms across 1,661
pages. The fixture is local in-memory SQLite and does not measure network
storage or cold-disk performance. The approved mapped test folder is not
visible in this environment, and no network fixture was accessed. MSI
generation remains blocked by the prior WiX download DNS failure. No GitHub
operation was attempted under the previous Auto-review denial.

After the parent source passed the full suite, source/test commit
`5e2c404ffa8e01fcbf479d6ec1947804fffda33d` added
`undo_can_retry_after_destination_folder_returns`. Its focused locked offline
Rust test passed. It moves only the synthetic fixture's destination folder,
confirms failed undo leaves source and copied output intact, restores the
folder, and confirms an explicit retry completes. This test-only follow-up did
not rerun the full suite or native release build.

## B2 CUDA capability discovery, 2026-12-17

From the Studio service directory, the focused model registry command
python -m pytest tests/test_model_registry.py -q passed 6 tests. The complete
Python 3.12.16 service command
python -m pytest -q --basetemp .pytest-b2-capability-checkpoint passed 79 tests
in 125.69 seconds. The same checkpoint ran
python -m compileall -q meshory tests successfully. The temporary test
directory was removed after checking its resolved path remained inside the
service checkout.

The synthetic provider tests represent two independently addressable CUDA
devices and validate sanitized compute capability and VRAM metadata. No CUDA
device, NVIDIA driver, TripoSR model, or real inference was available or
executed. Frontend, Rust, installer, remote-worker, and production release
gates were unaffected by this Python-only increment.

## A2 first-install restore failure recovery, 2026-12-17

At source commit `ebcd457c7e664f3fc3e5894014e1fb4bb197269b`, a failed restore
into a previously absent catalog removes the partial SQLite database and
sidecars created during that attempt while retaining the validated staged
backup. Pre-existing orphaned SQLite sidecars cause restore to stop and remain
untouched. The focused command
`cargo test --locked --manifest-path src-tauri/Cargo.toml --lib portability::restore_tests -- --test-threads=1`
passed 7 tests. The full command
`cargo test --locked --manifest-path src-tauri/Cargo.toml --all-targets -- --test-threads=2`
passed 192 unit tests, with eight ignored diagnostics, and one MockRuntime
event test. `cargo fmt --manifest-path src-tauri/Cargo.toml -- --check`,
`cargo check --locked --manifest-path src-tauri/Cargo.toml --all-targets`,
and `cargo clippy --locked --manifest-path src-tauri/Cargo.toml --all-targets`
completed. Clippy retained six existing warnings. `scripts/Build-Preview.ps1`
passed TypeScript, Vite, and Windows release compilation and refreshed the
isolated executable. No installer was generated, and the preview was not
launched interactively. Real disk-full and abrupt process termination remain
unverified.

## B2 bounded CPU and provider lanes, 2026-12-17

Source commit `36058d5ca38a83c3073b46c09e78e8961f340d06` adds a configurable
CPU worker lane bounded from one through four workers and a separate serialized
provider lane. CPU processing may overlap one provider operation. Health and
diagnostics report each lane's active and maximum counts. Provider work is not
assigned per GPU, and the service does not reserve GPU memory per device.

From the repository root,
`studio-service/.venv/Scripts/python.exe -m pytest -q studio-service/tests --basetemp=.pytest-tmp-resources-full`
passed all 94 tests in 135.06 seconds. New checks cover worker-limit
validation, provider-operation classification, CPU/provider overlap, provider
serialization, health capacity, and diagnostics. The command
`studio-service/.venv/Scripts/python.exe -m compileall -q studio-service/meshory studio-service/tests`
and `git diff --check` passed. The temporary pytest directories were removed
after confirming their paths were inside the repository. No GPU or real AI
inference was available or run. Frontend, Rust, installer, and external-host
checks were unchanged and were not rerun for this Python-only increment.

## Remote development history reconciliation, 2026-12-17

After the repository owner changed the permission mode to manual approval, a
command-specific approved `git fetch` refreshed
`origin/codex/meshory-development` to `beb21ca0ded1e99951225e97080851b2c167c492`.
The three remote-only commits were reviewed and merged with non-fast-forward
merge commit `bdc119b3b992939c7b8cef4c88ea9b4d06db0907`. Conflict resolution
kept the newer local files, which already contain the remote dependency-path
diagnostics, CI findings, and an expanded geometry negative set. The remote
commits remain merge parents. `npm.cmd test -- --run
src/GeometryFingerprint.test.ts` passed 13 tests. The reviewed branch was
published through the approved fast-forward workflow. Draft PR #1 now points
at `95bad8035147ee6d50824ef3b01cbcd69b69f413`. Dependency audit #74 passed.
Windows validation #79 failed in `reviewed_rules_determine_safe_destination`
because the fixture compared raw Windows paths instead of normalized paths;
the panic poisoned the shared fixture lock and caused secondary failures. The
local regression now compares the paths using the existing Windows-aware
normalizer. The correction was committed and published at
`73730f21069f4cd3fe5182ee6da9cf31e7c96072`. The full local Cargo suite then
passed 195 unit tests, with 8 optional diagnostics ignored, plus 1 MockRuntime
event test. Current-head Windows validation #80 and Dependency audit #75 are
in progress.

## A2 abrupt first-install restore interruption regression, 2026-12-17

Added `portability::restore_tests::interrupted_first_restore_recovers_from_staged_backup_on_next_start`.
The parent test launches the same Rust test binary as a subprocess. The child
begins a write transaction during a first-install restore and exits before
SQLite or Rust destructors run. The parent verifies that the hot rollback
journal and validated staged backup remain, then reruns normal startup restore
and confirms that the catalog is valid and the staged file is retained under
the applied-backup name.

The focused command
`cargo test --locked --manifest-path src-tauri/Cargo.toml --lib portability::restore_tests -- --test-threads=1`
passed all 8 tests. The full command
`cargo test --locked --manifest-path src-tauri/Cargo.toml --all-targets -- --test-threads=2`
passed 195 unit tests, with 8 opt-in diagnostics ignored, and 1 MockRuntime
event test. `cargo fmt --manifest-path src-tauri/Cargo.toml --all -- --check`
passed. This is deterministic process-exit injection, not machine power-loss
or disk-full testing. Those remain external acceptance gates.

## B2 per-device scheduling and Windows path assertion, 2026-12-17

Source commit `3a38914f52aac06bd65cc0719b2ef83a813d4b38` adds one single-job
lane per reported CUDA device for image-to-3D work. Provider jobs reserve the
serialized provider lane and all reported CUDA lanes while local ComfyUI device
affinity is unknown. Text-to-3D also reserves its requested compute device.
Health and diagnostics report independent lane limits. Synthetic regressions
cover concurrent work on two devices, exclusion for work targeting the same
device, provider serialization, unavailable-device routing and health output.
No GPU or real model inference was available.

From `studio-service`, the full service command
`.venv/Scripts/python.exe -m pytest -q --basetemp=..\artifacts\validation\pytest-b2-final`
passed 97 tests in 131.16 seconds. The focused command
`.venv/Scripts/python.exe -m pytest tests/test_queue_resources.py tests/test_model_registry.py -q --basetemp=..\artifacts\validation\pytest-b2-final-focused`
passed 12 tests. `.venv/Scripts/python.exe -m compileall -q meshory tests`
and `git diff --check` from the repository root passed.

The focused Windows path test
`cargo test --locked --manifest-path src-tauri/Cargo.toml --lib file_operations::copy::tests::reviewed_rules_determine_safe_destination -- --exact --nocapture`
passed. The full locked command
`cargo test --locked --manifest-path src-tauri/Cargo.toml --all-targets -- --test-threads=2`
passed 195 library tests with eight optional diagnostics ignored and one
MockRuntime event test. `cargo fmt --manifest-path src-tauri/Cargo.toml --all -- --check`
passed. The hosted Windows run #81 had failed because the expected fixture
retained a short Windows directory alias while the production resolver returned
the canonical long path. The fixture now derives its expected path through the
same destination-root resolver. Hosted validation of the corrected test had
not yet run when this checkpoint was written. It completed successfully in the
checkpoint below.

## B12 X11 organizer prototype, 2026-12-17

Source commit `1f5d7f320d17a9eb299668aad9166522faee7377` adds an original,
bounded organizer generator using a 42 mm cell pitch and 7 mm height units.
It supports up to four grid cells, multiple compartments, configurable wall
and floor thickness, STL/3MF output and a dimensional fit report. The current
prototype has a flat bottom and does not include baseplate-mating feet, a
stacking socket, or magnet/screw recesses. It is not baseplate-compatible.

The full service suite command
`.venv\Scripts\python.exe -m pytest -q --basetemp=..\artifacts\validation\pytest-x11-full`
passed 99 tests in 135.03 seconds before the final cancellation regression was
added. After all changes, the focused command
`.venv\Scripts\python.exe -m pytest tests/test_service.py -q -k 'gridfinity or print_gallery' --basetemp=..\artifacts\validation\pytest-gridfinity-focused`
passed four tests, including cancellation, invalid layouts, a four-cell/four-
compartment 3MF job, topology validation and dimensional fit reporting.
`.venv\Scripts\python.exe -m compileall -q meshory tests` passed. No physical
fit, representative slicer or baseplate acceptance was run.

## Hosted validation after reviewed synchronization, 2026-12-17

The owner authorized publication to `codex/meshory-development`. A fresh
command-specific request for the reviewed two-commit outgoing range was
explicitly permitted. The remote was fetched and confirmed as an ancestor of
local HEAD before a fast-forward push advanced it from
`13ceb9f0e319cc0168d709b5664e52fdf417b461` to
`ebf701953be630f2be551850bdba08fbfc420de5`. No force push or history rewrite
was used. Draft PR #1 was updated to the synchronized head.

On that exact head, Windows validation run #82 completed successfully,
including frontend, backend, and Studio service jobs. Dependency audit run #77
also completed successfully. This hosted result covers commit
`ebf701953be630f2be551850bdba08fbfc420de5`. The separate earlier
`create_blob` denial was not retried or cleared by this push approval.

## A2 canonical Unicode search, 2026-12-17

Source commit `dbaa38026cc8d8828d4d21076668b477b73f8c53` adds the pinned
`unicode-normalization` 0.1.25 dependency. Shared SQLite text search now
normalizes to NFC around Unicode lowercase conversion. Library folder filters
and archive-folder comparisons apply the same normalization while retaining
path-component boundaries. Tests cover composed/decomposed accents, mixed-case
query forms and similarly named sibling folders.

From `src-tauri`, `cargo fmt --all -- --check` passed.
`cargo test --locked --offline --all-targets` passed 197 library tests, with
eight optional diagnostics ignored, plus one MockRuntime event test. The suite
reported 119.24 seconds for the library tests. `cargo clippy --locked --offline
--all-targets` passed with six existing warnings and no new warning from this
change. `git diff --check` passed. Frontend and Studio-service sources were not
changed by this increment. The prior synchronized checkpoint
`3d9a7a71a1b08531c40e3ef67ba4c8182f0278d5` passed hosted Windows validation
#84 and Dependency audit #79. The A2 source and documentation were then
fast-forward synchronized at `e8d5c317b41126f7cf90d0d826cfe1883a704b0d`.
Windows validation #85 and Dependency audit #80 passed on that head.

## B12 X09 trophy template, 2026-12-17

Source commit `8f914ddac0a51a13e7962be1b406ad8f9ce6668c` adds a bounded local
CPU trophy-cup generator with adjustable base, stem, cup and wall dimensions.
It generates one closed tapered cup-and-base mesh and exports STL or 3MF. The
fit report includes opening and wall dimensions and discloses that handles and
engraving are absent.

From `studio-service`, the focused command
`.venv\Scripts\python.exe -m pytest tests/test_trophy.py tests/test_service.py -q -k 'trophy or print_gallery_exposes_versioned_schemas' --basetemp=..\artifacts\validation\pytest-x09-focused`
passed 3 tests, with 52 deselected. It checks bounds, cancellation cleanup,
closed STL/3MF edge topology, the template schema and the fit report. The full
command
`.venv\Scripts\python.exe -m pytest -q --basetemp=..\artifacts\validation\pytest-x09-full`
passed 102 tests in 140.97 seconds. Python byte-compilation and
`git diff --check` passed. Windows validation #85 and Dependency audit #80
passed on the prior synchronized head
`e8d5c317b41126f7cf90d0d826cfe1883a704b0d`. The X09 increment still needs
hosted checks. Slicer compatibility, strength and physical acceptance remain
open.

## A2 full Unicode case-folded search, 2026-12-17

Source commit `c631ec6443f589a6d31e506830bf226254416d1c` adds pinned
`icu_casemap` 2.4.0. ICU4X supplies default full, locale-independent case
folding from Unicode 18 data. The shared search normalizer canonicalizes to
NFC, folds, then canonicalizes again. ASCII input keeps a direct lowercase
path. Tests cover `Straße`/`STRASSE`, final and ordinary Greek sigma, the `ﬃ`
ligature, default dotted-I behavior, and SQLite-backed search for an expanding
fold.

From `src-tauri`, `cargo test --lib full_unicode` passed 2 focused tests.
`cargo fmt --all -- --check` passed after formatting. The complete
`cargo test --locked --offline --all-targets` run passed 199 library tests,
with eight optional diagnostics ignored, plus one MockRuntime event test. The
library tests took 112.84 seconds. `cargo clippy --locked --offline
--all-targets` passed with the same six existing warnings. The locked Windows
`cargo build --locked --offline --release` completed successfully in 2 minutes
22 seconds. This increment did not change frontend or Studio service code, so
their suites were not rerun. Locale-specific Turkic behavior, large-catalog
performance and search runtime acceptance remain open.

## Cargo build storage review and cleanup, 2026-12-18

Initial recursive measurement of `src-tauri/target` found 19.02 GiB. The
`debug` profile used 16.52 GiB, including 13.43 GiB in `debug/build` and 2.85
GiB in `debug/incremental`; `debug/build/modelvault` alone used 8.41 GiB across
multiple fingerprints. The `release` profile used 2.50 GiB, including 2.24
GiB in `release/build`. `deps`, `bundle`, and temporary output were absent or
negligible at the initial scan. There was one Cargo target directory and no
`CARGO_TARGET_DIR` override.

With Cargo, rustc and project test processes checked idle, Cargo's
`clean --profile dev --dry-run` estimated 16,522 files and 16.5 GiB. The
approved-workspace guarded `cargo clean --profile dev` removed only generated
dev-profile output. `target` decreased from 19.02 GiB to 2.50 GiB. Available C:
space increased from 20.82 GiB to 37.38 GiB, recovering 16.56 GiB. The release
executable and isolated preview SHA-256 values were checked before and after
cleanup and remained intact. Source, installed packages, recovery bundle, Git
history and artifacts outside Cargo's debug profile were not targeted.

Routine locked all-target tests ran with process-local `debug=0` and
`incremental=false` profile overrides. The full-debug wrapper path retains
`debug=2` and incremental compilation. It was exercised with formatting only,
not a full-symbol compilation.
After tests and Clippy, the debug profile measured 2.13 GiB: 2.07 GiB under
`debug/build`, no incremental directory, and the remainder in executable and
dependency outputs. The release profile measured 2.50 GiB: 2.24 GiB under
`release/build`, with no incremental directory. The current combined target is
about 4.62 GiB, below the configurable 10 GiB target and 15 GiB cleanup-review
threshold. Routine build and test took longer than the previous cache-rich
build, so cleanup is threshold-driven and does not run after every Cargo
command. `npm.cmd run cargo:fmt` passed through the wrapper. A forced threshold
run, `npm.cmd run cargo:fmt -- -TargetGiB 1 -CleanupReviewGiB 2`, confirmed
the wrapper skips cleaning when protected/release output alone remains above
the review threshold. It reported the 2.50 GiB release profile, preserved the
4.62 GiB target unchanged, and completed formatting. A full-debug formatting
invocation also passed. The Rust suite passed 199 library tests, with eight
optional diagnostics ignored, and one MockRuntime event test. The optimized
locked Windows executable build passed. Clippy passed with six existing
warnings. The installer artifacts are outside Cargo's target directory and
remain preserved.

The workspace also contains a 12,324,864-byte MSI and a 9,118,050-byte NSIS
installer dated 2026-12-15. Their source commit is not established. Both report
`NotSigned`, and neither package was installed or tested. They are not evidence
of a successful current-source installation gate.

## A2 scheduled retries resume saved scan work, 2026-12-18

Source/test commit `ce8374a` adds migration 030, which backfills durable
scheduler-origin markers from active scheduled jobs. Future scheduled jobs retain that marker after the per-run marker is
cleared. When a bounded retry becomes due, it selects the latest eligible
interrupted, partial or failed scheduled job with saved work for the enabled
source, and resumes that queue under the same job ID. Manual scans are not
eligible. Regression coverage checks newest-job selection, source isolation,
completed and empty-work exclusion, startup recovery and preserved retry state.
Terminal scans, removed schedules, and pruned queues release durable markers.

Validation completed:

- `npm.cmd test -- --reporter=dot`: 144 tests across 41 files passed.
- `npm.cmd run build`: passed with existing OpenCascade externalization and
  large-chunk warnings.
- `npm.cmd run check:ipc`: passed (173 registered commands, 207 literal and
  26 typed-helper payloads, zero unresolved dynamic calls).
- `npm.cmd run cargo:test`: 207 unit tests passed, eight optional diagnostics
  ignored, and one MockRuntime event test passed.
- `npm.cmd run cargo:check` and `npm.cmd run cargo:fmt`: passed.
- `npm.cmd run cargo:clippy`: passed with six existing warnings.

These checks validate queue selection and migration/reopen behavior. They do
not simulate a scheduler-thread restart during a live filesystem scan or prove
network-share recovery. A current-source Tauri no-bundle build and installer
generation remain open for the A4 release gate; the already-protected prior
executable and isolated preview were not overwritten during this A2 increment.

## A2 scheduled-retry queue retention, 2026-12-18

Source commit `337dbf5` protects old scheduled scan queues with pending work
from the bounded scan-history prune. The regression confirms ordinary old
manual queue work is still pruned and the four newest queues are retained.

- `npm.cmd run cargo:test`: 208 passed, 0 failed, 8 optional diagnostics
  ignored, plus one MockRuntime event test.
- `npm.cmd run cargo:check`: passed.
- `npm.cmd run cargo:fmt`: passed.
- `npm.cmd run cargo:clippy`: passed with six existing warnings.
- Cargo target before and after validation: 7.48 GiB; no cleanup was needed.

This Rust-only change did not rerun Vitest, the frontend build, or a Tauri
no-bundle build. Windows validation and Dependency audit #92/#87 passed on the
previous synchronized head `4a474292854a6b814f14e15017de8870638d1c78`. The
current branch head `fb8e67d1d8b775449f91c3d33c9170d086753adf` was published.
Windows validation #93 and Dependency audit #88 passed for that head.

## A4 committed-source Windows no-bundle build, 2026-12-18

`npm.cmd run tauri -- build --no-bundle` passed from committed snapshot
`2a2819e6ea899db6538b28aa639e39a3c7656604`. The build used a clean Git source
snapshot, excluded pending uncommitted Studio edits, and reused the existing
Cargo target directory. The production frontend build passed with existing
OpenCascade externalization and large-chunk warnings; optimized Windows Rust
release compilation passed.

The unsigned v1.2.0 executable is 24,799,744 bytes with SHA-256
`89ED7FA22CEA366A4A6808CD4381063B635992B63DE5754D6BA2EFBF785D3723`. The
checksum-verified isolated preview is
`artifacts/preview/ModelVault-Preview-1.2.0-StageA-source-2a2819e.exe`. The
previous 24,686,592-byte executable remains preserved with SHA-256
`7917EDAE288183B7FFF314EEF96DE3521D65C13A613A982F34A04C2A9C5F5EA8`.

Cargo target usage before and after the build was 7.48 GiB: debug 4.65 GiB,
release 2.83 GiB, debug/build 4.32 GiB, release/build 2.58 GiB and debug
incremental 0.27 GiB. This is below the 10 GiB target; no cleanup ran. The
no-bundle build generated no MSI or NSIS installer. WiX and NSIS tools are not
available in this environment. Interactive launch, clean installation,
upgrade/rollback, WebView2 runtime and signing remain open.

## A2 bounded scan-history maintenance, 2026-12-18

The scan-start transaction now prunes scan activity outside the newest 100
jobs. Active jobs and any job with saved `scan_work_items` are excluded from
pruning, so interrupted and scheduled recovery queues remain available. Old
`scan_errors` rows are deleted before their eligible parent job rows to honor
the existing foreign key. A focused regression verifies recent diagnostics,
active-job history, scheduled origin and recoverable work survive while old
terminal rows and their diagnostics are removed.

The focused regression passed. `npm.cmd run cargo:test` passed 209 locked
offline Rust unit tests, with eight optional diagnostics ignored, plus one
MockRuntime event test. `npm.cmd run cargo:check`, `npm.cmd run cargo:fmt`, and
`npm.cmd run cargo:clippy` passed; Clippy reported six existing warnings. The
threshold-aware validation wrapper measured Cargo target usage at 7.48 GiB
before and after these checks, below the 10 GiB target; no cleanup ran. The
frontend and committed-source Tauri build predate this Rust-only increment.

## A2 source-removal and artifact-discovery follow-up, 2026-12-18

Removing a source now clears its persisted scan-work queue and automatic
scheduled-resume marker in the same transaction as source removal. It retains
job/error history, indexed locations, and original model files. Removal is
rejected during an active scan. The focused regression verifies cleanup,
source isolation, retained history and locations, and rollback on rejection.

Vitest initially discovered duplicate tests from the isolated generated
`artifacts/validation/` source snapshot (288 tests across 82 files). The
configuration now adds `**/artifacts/**` to Vitest's default excludes. The
repeat run passed 144 tests across 41 files. The current locked offline Rust
suite passed 210 tests, with eight optional diagnostics ignored, plus one
MockRuntime event test. Cargo check, formatting, and Clippy passed with six
existing warnings. The frontend production build, IPC/CSP checks, and STEP/IGES
CAD smoke test passed. The committed-source Tauri build predates these source
changes.

Cargo metadata and manifest discovery found two repository Cargo manifests
and one active Cargo target directory, `src-tauri/target`, at 7.48 GiB. Its
current profile totals are debug 4.65 GiB and release 2.83 GiB; debug/build is
4.32 GiB, release/build 2.58 GiB, and debug/incremental 0.27 GiB. The remaining
reported deps, bundle, examples and temporary directories are below 0.01 GiB
at two-decimal precision. This is below the 10 GiB target, so cleanup did not
run and no additional disk space was reclaimed. The earlier approved
profile-scoped cleanup recovered 16.56 GiB. The cleanup guard now hashes every
file under `artifacts/preview/`, `artifacts/baselines/`, Cargo release bundles,
and named installer packages under `artifacts/`; this protects versioned
isolated previews as well as generic preview names.

The Cargo cleanup guard fails closed if a Cargo/Rust/Tauri build or a Windows
compiler process is active. Synthetic checks passed for Cargo, rustc, MSVC
`cl.exe`, and unrelated Node/Python processes. The local PowerShell CIM process
inventory is unavailable, so the guard uses the supported `Get-Process`
interface and reports only process names and IDs. The live process inventory,
PowerShell parser check, and `npm.cmd run cargo:fmt` passed after this change.
The 7.48 GiB target remains below the 10 GiB goal, so cleanup did not run; the
earlier 16.56 GiB profile-scoped cleanup is the only measured cleanup.

## A2 portable relationship metadata, 2026-12-18

Portable JSON now exports companion filenames/labels and model-version target
paths/labels. Preview remains read-only. Apply updates labels only for
same-owner companion links already present in the destination catalog and
restores version links only when both models resolve unambiguously. Missing
relationship targets contribute to the reported missing count. Self-links,
duplicate resolved targets, and ambiguous companion filenames are rejected
inside the transactional import. No files are copied and no imported arbitrary
companion path is stored. Existing JSON without the optional fields remains
compatible. Custom thumbnails and physical companion-file transfer remain
outside the portable format; full catalog backups retain the relationship
rows.

The portable import/export tests passed 8/8 after the final ambiguity case.
The latest complete Rust run passed 213 tests with eight optional diagnostics
ignored, plus one MockRuntime event test. Cargo check, formatting, and Clippy
passed with six existing warnings. Frontend tests passed 144 tests across 41
files; the production build and IPC/CSP checks passed. Cargo usage was 7.48 GiB
before and after validation; no cleanup was needed.

## A2 abrupt scan-process termination, 2026-12-18

The regression launches the current Rust test executable as a child with an
isolated synthetic catalog. A test-only checkpoint signals after a directory's
discovered file batch commits to SQLite. The parent kills the child, reopens
the catalog with production startup initialization, verifies the job is
interrupted and the pending file queue survived, then resumes scanning and
checks the model was indexed and the queue cleared.

The focused test passed 1/1 in 1.87 seconds. The complete locked offline Rust
suite then passed 214 tests with eight optional diagnostics ignored, plus one
MockRuntime event test. Cargo target usage measured 7.48 GiB both before and
after; no cleanup was triggered. This does not verify abrupt power loss,
corruption inside an open SQLite transaction, or network-filesystem failure.

## A2 portable custom-thumbnail metadata, 2026-12-18

Portable records encode custom PNG/JPEG thumbnails as Base64. Export rejects
signature/MIME mismatches, images over 4 MiB, and aggregate thumbnail bytes
over 24 MiB. Import rejects oversized encoded fields before decoding, validates
decoded bytes and the aggregate total before starting a transaction, and only
replaces a thumbnail for a catalog path that resolves. An absent field leaves
the destination thumbnail unchanged. Preview is read-only.

The focused portable suite passed 9/9. It verifies export/import image-byte
round trip, preview preservation, legacy JSON, bad encoding, MIME mismatch,
per-image and aggregate size limits, and existing relationship checks. The
complete locked offline Rust suite passed 215 tests, eight optional diagnostics
ignored, plus one MockRuntime event test. `npm.cmd test -- --reporter=dot`
passed 144 tests across 41 files. `npm.cmd run build` passed with existing
OpenCascade externalization and chunk-size warnings. Cargo check, formatting and
Clippy passed; Clippy reports the same six existing warnings. Rust target
usage was 7.48 GiB before and after validation, so no cleanup ran.

## A2 structured portable import result, 2026-12-18

The follow-up structured import result reports matched and missing references, thumbnail updates, existing companion-label updates, and resolvable version links. Preview and apply use the same resolution/count logic; preview remains read-only. The focused portable suite passed 9/9, including exact result counts for relationship and thumbnail records and preview/apply count parity. The full locked Rust suite passed 215 tests, with eight opt-in diagnostics ignored, plus one MockRuntime event test. `npm.cmd test -- --reporter=dot` passed 144 tests across 41 files; `npm.cmd run build` passed with existing OpenCascade and chunk-size warnings. Cargo check, Clippy, and `cargo fmt --check` passed; Clippy reported six existing warnings. Cargo target usage was 7.48 GiB before and after validation, so cleanup did not run. A Windows Tauri build was not rerun for this command/UI response change; no installer was generated.

## A2 AMF content invalidation and resume coverage, 2026-12-18

Scanner geometry identity now has a single supported-format predicate and 64 MiB bound shared by content invalidation, interrupted resume, and normal cache hashing. This includes AMF, which the geometry analyzer already accepted but the scanner previously omitted. Three same-size/same-timestamp regressions verify reconnection after unavailability, normal cache invalidation, and interrupted-scan resume; a format-boundary test covers STL/OBJ/PLY/OFF/3MF/AMF and rejects unrelated formats. The full locked Rust suite passed 216 tests, with eight opt-in diagnostics ignored, plus one MockRuntime event test. `npm.cmd run cargo:check`, `npm.cmd run cargo:clippy`, and `cargo fmt --check` passed. Clippy reported six existing warnings. Cargo target usage measured 7.48 GiB before and after test/check/clippy runs, below the 10 GiB goal; cleanup did not run. Frontend tests/build and Tauri packaging were not rerun because this increment changes Rust scanner code only.

## A2 OFF polygon parsing and coordinate bounds, 2026-12-18

The OFF parser now rejects coordinates that are finite in JavaScript but overflow Float32 storage. A new concave L-polygon fixture checks the triangulated area is exactly the polygon area rather than filling its notch. `npm.cmd test -- src/Formats.test.ts --reporter=dot` passed 2/2; the full `npm.cmd test -- --reporter=dot` suite passed 146 tests across 42 files. `npm.cmd run build` passed with the existing OpenCascade externalization and large-chunk warnings. No Rust or IPC implementation changed in this increment.
