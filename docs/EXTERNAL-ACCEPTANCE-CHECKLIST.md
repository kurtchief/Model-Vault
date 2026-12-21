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
- [x] Generate an unsigned isolated NSIS preview installer from clean committed
  Stage A snapshot `2c0c80a`. NSIS 3.13 was resolved by Tauri CLI 2.13.1; the
  8,969,145-byte package and SHA-256 are recorded in `DEVELOPMENT-PREVIEW.md`.
  Generation passed; installer execution and upgrade behavior remain open.
- [ ] Verify WebView2-dependent behavior on a clean supported Windows profile.
- [ ] Generate the current-source MSI after WiX v3 and VBSCRIPT are available;
  install, upgrade, roll back, and uninstall both it and the generated NSIS
  package using disposable catalog data. Confirm user files and the separate
  installed Model-Vault catalog remain unchanged.
- [ ] Validate updater manifests and signing with externally managed keys only.
- [x] Run the pinned Node.js 22 Windows validation workflow and attach its
  result to the release record (workflow #101 on `c6d1ad8`, successful).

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
  through `c6d1ad8bae2159549c0a350679c6b0eae2d1d35b`; local and remote branch
  heads matched with zero unpublished commits before this documentation update.
- [x] Updated draft PR #1 and reviewed Windows validation #101 and Dependency
  audit #96; all reported jobs passed on the synchronized code checkpoint.
- [ ] Repeat outgoing-history/content review and command-specific push approval
  for the next increment. The completed review above does not pre-approve a
  future push.

The earlier `create_blob` denial was followed by successful, explicitly
approved Git pushes, so it is not recorded as a blanket synchronization ban.
The denied `create_blob` action itself remains unapproved and must not be
retried. No fresh denial has occurred for the current outgoing range. See
`SYNC-REVIEW.md` for the publication history and current approval route.
