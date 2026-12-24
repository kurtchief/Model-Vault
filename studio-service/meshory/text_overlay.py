"""Bounded shared font-to-mesh overlays for printable primitive templates."""

from .image_tools import relief_triangles
from .mesh_boolean import from_triangles, to_triangles, union_closed_meshes
from .text_geometry import FONT_FAMILY, FONT_LICENSE, render_text_mask
from .mesh import Cancelled


def add_text_overlay(body_triangles, text, width_mm, depth_mm, z_mm,
                     height_mm, center_x_mm, center_y_mm, cancelled, progress):
    """Union raised bundled-font text into a generated closed primitive."""
    if cancelled():
        raise Cancelled()
    mask = render_text_mask(text, width_mm, depth_mm, max_dimension=96)
    overlay = list(relief_triangles(mask, {
        "resolution": mask.width,
        "max_rows": mask.height,
        "width_mm": width_mm,
        "depth_mm": depth_mm,
        "base_mm": 0.05,
        "relief_mm": height_mm,
        "invert": False,
    }))
    shifted = []
    for index, triangle in enumerate(overlay):
        if index % 1024 == 0:
            if cancelled():
                raise Cancelled()
            progress(index / max(1, len(overlay)))
        shifted.append(tuple((x + center_x_mm - width_mm / 2,
                              y + center_y_mm - depth_mm / 2,
                              z + z_mm - 0.025) for x, y, z in triangle))
    if cancelled():
        raise Cancelled()
    result = union_closed_meshes((from_triangles(body_triangles), from_triangles(shifted)))
    if cancelled():
        raise Cancelled()
    return list(to_triangles(result)), {
        "text": text,
        "font": FONT_FAMILY,
        "font_license": FONT_LICENSE,
        "raised_height_mm": height_mm,
        "manifold_union": True,
        "volume_mm3": float(result.volume()),
    }
