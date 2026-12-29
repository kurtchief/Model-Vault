"""Bounded sampled bidirectional surface-deviation diagnostics for remeshing."""

from __future__ import annotations

import math
import struct
from dataclasses import dataclass
from pathlib import Path
from typing import Callable

from .mesh import Cancelled

MAX_DEVIATION_TRIANGLES = 50_000
SAMPLE_TRIANGLES = 128
SILHOUETTE_RESOLUTION = 96


def evaluate_deviation_limit(report: dict, maximum: float | None) -> dict:
    """Evaluate an explicit user limit against sampled (not certified) deviation."""
    if maximum is None:
        return {"requested": False, "passed": True, "status": "not_requested"}
    if (not isinstance(maximum, (int, float)) or isinstance(maximum, bool) or
            not math.isfinite(maximum) or maximum <= 0):
        raise ValueError("Sampled deviation limit is invalid")
    if report.get("status") != "sampled" or not isinstance(report.get("max_distance"), (int, float)):
        return {"requested": True, "maximum": float(maximum), "passed": False,
                "status": "unverified", "reason": "sample_not_computed"}
    measured = float(report["max_distance"])
    passed = math.isfinite(measured) and measured <= maximum
    return {"requested": True, "maximum": float(maximum), "sampled_maximum": measured,
            "passed": passed, "status": "within_limit" if passed else "exceeds_limit",
            "measurement": "sampled bidirectional surface distance; not a certified Hausdorff bound"}


@dataclass
class _Node:
    low: tuple[float, float, float]
    high: tuple[float, float, float]
    left: _Node | None = None
    right: _Node | None = None
    triangles: tuple[tuple[tuple[float, float, float], ...], ...] = ()


def _read_triangles(path: Path, cancelled: Callable[[], bool]) -> list[tuple[tuple[float, float, float], ...]] | None:
    size = path.stat().st_size
    if size < 84:
        raise ValueError("Deviation input is not a binary STL")
    with path.open("rb") as stream:
        header = stream.read(84)
        count = struct.unpack_from("<I", header, 80)[0]
        if size != 84 + count * 50:
            raise ValueError("Deviation input is not a complete binary STL")
        if count > MAX_DEVIATION_TRIANGLES:
            return None
        triangles = []
        for index in range(count):
            if index % 1024 == 0 and cancelled():
                raise Cancelled()
            record = stream.read(50)
            if len(record) != 50:
                raise ValueError("Deviation input is truncated")
            values = struct.unpack("<12fH", record)
            if not all(math.isfinite(value) for value in values[3:12]):
                raise ValueError("Deviation input contains invalid coordinates")
            triangles.append(tuple(tuple(values[3 + vertex * 3 + axis] for axis in range(3))
                                   for vertex in range(3)))
        return triangles


def _bounds(triangles):
    return (tuple(min(point[axis] for tri in triangles for point in tri) for axis in range(3)),
            tuple(max(point[axis] for tri in triangles for point in tri) for axis in range(3)))


def _build(triangles, cancelled):
    if cancelled():
        raise Cancelled()
    low, high = _bounds(triangles)
    if len(triangles) <= 8:
        return _Node(low, high, triangles=tuple(triangles))
    axis = max(range(3), key=lambda value: high[value] - low[value])
    ordered = sorted(triangles, key=lambda tri: sum(point[axis] for point in tri) / 3)
    middle = len(ordered) // 2
    return _Node(low, high, _build(ordered[:middle], cancelled),
                 _build(ordered[middle:], cancelled))


def _box_distance_sq(point, low, high):
    return sum((low[axis] - point[axis]) ** 2 if point[axis] < low[axis]
               else (point[axis] - high[axis]) ** 2 if point[axis] > high[axis]
               else 0.0 for axis in range(3))


