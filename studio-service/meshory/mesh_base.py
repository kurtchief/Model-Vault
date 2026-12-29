"""Bounded Boolean base attachment for closed binary STL models."""

import math
import struct
from pathlib import Path

import manifold3d

from .mesh import Cancelled, process_stl
from .mesh_boolean import from_triangles, to_triangles, union_closed_meshes
from .mesh_edit import normal

MAX_BASE_TRIANGLES = 1_000_000


def add_base_stl(source: Path, destination: Path, shape: str, margin: float,
                 thickness: float, progress, cancelled) -> dict:
    size = source.stat().st_size
    if not 84 <= size <= 64 * 1024 * 1024:
        raise ValueError("STL size is outside the supported range")
    with source.open("rb") as stream:
        header = stream.read(84)
        count = struct.unpack_from("<I", header, 80)[0]
        if not 0 < count <= 50_000 or size != 84 + count * 50:
            raise ValueError("Base attachment supports up to 50,000 complete binary STL triangles")
        triangles = []
        for index in range(count):
            if index % 512 == 0:
                if cancelled():
                    raise Cancelled()
                progress(0.2 * index / count)
            record = struct.unpack("<12fH", stream.read(50))
            if not all(math.isfinite(value) for value in record[:12]):
                raise ValueError("STL contains non-finite coordinates")
            triangles.append(tuple(tuple(float(record[3 + vertex * 3 + axis])
                                         for axis in range(3)) for vertex in range(3)))
    solid = from_triangles(triangles)
    points = [point for triangle in triangles for point in triangle]
    bounds_min = [min(point[axis] for point in points) for axis in range(3)]
    bounds_max = [max(point[axis] for point in points) for axis in range(3)]
    width, depth = bounds_max[0] - bounds_min[0], bounds_max[1] - bounds_min[1]
    if min(width, depth) <= 0:
        raise ValueError("Model has no measurable horizontal footprint")
    width += margin * 2
    depth += margin * 2
    center_x, center_y = (bounds_min[0] + bounds_max[0]) / 2, (bounds_min[1] + bounds_max[1]) / 2
    base_z = bounds_min[2] - thickness
    base_radius = None
    if shape == "rectangular":
        base = manifold3d.Manifold.cube((width, depth, thickness)).translate(
            (center_x - width / 2, center_y - depth / 2, base_z))
    elif shape == "circular":
        base_radius = math.hypot(width / 2, depth / 2)
        base = manifold3d.Manifold.cylinder(thickness, base_radius, circular_segments=64).translate(
            (center_x, center_y, base_z))
    else:
        raise ValueError("Unsupported base shape")
    progress(0.35)
    if cancelled():
        raise Cancelled()
    combined = union_closed_meshes((solid, base))
    if combined.num_tri() > MAX_BASE_TRIANGLES:
        raise ValueError("Base attachment exceeds the bounded triangle limit")
    with destination.open("xb") as output:
        output.write(b"Meshory attached base".ljust(80, b"\0"))
        output.write(struct.pack("<I", combined.num_tri()))
        for index, triangle in enumerate(to_triangles(combined)):
            if index % 1024 == 0:
                if cancelled():
                    raise Cancelled()
                progress(0.4 + 0.5 * index / max(1, combined.num_tri()))
            output.write(struct.pack("<12fH", *normal(triangle),
                                     *(value for point in triangle for value in point), 0))
    checked = process_stl(destination, None, 1, (0, 0, 0), progress, cancelled)
    if checked["degenerate_triangles"]:
        raise ValueError("Base output contains degenerate triangles")
    base_footprint = ([width, depth] if base_radius is None
                      else [base_radius * 2, base_radius * 2])
    return {**checked, "format": "stl", "base": {"shape": shape, "units": "source coordinates", "margin": margin,
            "thickness": thickness, "model_footprint": [width - margin * 2, depth - margin * 2],
            "footprint": base_footprint,
            **({"radius": base_radius} if base_radius is not None else {}),
            "solid_volume": combined.volume(), "boolean_triangles": combined.num_tri()}}
