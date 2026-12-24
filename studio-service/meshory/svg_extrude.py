"""Extrude bounded SVG contours, including flattened curves and through-holes."""

import math
import re
import struct
from xml.etree import ElementTree as ET

from .mesh import Cancelled, process_stl
from .mesh_boolean import from_triangles, subtract_closed_meshes, union_closed_meshes, to_triangles
from .mesh_edit import normal

NUMBER = r"[-+]?(?:\d+\.?\d*|\.\d+)(?:[eE][-+]?\d+)?"
LENGTH = re.compile(r"^\s*(" + NUMBER + r")\s*(px|in|cm|mm|pt|pc|q)?\s*$")
TOKEN = re.compile(NUMBER + r"|[A-Za-z]")
TRANSFORM_FUNCTION = re.compile(r"([A-Za-z]+)\s*\(([^()]*)\)")
TRANSFORM_SEPARATOR = re.compile(r"\s*(?:,\s*|\s+)\s*")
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


def length(token):
    """Parse a bounded SVG shape length and normalize absolute units to px."""
    match = LENGTH.fullmatch(token)
    if not match:
        raise ValueError("SVG shape lengths must use bounded absolute units")
    value = number(match.group(1))
    factor = {None: 1.0, "px": 1.0, "in": 96.0, "cm": 96 / 2.54,
              "mm": 96 / 25.4, "pt": 96 / 72, "pc": 16.0, "q": 96 / 101.6}[match.group(2)]
    return number(str(value * factor))


def _transform_arguments(text):
    values, cursor = [], 0
    for match in re.finditer(NUMBER, text):
        separator = text[cursor:match.start()]
        sign_separated = not separator and match.group()[0] in "+-"
        if values and not (TRANSFORM_SEPARATOR.fullmatch(separator) or sign_separated):
            raise ValueError("Invalid SVG transform argument separators")
        if not values and separator.strip():
            raise ValueError("Invalid SVG transform arguments")
        values.append(number(match.group()))
        cursor = match.end()
    if not values or text[cursor:].strip():
        raise ValueError("Invalid SVG transform arguments")
    return values


def _transform_points(points, text):
    if not text:
        return points
    matrices, cursor = [], 0
    for match in TRANSFORM_FUNCTION.finditer(text):
        separator = text[cursor:match.start()]
        if matrices and not TRANSFORM_SEPARATOR.fullmatch(separator):
            raise ValueError("Invalid SVG transform list")
        if not matrices and separator.strip():
            raise ValueError("Invalid SVG transform list")
        name, values = match.group(1), _transform_arguments(match.group(2))
        if name == "matrix" and len(values) == 6:
            matrix = values
        elif name == "translate" and len(values) in (1, 2):
            matrix = [1, 0, 0, 1, values[0], values[1] if len(values) == 2 else 0]
        elif name == "scale" and len(values) in (1, 2):
            matrix = [values[0], 0, 0, values[-1], 0, 0]
        elif name == "rotate" and len(values) in (1, 3):
            angle = math.radians(values[0])
            cosine, sine = math.cos(angle), math.sin(angle)
            cx, cy = values[1:] if len(values) == 3 else (0, 0)
            matrix = [cosine, sine, -sine, cosine,
                      cx - cosine*cx + sine*cy,
                      cy - sine*cx - cosine*cy]
        elif name in ("skewX", "skewY") and len(values) == 1:
            angle = math.radians(values[0])
            cosine = math.cos(angle)
            if abs(cosine) < 1e-8:
                raise ValueError("SVG skew angle is singular")
            tangent = math.tan(angle)
            matrix = [1, 0, tangent, 1, 0, 0] if name == "skewX" else [1, tangent, 0, 1, 0, 0]
        else:
            raise ValueError("Unsupported SVG transform function or argument count")
        if any(not math.isfinite(value) or abs(value) > 1_000_000 for value in matrix):
            raise ValueError("SVG transform exceeds supported bounds")
        matrices.append(matrix)
        cursor = match.end()
        if len(matrices) > 32:
            raise ValueError("SVG transform list exceeds 32 functions")
    if not matrices or text[cursor:].strip():
        raise ValueError("Invalid SVG transform list")

    # SVG transform lists behave like nested coordinate-system transforms:
    # each later matrix is post-multiplied, so the first listed transform is
    # the outermost one. Compose once to avoid repeatedly rounding vertices.
    combined = [1, 0, 0, 1, 0, 0]
    for a, b, c, d, e, f in matrices:
        p, q, r, s, t, u = combined
        combined = [p*a + r*b, q*a + s*b,
                    p*c + r*d, q*c + s*d,
                    p*e + r*f + t, q*e + s*f + u]
    a, b, c, d, e, f = combined
    return [(number(str(a*x + c*y + e)),
             number(str(b*x + d*y + f))) for x, y in points]