def _point_triangle_distance_sq(p, tri):
    a, b, c = tri
    ab = tuple(b[i] - a[i] for i in range(3))
    ac = tuple(c[i] - a[i] for i in range(3))
    cross = (ab[1] * ac[2] - ab[2] * ac[1],
             ab[2] * ac[0] - ab[0] * ac[2],
             ab[0] * ac[1] - ab[1] * ac[0])
    if sum(value * value for value in cross) <= 1e-30:
        def segment_distance_sq(start, end):
            edge = tuple(end[i] - start[i] for i in range(3))
            length_sq = sum(value * value for value in edge)
            t = 0.0 if length_sq == 0 else max(0.0, min(1.0,
                sum((p[i] - start[i]) * edge[i] for i in range(3)) / length_sq))
            return sum((p[i] - (start[i] + t * edge[i])) ** 2 for i in range(3))
        return min(segment_distance_sq(a, b), segment_distance_sq(b, c),
                   segment_distance_sq(c, a))
    ap = tuple(p[i] - a[i] for i in range(3))
    d1, d2 = sum(ab[i] * ap[i] for i in range(3)), sum(ac[i] * ap[i] for i in range(3))
    if d1 <= 0 and d2 <= 0:
        return sum(v * v for v in ap)
    bp = tuple(p[i] - b[i] for i in range(3))
    d3, d4 = sum(ab[i] * bp[i] for i in range(3)), sum(ac[i] * bp[i] for i in range(3))
    if d3 >= 0 and d4 <= d3:
        return sum(v * v for v in bp)
    vc = d1 * d4 - d3 * d2
    if vc <= 0 and d1 >= 0 and d3 <= 0:
        v = d1 / (d1 - d3)
        return sum((p[i] - (a[i] + v * ab[i])) ** 2 for i in range(3))
    cp = tuple(p[i] - c[i] for i in range(3))
    d5, d6 = sum(ab[i] * cp[i] for i in range(3)), sum(ac[i] * cp[i] for i in range(3))
    if d6 >= 0 and d5 <= d6:
        return sum(v * v for v in cp)
    vb = d5 * d2 - d1 * d6
    if vb <= 0 and d2 >= 0 and d6 <= 0:
        w = d2 / (d2 - d6)
        return sum((p[i] - (a[i] + w * ac[i])) ** 2 for i in range(3))
    va = d3 * d6 - d5 * d4
    if va <= 0 and d4 - d3 >= 0 and d5 - d6 >= 0:
        edge = tuple(c[i] - b[i] for i in range(3))
        w = (d4 - d3) / ((d4 - d3) + (d5 - d6))
        return sum((p[i] - (b[i] + w * edge[i])) ** 2 for i in range(3))
    denominator_value = va + vb + vc
    if denominator_value == 0:
        return min(sum((p[i] - vertex[i]) ** 2 for i in range(3)) for vertex in (a, b, c))
    denominator = 1 / denominator_value
    v, w = vb * denominator, vc * denominator
    return sum((p[i] - (a[i] + ab[i] * v + ac[i] * w)) ** 2 for i in range(3))


def _nearest_sq(point, root):
    best = math.inf
    stack = [root]
    while stack:
        node = stack.pop()
        if _box_distance_sq(point, node.low, node.high) >= best:
            continue
        if node.triangles:
            for triangle in node.triangles:
                best = min(best, _point_triangle_distance_sq(point, triangle))
        else:
            children = sorted((node.left, node.right),
                              key=lambda child: _box_distance_sq(point, child.low, child.high),
                              reverse=True)
            stack.extend(children)
    return best


