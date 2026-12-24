"""Bounded, reusable image-to-mesh relief overlays for printable templates."""

from pathlib import Path

from PIL import Image

from .image_tools import read_image, relief_triangles
from .mesh import Cancelled
from .mesh_boolean import from_triangles, to_triangles, union_closed_meshes


def add_image_relief(body_triangles, image_source: Path, image_sha256: str,
                     max_width_mm: float, max_depth_mm: float,
                     surface_z_mm: float, relief_mm: float,
                     cancelled, progress, center_x_mm: float = 0):
    """Fit a bounded grayscale height field to a printable body and fuse it."""
    if cancelled():
        raise Cancelled()
    image = read_image(image_source)
    scale = min(max_width_mm / image.width, max_depth_mm / image.height)
    if not 0 < scale or not 0.4 <= relief_mm <= 2:
        raise ValueError("Image relief does not fit the selected printable surface")
    width_mm, depth_mm = image.width * scale, image.height * scale
    grayscale = Image.new("RGBA", image.size, (255, 255, 255, 255))
    grayscale.alpha_composite(image)
    relief = list(relief_triangles(grayscale.convert("L"), {
        "resolution": 96,
        "max_rows": 96,
        "width_mm": width_mm,
        "depth_mm": depth_mm,
        "base_mm": 0.05,
        "relief_mm": relief_mm,
        "invert": False,
    }))
    shifted = []
    for index, triangle in enumerate(relief):
        if index % 1024 == 0:
            if cancelled():
                raise Cancelled()
            progress(index / max(1, len(relief)))
        shifted.append(tuple((x - width_mm / 2 + center_x_mm, y - depth_mm / 2,
                              z + surface_z_mm - 0.025) for x, y, z in triangle))
    if cancelled():
        raise Cancelled()
    solid = union_closed_meshes((from_triangles(body_triangles), from_triangles(shifted)))
    if cancelled():
        raise Cancelled()
    return list(to_triangles(solid)), {
        "image_sha256": image_sha256,
        "width_mm": width_mm,
        "depth_mm": depth_mm,
        "center_x_mm": center_x_mm,
        "relief_mm": relief_mm,
        "manifold_union": True,
        "volume_mm3": float(solid.volume()),
    }
