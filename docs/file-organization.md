# File organization

The planner previews up to 100 selected models. Choose a flat, project or
format folder and an original, model ID or model ID plus original filename.
Project filtering applies to the selected project membership. Existing paths,
unsafe directories and collisions appear in the preview.

Prepare a copy review to record the exact destinations and SHA-256 hashes.
Approve the saved journal to start copying. The application checks the source
again, creates each destination without overwriting, flushes the output and
verifies its digest. Originals remain in place. A verified copy retains the
original asset identity. Scan a registered destination source to make the
new location available in the library.

Cancellation and process interruption can leave a partial destination. The
saved journal records the affected item for review. Inspect the output before
removing it manually. An existing output can be linked through the review
action only when both the original and output match the reviewed digest.
Missing outputs can be retried with approval.

Undo requires individual confirmation. The original and copy must both
match the reviewed digest. Undo stops if either file has changed or the
original is unavailable. An interrupted undo can be retried. Created
directories are retained. An opt-in mapped-share permission-denial, retry and
undo test passed at commit `33e831e`. A local deterministic race test now
verifies that an external writer creating the destination after the catalog
check cannot be overwritten. A mapped-share run of that race extension was
blocked when Windows denied access to the disposable test location. Whole-
share loss, blocked reads, real disk-full behavior, network-writer semantics,
symlink and reparse-point behavior still need disposable Windows validation.
