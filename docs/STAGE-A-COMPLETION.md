# Stage A functional completion register

**Scope lock.** This register is the finite functional checklist for the original
Model-Vault phases 1–10, subsequent v1.x requirements, the ten recovered v1.2
milestones, and Stage A requirements A1–A3 in `AGENTS.md`. It consolidates
overlapping statements into 19 acceptance packages; cross-references below map
the original requirements to those packages. A package is counted complete
when its functional behavior and deterministic automated acceptance criteria
are implemented. User-visible desktop, real network, installer/signing, and
representative-corpus acceptance are tracked separately and do not inflate the
functional count. No new feature ideas are added to this scope.

## Functional completion and release status

- **19 of 19 functional packages complete; zero original functional
  requirements outstanding.**
- The **Stage A functional completion gate is closed** by the user's explicit
  approval. Provisional baseline: commit
  `26e9dcee84b84681184d977c505b4601a525af21`, version `1.2.0`, protected by
  local ref `codex/model-vault-stage-a-provisional-1.2.0`; details and artifact
  checksums are in `STAGE-A-BASELINE.md`.
- The **Stage A production release acceptance gate remains open**. Manual
  installer use and upgrade/rollback, clean-profile WebView2, network-share,
  reparse-point, low-space, representative-corpus and signing/provider checks
  stay in the external checklist. Unperformed checks are not counted as pass.
- Stage B is authorized to resume. Existing Meshory source, tests,
  documentation, artifacts and commits are preserved.

## Functional requirement register

