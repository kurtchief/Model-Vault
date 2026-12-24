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
reader. Visible filesystem glTF, GLB and FBX gallery cards also render on
demand because their material and texture files can change independently of
the main model. These sidecar-aware results are not persisted. Cache-policy
tests cover visible filesystem OBJ, glTF, GLB and FBX, archive members and
other formats. Background thumbnail workers also parse OBJ files with no
material-library reference. Any OBJ containing an `mtllib` reference is
deferred without a failed-job retry. Visible filesystem and archive OBJ
previews use the existing companion-aware reader. Archive previews continue
to use the archive-content hash, which covers the model and its companions.
AMF and 3MF geometry workers use bounded Saxes parsing because the
Three.js XML loaders depend on DOMParser, which is unavailable in Web Workers.
The worker paths preserve mesh geometry and 3MF build/component transforms,
but use a default material and omit embedded model colors and textures. The
interactive preview continues to use Three.js loaders. Older geometry-only
cache entries for sidecar formats can remain stored, but visible cards do not
consume them. glTF and GLB Basis textures use
the bundled transcoder and WebGL capability detection. Actual GPU transcoding
and FBX texture rendering in WebView2 remain unverified.

Tests cover worker parsing for raw geometry-only OBJ input, deferral for
material-referencing raw and archived members, and visible archive companion
loading. Material tests cover colors, path resolution and rejected external references,
FBX binary and ASCII reference discovery, and native file access restrictions.
A React regression now completes a pre-rescan worker result after a
same-size/same-timestamp rescan advances the thumbnail revision. Its IPC mock
rejects the stale cache write, and the mounted card renders only the current
revision. A separate Rust regression verifies that the real cache writer
rejects an old worker after content invalidation. WebView2 worker timing, GPU
texture rendering and broader network-library behavior still require runtime
validation.

Archive gallery thumbnails include glTF and FBX and load companions through the
same bounded, archive-hash-verified readers. Automatic archive thumbnails can
also parse AMF and 3MF members with the bounded worker parsers. Opening a single-model archive
uses any format accepted by the viewer. The archive inspector offers an
on-demand preview action for every supported member format. STEP and IGES stay
on demand in the inspector so listing an archive does not start several CAD
workers at once. Automatic archive thumbnails remain limited to four eligible
members, each no larger than 64 MiB.
