# Model preview sidecars

Interactive OBJ previews load referenced MTL files and common PNG, JPEG,
WebP and BMP texture maps. Material references may use relative paths within
the model folder. The native reader checks file type, size and path
containment and rejects symlinks and Windows reparse points. The viewer limits
material libraries, texture count and aggregate bytes. Remote URLs are refused.

The glTF and GLB preview paths support local buffer and image companions.
GLB JSON chunks are inspected before loading and external URLs are rejected.
Missing or rejected companions produce a preview error. Geometry analysis
continues to use the mesh alone. Background thumbnails currently use the mesh
without external material sidecars, so their colors may differ from the
interactive preview. FBX external materials and KTX2/Basis decoding remain open.

Tests cover material colors, path resolution, rejected external references
and native file access restrictions. Real WebView2 texture rendering and
network-library behavior still require runtime validation.