| ID | Original scope | Status | Acceptance criteria | Required implementation work | Automated tests | External validation | Priority | Completion evidence |
|---|---|---|---|---|---|---|---|---|
| A1-F01 | v1.2 exact hashes and duplicate identification | Complete | Exact byte hashes identify duplicates; stale results are rejected; hashing is bounded, cancellable, and review-only. | None. | Hash distinction, candidate paging, stale baseline, streamed cancellation and progress tests. | WebView2 event delivery; cold network throughput. | P1 | `src-tauri/src/duplicates.rs`; `docs/FEATURE-INVENTORY.md`; latest recorded Rust suite. |
| A1-F02 | v1.2 persistent versioned fingerprint schema | Complete | Versioned fingerprints and source-content identity migrate safely; changed source bytes invalidate old results. | None. | Migration/version selection, same-size/same-time replacement and save-time identity checks. | Upgrade through supported Windows runtime. | P1 | `geometry_analysis.rs`, `scanner.rs`, migrations 019/022; archive and geometry regressions. |
| A1-F03 | v1.2 transform-invariant, cross-format and tessellation-tolerant review | Complete | Translation, rotation and uniform scale positives remain candidates; mirrored, degenerate and unrelated fixtures are not auto-merged; equivalent supported formats can be compared. Similarity is explicitly heuristic. | None for the finite functional scope. Corpus-wide precision measurement remains external acceptance. | Transform, mirror, degenerate, regular/uneven retessellation, cross-format and hard-negative fixtures. | Measure false-positive/negative rates on an independently labeled, licensed corpus. | P1 | `GeometryFingerprint.ts`, `geometry_analysis.rs`; algorithm-3 fixtures and the 80% review threshold; no automatic merge path. |
| A1-F04 | v1.2 bounded background analysis, cancellation, progress and pacing | Complete | Work reports progress, pauses/cancels safely, records failures, and does not publish stale work. | None. | Worker lifecycle, cancellation/unmount, deadline, progress and stale-write regressions. | Live WebView2 responsiveness and tray/background runtime. | P1 | `GeometryAnalysisClient.ts`, worker and UI tests; validation plan. |
| A1-F05 | v1.2 archive-member duplicate review, decisions, recommendations and reversible metadata copy | Complete | Archive hashes are content-verified; recommendations cannot delete; decisions persist; metadata changes are reviewable and undoable. | None. | Archive mutation, bounds, decision persistence, conflicts, undo and later-edit protection. | Representative malformed/large archive runtime. | P1 | `archive_duplicates.rs`, `duplicate_review.rs`, migrations 020/021 and related tests. |
| A2-F01 | Original phases 1–2: desktop catalog, settings, sources, indexing and scan lifecycle | Complete | Fresh/upgrade catalogs, paged indexing, schedules, cancellation, partial/offline handling, reconnect and interrupted-work recovery preserve prior records and original files. | None in the finite functional scope. A blocked operating-system read cannot be interrupted; this is recorded as an external platform limit. | Migration, startup recovery, scheduled retry, offline/reconnect, permission failure and child-process interruption tests. | Clean Windows profile, real UNC outage/ACL and WebView2 behavior. | P1 | `scanner.rs`, `scheduler.rs`, `monitor.rs`, migrations 001–030; 216-test recorded Rust run. |
| A2-F02 | Original phase 5: archive indexing, safe extraction and content cache | Complete | Same-size/same-time content changes invalidate member hashes, archive metadata, thumbnails and retries; interrupted processing publishes no partial cache; extraction enforces traversal/resource bounds. | None. | Changed bytes/members, stale metadata, cancellation, interruption, unavailable roots and large synthetic archives. | Real 7-Zip behavior and cold network archive performance. | P0 | `archives.rs`, `archive_catalog.rs`; same-metadata regressions and validation entries through 2026-12-18. |
| A2-F03 | Original phases 3 and 6: interactive preview and declared format support | Complete | Advertised STL, OBJ, PLY, 3MF, AMF, GLB/glTF, FBX, OFF, STEP/STP and IGES/IGS previews are bounded; supported companion paths are contained and source-verified; unsupported data fails clearly. | None. | Parser, malformed input, path traversal, package bounds, sidecar mutation and STEP/IGES smoke tests. | WebView2 rendering, representative format corpus and memory/runtime behavior. | P1 | `src/Formats.ts`, `src-tauri/src/preview.rs`, parser and format tests; latest recorded CAD smoke checks. |
| A2-F04 | Original phases 3, 6 and 9: background thumbnails, sidecars and content-bound caching | Complete | Bounded workers generate for self-contained supported inputs. Sidecar-dependent worker cases are explicitly typed as deferred, do not count as failures, and remain available through the visible companion-aware preview path. Primary and sidecar byte changes do not reuse stale visible thumbnails. | None for the original behavior. Faster background rendering with sidecars is an optional improvement, not a missing user-visible feature. | Self-contained worker formats; OBJ/MTL typed deferral; no failure-count inflation; visible OBJ/glTF/GLB/FBX companion loading; same-length changed-sidecar cache identity and stale-write rejection. | WebView2 worker/OffscreenCanvas behavior and large/network-backed sidecars. | P1 | `BackgroundThumbnails.tsx`, `ThumbnailRenderPolicy.ts`, `ObjWorker.test.ts`, `FilesystemObjThumbnail.test.ts`, `ModelContentFingerprint.test.ts`, and mounted deferred-OBJ regression; `FEATURE-INVENTORY.md` records the explicit worker/visible-preview boundary. |
| A2-F05 | Original phase 4: collections, tags, favorites, search, saved filters, batch edits and semantic metadata | Complete | Search is shared and Unicode-normalized; batch changes validate all targets and commit atomically; semantic results exclude stale/corrupt vectors and respect provider consent. | None. | Unicode/case-folding, batch rollback, provider cancellation/errors, vector invalidation and consent tests. | Disk-backed 10k–500k catalog timing and live provider behavior. | P1 | `organization.rs`, `local_ai.rs`, `portability.rs`; full Unicode and semantic-index regressions. |
| A2-F06 | Original phase 8: backups, retention, restore and portable metadata | Complete | Retention preserves designated recovery copies; invalid/failed first restore preserves its staged backup and prior data; preview is read-only and apply is transactional. | None. | Restore failure injection, schema upgrade, retention, rollback, portability path and import preview/apply tests. | Actual power loss, full-volume restore and manual recovery on Windows. | P0 | `auto_backup.rs`, `portability.rs`; first-install interrupted-restore and relationship-preservation tests. |
| A2-F07 | Original phases 5 and 8: conservative relocation/reconnect and reviewed metadata merge/undo | Complete | Relocation matches content identity and source state; reconnect validates bytes and containment; metadata merge is reversible and refuses to overwrite later edits. | None. | Identity/source eligibility, unavailable reconnect, merge persistence, undo and competing-edit protection. | Real network outages and extended filesystem race acceptance. | P0 | `relocation.rs`, `duplicate_review.rs`; focused regressions and feature inventory. |
| A2-F08 | Original phase 7: printing profiles, spool accounting, history and slicer launch | Complete | Profiles/history remain attached to assets; corrections update spool balances transactionally; slicer paths are passed as one argument without shell interpolation. | None. | Multi-spool correction/rollback and executable/path validation tests. | Representative Windows slicers and printer workflows. | P1 | `printing.rs`, `print_details.rs`; Rust tests in the validation record. |
| A2-F09 | Original phase 8: companion files, model versions, custom thumbnails and metadata interchange | Complete | Links are owner-scoped; unlink never deletes source files; version edges validate and restore; imported thumbnails are bounded and validated. | None. Physical companion-byte transfer is outside the documented portable format and remains an explicit limitation. | Ownership, unlink preservation, relationship validation/cascade, legacy import, size limits and transaction tests. | Desktop relationship editing and representative import/export workflow. | P1 | `portability.rs`, `Library.tsx`, migrations and latest portable-import tests. |
| A2-F10 | Original phase 9: tray, startup, pause/resume, schedules and activity center | Complete | Tray close/reopen/exit, startup visibility, persisted pause state, bounded scheduled retry and active/recent activity reporting are implemented. | None. | Scheduler and persisted pause state tests; active activity history visibility tests. | Actual Windows tray/startup behavior, timed pause/resume and sign-in runtime. | P2 | `background.rs`, `scheduler.rs`, `StartupSettings.tsx`, `BackgroundSettings.tsx`; source and UI tests. |
| A3-F01 | v1.9 safe organization: read-only plans, naming/folder rules, project grouping and conflict review | Complete | Preview plans do not mutate; rules resolve within the selected destination; conflicts are explicit and project grouping is optional. | None. | Plan read-only, rule validation, collision and destination containment tests. | Disposable library UI review and junction/reparse-point fixture. | P0 | `file_operations.rs`, `FileOrganizationPlanner.tsx`, migration 024; file-operation tests. |
| A3-F02 | v1.9: copy-only consolidation with explicit approval and verified cross-volume content | Complete | Nothing is removed during planning; execution requires approval; content is rechecked before catalog publication; originals remain unchanged. | None. | Synthetic cross-volume copy, cancellation, source mutation, competing writer, partial output and checksum tests. | Mapped-share outages, actual ACL denial and real disk-full conditions. | P0 | `file_operations/copy.rs`; recorded 16 MiB disposable copy/recovery test and local race regressions. |
| A3-F03 | v1.9: durable operation journal, interrupted recovery and confirmed undo | Complete | Every nonterminal plan remains discoverable; recovery is restart-safe; changed bytes are retained for review; undo never deletes an unverified replacement. | None. | Persistent-catalog reopen, interruption at journal phases, recovery-path tampering and competing destination tests. | Power-loss and reparse-point behavior on a permissive Windows test host. | P0 | `file_operations/copy.rs`, migrations 024/028; recovery and journal-retention regressions. |
| A3-F04 | v1.9: asset identity/metadata preservation and conservative conflicts | Complete | Catalog identity and metadata survive copy, review, retry and undo; no silent overwrite or automatic deletion occurs. | None. | Collision, stale source/destination, concurrent catalog edit, rollback and relationship preservation tests. | Large disposable library and mapped-storage acceptance. | P0 | File-operation and migration tests; product flow requires explicit confirmation. |