def _flatten_arc(start, rx, ry, rotation, large_arc, sweep, end):
    rx, ry = abs(rx), abs(ry)
    if rx == 0 or ry == 0:
        return [end]
    if start == end:
        return []
    phi = math.radians(rotation % 360)
    cos_phi, sin_phi = math.cos(phi), math.sin(phi)
    dx, dy = (start[0] - end[0]) / 2, (start[1] - end[1]) / 2
    x_prime = cos_phi * dx + sin_phi * dy
    y_prime = -sin_phi * dx + cos_phi * dy
    radii_scale = x_prime*x_prime/(rx*rx) + y_prime*y_prime/(ry*ry)
    if radii_scale > 1:
        factor = math.sqrt(radii_scale)
        rx, ry = rx*factor, ry*factor
    numerator = max(0.0, rx*rx*ry*ry - rx*rx*y_prime*y_prime - ry*ry*x_prime*x_prime)
    denominator = rx*rx*y_prime*y_prime + ry*ry*x_prime*x_prime
    coefficient = (-1 if large_arc == sweep else 1) * math.sqrt(numerator / denominator)
    cx_prime = coefficient * rx * y_prime / ry
    cy_prime = coefficient * -ry * x_prime / rx
    cx = cos_phi*cx_prime - sin_phi*cy_prime + (start[0] + end[0])/2
    cy = sin_phi*cx_prime + cos_phi*cy_prime + (start[1] + end[1])/2
    ux, uy = (x_prime-cx_prime)/rx, (y_prime-cy_prime)/ry
    vx, vy = (-x_prime-cx_prime)/rx, (-y_prime-cy_prime)/ry
    theta = math.atan2(uy, ux)
    delta = math.atan2(ux*vy-uy*vx, ux*vx+uy*vy)
    if sweep and delta < 0:
        delta += 2*math.pi
    elif not sweep and delta > 0:
        delta -= 2*math.pi
    segments = max(1, min(32, math.ceil(abs(delta)/(math.pi/8))))
    points = []
    for step in range(1, segments):
        angle = theta + delta*step/segments
        x = rx*math.cos(angle)
        y = ry*math.sin(angle)
        points.append((cos_phi*x - sin_phi*y + cx,
                       sin_phi*x + cos_phi*y + cy))
    points.append(end)
    return points


