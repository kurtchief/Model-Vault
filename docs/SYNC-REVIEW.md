# GitHub synchronization review

## Branch state

The intended destination is kurtchief/Model-Vault, branch
codex/meshory-development. The latest source commit is
`937e3ba` (`fix: validate portable metadata paths and writes`), following
`d337359` (`test: cover print accounting and slicer launch`),
`010fd75` (`test: cover schedule retry reset`), `3ea98c9`
(`test: cover offline library reconnect`), and `3ecfb25`
(`fix: retry failed scheduled scans`). The prior docs checkpoint is `68e02a0`.
The locally cached remote-tracking
branch is at `beb21ca0ded1e99951225e97080851b2c167c492`. They diverged after
common ancestor `68d3c6b9f50387d337cfd35bb4efc84e4cd0e160`. The source commit
range begins at `fb569ba55b059d6bfc9f97ac905bb25521effe9b`. The current local
branch has 149 commits unavailable on the remote branch, and the remote branch
has three commits unavailable locally. This documentation checkpoint will
bring the local-only count to 150. The complete local-side change inventory
from that ancestor contains 144 repository paths.
A read-only GitHub comparison
previously confirmed the remote branch head, and a local read-only
`git ls-remote` request could not resolve github.com. No merge, rebase, or
remote write was attempted. The local development branch has no configured
upstream, so these counts use the cached `origin/codex/meshory-development`
reference and are not a fresh remote status check.

This review snapshot covers retry implementation `3ecfb25`, reconnect test
`3ea98c9`, schedule-reset test `010fd75`, print accounting and slicer tests
`d337359`, portable metadata path/write fix `937e3ba`, current validation,
this documentation checkpoint, and the 144-path local change inventory. The
local-only range is
`68d3c6b9f50387d337cfd35bb4efc84e4cd0e160..HEAD`, with 150 commits after this
checkpoint is committed. The remote branch has three commits absent locally.
Both histories must be reconciled without rewriting either side before
publication can be considered.

## Publication status

A previous Auto-review denied a GitHub create_blob upload for
`docs/IMPLEMENTATION-AUDIT.md`. No remote write or push was attempted during
this continuation. The user's repository authorization is recorded, and this
review respects the existing security decision. The required action is manual
security review and explicit clearance of the sanitized audit document and
the complete 150-commit local range by an authorized repository/security
reviewer or Auto-review. The user's repository authorization does not clear
the prior denial by itself. After clearance, inspect and integrate the three
remote-only commits through a non-rewriting history integration before any
push. Do not use an alternate upload route or retry the denied operation.

A targeted scan of added lines from common ancestor `68d3c6b` through
implementation commit `3ecfb25`, test commits `3ea98c9`, `010fd75`, and
`d337359`, source commit `937e3ba`, and this documentation checkpoint found no
matches for
private-key headers, common GitHub, AWS or model API token formats, bearer
tokens, private IPv4 ranges, Windows or Unix user home paths, email addresses,
or credential-like assignments. The existing implementation audit was also checked for these
patterns. The source and documentation inventory is confined to this
repository. Pattern checks cannot establish that all content is public-safe,
so the blocked audit document and complete outgoing range remain subject to
security review. All commits remain local. The remote-tracking branch is still
`beb21ca0ded1e99951225e97080851b2c167c492`.

## Outgoing file inventory

