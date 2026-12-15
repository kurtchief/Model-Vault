"""Extrude one simple, closed SVG polygon or straight-line path."""

import math
import re
import struct
from xml.etree import ElementTree as ET

from .mesh import Cancelled, process_stl
from .mesh_edit import normal

NUMBER = r"[-+]?(?:\d+\.?\d*|\.\d+)(?:[eE][-+]?\d+)?"
TOKEN = re.compile(NUMBER + r"|[A-Za-z]")
NS = "{http://www.w3.org/2000/svg}"


def tokens(text):
    result, end = [], 0
    for match in TOKEN.finditer(text):
        if text[end:match.start()].strip(" ,\t\r\n"):
            raise ValueError("Unsupported SVG coordinate syntax")
        result.append(match.group())
        end = match.end()
    if text[end:].strip(" ,\t\r\n") or len(result) > 2048:
        raise ValueError("SVG path exceeds supported limits")
    return result


def number(token):
    try:
        value = float(token)
    except ValueError:
        raise ValueError("Expected an SVG coordinate") from None
    if not math.isfinite(value) or abs(value) > 1_000_000:
        raise ValueError("SVG coordinate exceeds supported bounds")
    return value


def read_polygon(source):
    if source.stat().st_size > 256 * 1024:
        raise ValueError("SVG exceeds 256 KiB")
    try:
        text = source.read_text(encoding="utf-8-sig")
        text = re.sub(r"^\s*<\?xml\s+[^?]*\?>", "", text, count=1)
        if "<!" in text or "<?" in text:
            raise ValueError("SVG declarations and processing instructions are unsupported")
        root = ET.fromstring(text)
    except (UnicodeError, ET.ParseError):
        raise ValueError("Invalid UTF-8 SVG") from None
    if root.tag not in ("svg", NS+"svg") or set(root.attrib) - {"width","height","viewBox","version"} or len(root) != 1:
        raise ValueError("SVG must contain one untransformed polygon or path")
    shape = root[0]
    if len(shape) or set(shape.attrib) - {"id","fill","points","d"} or shape.attrib.get("fill") == "none":
        raise ValueError("SVG styles, transforms and nested shapes are unsupported")
    if shape.tag in ("polygon", NS+"polygon") and "points" in shape.attrib and "d" not in shape.attrib:
        values = [number(t) for t in tokens(shape.attrib["points"])]
        if len(values) % 2:
            raise ValueError("Polygon requires coordinate pairs")
        points = list(zip(values[::2],values[1::2]))
    elif shape.tag in ("path", NS+"path") and "d" in shape.attrib and "points" not in shape.attrib:
        values = tokens(shape.attrib["d"])
        if not values or values[0] != "M":
            raise ValueError("SVG path must begin with M")
        points, i, command = [], 0, None
        while i < len(values):
            if values[i].isalpha():
                command = values[i]
                i += 1
                if command == "Z":
                    if i != len(values) or not points:
                        raise ValueError("Only one closed SVG path is supported")
                    break
                if command not in ("M","L","H","V") or (command == "M" and points):
                    raise ValueError("Only absolute straight-line SVG commands are supported")
            if command in ("M","L") and i+1 < len(values):
                points.append((number(values[i]),number(values[i+1])))
                i += 2
                command = "L"
            elif command in ("H","V") and points and i < len(values):
                v = number(values[i]); i += 1
                points.append((v,points[-1][1]) if command == "H" else (points[-1][0],v))
            else:
                raise ValueError("Invalid SVG path command")
        if not values or values[-1] != "Z":
            raise ValueError("SVG path must end with Z")
    else:
        raise ValueError("SVG must contain a polygon or closed straight-line path")
    if len(points) > 1 and points[0] == points[-1]:
        points.pop()
    if not 3 <= len(points) <= 256 or len(set(points)) != len(points):
        raise ValueError("SVG requires 3 to 256 distinct vertices")
    return points


def cross(a,b,c):
    return (b[0]-a[0])*(c[1]-a[1])-(b[1]-a[1])*(c[0]-a[0])


def normalized_polygon(source, width, cancelled):
    points = read_polygon(source)
    min_x, max_x = min(p[0] for p in points), max(p[0] for p in points)
    min_y, max_y = min(p[1] for p in points), max(p[1] for p in points)
    if max_x == min_x or max_y == min_y or width*(max_y-min_y)/(max_x-min_x) > 500:
        raise ValueError("SVG dimensions exceed the supported bounds")
    scale = width/(max_x-min_x)
    points = [((x-min_x)*scale,(max_y-y)*scale) for x,y in points]
    def on_segment(a,b,p):
        return cross(a,b,p) == 0 and all(min(a[k],b[k]) <= p[k] <= max(a[k],b[k]) for k in range(2))
    n = len(points)
    for i in range(n):
        if cancelled():
            raise Cancelled()
        a,b = points[i],points[(i+1)%n]
        for j in range(i+1,n):
            if j == i+1 or (i == 0 and j == n-1):
                continue
            c,d = points[j],points[(j+1)%n]
            if (cross(a,b,c)*cross(a,b,d) < 0 and cross(c,d,a)*cross(c,d,b) < 0) or any(
                (on_segment(a,b,c),on_segment(a,b,d),on_segment(c,d,a),on_segment(c,d,b))):
                raise ValueError("Self-intersecting SVG polygons are unsupported")
    area = sum(points[i][0]*points[(i+1)%n][1]-points[(i+1)%n][0]*points[i][1] for i in range(n))
    if area == 0:
        raise ValueError("SVG polygon has zero area")
    if area < 0:
        points.reverse()
    return points


def extrude_svg(source, destination, width, height, progress, cancelled):
    points = normalized_polygon(source, width, cancelled)
    n = len(points)
    remaining, caps = list(range(n)), []
    while len(remaining) > 3:
        for i,b in enumerate(remaining):
            a,c = remaining[i-1],remaining[(i+1)%len(remaining)]
            if cross(points[a],points[b],points[c]) <= 0:
                continue
            if any(all(cross(points[x],points[y],points[p]) >= 0 for x,y in ((a,b),(b,c),(c,a)))
                   for p in remaining if p not in (a,b,c)):
                continue
            caps.append((a,b,c)); remaining.pop(i); break
        else:
            raise ValueError("SVG polygon cannot be triangulated")
    caps.append(tuple(remaining))
    def point(i,z):
        return (*points[i],z)
    triangles = []
    for a,b,c in caps:
        triangles.extend(((point(a,height),point(b,height),point(c,height)),
                          (point(c,0),point(b,0),point(a,0))))
    for a in range(n):
        b = (a+1)%n
        triangles.extend(((point(a,0),point(b,0),point(b,height)),
                          (point(a,0),point(b,height),point(a,height))))
    with destination.open("xb") as output:
        output.write(b"Meshory SVG extrusion mm".ljust(80,b"\0") + struct.pack("<I",len(triangles)))
        for triangle in triangles:
            output.write(struct.pack("<12fH",*normal(triangle),*(v for p in triangle for v in p),0))
    result = process_stl(destination, None, 1, (0,0,0), progress, cancelled)
    if result["degenerate_triangles"]:
        raise ValueError("SVG dimensions exceed STL precision")
    return {**result,"format":"stl","units":"mm"}
