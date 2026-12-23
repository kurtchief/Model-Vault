"""Bounded topology checks for binary STL print preparation."""

import math
import struct
from collections.abc import Callable
from pathlib import Path

from .mesh import Cancelled, process_stl
from .mesh_boolean import from_triangles

MAX_TOPOLOGY_TRIANGLES = 100_000


def inspect_print(source: Path, millimeters_per_unit: float, progress: Callable[[float], None],
                  cancelled: Callable[[], bool]) -> dict:
    with source.open("rb") as stream:
        header = stream.read(84)
    if len(header) != 84 or not 0 < struct.unpack_from("<I", header, 80)[0] <= MAX_TOPOLOGY_TRIANGLES:
        raise ValueError("Print topology checks support at most 100,000 binary STL triangles")
    bounds = process_stl(source, None, millimeters_per_unit, (0, 0, 0),
                         lambda p: progress(p / 2), cancelled)
    edges = {}
    volume = 0.0
    with source.open("rb") as stream:
        stream.read(84)
        for index in range(bounds["triangles"]):
            if index % 1024 == 0:
                if cancelled():
                    raise Cancelled()
                progress(0.5 + 0.5 * index / bounds["triangles"])
            values = struct.unpack("<12fH", stream.read(50))
            points = [tuple(values[3 + 3*v + a] * millimeters_per_unit for a in range(3)) for v in range(3)]
            a, b, c = points
            volume += (a[0]*(b[1]*c[2]-b[2]*c[1]) + a[1]*(b[2]*c[0]-b[0]*c[2]) + a[2]*(b[0]*c[1]-b[1]*c[0])) / 6
            if len(set(points)) < 3:
                continue
            for start, end in ((a,b),(b,c),(c,a)):
                key = (start,end) if start < end else (end,start)
                count, direction = edges.get(key, (0,0))
                edges[key] = (count + 1, direction + (1 if start < end else -1))
    if not math.isfinite(volume):
        raise ValueError("Mesh volume is outside supported bounds")
    def triangles():
        with source.open("rb") as stream:
            stream.seek(84)
            for index in range(bounds["triangles"]):
                if index % 1024 == 0 and cancelled():
                    raise Cancelled()
                values = struct.unpack("<12fH", stream.read(50))
                yield tuple(
                    tuple(values[3 + 3 * vertex + axis] * millimeters_per_unit
                          for axis in range(3))
                    for vertex in range(3)
                )

    try:
        solid = from_triangles(triangles())
        manifold = {"manifold_valid": True,
                    "manifold_volume_mm3": float(solid.volume()),
                    "manifold_components": len(solid.decompose())}
    except ValueError:
        manifold = {"manifold_valid": False,
                    "manifold_error": "Mesh is not a closed, consistently oriented manifold"}
    boundary = sum(count == 1 for count, _ in edges.values())
    nonmanifold = sum(count > 2 for count, _ in edges.values())
    winding = sum(count == 2 and direction != 0 for count, direction in edges.values())
    return {**bounds, **manifold,
            "dimensions_mm": [b-a for a,b in zip(bounds["bounds_min"], bounds["bounds_max"])],
            "boundary_edges": boundary, "nonmanifold_edges": nonmanifold,
            "inconsistent_winding_edges": winding, "signed_volume_mm3": volume,
            "closed_consistent_edges": not (boundary or nonmanifold or winding or bounds["degenerate_triangles"]),
            "limitations": ["Exact vertex matching only", "Wall thickness and self-intersections not checked"]}
