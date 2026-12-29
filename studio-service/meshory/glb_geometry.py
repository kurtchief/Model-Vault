"""Bounded geometry optimization for a static glTF 2.0 subset."""

import json
import math
import struct

import manifold3d
import numpy as np

from .mesh import MAX_BYTES, Cancelled

_COMPONENTS = {
    5120: ("b", 1), 5121: ("B", 1), 5122: ("h", 2),
    5123: ("H", 2), 5125: ("I", 4), 5126: ("f", 4),
}
_COMPONENTS_PER_TYPE = {
    "SCALAR": 1, "VEC2": 2, "VEC3": 3, "VEC4": 4,
    "MAT2": 4, "MAT3": 9, "MAT4": 16,
}
_MAX_PRIMITIVES = 4096
_MAX_VERTICES_PER_PRIMITIVE = 1_000_000
_MAX_VERTICES_PER_GLB = 1_000_000
_MAX_INDICES_PER_GLB = 2_000_000
_MAX_ATTRIBUTES_PER_PRIMITIVE = 16


def _is_rigid_node_matrix(matrix):
    """Return whether a glTF column-major matrix is a finite isometry."""
    if (not isinstance(matrix, list) or len(matrix) != 16
            or any(type(value) not in (int, float) or not math.isfinite(value)
                   for value in matrix)):
        return False
    tolerance = 1e-6
    if (any(abs(matrix[index]) > tolerance for index in (3, 7, 11))
            or abs(matrix[15] - 1) > tolerance):
        return False
    columns = [tuple(matrix[column * 4 + row] for row in range(3))
               for column in range(3)]
    for first in range(3):
        for second in range(3):
            dot = sum(columns[first][axis] * columns[second][axis]
                      for axis in range(3))
            if abs(dot - (1 if first == second else 0)) > tolerance:
                return False
    return True


def _unique_keys(pairs):
    result = {}
    for key, value in pairs:
        if key in result:
            raise ValueError("GLB JSON contains duplicate object keys")
        result[key] = value
    return result


def _has_extension(value) -> bool:
    if isinstance(value, dict):
        return "extensions" in value or any(_has_extension(child) for child in value.values())
    if isinstance(value, list):
        return any(_has_extension(child) for child in value)
    return False


def _chunks(data: bytes) -> tuple[dict, bytes, list[tuple[bytes, bytes]]]:
    if not 20 <= len(data) <= MAX_BYTES:
        raise ValueError("GLB size is outside the supported range")
    magic, version, declared_size = struct.unpack_from("<4sII", data)
    if magic != b"glTF" or version != 2 or declared_size != len(data):
        raise ValueError("GLB header, version, or declared length is invalid")
    json_size, kind = struct.unpack_from("<I4s", data, 12)
    if kind != b"JSON" or json_size % 4 or 20 + json_size > len(data):
        raise ValueError("GLB JSON chunk is invalid")
    try:
        document = json.loads(data[20:20 + json_size].decode("utf-8"),
                              object_pairs_hook=_unique_keys,
                              parse_constant=lambda _: (_ for _ in ()).throw(
                                  ValueError("GLB JSON contains a non-finite number")))
    except (UnicodeDecodeError, json.JSONDecodeError):
        raise ValueError("GLB JSON document is invalid") from None
    if (not isinstance(document, dict) or not isinstance(document.get("asset"), dict)
            or document["asset"].get("version") != "2.0"):
        raise ValueError("GLB must declare glTF asset version 2.0")
    offset = 20 + json_size
    binary = None
    extras = []
    while offset < len(data):
        if offset + 8 > len(data):
            raise ValueError("GLB chunk header is truncated")
        size, chunk_kind = struct.unpack_from("<I4s", data, offset)
        offset += 8
        if size % 4 or offset + size > len(data):
            raise ValueError("GLB chunk length is invalid")
        payload = data[offset:offset + size]
        offset += size
        if chunk_kind == b"BIN\0":
            if binary is not None:
                raise ValueError("GLB contains duplicate binary chunks")
            binary = payload
        else:
            extras.append((chunk_kind, payload))
    if offset != len(data):
        raise ValueError("GLB chunks do not fill the declared file length")
    if binary is None:
        raise ValueError("Exact vertex deduplication requires an embedded GLB buffer")
    return document, binary, extras