## Crosswalk to original phases and v1.2 milestones

This crosswalk prevents double counting; each source requirement maps to one or
more packages above, while the package denominator remains fixed at 19.

| Original requirement | Register IDs |
|---|---|
| Phase 1 — desktop/catalog foundation | A2-F01 |
| Phase 2 — scanning/indexing | A2-F01, A2-F10 |
| Phase 3 — gallery/preview | A2-F03, A2-F04 |
| Phase 4 — organization/search | A2-F05 |
| Phase 5 — duplicates/archive handling | A1-F01, A1-F03, A1-F05, A2-F02 |
| Phase 6 — CAD/format support | A2-F03, A2-F04 |
| Phase 7 — printing | A2-F08 |
| Phase 8 — metadata/backup/semantic tools | A2-F05, A2-F06, A2-F09 |
| Phase 9 — hardening/background services | A2-F01, A2-F04, A2-F10 |
| Phase 10 — deployment/update foundation | A4 external acceptance; no missing user-facing function is counted in this register |
| v1.2 persistent versioned geometry fingerprint schema | A1-F02 |
| v1.2 invariant triangle candidate fingerprints and worker foundation | A1-F03, A1-F04 |
| v1.2 cross-format geometry analysis and candidate browsing | A1-F03 |
| v1.2 bounded reference-model similarity scoring | A1-F03 |
| v1.2 archive member hashes and indexed folder comparison | A1-F05, A2-F02 |
| v1.2 side-by-side duplicate review | A1-F05 |
| v1.2 explainable keeper recommendations and package safeguards | A1-F05 |
| v1.2 persistent duplicate decisions and reversible metadata copy | A1-F05 |
| v1.2 geometry diagnostics, failures, pause and coordinated pace | A1-F04 |
| v1.2 integration/migrations and 1.2.0 candidate | A1-F02, A1-F04; release acceptance in A4 |

