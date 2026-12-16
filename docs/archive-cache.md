# Archive cache verification

Archive member indexes and member hashes are bound to the SHA-256 of the
complete archive. Size and modification time reject obvious changes quickly
but do not establish content identity. A source scan or explicit archive
request streams the file through SHA-256. Unchanged archives reuse their
existing index. Changed archives are listed again and verified a second time
before the replacement index is committed in one transaction.

When a source scan has already produced a stable archive digest, archive
indexing reuses that digest instead of immediately reading the same large file
again. The digest is passed only from the scanner's cancellable hash of the
same indexed path. If that digest still matches the existing size, timestamp,
and SHA-256 cache identity, indexing performs a fresh hash before reusing the
cached members. This closes the stale-digest window where content could change
after the scan hash while preserving cache correctness. A new or changed index
is still checked against the archive after member enumeration and before its
transaction commits.

Changing the content invalidates member hashes, generated thumbnails and
thumbnail failures. Archive thumbnail keys include the source digest and
member index. A thumbnail rendered against an older index cannot be saved
after the index changes. Member hashes are stored in bounded batches after
source verification, allowing a later pass to resume completed work. An
interrupted pass does not publish its pending batch.

Source scans propagate cancellation through archive hashing and ZIP member
enumeration. SHA-256 checks the scan token between 64 KiB reads, and the
indexing transaction checks again before inserting each member. If cancellation
arrives during publication, the transaction rolls back. External 7-Zip listing
checks the token and terminates its child process on cancellation. An
operating-system read already blocked on a network location cannot be
interrupted until that read returns. User-triggered extraction still relies on
the existing process timeout.

Unavailable sources produce an error and cannot be used to validate a cache.
Existing catalog data is retained for recovery. Archive reads verify the
indexed digest before returning content. The first scan of a large archive
reads it twice, and an unchanged scan reads it once. Reusing a scan digest
avoids a redundant pre-index read when the scanner already hashed that file.
Network libraries incur
the corresponding sequential I/O. This is a deliberate correctness tradeoff
for detecting changes with unchanged timestamps and sizes. Benchmark actual
network throughput before selecting a scan schedule.

Migration 23 discards legacy archive caches that lack a content identity.
Original files and catalog metadata are preserved. The Rust regression suite
includes same-metadata replacements, member changes, unavailable files,
interrupted publication and a 32 MiB stored ZIP fixture. Geometry cache
replacement is covered by the scanner regression suite.

## Hash throughput diagnostic

Run `python scripts/benchmark_archive_hash.py --repeats 5 <archive-path>` to
measure sequential SHA-256 throughput at 64 KiB, 1 MiB and 4 MiB read sizes.
The tool is read-only, verifies consistent digests and file metadata during
each repetition, and prints only the file basename by default. Its Python
results help compare local and reachable network paths. They do not replace
measurements of the Rust application, archive listing, or UNC cancellation.

On 2026-12-15, a 33,554,548-byte locally stored ZIP fixture measured median
throughput of 351.25 MiB/s with 64 KiB reads, 317.11 MiB/s with 1 MiB reads,
and 318.62 MiB/s with 4 MiB reads over five repeats. This local result does
not establish physical-disk or network throughput. It gives no evidence to
increase the application's current 64 KiB buffer. A representative UNC run
remains a release gate.