def _accessor_layout(document: dict, binary: bytes, accessor_index: int,
                     expected_count: int | None) -> tuple[dict, dict, memoryview, int, int, int]:
    accessors = document.get("accessors")
    views = document.get("bufferViews")
    if type(accessor_index) is not int or not isinstance(accessors, list) \
            or not 0 <= accessor_index < len(accessors):
        raise ValueError("GLB primitive references an invalid accessor")
    accessor = accessors[accessor_index]
    if not isinstance(accessor, dict) or "sparse" in accessor:
        raise ValueError("Sparse or malformed accessors are not supported for exact deduplication")
    component = _COMPONENTS.get(accessor.get("componentType"))
    component_count = _COMPONENTS_PER_TYPE.get(accessor.get("type"))
    count = accessor.get("count")
    view_index = accessor.get("bufferView")
    if (component is None or component_count is None or type(count) is not int
            or not 1 <= count <= _MAX_VERTICES_PER_PRIMITIVE or type(view_index) is not int
            or not isinstance(views, list) or not 0 <= view_index < len(views)):
        raise ValueError("GLB accessor fields exceed the bounded geometry subset")
    if expected_count is not None and count != expected_count:
        raise ValueError("Vertex attributes must have matching accessor counts")
    view = views[view_index]
    if (not isinstance(view, dict) or view.get("buffer") != 0
            or type(view.get("buffer", 0)) is not int
            or type(view.get("byteOffset", 0)) is not int or view.get("byteOffset", 0) < 0
            or type(view.get("byteLength")) is not int or view.get("byteLength") < 0):
        raise ValueError("GLB accessor buffer view is invalid")
    component_format, component_size = component
    element_size = component_size * component_count
    stride = view.get("byteStride", element_size)
    view_offset = view.get("byteOffset", 0)
    accessor_offset = accessor.get("byteOffset", 0)
    buffer_length = document["buffers"][0]["byteLength"]
    if (type(stride) is not int or stride < element_size or stride % component_size
            or type(accessor_offset) is not int or accessor_offset < 0
            or view_offset % component_size or accessor_offset % component_size
            or view_offset + view["byteLength"] > buffer_length or buffer_length > len(binary)):
        raise ValueError("GLB accessor alignment or byte range is invalid")
    start = view_offset + accessor_offset
    end = start + (count - 1) * stride + element_size
    if end > view_offset + view["byteLength"] or end > buffer_length:
        raise ValueError("GLB accessor extends beyond its buffer view")
    return accessor, view, memoryview(binary), start, stride, element_size


def _make_glb(document: dict, binary: bytes, extras: list[tuple[bytes, bytes]]) -> bytes:
    json_bytes = json.dumps(document, sort_keys=True, separators=(",", ":"),
                            ensure_ascii=False, allow_nan=False).encode("utf-8")
    json_bytes += b" " * (-len(json_bytes) % 4)
    padded_binary = binary + b"\0" * (-len(binary) % 4)
    output = bytearray(b"glTF\x02\0\0\0\0\0\0\0")
    output.extend(struct.pack("<I4s", len(json_bytes), b"JSON"))
    output.extend(json_bytes)
    output.extend(struct.pack("<I4s", len(padded_binary), b"BIN\0"))
    output.extend(padded_binary)
    for kind, payload in extras:
        output.extend(struct.pack("<I4s", len(payload), kind))
        output.extend(payload)
    struct.pack_into("<I", output, 8, len(output))
    return bytes(output)