- .github/workflows/dependency-review.yml
- .github/workflows/publish-candidate.yml
- .github/workflows/windows-validation.yml
- .gitignore
- docs/advanced-duplicates.md
- docs/AI-STUDIO-ARCHITECTURE.md
- docs/AI-STUDIO-REQUIREMENTS.md
- docs/archive-cache.md
- docs/deployment.md
- docs/FEATURE-INVENTORY.md
- docs/file-organization.md
- docs/IMPLEMENTATION-AUDIT.md
- docs/MASTER-ROADMAP.md
- docs/model-sidecars.md
- docs/PROGRESS.md
- docs/RELEASE-CHECKLIST.md
- docs/studio-api.md
- docs/studio-mcp.md
- docs/studio-service.md
- docs/SYNC-REVIEW.md
- docs/TEMPLATE-CATALOG.md
- docs/validation-plan.md
- package-lock.json
- package.json
- scripts/benchmark_archive_hash.py
- scripts/benchmark_catalog.mjs
- scripts/benchmark_catalog.py
- scripts/Build-Windows.ps1
- scripts/check-cad-engine.cjs
- scripts/check-ipc-arguments.mjs
- scripts/check-ipc.mjs
- scripts/New-Icon.ps1
- scripts/Studio-Service.ps1
- scripts/test_benchmark_archive_hash.py
- scripts/studio-service.sh
- src-tauri/build.rs
- src-tauri/capabilities/main.json
- src-tauri/Cargo.lock
- src-tauri/Cargo.toml
- src-tauri/icons/icon.ico
- src-tauri/icons/source.png
- src-tauri/migrations/022_geometry_content_hash.sql
- src-tauri/migrations/023_archive_content_hash.sql
- src-tauri/migrations/024_copy_journal.sql
- src-tauri/migrations/025_studio_provenance.sql
- src-tauri/migrations/026_scheduled_scan_retries.sql
- src-tauri/src/archive_catalog.rs
- src-tauri/src/archive_duplicates.rs
- src-tauri/src/archives.rs
- src-tauri/src/auto_backup.rs
- src-tauri/src/background.rs
- src-tauri/src/cache.rs
- src-tauri/src/duplicate_review.rs
- src-tauri/src/duplicates.rs
- src-tauri/src/file_operations.rs
- src-tauri/src/file_operations/copy.rs
- src-tauri/src/file_safety.rs
- src-tauri/src/geometry_analysis.rs
- src-tauri/src/lib.rs
- src-tauri/src/local_ai.rs
- src-tauri/src/main.rs
- src-tauri/src/model_sets.rs
- src-tauri/src/monitor.rs
- src-tauri/src/organization.rs
- src-tauri/src/portability.rs
- src-tauri/src/power.rs
- src-tauri/src/preview.rs
- src-tauri/src/print_details.rs
- src-tauri/src/printing.rs
- src-tauri/src/relocation.rs
- src-tauri/src/scanner.rs
- src-tauri/src/scheduler.rs
- src-tauri/src/studio.rs
- src-tauri/src/thumbnail_jobs.rs
- src-tauri/src/updates.rs
- src/Advanced.tsx
- src/ArchivePreview.tsx
- src/BackgroundThumbnails.tsx
- src/Duplicates.tsx
- src/FbxResources.test.ts
- src/FbxResources.ts
- src/FileOrganizationPlanner.tsx
- src/Formats.ts
- src/GeometryAnalysis.worker.ts
- src/GeometryAnalysisClient.test.ts
- src/GeometryAnalysisClient.ts
- src/GeometryDuplicates.tsx
- src/GeometryFingerprint.test.ts
- src/GeometryFingerprint.ts
- src/GeometrySourceHash.test.ts
- src/GeometrySourceHash.ts
- src/GltfLoader.test.ts
- src/GltfResources.test.ts
- src/GltfResources.ts
- src/Library.tsx
- src/main.tsx
- src/ObjMaterials.test.ts
- src/ObjMaterials.ts
- src/Organization.tsx
- src/Preview.tsx
- src/Safe3mf.ts
- src/StudioLineage.tsx
- src/StudioWorkspace.test.tsx
- src/StudioWorkspace.tsx
- src/ThreeMfLoader.test.ts
- src/ThumbnailCacheKey.test.ts
- src/ThumbnailCacheKey.ts
- src/ThumbnailDescription.test.ts
- src/ThumbnailDescription.ts
- src/ThumbnailGeometry.ts
- src/WorkflowEditor.test.ts
- src/WorkflowEditor.tsx
- studio-engines/rembg/pyproject.toml
- studio-engines/rembg/uv.lock
- studio-service/meshory/__init__.py
- studio-service/meshory/api.py
- studio-service/meshory/background_removal.py
- studio-service/meshory/comfy_image.py
- studio-service/meshory/cookie_cutter.py
- studio-service/meshory/decorative_insert.py
- studio-service/meshory/generation.py
- studio-service/meshory/image_tools.py
- studio-service/meshory/mcp_bridge.py
- studio-service/meshory/mesh_edit.py
- studio-service/meshory/mesh.py
- studio-service/meshory/nameplate.py
- studio-service/meshory/phone_stand.py
- studio-service/meshory/print_3mf.py
- studio-service/meshory/print_checks.py
- studio-service/meshory/print_gallery.py
- studio-service/meshory/print_primitives.py
- studio-service/meshory/queue.py
- studio-service/meshory/rembg_runner.py
- studio-service/meshory/segmentation.py
- studio-service/meshory/svg_extrude.py
- studio-service/meshory/textures.py
- studio-service/meshory/triposr_runner.py
- studio-service/meshory/workflows.py
- studio-service/pyproject.toml
- studio-service/tests/test_comfy_image.py
- studio-service/tests/test_mcp_bridge.py
- studio-service/tests/test_service.py
- studio-service/uv.lock
- vite.config.ts