def _samples(triangles):
    stride = max(1, len(triangles) // SAMPLE_TRIANGLES)
    selected = triangles[::stride][:SAMPLE_TRIANGLES]
    return [point for triangle in selected for point in
            (*triangle, tuple(sum(vertex[axis] for vertex in triangle) / 3 for axis in range(3)))]


def sampled_surface_deviation(source: Path, output: Path,
                              cancelled: Callable[[], bool] = lambda: False) -> dict:
    """Return sampled bidirectional point-to-surface max/RMS diagnostics, or a skip reason."""
    if cancelled():
        raise Cancelled()
    source_triangles = _read_triangles(source, cancelled)
    output_triangles = _read_triangles(output, cancelled)
    if source_triangles is None or output_triangles is None:
        return {"status": "not_computed", "reason": "triangle_limit",
                "max_distance": None, "rms_distance": None}
    if not source_triangles or not output_triangles:
        return {"status": "not_computed", "reason": "empty_mesh",
                "max_distance": None, "rms_distance": None}
    output_tree, source_tree = _build(output_triangles, cancelled), _build(source_triangles, cancelled)
    source_samples, output_samples = _samples(source_triangles), _samples(output_triangles)
    squared = []
    for sample_index, point in enumerate(source_samples + output_samples):
        if sample_index % 32 == 0 and cancelled():
            raise Cancelled()
        tree = output_tree if sample_index < len(source_samples) else source_tree
        squared.append(_nearest_sq(point, tree))
    distances = [math.sqrt(value) for value in squared]
    return {"status": "sampled", "method": "bidirectional_vertex_and_centroid_to_triangle",
            "sample_count": len(distances), "max_distance": max(distances),
            "rms_distance": math.sqrt(math.fsum(squared) / len(squared)),
            "units": "source_model_units"}


def _raster_silhouette(triangles, first_axis, second_axis, low, high,
                       cancelled: Callable[[], bool]) -> list[bytearray] | None:
    resolution = SILHOUETTE_RESOLUTION
    extents = (high[first_axis] - low[first_axis], high[second_axis] - low[second_axis])
    if min(extents) <= max(1e-12, max(extents) * 1e-12):
        return None
    mask = [bytearray(resolution) for _ in range(resolution)]
    for index, triangle in enumerate(triangles):
        if index % 256 == 0 and cancelled():
            raise Cancelled()
        projected = [((point[first_axis] - low[first_axis]) / extents[0] * (resolution - 1),
                      (point[second_axis] - low[second_axis]) / extents[1] * (resolution - 1))
                     for point in triangle]
        min_y = max(0, math.ceil(min(point[1] for point in projected) - 0.5))
        max_y = min(resolution - 1, math.floor(max(point[1] for point in projected) - 0.5))
        for row_index in range(min_y, max_y + 1):
            if row_index % 32 == 0 and cancelled():
                raise Cancelled()
            scan_y = row_index + 0.5
            intersections = []
            for edge in range(3):
                first, second = projected[edge], projected[(edge + 1) % 3]
                if (first[1] <= scan_y < second[1]) or (second[1] <= scan_y < first[1]):
                    intersections.append(first[0] + (scan_y - first[1]) *
                                         (second[0] - first[0]) / (second[1] - first[1]))
            if len(intersections) < 2:
                continue
            start = max(0, math.ceil(min(intersections) - 0.5))
            end = min(resolution - 1, math.floor(max(intersections) - 0.5))
            if start <= end:
                mask[row_index][start:end + 1] = b"\x01" * (end - start + 1)
    return mask


def sampled_silhouette_error(source: Path, output: Path,
                             cancelled: Callable[[], bool] = lambda: False) -> dict:
    """Compare bounded orthographic silhouette masks along the three principal axes.

    Each view reports one minus raster-mask IoU on a shared source/output frame.
    This is a finite-resolution shape diagnostic, not a continuous silhouette bound.
    """
    if cancelled():
        raise Cancelled()
    source_triangles = _read_triangles(source, cancelled)
    output_triangles = _read_triangles(output, cancelled)
    if source_triangles is None or output_triangles is None:
        return {"status": "not_computed", "reason": "triangle_limit",
                "max_error": None, "mean_error": None, "views": []}
    if not source_triangles or not output_triangles:
        return {"status": "not_computed", "reason": "empty_mesh",
                "max_error": None, "mean_error": None, "views": []}
    combined = source_triangles + output_triangles
    low, high = _bounds(combined)
    views = []
    for axis, label in enumerate(("x", "y", "z")):
        if cancelled():
            raise Cancelled()
        projected_axes = tuple(value for value in range(3) if value != axis)
        source_mask = _raster_silhouette(source_triangles, *projected_axes, low, high, cancelled)
        output_mask = _raster_silhouette(output_triangles, *projected_axes, low, high, cancelled)
        if source_mask is None or output_mask is None:
            continue
        intersection = sum(sum(left == 1 and right == 1 for left, right in zip(source_row, output_row))
                           for source_row, output_row in zip(source_mask, output_mask))
        union = sum(sum(left == 1 or right == 1 for left, right in zip(source_row, output_row))
                    for source_row, output_row in zip(source_mask, output_mask))
        if union:
            views.append({"axis": label, "intersection_pixels": intersection,
                          "union_pixels": union, "error": 1.0 - intersection / union})
    if not views:
        return {"status": "not_computed", "reason": "degenerate_projection",
                "max_error": None, "mean_error": None, "views": []}
    errors = [view["error"] for view in views]
    return {"status": "sampled", "method": "three_axis_orthographic_raster_iou",
            "resolution": SILHOUETTE_RESOLUTION, "views": views,
            "max_error": max(errors), "mean_error": math.fsum(errors) / len(errors),
            "units": "fraction_of_projected_union_area"}