def optimize_glb_geometry(data: bytes, cancelled) -> tuple[bytes, dict]:
    """Remove byte-identical vertices in static, unskinned triangle primitives.

    Every vertex attribute is part of the deduplication key, so this changes no
    vertex values or triangle positions. Unsupported glTF features fail closed.
    """
    document, binary, extras = _chunks(data)
    if any(document.get(key) for key in ("animations", "skins", "cameras", "images", "textures",
                                         "extensionsUsed", "extensionsRequired")):
        raise ValueError("Exact geometry optimization supports static untextured GLB meshes only")
    buffers = document.get("buffers")
    if (not isinstance(buffers, list) or len(buffers) != 1 or not isinstance(buffers[0], dict)
            or buffers[0].get("uri") is not None):
        raise ValueError("Exact geometry optimization requires one embedded GLB buffer")
    if len(extras) > 0 or _has_extension(document):
        raise ValueError("Exact geometry optimization does not modify GLB extension chunks")
    nodes = document.get("nodes", [])
    if not isinstance(nodes, list) or any(not isinstance(node, dict) for node in nodes):
        raise ValueError("GLB node list is invalid")
    for node in nodes:
        if any(key in node for key in ("skin", "weights", "camera", "extensions")):
            raise ValueError("Exact geometry optimization does not support skinned or extended nodes")
    meshes = document.get("meshes")
    if not isinstance(meshes, list) or not meshes:
        raise ValueError("GLB has no mesh primitives to optimize")
    if any(not isinstance(mesh, dict) or "weights" in mesh or "extensions" in mesh
           for mesh in meshes):
        raise ValueError("Exact geometry optimization does not support morph targets or extensions")
    if any(not isinstance(mesh.get("primitives"), list) for mesh in meshes):
        raise ValueError("GLB mesh primitive lists are invalid")
    primitive_total = sum(len(mesh["primitives"]) for mesh in meshes)
    if not 1 <= primitive_total <= _MAX_PRIMITIVES:
        raise ValueError("GLB primitive count exceeds the optimization limit")

    original_buffer_bytes = buffers[0].get("byteLength")
    if (type(original_buffer_bytes) is not int or not 0 <= original_buffer_bytes <= len(binary)
            or len(binary) - original_buffer_bytes > 3):
        raise ValueError("GLB embedded buffer length is invalid")
    binary = binary[:original_buffer_bytes]
    output_binary = bytearray()
    output_views = []
    output_accessors = []
    source_vertices = output_vertices = source_index_bytes = output_index_bytes = 0
    duplicate_count = 0
    total_index_count = 0
    total_attribute_bytes = 0

    def read_element(layout, index: int) -> memoryview:
        _, _, raw, start, stride, element_size = layout
        offset = start + index * stride
        return raw[offset:offset + element_size]

    def append_view(payload: bytes, source_view: dict, target: int) -> int:
        output_binary.extend(b"\0" * (-len(output_binary) % 4))
        view_index = len(output_views)
        view = {"buffer": 0, "byteOffset": len(output_binary), "byteLength": len(payload),
                "target": target}
        for key in ("name", "extras"):
            if key in source_view:
                view[key] = source_view[key]
        output_views.append(view)
        output_binary.extend(payload)
        return view_index

    for mesh in meshes:
        primitives = mesh.get("primitives")
        if not isinstance(primitives, list):
            raise ValueError("GLB mesh primitives are invalid")
        for primitive in primitives:
            if not isinstance(primitive, dict) or primitive.get("mode", 4) != 4 \
                    or "targets" in primitive or "extensions" in primitive:
                raise ValueError("Exact geometry optimization supports static triangle primitives only")
            attributes = primitive.get("attributes")
            if not isinstance(attributes, dict) or "POSITION" not in attributes:
                raise ValueError("Exact geometry optimization requires POSITION attributes")
            if not 1 <= len(attributes) <= _MAX_ATTRIBUTES_PER_PRIMITIVE:
                raise ValueError("GLB primitive attribute count exceeds the optimization limit")
            ordered_attributes = sorted(attributes.items())
            if any(type(index) is not int for _, index in ordered_attributes):
                raise ValueError("GLB primitive attribute accessor is invalid")
            position_layout = _accessor_layout(document, binary, attributes["POSITION"], None)
            positions = position_layout[0]
            if positions.get("type") != "VEC3" or positions.get("componentType") != 5126:
                raise ValueError("Exact geometry optimization requires float VEC3 positions")
            vertex_count = positions["count"]
            source_vertices += vertex_count
            if source_vertices > _MAX_VERTICES_PER_GLB:
                raise ValueError("GLB total vertex count exceeds the optimization limit")
            attribute_layouts = {}
            attribute_meta = {}
            for semantic, accessor_index in ordered_attributes:
                if semantic == "POSITION":
                    full_layout = position_layout
                    accessor, view = full_layout[:2]
                else:
                    full_layout = _accessor_layout(document, binary, accessor_index, vertex_count)
                    accessor, view = full_layout[:2]
                attribute_layouts[semantic] = full_layout
                attribute_meta[semantic] = (accessor, view)
                total_attribute_bytes += vertex_count * full_layout[5]
            if total_attribute_bytes > MAX_BYTES:
                raise ValueError("GLB vertex attributes exceed the optimization memory limit")
            if "indices" in primitive:
                index_layout = _accessor_layout(document, binary, primitive["indices"], None)
                index_accessor, index_view = index_layout[:2]
                if index_accessor.get("type") != "SCALAR" or index_accessor.get("normalized", False) \
                        or index_accessor.get("componentType") not in (5121, 5123, 5125):
                    raise ValueError("GLB indices must use an unsigned scalar accessor")
                index_format, index_size = _COMPONENTS[index_accessor["componentType"]]
                index_count = index_accessor["count"]
                indices = []
                for index in range(index_count):
                    if index % 8192 == 0 and cancelled():
                        raise Cancelled()
                    indices.append(struct.unpack("<" + index_format,
                                                 read_element(index_layout, index))[0])
            else:
                index_accessor, index_view = {}, {}
                index_layout = None
                index_count = vertex_count
                indices = range(vertex_count)
                index_size = 0
            total_index_count += index_count
            if total_index_count > _MAX_INDICES_PER_GLB:
                raise ValueError("GLB total index count exceeds the optimization limit")
            if not index_count or index_count % 3:
                raise ValueError("GLB triangle indices must contain complete triangles")
            if any(type(index) is not int or index < 0 or index >= vertex_count for index in indices):
                raise ValueError("GLB triangle index is outside its vertex range")
            old_to_new = []
            unique_source_indices = []
            deduplicated = {}
            for vertex in range(vertex_count):
                if vertex % 8192 == 0 and cancelled():
                    raise Cancelled()
                key = b"".join(read_element(attribute_layouts[semantic], vertex)
                                for semantic, _ in ordered_attributes)
                new_index = deduplicated.get(key)
                if new_index is None:
                    new_index = len(unique_source_indices)
                    deduplicated[key] = new_index
                    unique_source_indices.append(vertex)
                old_to_new.append(new_index)
            remapped_indices = [old_to_new[index] for index in indices]
            unique_count = len(unique_source_indices)
            duplicate_count += vertex_count - unique_count
            output_vertices += unique_count

            replacement_attributes = {}
            for semantic, _ in ordered_attributes:
                accessor, view = attribute_meta[semantic]
                layout = attribute_layouts[semantic]
                packed = b"".join(read_element(layout, index) for index in unique_source_indices)
                view_index = append_view(packed, view, 34962)
                replacement = {key: value for key, value in accessor.items()
                               if key not in ("bufferView", "byteOffset", "count")}
                replacement.update({"bufferView": view_index, "byteOffset": 0, "count": unique_count})
                replacement_attributes[semantic] = len(output_accessors)
                output_accessors.append(replacement)

            maximum_index = unique_count - 1
            if maximum_index <= 255:
                index_component, index_format = 5121, "B"
            elif maximum_index <= 65535:
                index_component, index_format = 5123, "H"
            else:
                index_component, index_format = 5125, "I"
            packed_indices = bytearray(index_count * struct.calcsize("<" + index_format))
            minimum_remapped_index = unique_count
            maximum_remapped_index = 0
            for index, source_index in enumerate(indices):
                if index % 8192 == 0 and cancelled():
                    raise Cancelled()
                remapped = old_to_new[source_index]
                minimum_remapped_index = min(minimum_remapped_index, remapped)
                maximum_remapped_index = max(maximum_remapped_index, remapped)
                struct.pack_into("<" + index_format, packed_indices,
                                 index * struct.calcsize("<" + index_format), remapped)
            if "indices" in primitive:
                source_index_bytes += index_count * index_size
            else:
                source_index_bytes += 0
            output_index_bytes += len(packed_indices)
            index_view_index = append_view(bytes(packed_indices), index_view, 34963)
            replacement_index = {key: value for key, value in index_accessor.items()
                                 if key not in ("bufferView", "byteOffset", "count", "componentType",
                                                "type", "min", "max", "normalized")}
            replacement_index.update({"bufferView": index_view_index, "byteOffset": 0,
                                      "componentType": index_component, "count": index_count,
                                      "type": "SCALAR", "min": [minimum_remapped_index],
                                      "max": [maximum_remapped_index]})
            primitive["attributes"] = replacement_attributes
            primitive["indices"] = len(output_accessors)
            output_accessors.append(replacement_index)

    output_document = dict(document)
    output_document["bufferViews"] = output_views
    output_document["accessors"] = output_accessors
    output_document["buffers"] = [dict(document["buffers"][0], byteLength=len(output_binary))]
    candidate = _make_glb(output_document, bytes(output_binary), extras)
    if len(candidate) > MAX_BYTES:
        raise ValueError("Optimized GLB exceeds the supported output size")
    geometry_bytes_saved = original_buffer_bytes - len(output_binary)
    optimized = duplicate_count > 0 and geometry_bytes_saved > 0 and len(candidate) < len(data)
    if not optimized:
        return data, {"method": "exact_vertex_deduplication", "optimized": False,
                      "source_vertices": source_vertices, "output_vertices": source_vertices,
                      "vertices_removed": 0, "source_index_bytes": source_index_bytes,
                      "output_index_bytes": source_index_bytes,
                      "geometry_bytes_saved": 0, "visual_error": 0}
    return candidate, {"method": "exact_vertex_deduplication", "optimized": True,
                       "source_vertices": source_vertices, "output_vertices": output_vertices,
                       "vertices_removed": source_vertices - output_vertices,
                       "source_index_bytes": source_index_bytes,
                       "output_index_bytes": output_index_bytes,
                       "geometry_bytes_saved": geometry_bytes_saved, "visual_error": 0}


