"""Hollow cookie cutter walls from bounded SVG contours."""

import math
import struct

from .mesh import Cancelled, process_stl
from .mesh_edit import normal
from .mesh_boolean import manifold3d
from .svg_extrude import normalized_polygons


def _offset_contour(points, distance):
    """Offset one SVG contour and retain a one-to-one vertex correspondence."""
    count = len(points)
    contours = manifold3d.CrossSection([points]).offset(
        distance, manifold3d.JoinType.Miter, 2.0).to_polygons()
    if len(contours) != 1 or len(contours[0]) != count:
        raise ValueError("Cutter wall offset collapses or changes contour topology")
    contour = [tuple(float(value) for value in point) for point in contours[0]]
    indices = [min(range(count), key=lambda index: math.dist(point, contour[index]))
               for point in points]
    if len(set(indices)) != count:
        raise ValueError("Cutter wall offset cannot be paired to its SVG contour")
    steps = [(indices[(index + 1) % count] - indices[index]) % count
             for index in range(count)]
    if all(step == count - 1 for step in steps):
        contour.reverse()
        indices = [min(range(count), key=lambda index: math.dist(point, contour[index]))
                   for point in points]
        steps = [(indices[(index + 1) % count] - indices[index]) % count
                 for index in range(count)]
    if any(step != 1 for step in steps):
        raise ValueError("Cutter wall offset changes contour vertex order")
    ordered = [contour[index] for index in indices]
    if (max(point[0] for point in ordered) - min(point[0] for point in ordered) > 500
            or max(point[1] for point in ordered) - min(point[1] for point in ordered) > 500):
        raise ValueError("Cutter dimensions exceed 500 mm")
    return ordered


def create_cutter(source, destination, width, height, wall, tip, progress, cancelled):
    polygons = normalized_polygons(source, width, cancelled)

    def at(poly, index, z):
        return (*poly[index], z)

    triangles = []
    for polygon_index, points in enumerate(polygons):
        if cancelled():
            raise Cancelled()
        count = len(points)
        outer_base, outer_tip = _offset_contour(points, wall), _offset_contour(points, tip)
        for i in range(count):
            j = (i + 1) % count
            a, b, c, d = (at(outer_base, i, 0), at(outer_base, j, 0),
                          at(outer_tip, j, height), at(outer_tip, i, height))
            triangles.extend(((a, b, c), (a, c, d)))
            a, b, c, d = (at(points, i, 0), at(points, j, 0),
                          at(points, j, height), at(points, i, height))
            triangles.extend(((a, c, b), (a, d, c)))
            a, b, c, d = (at(outer_tip, i, height), at(outer_tip, j, height),
                          at(points, j, height), at(points, i, height))
            triangles.extend(((a, b, c), (a, c, d)))
            a, b, c, d = (at(outer_base, i, 0), at(outer_base, j, 0),
                          at(points, j, 0), at(points, i, 0))
            triangles.extend(((a, c, b), (a, d, c)))
        progress(0.4 * (polygon_index + 1) / len(polygons))

    with destination.open("xb") as output:
        output.write(b"Meshory cookie cutter mm".ljust(80, b"\0") + struct.pack("<I", len(triangles)))
        for i, triangle in enumerate(triangles):
            if i % 64 == 0:
                if cancelled():
                    raise Cancelled()
                progress(0.4 * i / len(triangles))
            output.write(struct.pack("<12fH", *normal(triangle),
                                     *(value for point in triangle for value in point), 0))
    result = process_stl(destination, None, 1, (0, 0, 0),
                         lambda value: progress(0.4 + 0.6 * value), cancelled)
    if result["degenerate_triangles"]:
        raise ValueError("Cutter dimensions exceed STL precision")
    return {**result, "format": "stl", "units": "mm", "template": "P31",
            "contours": len(polygons), "closed_manifold_output": True}
