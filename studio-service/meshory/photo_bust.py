"""Bounded print finishing for single-image photo busts."""

import math
import struct
from pathlib import Path

import manifold3d

from .mesh import Cancelled
from .mesh_boolean import (
    MAX_BOOLEAN_OUTPUT_TRIANGLES,
    _read_binary_stl_solid,
    to_triangles,
    union_closed_meshes,
)
from .mesh_edit import normal
from .print_checks import inspect_print


def add_print_base(source: Path, destination: Path, width_mm: float,
                   base_width_mm: float, base_height_mm: float,
                   progress, cancelled) -> dict:
    """Center, scale-check, and fuse a closed bust mesh onto a round base."""
    if (not all(math.isfinite(value) for value in (width_mm, base_width_mm, base_height_mm))
            or not 30 <= width_mm <= 100
            or not 40 <= base_width_mm <= 130
            or base_width_mm < width_mm * 1.05
            or not 2 <= base_height_mm <= 10):
        raise ValueError("Photo-bust width and base dimensions are outside supported bounds")
    body = _read_binary_stl_solid(source, cancelled, lambda value: progress(value * 0.25))
    if body.num_tri() > 50_000:
        raise ValueError("Photo-bust reconstruction exceeds the 50,000-triangle print limit")
    body_bounds = body.bounding_box()
    body_width = body_bounds[3] - body_bounds[0]
    body_depth = body_bounds[4] - body_bounds[1]
    body_height = body_bounds[5] - body_bounds[2]
    if (not all(math.isfinite(value) and value > 0 for value in
                (body_width, body_depth, body_height))
            or abs(body_width - width_mm) > max(0.02, width_mm * 0.002)):
        raise ValueError("Photo-bust reconstruction did not preserve the requested width")

    centered_body = body.translate((
        -(body_bounds[0] + body_bounds[3]) / 2,
        -(body_bounds[1] + body_bounds[4]) / 2,
        base_height_mm - 0.02 - body_bounds[2],
    ))
    base = manifold3d.CrossSection.circle(
        base_width_mm / 2, circular_segments=64).extrude(base_height_mm)
    solid = union_closed_meshes((centered_body, base))
    components = len(solid.decompose())
    triangle_count = solid.num_tri()
    if components != 1:
        raise ValueError("Photo bust and print base did not fuse into one solid")
    if not 0 < triangle_count <= min(100_000, MAX_BOOLEAN_OUTPUT_TRIANGLES):
        raise ValueError("Photo-bust output exceeds the bounded print-mesh limit")

    created = False
    try:
        with destination.open("xb") as output:
            created = True
            output.write(b"Meshory X08 photo bust".ljust(80, b"\0"))
            output.write(struct.pack("<I", triangle_count))
            for index, triangle in enumerate(to_triangles(solid)):
                if index % 1024 == 0:
                    if cancelled():
                        raise Cancelled()
                    progress(0.25 + 0.65 * index / triangle_count)
                output.write(struct.pack("<12fH", *normal(triangle),
                                         *(value for point in triangle for value in point), 0))
        checked = inspect_print(destination, 1,
                                lambda value: progress(0.9 + value * 0.1), cancelled)
        if (checked["triangles"] != triangle_count or checked["degenerate_triangles"]
                or not checked.get("manifold_valid") or checked.get("manifold_components") != 1
                or not checked.get("closed_consistent_edges")):
            raise ValueError("Photo-bust output failed closed-manifold validation")
    except BaseException:
        if created:
            destination.unlink(missing_ok=True)
        raise

    bounds = solid.bounding_box()
    progress(1)
    return {
        "format": "stl",
        "units": "mm",
        "template": "X08",
        "engine": "triposr",
        "triangles": triangle_count,
        "components": components,
        "closed_manifold_output": True,
        "dimensions_mm": [bounds[index + 3] - bounds[index] for index in range(3)],
        "body_width_mm": body_width,
        "body_depth_mm": body_depth,
        "body_height_mm": body_height,
        "base_width_mm": base_width_mm,
        "base_height_mm": base_height_mm,
        "color_texture_preserved": False,
        "source_preserved": True,
    }
