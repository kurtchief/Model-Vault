"""Bounded thresholded raster-to-SVG conversion for stencil workflows."""

from __future__ import annotations

import math
from pathlib import Path
from xml.etree.ElementTree import Element, SubElement, tostring

from PIL import Image
from pydantic import BaseModel, ConfigDict, Field
from typing import Annotated

from .image_tools import read_image
from .mesh import Cancelled
from .svg_extrude import _contour_depths, normalized_polygons


class RasterVectorRecipe(BaseModel):
    model_config = ConfigDict(extra="forbid", allow_inf_nan=False)
    threshold: Annotated[int, Field(ge=1, le=254)] = 128
    min_area_px: Annotated[int, Field(ge=1, le=10_000)] = 4
    simplify_px: Annotated[float, Field(ge=0, le=5)] = 1.0


def _rdp(points, tolerance):
    if len(points) <= 2:
        return points
    start, end = points[0], points[-1]
    dx, dy = end[0] - start[0], end[1] - start[1]
    length = math.hypot(dx, dy)
    best_distance, best_index = -1.0, 0
    for index, point in enumerate(points[1:-1], 1):
        if length == 0:
            distance = math.dist(start, point)
        else:
            distance = abs(dy * point[0] - dx * point[1]
                           + end[0] * start[1] - end[1] * start[0]) / length
        if distance > best_distance:
            best_distance, best_index = distance, index
    if best_distance <= tolerance:
        return [start, end]
    left = _rdp(points[:best_index + 1], tolerance)
    right = _rdp(points[best_index:], tolerance)
    return left[:-1] + right


def _simplify_ring(points, tolerance):
    compact = []
    for point in points:
        if not compact or point != compact[-1]:
            compact.append(point)
    if len(compact) > 1 and compact[0] == compact[-1]:
        compact.pop()
    if len(compact) < 4:
        return compact
    farthest = max(range(1, len(compact)), key=lambda index: math.dist(compact[0], compact[index]))
    first = _rdp(compact[:farthest + 1], tolerance)
    second = _rdp(compact[farthest:] + [compact[0]], tolerance)
    result = first[:-1] + second[:-1]
    return result if len(result) >= 3 else compact


def _components(mask: bytearray, width: int, height: int, minimum: int, cancelled):
    visited = bytearray(len(mask))
    kept = bytearray(len(mask))
    for start, filled in enumerate(mask):
        if not filled or visited[start]:
            continue
        if cancelled():
            raise Cancelled()
        visited[start] = 1
        stack, component = [start], []
        visited_count = 0
        while stack:
            if visited_count % 8192 == 0 and cancelled():
                raise Cancelled()
            visited_count += 1
            index = stack.pop()
            component.append(index)
            x, y = index % width, index // width
            for neighbor in ((index - 1) if x else -1,
                             (index + 1) if x + 1 < width else -1,
                             (index - width) if y else -1,
                             (index + width) if y + 1 < height else -1):
                if neighbor >= 0 and mask[neighbor] and not visited[neighbor]:
                    visited[neighbor] = 1
                    stack.append(neighbor)
        if len(component) >= minimum:
            for index in component:
                kept[index] = 1
    return kept


def _trace(mask: bytearray, width: int, height: int, cancelled):
    edges = []
    for y in range(height):
        if y % 32 == 0 and cancelled():
            raise Cancelled()
        for x in range(width):
            index = y * width + x
            if not mask[index]:
                continue
            if y == 0 or not mask[index - width]:
                edges.append(((x, y), (x + 1, y)))
            if x + 1 == width or not mask[index + 1]:
                edges.append(((x + 1, y), (x + 1, y + 1)))
            if y + 1 == height or not mask[index + width]:
                edges.append(((x + 1, y + 1), (x, y + 1)))
            if x == 0 or not mask[index - 1]:
                edges.append(((x, y + 1), (x, y)))
            if len(edges) > 65_536:
                raise ValueError("Raster vector boundary exceeds the edge limit")
    outgoing: dict[tuple[int, int], list[int]] = {}
    for edge_index, (start, _) in enumerate(edges):
        outgoing.setdefault(start, []).append(edge_index)
    if any(len(indices) != 1 for indices in outgoing.values()):
        raise ValueError("Raster has diagonally touching regions; adjust threshold or input")
    used = bytearray(len(edges))
    loops = []
    for initial in range(len(edges)):
        if used[initial]:
            continue
        points, edge_index = [], initial
        start = edges[initial][0]
        while not used[edge_index]:
            used[edge_index] = 1
            edge_start, edge_end = edges[edge_index]
            points.append(edge_start)
            if edge_end == start:
                break
            choices = outgoing.get(edge_end, [])
            if len(choices) != 1:
                raise ValueError("Raster contour is open or ambiguous")
            edge_index = choices[0]
        else:
            if edges[edge_index][1] != start:
                raise ValueError("Raster contour loops intersect")
        if len(points) < 4:
            raise ValueError("Raster contour is degenerate")
        loops.append(points)
        if len(loops) > 16:
            raise ValueError("Raster produces more than 16 contours; increase noise filtering")
    return loops


def raster_to_svg(source: Path, destination: Path, recipe: dict,
                  progress, cancelled) -> dict:
    validated = RasterVectorRecipe.model_validate(recipe).model_dump(mode="json")
    image = read_image(source)
    source_dimensions = list(image.size)
    if max(image.size) > 1024:
        image.thumbnail((1024, 1024), Image.Resampling.LANCZOS)
    width, height = image.size
    background = Image.new("RGBA", image.size, (255, 255, 255, 255))
    background.alpha_composite(image)
    gray = background.convert("L")
    raw = gray.tobytes()
    mask = bytearray(value < validated["threshold"] for value in raw)
    mask = _components(mask, width, height, validated["min_area_px"], cancelled)
    progress(0.35)
    loops = _trace(mask, width, height, cancelled)
    if not loops:
        raise ValueError("Threshold produced no foreground contours")
    polygons = [_simplify_ring(loop, validated["simplify_px"]) for loop in loops]
    if sum(map(len, polygons)) > 512:
        raise ValueError("Vector output exceeds the 512 vertex limit; increase simplification")
    root = Element("svg", {"xmlns": "http://www.w3.org/2000/svg",
                            "width": str(width), "height": str(height),
                            "viewBox": f"0 0 {width} {height}"})
    for points in polygons:
        SubElement(root, "polygon", {"points": " ".join(f"{x},{y}" for x, y in points)})
    data = tostring(root, encoding="utf-8", xml_declaration=True)
    with destination.open("xb") as output:
        output.write(data)
    validated_polygons = normalized_polygons(destination, 500, cancelled)
    _, depths = _contour_depths(validated_polygons)
    progress(1.0)
    return {"format": "svg", "units": "px", "dimensions_px": [width, height],
            "source_dimensions_px": source_dimensions, "contours": len(polygons),
            "holes": sum(depth % 2 for depth in depths),
            "vertices": sum(map(len, polygons)), "threshold": validated["threshold"],
            "min_area_px": validated["min_area_px"],
            "simplify_px": validated["simplify_px"]}
