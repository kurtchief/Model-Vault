# Model preview sidecars

Interactive OBJ previews load referenced MTL files and common PNG, JPEG,
WebP and BMP texture maps. Material references may use relative paths within
the model folder. The native reader checks file type, size and path
containment and rejects symlinks and Windows reparse points. The viewer limits
material libraries, texture count and aggregate bytes. Remote URLs are refused.

The glTF and GLB preview paths support local buffer and image companions.
GLB JSON chunks are inspected before loading and external URLs are rejected.
FBX preview discovers local image references in ASCII and binary video
records. Ambiguous names and paths outside the model folder are rejected.
Missing or rejected companions produce a preview error. Geometry analysis
continues to use the mesh alone. Background thumbnails use the mesh without
external material sidecars, so their colors may differ from the interactive
preview. Visible filesystem OBJ cards therefore bypass both in-memory and
persistent geometry-only cache entries and load through the bounded companion
reader. These sidecar-aware results are not persisted. A named cache policy has
regression coverage for visible filesystem OBJ, background OBJ, archive members
and other formats. New filesystem OBJ jobs are excluded from background cache
generation because their geometry-only results are never reused by visible
cards. Archive OBJ members are also excluded from background generation and
render on demand through the sidecar-aware archive reader. Old filesystem OBJ
cache entries can remain stored, but visible cards do not consume them. glTF
and GLB Basis textures use the bundled transcoder and WebGL capability
detection. Actual GPU transcoding and FBX texture rendering in WebView2 remain
unverified.

Tests cover material colors, path resolution, rejected external references,
FBX binary and ASCII reference discovery, and native file access restrictions.
Network-library behavior still requires runtime validation.
