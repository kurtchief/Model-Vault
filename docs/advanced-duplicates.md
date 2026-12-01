# Advanced duplicates (v1.2)

Milestone 1: schema 19 adds versioned, location-specific geometry fingerprints and analysis failures. Results are valid only when the indexed file size, modification stamp and format still match. Future readers must join on these fields and exclude unavailable files. No file operations are introduced. Geometry fingerprints are candidates, not proof of identical printable projects.

The existing SHA-256 duplicate workflow remains independent. Subsequent milestones implement bounded analysis, invariant descriptors, cross-format comparisons, review and safe cleanup.