def _read_shape(shape, inherited_transform=""):
    allowed = {"id", "fill", "points", "d", "transform"}
    if shape.tag in ("rect", NS + "rect"):
        allowed = {"id", "fill", "x", "y", "width", "height", "rx", "ry", "transform"}
    elif shape.tag in ("circle", NS + "circle"):
        allowed = {"id", "fill", "cx", "cy", "r", "transform"}
    elif shape.tag in ("ellipse", NS + "ellipse"):
        allowed = {"id", "fill", "cx", "cy", "rx", "ry", "transform"}
    if len(shape) or set(shape.attrib) - allowed or shape.attrib.get("fill") == "none":
        raise ValueError("SVG styles and nested shapes are unsupported")
    if shape.tag in ("circle", NS + "circle", "ellipse", NS + "ellipse"):
        center_x = length(shape.attrib.get("cx", "0"))
        center_y = length(shape.attrib.get("cy", "0"))
        if shape.tag in ("circle", NS + "circle"):
            if "r" not in shape.attrib:
                raise ValueError("SVG circles require a radius")
            radius_x = radius_y = length(shape.attrib["r"])
        else:
            if "rx" not in shape.attrib or "ry" not in shape.attrib:
                raise ValueError("SVG ellipses require horizontal and vertical radii")
            radius_x, radius_y = length(shape.attrib["rx"]), length(shape.attrib["ry"])
        if radius_x <= 0 or radius_y <= 0:
            raise ValueError("SVG circle and ellipse radii must be positive")
        points = [(center_x + radius_x * math.cos(math.tau * step / 64),
                   center_y + radius_y * math.sin(math.tau * step / 64))
                  for step in range(64)]
    elif shape.tag in ("rect", NS + "rect"):
        if "width" not in shape.attrib or "height" not in shape.attrib:
            raise ValueError("SVG rectangles require width and height")
        x, y = length(shape.attrib.get("x", "0")), length(shape.attrib.get("y", "0"))
        width, height = length(shape.attrib["width"]), length(shape.attrib["height"])
        if width <= 0 or height <= 0:
            raise ValueError("SVG rectangle dimensions must be positive")
        rx, ry = length(shape.attrib.get("rx", shape.attrib.get("ry", "0"))), \
            length(shape.attrib.get("ry", shape.attrib.get("rx", "0")))
        if rx < 0 or ry < 0:
            raise ValueError("SVG rectangle corner radii cannot be negative")
        if rx == 0 or ry == 0:
            points = [(x, y), (x + width, y), (x + width, y + height), (x, y + height)]
        else:
            rx, ry = min(rx, width / 2), min(ry, height / 2)
            points = []
            for center_x, center_y, start in (
                    (x + rx, y + ry, math.pi),
                    (x + width - rx, y + ry, 1.5 * math.pi),
                    (x + width - rx, y + height - ry, 0),
                    (x + rx, y + height - ry, 0.5 * math.pi)):
                for step in range(9):
                    angle = start + step * math.pi / 16
                    points.append((center_x + rx * math.cos(angle),
                                   center_y + ry * math.sin(angle)))
    elif shape.tag in ("polygon", NS+"polygon") and "points" in shape.attrib and "d" not in shape.attrib:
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
                if command not in ("M","L","H","V","Q","C","A") or (command == "M" and points):
                    raise ValueError("Only bounded absolute SVG path commands are supported")
            if command in ("M","L") and i+1 < len(values):
                points.append((number(values[i]),number(values[i+1])))
                i += 2
                command = "L"
            elif command in ("H","V") and points and i < len(values):
                v = number(values[i]); i += 1
                points.append((v,points[-1][1]) if command == "H" else (points[-1][0],v))
            elif command == "Q" and points and i + 3 < len(values):
                start = points[-1]
                control = (number(values[i]), number(values[i+1]))
                end = (number(values[i+2]), number(values[i+3]))
                i += 4
                for step in range(1, 9):
                    t = step / 8
                    u = 1 - t
                    points.append((u*u*start[0] + 2*u*t*control[0] + t*t*end[0],
                                   u*u*start[1] + 2*u*t*control[1] + t*t*end[1]))
            elif command == "C" and points and i + 5 < len(values):
                start = points[-1]
                control_a = (number(values[i]), number(values[i+1]))
                control_b = (number(values[i+2]), number(values[i+3]))
                end = (number(values[i+4]), number(values[i+5]))
                i += 6
                for step in range(1, 9):
                    t = step / 8
                    u = 1 - t
                    points.append((u**3*start[0] + 3*u*u*t*control_a[0]
                                   + 3*u*t*t*control_b[0] + t**3*end[0],
                                   u**3*start[1] + 3*u*u*t*control_a[1]
                                   + 3*u*t*t*control_b[1] + t**3*end[1]))
            elif command == "A" and points and i + 6 < len(values):
                rx, ry, rotation = (number(values[i+j]) for j in range(3))
                large_value, sweep_value = number(values[i+3]), number(values[i+4])
                if large_value not in (0, 1) or sweep_value not in (0, 1):
                    raise ValueError("SVG arc flags must be zero or one")
                end = (number(values[i+5]), number(values[i+6]))
                i += 7
                points.extend(_flatten_arc(points[-1], rx, ry, rotation,
                                           bool(large_value), bool(sweep_value), end))
            else:
                raise ValueError("Invalid SVG path command")
            if len(points) > 256:
                raise ValueError("SVG path exceeds 256 flattened vertices")
        if not values or values[-1] != "Z":
            raise ValueError("SVG path must end with Z")
    else:
        raise ValueError("SVG must contain a polygon or closed absolute path")
    if len(points) > 1 and points[0] == points[-1]:
        points.pop()
    if not 3 <= len(points) <= 256 or len(set(points)) != len(points):
        raise ValueError("SVG requires 3 to 256 distinct vertices")
    transform = " ".join(value for value in
                         (inherited_transform, shape.attrib.get("transform", "")) if value)
    return _transform_points(points, transform)


