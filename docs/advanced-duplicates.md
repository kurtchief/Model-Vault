# Advanced duplicates (v1.2)

Milestone 1: schema 19 adds versioned, location-specific geometry fingerprints and analysis failures. Results are valid only when the indexed file size, modification stamp and format still match. Future readers must join on these fields and exclude unavailable files. No file operations are introduced. Geometry fingerprints are candidates, not proof of identical printable projects.

The existing SHA-256 duplicate workflow remains independent. The current branch wires geometry candidate indexing for STL/OBJ/PLY/OFF/3MF, using invariant triangle-edge descriptors and manual review without automatic merging. The 3MF worker preflights ZIP metadata at 128 MiB expanded size and 4,096 entries before parsing. These additions await frontend and Rust tests. Exact cache validity still relies on file size, modification stamp, and format; same-size/same-stamp content replacement remains a known gap. Physical file cleanup is not implemented.