## Defects, refinements, performance and external acceptance

These items are not counted as missing functional requirements unless new
evidence shows that the specified behavior itself is absent or incorrect.

### Known defects

- No unresolved critical security or data-integrity defect is currently
  recorded. The latest cache invalidation and OFF parsing regressions are
  covered by commits `bd3ad4b` and `0adecb4` respectively.
- Reopen this section only for a reproduced correctness or security failure;
  do not repeat an unchanged audit.

### Optional future-development backlog

- Broader model identity review affordances beyond the original manual review
  requirements.
- Use validated filesystem/archive sidecars inside background thumbnail workers
  where safe, rather than deferring to the visible companion-aware path. This
  reduces visible work but is an optional optimization.
- Portable transfer of companion file bytes (portable metadata currently
  carries safe labels/relationships and bounded custom thumbnails only).
- New format engines, new background-renderer codecs, or new user workflows
  not present in the original phase/v1.x/Stage A scope.

### Performance work (not missing functionality)

- Representative cold-cache/network throughput and large-library benchmarks.
- Optimize repeated archive reads only when measured results show a material
  regression; the current content hash trades extra reads for correctness.
- Keep Cargo output within the documented 10 GiB target; review above 15 GiB.

### External acceptance and release gates

Track these in `EXTERNAL-ACCEPTANCE-CHECKLIST.md` and `RELEASE-CHECKLIST.md`;
they do not change the 19/19 function count:

- WebView2, Windows startup/tray, clean profile launch and isolated preview.
- Real mapped-share offline/reconnect, ACL, junction/reparse-point, cold
  network and full-volume validation.
- Independently labeled geometry corpus precision measurements.
- Node 22 CI, current-source Windows preview packaging, MSI/NSIS generation,
  install/upgrade/rollback, updater manifest and signing review.
- Review and synchronization of the local development branch, hosted CI, and
  standalone Stage A baseline.

## Stage A baseline and next task

There are no remaining functional packages in this finite register. The
provisional functional baseline is recorded in `STAGE-A-BASELINE.md`.
Production acceptance remains open, but does not block Stage B development.
Keep the optional worker-side sidecar rendering improvement in the separate
backlog; reopen Stage A only for a reproduced acceptance failure, security
defect or data-integrity issue.