def read_polygons(source):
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
    if (root.tag not in ("svg", NS+"svg") or
            set(root.attrib) - {"width", "height", "viewBox", "version", "transform"}):
        raise ValueError("SVG must contain supported elements and attributes")
    polygons, nodes = [], 0

    def visit(element, inherited_transform, depth):
        nonlocal nodes
        nodes += 1
        if nodes > 64 or depth > 8:
            raise ValueError("SVG group nesting exceeds supported limits")
        own_transform = element.attrib.get("transform", "")
        transform = " ".join(value for value in (inherited_transform, own_transform) if value)
        if element.tag in ("g", NS+"g"):
            if set(element.attrib) - {"id", "transform"} or not len(element):
                raise ValueError("SVG groups must be non-empty and use supported attributes")
            for child in element:
                visit(child, transform, depth + 1)
            return
        polygons.append(_read_shape(element, inherited_transform))
        if len(polygons) > 16:
            raise ValueError("SVG must contain at most 16 polygons or paths")

    root_transform = root.attrib.get("transform", "")
    for child in root:
        visit(child, root_transform, 0)
    if not 1 <= len(polygons) <= 16:
        raise ValueError("SVG must contain 1 to 16 polygons or paths")
    if sum(map(len, polygons)) > 512:
        raise ValueError("SVG exceeds the total vertex limit")
    return polygons


def read_polygon(source):
    polygons = read_polygons(source)
    if len(polygons) != 1:
        raise ValueError("This operation accepts exactly one SVG contour")
    return polygons[0]


def cross(a,b,c):
    return (b[0]-a[0])*(c[1]-a[1])-(b[1]-a[1])*(c[0]-a[0])


def _segments_intersect(a, b, c, d):
    def on_segment(p, q, r):
        return cross(p, q, r) == 0 and all(min(p[k], q[k]) <= r[k] <= max(p[k], q[k]) for k in range(2))
    ab_c, ab_d = cross(a, b, c), cross(a, b, d)
    cd_a, cd_b = cross(c, d, a), cross(c, d, b)
    return ((ab_c * ab_d < 0 and cd_a * cd_b < 0) or on_segment(a, b, c) or
            on_segment(a, b, d) or on_segment(c, d, a) or on_segment(c, d, b))


def _point_inside(point, polygon):
    x, y = point
    inside = False
    for index, a in enumerate(polygon):
        b = polygon[(index + 1) % len(polygon)]
        if (a[1] > y) != (b[1] > y) and x < (b[0] - a[0]) * (y - a[1]) / (b[1] - a[1]) + a[0]:
            inside = not inside
    return inside


