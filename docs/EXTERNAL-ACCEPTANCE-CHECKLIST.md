# External acceptance checklist

This checklist holds validation that requires a user-visible desktop, hardware,
installer tools, or an external storage environment. An unchecked item remains
open and is not counted as a passed test.

## Windows application and release

- [ ] Launch the isolated preview on the target Windows desktop and verify its
  reported application-data directory is `app.modelvault.preview`.
- [ ] Confirm the preview database is separate from any installed catalog and
  that no library root is scanned until explicitly selected.
- [ ] Verify WebView2-dependent behavior on a clean supported Windows profile.
- [ ] Install, upgrade, rollback, and uninstall the current MSI and NSIS
  packages using disposable catalog data. Confirm user files and the separate
  installed Model-Vault catalog remain unchanged.
- [ ] Validate updater manifests and signing with externally managed keys only.
- [ ] Run the pinned Node.js 22 workflow and attach its result to the release
  record.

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

- [ ] Refresh the authorized development branch and verify ancestry before
  publication. The last live branch read was `829e155`; the current local
  branch is a fast-forward descendant with ten unpublished commits.
- [ ] Review the complete outgoing commit range and public-safe file inventory,
  then submit a new, command-specific fast-forward `git push` for approval.
- [ ] Update draft PR #1 and review Windows validation and dependency-audit
  workflows for the synchronized head.

The earlier `create_blob` denial was followed by successful, explicitly
approved Git pushes, so it is not recorded as a blanket synchronization ban.
The denied `create_blob` action itself remains unapproved and must not be
retried. No fresh denial has occurred for the current outgoing range. See
`SYNC-REVIEW.md` for the publication history and current approval route.
