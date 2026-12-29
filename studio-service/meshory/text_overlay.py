"""Bounded shared font-to-mesh overlays for printable primitive templates."""

from .image_tools import relief_triangles
from .mesh_boolean import (from_triangles, subtract_closed_meshes, to_triangles,
                           union_closed_meshes)
from .font_masks import font_info, render_text_mask
from .mesh import Cancelled


def add_text_overlay(body_triangles, text, width_mm, depth_mm, z_mm,
                     height_mm, center_x_mm, center_y_mm, cancelled, progress,
                     font_id="aileron_regular", multiline=False):
    """Union raised bundled-font text into a generated closed primitive."""
    if cancelled():
        raise Cancelled()
    info = font_info(font_id)
    mask = render_text_mask(text, width_mm, depth_mm, max_dimension=96,
                            font_id=font_id, multiline=multiline)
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
    report = {
        "text": text,
        "font": info["family"],
        "font_id": font_id,
        "font_license": info["license"],
        "raised_height_mm": height_mm,
        "manifold_union": True,
        "volume_mm3": float(result.volume()),
    }
    if multiline:
        report["text_line_count"] = len(text.split("\n"))
    return list(to_triangles(result)), report


def subtract_text_cut(body_triangles, text, width_mm, depth_mm, surface_z_mm,
                      cut_depth_mm, center_x_mm, center_y_mm, cancelled, progress,
                      font_id="aileron_regular", multiline=False):
    """Cut bounded bundled-font lettering into a closed solid surface."""
    if cancelled():
        raise Cancelled()
    info = font_info(font_id)
    mask = render_text_mask(text, width_mm, depth_mm, max_dimension=96,
                            font_id=font_id, multiline=multiline)
    cutter = list(relief_triangles(mask, {
        "resolution": mask.width,
        "max_rows": mask.height,
        "width_mm": width_mm,
        "depth_mm": depth_mm,
        "base_mm": 0.1,
        "relief_mm": cut_depth_mm,
        "invert": False,
    }))
    # Run the cutter slightly above the face to avoid a coplanar Boolean cap.
    offset_z = surface_z_mm + 0.1 - (0.1 + cut_depth_mm)
    moved = []
    for index, triangle in enumerate(cutter):
        if index % 1024 == 0:
            if cancelled():
                raise Cancelled()
            progress(index / max(1, len(cutter)))
        moved.append(tuple((x + center_x_mm - width_mm / 2,
                            y + center_y_mm - depth_mm / 2,
                            z + offset_z) for x, y, z in triangle))
    solid = subtract_closed_meshes(from_triangles(body_triangles),
                                   (from_triangles(moved),))
    if cancelled():
        raise Cancelled()
    report = {
        "text": text,
        "font": info["family"],
        "font_id": font_id,
        "font_license": info["license"],
        "cut_depth_mm": cut_depth_mm,
        "manifold_difference": True,
        "volume_mm3": float(solid.volume()),
    }
    if multiline:
        report["text_line_count"] = len(text.split("\n"))
    return list(to_triangles(solid)), report