def normalized_polygons(source, width, cancelled):
    polygons = read_polygons(source)
    min_x = min(p[0] for polygon in polygons for p in polygon)
    max_x = max(p[0] for polygon in polygons for p in polygon)
    min_y = min(p[1] for polygon in polygons for p in polygon)
    max_y = max(p[1] for polygon in polygons for p in polygon)
    if max_x == min_x or max_y == min_y or width*(max_y-min_y)/(max_x-min_x) > 500:
        raise ValueError("SVG dimensions exceed the supported bounds")
    scale = width/(max_x-min_x)
    polygons = [[((x-min_x)*scale,(max_y-y)*scale) for x,y in polygon] for polygon in polygons]
    for polygon in polygons:
        n = len(polygon)
        for i in range(n):
            if cancelled():
                raise Cancelled()
            a, b = polygon[i], polygon[(i+1)%n]
            for j in range(i+1,n):
                if j == i+1 or (i == 0 and j == n-1):
                    continue
                if _segments_intersect(a,b,polygon[j],polygon[(j+1)%n]):
                    raise ValueError("Self-intersecting SVG polygons are unsupported")
        area = sum(polygon[i][0]*polygon[(i+1)%n][1]-polygon[(i+1)%n][0]*polygon[i][1] for i in range(n))
        if area == 0:
            raise ValueError("SVG polygon has zero area")
        if area < 0:
            polygon.reverse()
    for i, polygon in enumerate(polygons):
        for other in polygons[i+1:]:
            if any(_segments_intersect(a, polygon[(index+1)%len(polygon)], b, other[(j+1)%len(other)])
                   for index, a in enumerate(polygon) for j, b in enumerate(other)):
                raise ValueError("SVG contours must not intersect or touch; holes are unsupported")
    return polygons


def _contour_depths(polygons):
    """Return even-odd nesting depth for nonintersecting SVG contours."""
    areas = [abs(sum(polygon[i][0] * polygon[(i+1) % len(polygon)][1]
                     - polygon[(i+1) % len(polygon)][0] * polygon[i][1]
                     for i in range(len(polygon))) / 2) for polygon in polygons]
    parents = []
    for index, polygon in enumerate(polygons):
        containers = [other for other, candidate in enumerate(polygons)
                      if other != index and _point_inside(polygon[0], candidate)]
        parents.append(min(containers, key=lambda other: areas[other]) if containers else None)
    depths = []
    for index in range(len(polygons)):
        depth, parent, visited = 0, parents[index], {index}
        while parent is not None:
            if parent in visited:
                raise ValueError("SVG contour containment is cyclic")
            visited.add(parent)
            depth += 1
            parent = parents[parent]
        depths.append(depth)
    return parents, depths


def normalized_polygon(source, width, cancelled):
    polygons = normalized_polygons(source, width, cancelled)
    if len(polygons) != 1:
        raise ValueError("This operation accepts exactly one SVG contour")
    return polygons[0]


def _triangulate(points):
    n = len(points)
    remaining, caps = list(range(n)), []
    while len(remaining) > 3:
        for i, b in enumerate(remaining):
            a, c = remaining[i-1], remaining[(i+1) % len(remaining)]
            if cross(points[a], points[b], points[c]) <= 0:
                continue
            if any(all(cross(points[x], points[y], points[p]) >= 0
                       for x, y in ((a, b), (b, c), (c, a)))
                   for p in remaining if p not in (a, b, c)):
                continue
            caps.append((a, b, c))
            remaining.pop(i)
            break
        else:
            raise ValueError("SVG polygon cannot be triangulated")
    caps.append(tuple(remaining))
    return caps


def _extruded_polygon(points, height):
    caps = _triangulate(points)
    n = len(points)

    def point(index, z):
        return (*points[index], z)

    triangles = []
    for a, b, c in caps:
        triangles.extend(((point(a, height), point(b, height), point(c, height)),
                          (point(c, 0), point(b, 0), point(a, 0))))
    for a in range(n):
        b = (a + 1) % n
        triangles.extend(((point(a, 0), point(b, 0), point(b, height)),
                          (point(a, 0), point(b, height), point(a, height))))
    return from_triangles(triangles), caps


