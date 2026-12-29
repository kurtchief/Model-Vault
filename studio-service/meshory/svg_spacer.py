"""Validated SVG outlines for dimension-driven spacer bodies."""

import math
import os
import tempfile
from pathlib import Path

from .mesh import Cancelled
from .svg_extrude import _contour_depths, extrude_svg, normalized_polygons


def _centroid(points):
    twice_area = sum(points[i][0] * points[(i + 1) % len(points)][1]
                     - points[(i + 1) % len(points)][0] * points[i][1]
                     for i in range(len(points)))
    if abs(twice_area) < 1e-9:
        raise ValueError("SVG spacer bore has zero area")
    x = sum((points[i][0] + points[(i + 1) % len(points)][0])
            * (points[i][0] * points[(i + 1) % len(points)][1]
               - points[(i + 1) % len(points)][0] * points[i][1])
            for i in range(len(points))) / (3 * twice_area)
    y = sum((points[i][1] + points[(i + 1) % len(points)][1])
            * (points[i][0] * points[(i + 1) % len(points)][1]
               - points[(i + 1) % len(points)][0] * points[i][1])
            for i in range(len(points))) / (3 * twice_area)
    return x, y


def _segment_distance(point, start, end):
    delta = (end[0] - start[0], end[1] - start[1])
    length_squared = delta[0] ** 2 + delta[1] ** 2
    if length_squared <= 1e-18:
        return math.dist(point, start)
    offset = (point[0] - start[0], point[1] - start[1])
    fraction = max(0.0, min(1.0,
        (offset[0] * delta[0] + offset[1] * delta[1]) / length_squared))
    closest = (start[0] + fraction * delta[0], start[1] + fraction * delta[1])
    return math.dist(point, closest)


def inspect_svg_spacer_profile(source: Path, outer_diameter: float,
                               nominal_bore: float, clearance: float,
                               cancelled=lambda: False):
    """Require one enclosing outline and up to four dimensioned circular bores."""
    if cancelled():
        raise Cancelled()
    polygons = normalized_polygons(source, outer_diameter, cancelled)
    if not 2 <= len(polygons) <= 5:
        raise ValueError("SVG spacer profile needs one outer contour and one to four bores")
    _, depths = _contour_depths(polygons)
    if sorted(depths) != [0] + [1] * (len(polygons) - 1):
        raise ValueError("SVG spacer bores must be separate holes inside the outer contour")
    outer = polygons[depths.index(0)]
    target_bore = nominal_bore + clearance
    tolerance = max(0.05, target_bore * 0.015)
    bores = []
    for bore in (polygons[index] for index, depth in enumerate(depths) if depth == 1):
        center = _centroid(bore)
        radii = [math.dist(center, point) for point in bore]
        radius = sum(radii) / len(radii)
        if radius <= 0 or max(abs(value - radius) for value in radii) / radius > 0.035:
            raise ValueError("Each SVG spacer bore must be circular within 3.5 percent")
        measured_bore = 2 * radius
        if abs(measured_bore - target_bore) > tolerance:
            raise ValueError("Each SVG bore diameter must match nominal bore plus clearance")
        radial_wall = min(_segment_distance(center, outer[i], outer[(i + 1) % len(outer)])
                          for i in range(len(outer))) - radius
        if radial_wall < 0.8:
            raise ValueError("SVG spacer needs at least 0.8 mm of radial wall around every bore")
        bores.append((center, radius, radial_wall, measured_bore))
    for index, (center, radius, _, _) in enumerate(bores):
        for other_center, other_radius, _, _ in bores[index + 1:]:
            if math.dist(center, other_center) < radius + other_radius + 1.6:
                raise ValueError("SVG spacer bores need at least 1.6 mm of material between them")
    if cancelled():
        raise Cancelled()
    radial_wall = min(bore[2] for bore in bores)
    return {
        "profile_width_mm": outer_diameter,
        "profile_depth_mm": max(point[1] for point in outer) - min(point[1] for point in outer),
        "bore_diameter_mm": sum(bore[3] for bore in bores) / len(bores),
        "bore_count": len(bores),
        "bore_diameters_mm": [bore[3] for bore in bores],
        "bore_centers_mm": [list(bore[0]) for bore in bores],
        "minimum_radial_wall_mm": radial_wall,
    }


def create_svg_spacer(recipe: dict, source: Path, destination: Path,
                      progress, cancelled):
    """Extrude an accepted sketch profile and return the standard X10 fit report."""
    if recipe.get("flange_diameter", 0):
        raise ValueError("SVG spacer profiles do not support an additional flange")
    inspection = inspect_svg_spacer_profile(
        source, recipe["outer_diameter"], recipe["nominal_bore"],
        recipe["clearance"], cancelled)
    with tempfile.TemporaryDirectory(prefix=".meshory-x10-", dir=destination.parent) as work_dir:
        staged = Path(work_dir) / "svg-spacer.stl"
        result = extrude_svg(source, staged, recipe["outer_diameter"],
                             recipe["height"], progress, cancelled)
        if os.name == "nt":
            os.rename(staged, destination)
        else:
            os.link(staged, destination)
    bore = recipe["nominal_bore"] + recipe["clearance"]
    envelope = [result["bounds_max"][axis] - result["bounds_min"][axis]
                for axis in range(3)]
    report = {
        "fit_check": "dimension_only",
        "nominal_bore_mm": recipe["nominal_bore"],
        "bore_diameter_mm": inspection["bore_diameter_mm"],
        "bore_count": inspection["bore_count"],
        "bore_diameters_mm": inspection["bore_diameters_mm"],
        "bore_centers_mm": inspection["bore_centers_mm"],
        "target_bore_diameter_mm": bore,
        "radial_wall_mm": inspection["minimum_radial_wall_mm"],
        "diametral_clearance_mm": recipe["clearance"],
        "flange_diameter_mm": None,
        "flange_height_mm": 0,
        "profile_width_mm": inspection["profile_width_mm"],
        "profile_depth_mm": inspection["profile_depth_mm"],
        "overall_envelope_mm": envelope,
        "overall_height_mm": envelope[2],
        "profile_svg_sha256": recipe["profile_svg_sha256"],
    }
    return {**result, "format": "stl", "units": "mm", "dimensions_mm": envelope,
            "template": "X10", "fit_report": report}
