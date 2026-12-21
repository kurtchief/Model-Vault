# External acceptance checklist

This checklist holds validation that requires a user-visible desktop, hardware,
installer tools, or an external storage environment. An unchecked item remains
open and is not counted as a passed test.

## Windows application and release

- [x] Launch the isolated preview on the current Windows desktop and verify its
  reported catalog directory is under `app.modelvault.preview` (2026-12-19;
  exact profile path is kept local).
- [x] Confirm the preview uses its distinct Tauri application-data namespace
  and no library root is scanned until explicitly selected. The fresh welcome
  screen showed zero models and prompted to add a source; no production catalog
  or model-library path was inspected.
- [ ] Verify WebView2-dependent behavior on a clean supported Windows profile.
- [ ] Install, upgrade, rollback, and uninstall the current MSI and NSIS
  packages using disposable catalog data. Confirm user files and the separate
  installed Model-Vault catalog remain unchanged.
- [ ] Validate updater manifests and signing with externally managed keys only.
- [x] Run the pinned Node.js 22 Windows validation workflow and attach its
  result to the release record (workflow #99 on `10112a7`, successful).

## Storage and file operations

- [ ] Run synthetic archive replacement, indexing, extraction, thumbnail, and
  interrupted-processing fixtures on a reachable network location.
- [ ] Exercise offline/reconnect indexing and copy/undo recovery across mapped
  storage outages.
- [ ] Run junction and reparse-point fixtures in a Windows test environment
  that permits creating disposable links.
- [ ] Inject actual low-space and permission-denied conditions in a disposable
  volume, then verify recovery preserves source data.
- [ ] Validate representative similarity results against an independently
  labeled model corpus and record false-positive and false-negative rates.
- [ ] Measure cold-cache and concurrent throughput on representative local and
  remote libraries.

## Meshory and hardware

- [ ] Run licensed local inference and record exact model, runtime, driver,
  CUDA/PyTorch, precision, memory, latency, and output validation.
- [ ] Test each Tesla T4 independently. Record CPU fallback and out-of-memory
  recovery. Do not assume the two devices share VRAM.
- [ ] Validate outputs in representative slicers and supported DCC tools.
- [ ] Validate X11 organizer dimensions and drawer fit in a target slicer and
  with a physical test print. Treat baseplate compatibility as unsupported
  until mating feet and a stacking interface are implemented and separately
  verified.
- [ ] Validate authenticated remote processing and deployment scripts on the
  approved Linux/Proxmox test system without deploying from this development
  environment.

## Publication review

- [x] Reviewed and fast-forward-pushed the public-safe development increment
  through `10112a7b7237426349f56aa2a49f8488da09d449`; local and remote branch
  heads match, with zero unpublished commits.
- [x] Updated draft PR #1 and reviewed Windows validation #99 and Dependency
  audit #94; all reported jobs passed on the synchronized head.
- [ ] Repeat outgoing-history/content review and command-specific push approval
  for the next increment. The completed review above does not pre-approve a
  future push.

The earlier `create_blob` denial was followed by successful, explicitly
approved Git pushes, so it is not recorded as a blanket synchronization ban.
The denied `create_blob` action itself remains unapproved and must not be
retried. No fresh denial has occurred for the current outgoing range. See
`SYNC-REVIEW.md` for the publication history and current approval route.