def _bridge_polygon(island, hole, outer, width):
    caps = _triangulate(island)
    a, b, c = (island[index] for index in caps[0])
    anchor = ((a[0] + b[0] + c[0]) / 3, (a[1] + b[1] + c[1]) / 3)
    candidates = []
    for index, start in enumerate(hole):
        end = hole[(index + 1) % len(hole)]
        delta = (end[0] - start[0], end[1] - start[1])
        length_sq = delta[0] ** 2 + delta[1] ** 2
        t = max(0.0, min(1.0, ((anchor[0] - start[0]) * delta[0]
                              + (anchor[1] - start[1]) * delta[1]) / length_sq))
        point = (start[0] + t * delta[0], start[1] + t * delta[1])
        candidates.append((math.dist(anchor, point), point))
    _, boundary = min(candidates, key=lambda item: item[0])
    direction = (boundary[0] - anchor[0], boundary[1] - anchor[1])
    length = math.hypot(*direction)
    if length <= 1e-6:
        raise ValueError("Stencil island is too close to its hole boundary for a bridge")
    unit = (direction[0] / length, direction[1] / length)
    end = (boundary[0] + unit[0] * max(0.5, width / 2),
           boundary[1] + unit[1] * max(0.5, width / 2))
    perpendicular = (-unit[1] * width / 2, unit[0] * width / 2)
    polygon = [
        (anchor[0] + perpendicular[0], anchor[1] + perpendicular[1]),
        (end[0] + perpendicular[0], end[1] + perpendicular[1]),
        (end[0] - perpendicular[0], end[1] - perpendicular[1]),
        (anchor[0] - perpendicular[0], anchor[1] - perpendicular[1]),
    ]
    if not all(_point_inside(point, outer) for point in polygon[1:3]):
        raise ValueError("Stencil bridge width reaches outside the enclosing contour")
    if sum(polygon[i][0] * polygon[(i+1) % 4][1]
           - polygon[(i+1) % 4][0] * polygon[i][1] for i in range(4)) < 0:
        polygon.reverse()
    return polygon


def extrude_svg(source, destination, width, height, progress, cancelled, bridge_mm=0):
    if not math.isfinite(bridge_mm) or not 0 <= bridge_mm <= 10:
        raise ValueError("Stencil bridge width must be between 0 and 10 mm")
    polygons = normalized_polygons(source, width, cancelled)
    parents, depths = _contour_depths(polygons)
    shells = []
    for polygon_index, points in enumerate(polygons):
        if cancelled():
            raise Cancelled()
        shell, _ = _extruded_polygon(points, height)
        shells.append(shell)
        progress(0.65 * (polygon_index+1) / len(polygons))
    if cancelled():
        raise Cancelled()
    children = {index: [] for index in range(len(polygons))}
    roots = []
    for index, parent in enumerate(parents):
        if parent is None:
            roots.append(index)
        else:
            children[parent].append(index)

    def region(index):
        holes = [shells[child] for child in children[index]
                 if depths[child] == depths[index] + 1]
        result = subtract_closed_meshes(shells[index], holes)
        islands = [region(island) for hole in children[index]
                   if depths[hole] == depths[index] + 1
                   for island in children[hole]
                   if depths[island] == depths[index] + 2]
        return union_closed_meshes((result, *islands)) if islands else result

    solid = union_closed_meshes(region(root) for root in roots)
    bridge_solids = []
    if bridge_mm:
        for island_index, parent_hole in enumerate(parents):
            if parent_hole is None or depths[island_index] % 2:
                continue
            enclosing = parents[parent_hole]
            if enclosing is None:
                continue
            bridge = _bridge_polygon(polygons[island_index], polygons[parent_hole],
                                     polygons[enclosing], bridge_mm)
            bridge_solids.append(_extruded_polygon(bridge, height)[0])
    if bridge_solids:
        solid = union_closed_meshes((solid, *bridge_solids))
    if solid.num_tri() > 1_000_000:
        raise ValueError("SVG extrusion exceeds the bounded triangle limit")
    triangles = list(to_triangles(solid))
    if cancelled():
        raise Cancelled()
    with destination.open("xb") as output:
        output.write(b"Meshory SVG extrusion mm".ljust(80,b"\0") + struct.pack("<I",len(triangles)))
        for triangle in triangles:
            output.write(struct.pack("<12fH",*normal(triangle),*(v for p in triangle for v in p),0))
    result = process_stl(destination, None, 1, (0,0,0),
                         lambda value: progress(0.7 + 0.3 * value), cancelled)
    if result["degenerate_triangles"]:
        raise ValueError("SVG dimensions exceed STL precision")
    return {**result,"format":"stl","units":"mm","contours":len(polygons),
            "holes":sum(depth % 2 for depth in depths),
            "bridges":len(bridge_solids), "bridge_width_mm":bridge_mm,
            "components":len(solid.decompose()),
            "solid_volume_mm3":solid.volume(), "closed_manifold_output":True}