def simplify_glb_geometry(data: bytes, max_surface_deviation: float, cancelled) -> tuple[bytes, dict]:
    """Simplify untextured, closed GLB solids within a Manifold3D surface bound.

    The tolerance is expressed in mesh-local glTF scene units. To keep that
    bound meaningful for rendered instances, mesh nodes may translate or rotate
    but cannot scale the geometry.
    """
    if (not math.isfinite(max_surface_deviation)
            or not 0.000001 <= max_surface_deviation <= 1000):
        raise ValueError("GLB surface deviation must be between 0.000001 and 1000 scene units")
    document, binary, extras = _chunks(data)
    if any(document.get(key) for key in ("animations", "skins", "cameras", "images", "textures",
                                         "materials", "extensionsUsed", "extensionsRequired")):
        raise ValueError("Lossy GLB simplification supports static untextured geometry only")
    buffers = document.get("buffers")
    if (not isinstance(buffers, list) or len(buffers) != 1 or not isinstance(buffers[0], dict)
            or buffers[0].get("uri") is not None):
        raise ValueError("Lossy GLB simplification requires one embedded GLB buffer")
    if extras or _has_extension(document):
        raise ValueError("Lossy GLB simplification does not support GLB extension chunks")
    original_buffer_bytes = buffers[0].get("byteLength")
    if (type(original_buffer_bytes) is not int or not 0 <= original_buffer_bytes <= len(binary)
            or len(binary) - original_buffer_bytes > 3):
        raise ValueError("GLB embedded buffer length is invalid")
    binary = binary[:original_buffer_bytes]

    nodes = document.get("nodes", [])
    meshes = document.get("meshes")
    if not isinstance(nodes, list) or not isinstance(meshes, list) or not meshes:
        raise ValueError("Lossy GLB simplification requires valid nodes and mesh data")
    for node in nodes:
        if not isinstance(node, dict):
            raise ValueError("GLB node list is invalid")
        if "scale" in node:
            scale = node["scale"]
            if (not isinstance(scale, list) or len(scale) != 3
                    or any(type(value) not in (int, float) or not math.isfinite(value)
                           or value != 1 for value in scale)):
                raise ValueError("Lossy GLB simplification requires unit scene-node scales")
        if "matrix" in node and not _is_rigid_node_matrix(node["matrix"]):
            raise ValueError("Lossy GLB simplification requires rigid, unscaled scene-node matrices")
        if "mesh" in node and (type(node["mesh"]) is not int or not 0 <= node["mesh"] < len(meshes)):
            raise ValueError("GLB node references an invalid mesh")

    primitive_total = sum(len(mesh.get("primitives", [])) for mesh in meshes
                          if isinstance(mesh, dict) and isinstance(mesh.get("primitives"), list))
    if not 1 <= primitive_total <= _MAX_PRIMITIVES:
        raise ValueError("GLB primitive count exceeds the simplification limit")
    if any(not isinstance(mesh, dict) or "weights" in mesh or "extensions" in mesh
           or not isinstance(mesh.get("primitives"), list) for mesh in meshes):
        raise ValueError("Lossy GLB simplification does not support morph targets or extensions")

    output_binary = bytearray()
    output_views = []
    output_accessors = []
    output_meshes = []
    source_vertices = output_vertices = source_triangles = output_triangles = 0

    def append_buffer(payload: bytes, target: int) -> int:
        output_binary.extend(b"\0" * (-len(output_binary) % 4))
        view_index = len(output_views)
        output_views.append({"buffer": 0, "byteOffset": len(output_binary),
                             "byteLength": len(payload), "target": target})
        output_binary.extend(payload)
        return view_index

    for mesh_index, mesh in enumerate(meshes):
        replacement_mesh = {key: value for key, value in mesh.items() if key != "primitives"}
        replacement_primitives = []
        for primitive in mesh["primitives"]:
            if (not isinstance(primitive, dict) or primitive.get("mode", 4) != 4
                    or any(key in primitive for key in ("material", "targets", "extensions"))):
                raise ValueError("Lossy GLB simplification supports unmaterialed triangle primitives only")
            attributes = primitive.get("attributes")
            if not isinstance(attributes, dict) or set(attributes) != {"POSITION"}:
                raise ValueError("Lossy GLB simplification requires POSITION-only vertex attributes")
            position_layout = _accessor_layout(document, binary, attributes["POSITION"], None)
            position_accessor = position_layout[0]
            if (position_accessor.get("type") != "VEC3"
                    or position_accessor.get("componentType") != 5126
                    or position_accessor.get("normalized", False)):
                raise ValueError("Lossy GLB simplification requires unnormalized float VEC3 positions")
            vertex_count = position_accessor["count"]
            source_vertices += vertex_count
            if source_vertices > _MAX_VERTICES_PER_GLB:
                raise ValueError("GLB total vertex count exceeds the simplification limit")
            _, _, raw, start, stride, _ = position_layout
            positions = np.empty((vertex_count, 3), dtype=np.float32)
            for vertex in range(vertex_count):
                if vertex % 8192 == 0 and cancelled():
                    raise Cancelled()
                positions[vertex] = struct.unpack_from("<3f", raw, start + vertex * stride)
            if not np.isfinite(positions).all():
                raise ValueError("GLB positions contain non-finite coordinates")

            if "indices" in primitive:
                index_layout = _accessor_layout(document, binary, primitive["indices"], None)
                index_accessor = index_layout[0]
                if (index_accessor.get("type") != "SCALAR" or index_accessor.get("normalized", False)
                        or index_accessor.get("componentType") not in (5121, 5123, 5125)):
                    raise ValueError("GLB indices must use an unsigned scalar accessor")
                component_format = _COMPONENTS[index_accessor["componentType"]][0]
                _, _, index_raw, index_start, index_stride, _ = index_layout
                index_count = index_accessor["count"]
                indices = np.empty(index_count, dtype=np.uint32)
                for index in range(index_count):
                    if index % 8192 == 0 and cancelled():
                        raise Cancelled()
                    indices[index] = struct.unpack_from("<" + component_format,
                                                        index_raw, index_start + index * index_stride)[0]
            else:
                index_count = vertex_count
                indices = np.arange(vertex_count, dtype=np.uint32)
            if (not index_count or index_count % 3 or index_count > _MAX_INDICES_PER_GLB
                    or int(indices.max(initial=0)) >= vertex_count):
                raise ValueError("GLB triangle indices are invalid or exceed the simplification limit")
            triangles = indices.reshape((-1, 3))
            source_triangles += len(triangles)
            try:
                solid = manifold3d.Manifold(manifold3d.Mesh(positions, triangles))
            except (RuntimeError, TypeError, ValueError):
                raise ValueError("GLB geometry could not be converted safely for simplification") from None
            if solid.status() != manifold3d.Error.NoError or solid.is_empty():
                raise ValueError(f"Lossy GLB simplification requires closed oriented solids ({solid.status()})")
            if solid.num_tri() != len(triangles):
                raise ValueError("Lossy GLB simplification does not accept degenerate input triangles")
            if cancelled():
                raise Cancelled()
            try:
                simplified = solid.simplify(max_surface_deviation)
                simplified_mesh = simplified.to_mesh()
            except (RuntimeError, TypeError, ValueError):
                raise ValueError("Manifold3D could not simplify the GLB geometry safely") from None
            if cancelled():
                raise Cancelled()
            if simplified.status() != manifold3d.Error.NoError or simplified.is_empty():
                raise ValueError("GLB simplification produced an empty or invalid solid")
            output_positions = np.ascontiguousarray(simplified_mesh.vert_properties[:, :3], dtype="<f4")
            output_faces = np.ascontiguousarray(simplified_mesh.tri_verts, dtype=np.uint32)
            if (not len(output_positions) or not len(output_faces)
                    or len(output_positions) > _MAX_VERTICES_PER_GLB
                    or len(output_faces) * 3 > _MAX_INDICES_PER_GLB
                    or not np.isfinite(output_positions).all()):
                raise ValueError("GLB simplification output exceeds its geometry limits")
            output_vertices += len(output_positions)
            output_triangles += len(output_faces)
            if output_vertices > _MAX_VERTICES_PER_GLB or output_triangles * 3 > _MAX_INDICES_PER_GLB:
                raise ValueError("GLB simplification output exceeds the geometry limits")
            position_bytes = output_positions.tobytes()
            position_view = append_buffer(position_bytes, 34962)
            position_min = output_positions.min(axis=0).astype(float).tolist()
            position_max = output_positions.max(axis=0).astype(float).tolist()
            new_position_accessor = len(output_accessors)
            output_accessors.append({"bufferView": position_view, "byteOffset": 0,
                                     "componentType": 5126, "count": len(output_positions),
                                     "type": "VEC3", "min": position_min, "max": position_max})
            maximum_index = int(output_faces.max(initial=0))
            index_format = "H" if maximum_index <= 65535 else "I"
            index_component = 5123 if index_format == "H" else 5125
            index_values = output_faces.astype("<u2" if index_format == "H" else "<u4", copy=False)
            index_view = append_buffer(index_values.tobytes(), 34963)
            new_index_accessor = len(output_accessors)
            output_accessors.append({"bufferView": index_view, "byteOffset": 0,
                                     "componentType": index_component,
                                     "count": int(output_faces.size), "type": "SCALAR",
                                     "min": [0], "max": [maximum_index]})
            replacement_primitives.append({"attributes": {"POSITION": new_position_accessor},
                                           "indices": new_index_accessor, "mode": 4})
            if "extras" in primitive:
                replacement_primitives[-1]["extras"] = primitive["extras"]
        replacement_mesh["primitives"] = replacement_primitives
        output_meshes.append(replacement_mesh)
        if cancelled():
            raise Cancelled()

    output_document = dict(document)
    output_document["meshes"] = output_meshes
    output_document["bufferViews"] = output_views
    output_document["accessors"] = output_accessors
    output_document["buffers"] = [dict(buffers[0], byteLength=len(output_binary))]
    candidate = _make_glb(output_document, bytes(output_binary), extras)
    if len(candidate) > MAX_BYTES:
        raise ValueError("Simplified GLB exceeds the supported output size")
    optimized = output_triangles < source_triangles
    if not optimized:
        return data, {"method": "manifold3d_surface_tolerance", "optimized": False,
                      "source_vertices": source_vertices, "output_vertices": source_vertices,
                      "source_triangles": source_triangles, "output_triangles": source_triangles,
                      "vertices_removed": 0, "geometry_bytes_saved": 0,
                      "max_surface_deviation": max_surface_deviation}
    return candidate, {"method": "manifold3d_surface_tolerance", "optimized": True,
                       "source_vertices": source_vertices, "output_vertices": output_vertices,
                       "source_triangles": source_triangles, "output_triangles": output_triangles,
                       "vertices_removed": max(0, source_vertices - output_vertices),
                       "geometry_bytes_saved": original_buffer_bytes - len(output_binary),
                       "max_surface_deviation": max_surface_deviation}
