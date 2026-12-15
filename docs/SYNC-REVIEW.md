# Synchronization review

The GitHub development branch was observed at `
beb21ca0ded1e99951225e97080851b2c167c492
` on 2026-12-15.
The local branch is `codex/meshory-development`. The reviewed range is
`
beb21ca0ded1e99951225e97080851b2c167c492
..
55c7dd5cb6fdea4a36b1e1f6b3babe89dbb902ab
` (
62
 commits).
This inventory includes paths touched anywhere in the range, including deletions.
The commit adding this review document is also outgoing. Refresh the range and
inventory before any later publication.

## Review required

A previous automatic review denied an upload of implementation audit documentation.
No upload or push was attempted in this session. The outgoing history includes
development documentation and source changes. Review the complete outgoing history,
especially the implementation audit and progress documents, for credentials, private
paths, infrastructure details and confidential material. The prior denial remains
in force until the applicable security review permits publication. Do not retry
through another transport or rewrite history to evade the decision.

An automated scan of added lines across the range found no matches for the checked
private-key headers, common GitHub/AWS token formats, user home paths or RFC1918
addresses. Pattern scanning cannot establish that all content is public-safe.
A reviewer must inspect the actual changes and any prior denied content. If the
security control still blocks synchronization, request its specific review and
keep the commits local.

## Outgoing file inventory

- `.github/workflows/dependency-review.yml`
- `.github/workflows/publish-candidate.yml`
- `.github/workflows/windows-validation.yml`
- `.gitignore`
- `docs/advanced-duplicates.md`
- `docs/AI-STUDIO-ARCHITECTURE.md`
- `docs/AI-STUDIO-REQUIREMENTS.md`
- `docs/archive-cache.md`
- `docs/deployment.md`
- `docs/FEATURE-INVENTORY.md`
- `docs/file-organization.md`
- `docs/IMPLEMENTATION-AUDIT.md`
- `docs/MASTER-ROADMAP.md`
- `docs/model-sidecars.md`
- `docs/PROGRESS.md`
- `docs/RELEASE-CHECKLIST.md`
- `docs/studio-service.md`
- `docs/TEMPLATE-CATALOG.md`
- `docs/validation-plan.md`
- `package-lock.json`
- `package.json`
- `scripts/benchmark_catalog.mjs`
- `scripts/benchmark_catalog.py`
- `scripts/Build-Windows.ps1`
- `scripts/check-cad-engine.cjs`
- `scripts/check-ipc-arguments.mjs`
- `scripts/check-ipc.mjs`
- `scripts/New-Icon.ps1`
- `scripts/Studio-Service.ps1`
- `scripts/studio-service.sh`
- `src-tauri/build.rs`
- `src-tauri/capabilities/main.json`
- `src-tauri/Cargo.lock`
- `src-tauri/Cargo.toml`
- `src-tauri/icons/icon.ico`
- `src-tauri/icons/source.png`
- `src-tauri/migrations/022_geometry_content_hash.sql`
- `src-tauri/migrations/023_archive_content_hash.sql`
- `src-tauri/migrations/024_copy_journal.sql`
- `src-tauri/migrations/025_studio_provenance.sql`
- `src-tauri/src/archive_catalog.rs`
- `src-tauri/src/archive_duplicates.rs`
- `src-tauri/src/archives.rs`
- `src-tauri/src/auto_backup.rs`
- `src-tauri/src/background.rs`
- `src-tauri/src/cache.rs`
- `src-tauri/src/duplicate_review.rs`
- `src-tauri/src/duplicates.rs`
- `src-tauri/src/file_operations.rs`
- `src-tauri/src/file_operations/copy.rs`
- `src-tauri/src/file_safety.rs`
- `src-tauri/src/geometry_analysis.rs`
- `src-tauri/src/lib.rs`
- `src-tauri/src/local_ai.rs`
- `src-tauri/src/main.rs`
- `src-tauri/src/model_sets.rs`
- `src-tauri/src/monitor.rs`
- `src-tauri/src/organization.rs`
- `src-tauri/src/portability.rs`
- `src-tauri/src/power.rs`
- `src-tauri/src/preview.rs`
- `src-tauri/src/print_details.rs`
- `src-tauri/src/printing.rs`
- `src-tauri/src/relocation.rs`
- `src-tauri/src/scanner.rs`
- `src-tauri/src/scheduler.rs`
- `src-tauri/src/studio.rs`
- `src-tauri/src/thumbnail_jobs.rs`
- `src-tauri/src/updates.rs`
- `src/Advanced.tsx`
- `src/ArchivePreview.tsx`
- `src/BackgroundThumbnails.tsx`
- `src/FbxResources.test.ts`
- `src/FbxResources.ts`
- `src/FileOrganizationPlanner.tsx`
- `src/Formats.ts`
- `src/GeometryAnalysis.worker.ts`
- `src/GeometryAnalysisClient.test.ts`
- `src/GeometryAnalysisClient.ts`
- `src/GeometryDuplicates.tsx`
- `src/GeometryFingerprint.test.ts`
- `src/GeometryFingerprint.ts`
- `src/GeometrySourceHash.test.ts`
- `src/GeometrySourceHash.ts`
- `src/GltfLoader.test.ts`
- `src/GltfResources.test.ts`
- `src/GltfResources.ts`
- `src/Library.tsx`
- `src/main.tsx`
- `src/ObjMaterials.test.ts`
- `src/ObjMaterials.ts`
- `src/Organization.tsx`
- `src/Preview.tsx`
- `src/Safe3mf.ts`
- `src/StudioLineage.tsx`
- `src/StudioWorkspace.test.tsx`
- `src/StudioWorkspace.tsx`
- `src/ThreeMfLoader.test.ts`
- `src/ThumbnailCacheKey.test.ts`
- `src/ThumbnailCacheKey.ts`
- `src/ThumbnailGeometry.ts`
- `studio-service/meshory/__init__.py`
- `studio-service/meshory/api.py`
- `studio-service/meshory/generation.py`
- `studio-service/meshory/mesh_edit.py`
- `studio-service/meshory/mesh.py`
- `studio-service/meshory/print_3mf.py`
- `studio-service/meshory/print_checks.py`
- `studio-service/meshory/print_primitives.py`
- `studio-service/meshory/queue.py`
- `studio-service/meshory/triposr_runner.py`
- `studio-service/meshory/workflows.py`
- `studio-service/pyproject.toml`
- `studio-service/tests/test_service.py`
- `studio-service/uv.lock`
- `vite.config.ts`
- `docs/SYNC-REVIEW.md` (this review)
