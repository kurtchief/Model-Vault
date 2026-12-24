"""Bounded, image-derived multicolor logo plaques for 3MF slicing."""

import os
import tempfile
from pathlib import Path

from .mesh import Cancelled


def _quad(points, material):
    a, b, c, d = points
    yield (a, b, c), material
    yield (a, c, d), material


def _box(width, depth, height, material):
    x0 = (0.0, 0.0, height)
    x1 = (width, 0.0, height)
    x2 = (width, depth, height)
    x3 = (0.0, depth, height)
    b0 = (0.0, 0.0, 0.0)
    b1 = (width, 0.0, 0.0)
    b2 = (width, depth, 0.0)
    b3 = (0.0, depth, 0.0)
    yield from _quad((x0, x1, x2, x3), material)
    yield from _quad((b0, b3, b2, b1), material)
    yield from _quad((b0, b1, x1, x0), material)
    yield from _quad((b1, b2, x2, x1), material)
    yield from _quad((b2, b3, x3, x2), material)
    yield from _quad((b3, b0, x0, x3), material)


def _top_shells(pixels, width_mm, depth_mm, base_mm, relief_mm, palette_to_material,
                progress, cancelled):
    rows = len(pixels)
    columns = len(pixels[0])
    dx = width_mm / columns
    dy = depth_mm / rows
    low, high = base_mm, base_mm + relief_mm

    def p(x, y, z):
        return (x * dx, y * dy, z)

    for y, row in enumerate(pixels):
        if y % 2 == 0:
            if cancelled():
                raise Cancelled()
            progress(0.1 + 0.1 * y / rows)
        for x, color in enumerate(row):
            if color is None:
                continue
            material = palette_to_material[color]
            yield from _quad((p(x, y, high), p(x + 1, y, high),
                              p(x + 1, y + 1, high), p(x, y + 1, high)), material)
            yield from _quad((p(x, y, low), p(x, y + 1, low),
                              p(x + 1, y + 1, low), p(x + 1, y, low)), material)

            left = pixels[y][x - 1] if x > 0 else None
            right = pixels[y][x + 1] if x + 1 < columns else None
            front = pixels[y - 1][x] if y > 0 else None
            back = pixels[y + 1][x] if y + 1 < rows else None
            if left != color:
                yield from _quad((p(x, y + 1, low), p(x, y, low),
                                  p(x, y, high), p(x, y + 1, high)), material)
            if right != color:
                yield from _quad((p(x + 1, y, low), p(x + 1, y + 1, low),
                                  p(x + 1, y + 1, high), p(x + 1, y, high)), material)
            if front != color:
                yield from _quad((p(x, y, low), p(x + 1, y, low),
                                  p(x + 1, y, high), p(x, y, high)), material)
            if back != color:
                yield from _quad((p(x + 1, y + 1, low), p(x, y + 1, low),
                                  p(x, y + 1, high), p(x + 1, y + 1, high)), material)


def create_multicolor_logo(image, destination: Path, recipe: dict, progress, cancelled):
    """Create a bounded 3MF plaque with closed, palette-separated color shells."""
    from PIL import Image

    from .print_3mf import create_material_mesh_3mf

    palette = [color.upper() for color in recipe["palette"]]
    base_color = recipe["base_color"].upper()
    columns = recipe["resolution"]
    rows = max(2, round(columns * image.height / image.width))
    if rows > 96:
        raise ValueError("Logo aspect ratio exceeds the 96-cell height limit")
    width_mm = recipe["width_mm"]
    depth_mm = width_mm * image.height / image.width
    if depth_mm > 300:
        raise ValueError("Logo plaque depth exceeds 300 mm")

    base_rgb = tuple(bytes.fromhex(base_color[1:]))
    palette_rgb = [tuple(bytes.fromhex(color[1:])) for color in palette]
    source = image.convert("RGBA").resize((columns, rows), Image.Resampling.LANCZOS)
    source_pixels = source.load()
    pixels = []
    used = set()
    for y in range(rows):
        if y % 8 == 0:
            if cancelled():
                raise Cancelled()
            progress(0.05 * y / rows)
        row = []
        for x in range(columns):
            red, green, blue, alpha = source_pixels[x, rows - 1 - y]
            if alpha < 8:
                row.append(None)
                continue
            rgb = tuple((channel * alpha + background * (255 - alpha) + 127) // 255
                        for channel, background in zip((red, green, blue), base_rgb))
            nearest = min(range(len(palette_rgb)),
                          key=lambda index: sum((a - b) ** 2 for a, b in zip(rgb, palette_rgb[index])))
            row.append(nearest)
            used.add(nearest)
        pixels.append(row)
    if not used:
        raise ValueError("Logo image has no visible pixels")

    materials = [("Plaque", base_color)]
    palette_to_material = {}
    for index, color in enumerate(palette):
        if index in used:
            palette_to_material[index] = len(materials)
            materials.append((f"Logo color {len(palette_to_material) + 1}", color))

    triangles = list(_box(width_mm, depth_mm, recipe["base_mm"], 0))
    triangles.extend(_top_shells(pixels, width_mm, depth_mm, recipe["base_mm"],
                                 recipe["relief_mm"], palette_to_material,
                                 progress, cancelled))
    with tempfile.TemporaryDirectory(prefix=".meshory-x13-", dir=destination.parent) as work_dir:
        staged = Path(work_dir) / "multicolor-logo.3mf"
        result = create_material_mesh_3mf(
            triangles,
            staged,
            materials,
            lambda value: progress(0.2 + 0.8 * value),
            cancelled,
            triangle_count=len(triangles),
            isolate_material_shells=True,
        )
        if os.name == "nt":
            os.rename(staged, destination)
        else:
            os.link(staged, destination)

    color_counts = {str(index): sum(cell == index for row in pixels for cell in row)
                    for index in sorted(used)}
    return {
        **result,
        "template": "X13",
        "fit_report": {
            "width_mm": width_mm,
            "depth_mm": depth_mm,
            "base_mm": recipe["base_mm"],
            "relief_mm": recipe["relief_mm"],
            "total_height_mm": recipe["base_mm"] + recipe["relief_mm"],
            "grid_cells": [columns, rows],
            "material_colors": [color for _name, color in materials],
            "visible_cells_by_palette_index": color_counts,
        },
        "limitations": [
            "The raster logo is reduced to a bounded grid and nearest-color palette",
            "The output contains a base plaque and closed color shells as 3MF mesh geometry",
            "Use a compatible multicolor slicer and inspect color regions before printing",
        ],
    }
