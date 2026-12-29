"""Shared, bounded Pillow/Aileron text masks and printable relief geometry."""

import struct

from .image_tools import relief_triangles
from .mesh import process_stl
from .mesh_edit import normal
from .font_masks import font_info, render_text_mask


def write_text_relief(recipe, destination, progress, cancelled, template="T28"):
    font_id = recipe.get("font", "aileron_regular")
    info = font_info(font_id)
    image = render_text_mask(recipe["text"], recipe["width"], recipe["depth"],
                             font_id=font_id, multiline=True)
    triangles = list(relief_triangles(image, {
        "resolution": image.width,
        "width_mm": recipe["width"],
        "depth_mm": recipe["depth"],
        "max_rows": image.height,
        "base_mm": recipe["base"],
        "relief_mm": recipe["relief"],
        "invert": recipe.get("recessed", False),
    }))
    with destination.open("xb") as output:
        output.write(b"Meshory text relief mm".ljust(80, b"\0") + struct.pack("<I", len(triangles)))
        for index, points in enumerate(triangles):
            if index % 1024 == 0:
                if cancelled():
                    from .mesh import Cancelled
                    raise Cancelled()
                progress(0.8 * index / len(triangles))
            output.write(struct.pack("<12fH", *normal(points),
                                     *(value for point in points for value in point), 0))
    result = process_stl(destination, None, 1, (0, 0, 0),
                         lambda value: progress(0.8 + 0.2 * value), cancelled)
    if result["degenerate_triangles"]:
        raise ValueError("Text dimensions exceed STL precision")
    return {**result, "format": "stl", "units": "mm", "template": template,
            "font": info["family"], "font_id": font_id,
            "font_license": info["license"],
            "text_line_count": len(recipe["text"].split("\n")),
            "width_mm": recipe["width"], "depth_mm": recipe["depth"],
            "base_mm": recipe["base"], "relief_mm": recipe["relief"],
            "recessed": recipe.get("recessed", False)}
