"""Hollow cutter from a convex SVG outline with a tapered outer wall."""

import math
import struct

from .mesh import Cancelled, process_stl
from .mesh_edit import normal
from .svg_extrude import cross, normalized_polygon


def create_cutter(source, destination, width, height, wall, tip, progress, cancelled):
    points = normalized_polygon(source, width, cancelled)
    count = len(points)
    if any(cross(points[i-1], points[i], points[(i+1)%count]) <= 0 for i in range(count)):
        raise ValueError("Cookie cutters currently require a strictly convex outline")
    normals = []
    for i in range(count):
        a,b = points[i],points[(i+1)%count]
        dx,dy = b[0]-a[0],b[1]-a[1]
        length = math.hypot(dx,dy)
        normals.append((dy/length,-dx/length))

    def offset(distance):
        result = []
        for i,p in enumerate(points):
            a,b = normals[i-1],normals[i]
            divisor = 1+a[0]*b[0]+a[1]*b[1]
            if divisor < 0.02:
                raise ValueError("SVG corner is too sharp for a cutter wall")
            result.append(tuple(p[k] + (a[k]+b[k])*distance/divisor for k in range(2)))
        if max(p[0] for p in result)-min(p[0] for p in result) > 500 or max(p[1] for p in result)-min(p[1] for p in result) > 500:
            raise ValueError("Cutter dimensions exceed 500 mm")
        return result

    outer_base, outer_tip = offset(wall), offset(tip)
    def at(poly, index, z):
        return (*poly[index],z)

    triangles = []
    for i in range(count):
        j = (i+1)%count
        a,b,c,d = at(outer_base,i,0),at(outer_base,j,0),at(outer_tip,j,height),at(outer_tip,i,height)
        triangles.extend(((a,b,c),(a,c,d)))
        a,b,c,d = at(points,i,0),at(points,j,0),at(points,j,height),at(points,i,height)
        triangles.extend(((a,c,b),(a,d,c)))
        a,b,c,d = at(outer_tip,i,height),at(outer_tip,j,height),at(points,j,height),at(points,i,height)
        triangles.extend(((a,b,c),(a,c,d)))
        a,b,c,d = at(outer_base,i,0),at(outer_base,j,0),at(points,j,0),at(points,i,0)
        triangles.extend(((a,c,b),(a,d,c)))
    with destination.open("xb") as output:
        output.write(b"Meshory cookie cutter mm".ljust(80,b"\0") + struct.pack("<I",len(triangles)))
        for i, triangle in enumerate(triangles):
            if i % 64 == 0:
                if cancelled():
                    raise Cancelled()
                progress(0.5*i/len(triangles))
            output.write(struct.pack("<12fH",*normal(triangle),*(v for p in triangle for v in p),0))
    result = process_stl(destination, None, 1, (0,0,0), lambda p: progress(0.5+0.5*p), cancelled)
    if result["degenerate_triangles"]:
        raise ValueError("Cutter dimensions exceed STL precision")
    return {**result,"format":"stl","units":"mm","template":"P31"}
