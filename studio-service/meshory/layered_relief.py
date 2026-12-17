"""Bounded image-to-3MF layered filament relief generation."""

import os
import tempfile
from pathlib import Path

from PIL import Image

from .mesh import Cancelled


def _quad(points, material):
    a, b, c, d = points
    yield (a, b, c), material
    yield (a, c, d), material


def _visible_layers(steps):
    used = {0}
    rows = len(steps)
    columns = len(steps[0])
    for y, row in enumerate(steps):
        for x, height in enumerate(row):
            used.add(height)
            neighbors = (
                steps[y][x - 1] if x > 0 else 0,
                steps[y][x + 1] if x + 1 < columns else 0,
                steps[y - 1][x] if y > 0 else 0,
                steps[y + 1][x] if y + 1 < rows else 0,
            )
            for neighbor in neighbors:
                low, high = sorted((height, neighbor))
                used.update(range(low + 1, high + 1))
    return sorted(used)


def _surface_triangle_count(steps):
    rows = len(steps)
    columns = len(steps[0])
    triangles = 0
    for y, row in enumerate(steps):
        for x, height in enumerate(row):
            neighbors = (
                steps[y][x - 1] if x > 0 else -1,
                steps[y][x + 1] if x + 1 < columns else -1,
                steps[y - 1][x] if y > 0 else -1,
                steps[y + 1][x] if y + 1 < rows else -1,
            )
            for level in range(height + 1):
                quads = int(level == 0) + int(level == height)
                quads += sum(neighbor < level for neighbor in neighbors)
                triangles += 2 * quads
    return triangles


def _voxel_surface(steps, width_mm, depth_mm, base_mm, relief_mm, layer_count, material_ids,
                   progress, cancelled):
    rows = len(steps)
    columns = len(steps[0])
    dx = width_mm / columns
    dy = depth_mm / rows
    layer_height = relief_mm / layer_count

    def point(x, y, z):
        return (x * dx, y * dy, z)

    for y, row in enumerate(steps):
        if y % 2 == 0:
            if cancelled():
                raise Cancelled()
            progress(0.4 * y / rows)
        for x, height in enumerate(row):
            for level in range(height + 1):
                if level == 0:
                    low, high, material = 0.0, base_mm, material_ids[0]
                else:
                    low = base_mm + (level - 1) * layer_height
                    high = base_mm + level * layer_height
                    material = material_ids[level]

                if level == 0:
                    yield from _quad((point(x, y, 0), point(x, y + 1, 0),
                                      point(x + 1, y + 1, 0), point(x + 1, y, 0)), material)
                if level == height:
                    yield from _quad((point(x, y, high), point(x + 1, y, high),
                                      point(x + 1, y + 1, high), point(x, y + 1, high)), material)

                left_height = steps[y][x - 1] if x > 0 else -1
                right_height = steps[y][x + 1] if x + 1 < columns else -1
                front_height = steps[y - 1][x] if y > 0 else -1
                back_height = steps[y + 1][x] if y + 1 < rows else -1

                if x == 0 or left_height < level:
                    yield from _quad((point(x, y, low), point(x, y, high),
                                      point(x, y + 1, high), point(x, y + 1, low)), material)
                if x + 1 == columns or right_height < level:
                    yield from _quad((point(x + 1, y, low), point(x + 1, y + 1, low),
                                      point(x + 1, y + 1, high), point(x + 1, y, high)), material)
                if y == 0 or front_height < level:
                    yield from _quad((point(x, y, low), point(x + 1, y, low),
                                      point(x + 1, y, high), point(x, y, high)), material)
                if y + 1 == rows or back_height < level:
                    yield from _quad((point(x, y + 1, low), point(x, y + 1, high),
                                      point(x + 1, y + 1, high), point(x + 1, y + 1, low)), material)


def create_layered_relief(image, destination: Path, recipe: dict, progress, cancelled):
    """Create a closed voxel-surface 3MF with discrete, real material regions."""
    from .print_3mf import create_material_mesh_3mf

    palette = [color.upper() for color in recipe["palette"]]
    base_color = recipe["base_color"].upper()
    if not 2 <= len(palette) <= 4 or len({base_color, *palette}) != len(palette) + 1:
        raise ValueError("Layered relief requires two to four distinct colors and a distinct base color")

    columns = recipe["resolution"]
    rows = max(2, round(columns * image.height / image.width))
    if rows > 96:
        raise ValueError("Layered relief aspect ratio exceeds the 64 by 96 cell limit")
    width_mm = recipe["width_mm"]
    depth_mm = width_mm * image.height / image.width
    if depth_mm > 300:
        raise ValueError("Layered relief depth exceeds 300 mm")

    background_color = tuple(bytes.fromhex(base_color[1:])) + (255,)
    background = Image.new("RGBA", image.size, background_color)
    background.alpha_composite(image.convert("RGBA"))
    field = background.convert("L").resize((columns, rows), Image.Resampling.LANCZOS)
    pixels = field.load()
    layer_count = len(palette)
    steps = []
    for y in range(rows):
        if y % 8 == 0:
            if cancelled():
                raise Cancelled()
            progress(0.1 * y / rows)
        row = []
        for x in range(columns):
            value = pixels[x, rows - 1 - y]
            if recipe["invert"]:
                value = 255 - value
            row.append(value * (layer_count + 1) // 256)
        steps.append(row)

    visible = _visible_layers(steps)
    materials = [("Base", base_color)]
    raw_to_export = {0: 0}
    for raw_layer in visible:
        if raw_layer == 0:
            continue
        raw_to_export[raw_layer] = len(materials)
        materials.append((f"Relief layer {raw_layer}", palette[raw_layer - 1]))

    raw_triangles = _voxel_surface(
        steps, width_mm, depth_mm, recipe["base_mm"], recipe["relief_mm"],
        layer_count, raw_to_export, progress, cancelled,
    )
    # Build in a private sibling directory, then publish atomically without
    # replacing an existing destination. This keeps cancellation and failures
    # from leaving partial 3MF files at the requested destination.
    with tempfile.TemporaryDirectory(prefix=".meshory-x07-", dir=destination.parent) as work_dir:
        staged = Path(work_dir) / "layered-relief.3mf"
        result = create_material_mesh_3mf(
            raw_triangles,
            staged,
            materials,
            lambda value: progress(0.4 + 0.6 * value),
            cancelled,
            triangle_count=_surface_triangle_count(steps),
        )
        if os.name == "nt":
            # MoveFile semantics on Windows fail when the target already exists.
            os.rename(staged, destination)
        else:
            os.link(staged, destination)
    highest = max(max(row) for row in steps)
    return {
        **result,
        "template": "X07",
        "fit_report": {
            "width_mm": width_mm,
            "depth_mm": depth_mm,
            "base_mm": recipe["base_mm"],
            "relief_mm": recipe["relief_mm"] * highest / layer_count,
            "maximum_relief_mm": recipe["relief_mm"],
            "total_height_mm": recipe["base_mm"] + recipe["relief_mm"] * highest / layer_count,
            "grid_cells": [columns, rows],
            "relief_layer_height_mm": recipe["relief_mm"] / layer_count,
            "material_colors": [color for _name, color in materials],
        },
        "limitations": [
            "Brightness is quantized into discrete vertical material layers",
            "Use a multicolor slicer that honors 3MF facet material assignments",
            "Inspect layer transitions and verify the result in the intended slicer before printing",
        ],
    }
