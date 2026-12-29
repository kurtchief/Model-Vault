"""Extrude bounded SVG contours, including flattened curves and through-holes."""

import math
import re
import struct
from xml.etree import ElementTree as ET

from manifold3d import CrossSection, FillRule, JoinType

from .font_masks import FONT_CHOICES, font_info
from .font_vectors import render_font_contours
from .mesh import Cancelled, process_stl
from .mesh_boolean import from_triangles, subtract_closed_meshes, union_closed_meshes, to_triangles
from .mesh_edit import normal

NUMBER = r"[-+]?(?:\d+\.?\d*|\.\d+)(?:[eE][-+]?\d+)?"
LENGTH = re.compile(r"^\s*(" + NUMBER + r")\s*(px|in|cm|mm|pt|pc|q|rem|em|ex|%)?\s*$")
TOKEN = re.compile(NUMBER + r"|[A-Za-z]")
PATH_TOKEN = re.compile(r"[MmLlHhVvQqCcAaZz]|" + NUMBER
                        + r"(?:px|in|cm|mm|pt|pc|q|rem|em|ex|%)?")
TRANSFORM_FUNCTION = re.compile(r"([A-Za-z]+)\s*\(([^()]*)\)")
TRANSFORM_SEPARATOR = re.compile(r"\s*(?:,\s*|\s+)\s*")
CSS_CLASS = re.compile(r"[A-Za-z_][A-Za-z0-9_-]{0,63}")
CSS_RULE = re.compile(r"\s*\.([A-Za-z_][A-Za-z0-9_-]{0,63})\s*\{([^{}]*)\}")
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


def _path_tokens(text):
    result, end = [], 0
    for match in PATH_TOKEN.finditer(text):
        if text[end:match.start()].strip(" ,\t\r\n"):
            raise ValueError("Unsupported SVG path coordinate syntax")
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


def length(token, percent_base=None, percent_origin=0):
    """Parse a bounded SVG length, including deterministic relative units."""
    match = LENGTH.fullmatch(token)
    if not match:
        raise ValueError("SVG length uses an unsupported or unbounded unit")
    value = number(match.group(1))
    unit = match.group(2)
    if unit == "%":
        if percent_base is None:
            raise ValueError("SVG percentage length requires a viewport")
        return number(str(percent_origin + value * percent_base / 100))
    factor = {None: 1.0, "px": 1.0, "in": 96.0, "cm": 96 / 2.54,
              "mm": 96 / 25.4, "pt": 96 / 72, "pc": 16.0, "q": 96 / 101.6,
              "em": 16.0, "rem": 16.0, "ex": 8.0}[unit]
    return number(str(value * factor))


def _shape_length(token, unit_context, axis, position=False):
    if unit_context is None:
        return length(token)
    base = unit_context[axis]
    origin = unit_context["origin_" + axis] if position else 0
    return length(token, base, origin)


def _unit_context(root):
    # Standalone SVGs without a declared viewport use the common 300 × 150 px
    # initial viewport. Percentages in a viewBox use its user-space extents.
    viewport_width = length(root.attrib.get("width", "300"), 300)
    viewport_height = length(root.attrib.get("height", "150"), 150)
    if viewport_width <= 0 or viewport_height <= 0:
        raise ValueError("SVG viewport dimensions must be positive")
    view_box = root.attrib.get("viewBox")
    if view_box is None:
        origin_x = origin_y = 0.0
        width, height = viewport_width, viewport_height
    else:
        values = [number(value) for value in tokens(view_box)]
        if len(values) != 4 or values[2] <= 0 or values[3] <= 0:
            raise ValueError("SVG viewBox requires a finite origin and positive dimensions")
        origin_x, origin_y, width, height = values
    return {"origin_x": origin_x, "origin_y": origin_y, "x": width, "y": height,
            "dash": math.hypot(width, height) / math.sqrt(2)}


def _parse_declarations(text):
    properties = {}
    for declaration in text.split(";"):
        if not declaration.strip():
            continue
        if ":" not in declaration:
            raise ValueError("Invalid inline SVG CSS declaration")
        key, value = (part.strip() for part in declaration.split(":", 1))
        if key not in ("fill", "fill-rule", "stroke", "stroke-width",
                       "stroke-linecap", "stroke-linejoin", "stroke-dasharray",
                       "stroke-dashoffset") or not value or key in properties:
            raise ValueError("Unsupported or duplicate SVG CSS declaration")
        if "url(" in value.lower() or "!important" in value.lower():
            raise ValueError("Unsupported SVG CSS value")
        properties[key] = value
    return properties


def _class_styles(root):
    styles = {}
    rule_count = 0
    for element in root:
        if element.tag not in ("style", NS + "style"):
            continue
        if set(element.attrib) - {"type"} or element.attrib.get("type", "text/css") != "text/css" or len(element):
            raise ValueError("SVG stylesheet uses unsupported attributes or content")
        text = element.text or ""
        cursor = 0
        for match in CSS_RULE.finditer(text):
            if text[cursor:match.start()].strip():
                raise ValueError("SVG stylesheet supports simple class selectors only")
            name, declarations = match.groups()
            if name in styles:
                raise ValueError("Duplicate SVG CSS class rule")
            styles[name] = _parse_declarations(declarations)
            rule_count += 1
            if rule_count > 64:
                raise ValueError("SVG stylesheet exceeds 64 class rules")
            cursor = match.end()
        if cursor == 0 or text[cursor:].strip():
            raise ValueError("SVG stylesheet supports simple class selectors only")
    return styles


def _paint_properties(element, inherited, class_styles):
    properties = dict(inherited or {})
    paint_attributes = ("fill", "fill-rule", "stroke", "stroke-width",
                        "stroke-linecap", "stroke-linejoin", "stroke-dasharray",
                        "stroke-dashoffset")
    for name in paint_attributes:
        if name in element.attrib:
            properties[name] = element.attrib[name]
    classes = element.attrib.get("class", "").split()
    if len(classes) > 16 or len(set(classes)) != len(classes):
        raise ValueError("SVG element has an invalid class list")
    for name in classes:
        if not CSS_CLASS.fullmatch(name) or name not in class_styles:
            raise ValueError("SVG class must have a supported local stylesheet rule")
    # Equal-specificity class rules follow stylesheet order, independent of the
    # order of tokens in an element's class attribute.
    for name, declarations in class_styles.items():
        if name in classes:
            properties.update(declarations)
    if "style" in element.attrib:
        inline = _parse_declarations(element.attrib["style"])
        if set(inline) & set(element.attrib):
            raise ValueError("SVG paint properties cannot be specified twice")
        properties.update(inline)
    fill = properties.get("fill", "black")
    if "url(" in fill.lower():
        raise ValueError("SVG fill must be a solid paint")
    if properties.get("fill-rule", "nonzero") not in ("nonzero", "evenodd"):
        raise ValueError("Unsupported SVG fill rule")
    return properties


def _stroke_dash_pattern(value, unit_context=None):
    if value.strip().lower() == "none":
        return None
    text = value.strip()
    if (not text or text.startswith(",") or text.endswith(",")
            or re.search(r",\s*,", text)):
        raise ValueError("SVG dash array must contain bounded length values")
    parts = re.split(r"[\s,]+", text)
    if not 1 <= len(parts) <= 16:
        raise ValueError("SVG dash array must contain 1 to 16 values")
    percent_base = unit_context["dash"] if unit_context is not None else None
    values = [length(part, percent_base) for part in parts]
    if any(not 1e-6 <= item <= 1000 for item in values):
        raise ValueError("SVG dash lengths must be greater than 0 and at most 1000")
    if sum(values) > 4000:
        raise ValueError("SVG dash pattern exceeds its length limit")
    if len(values) % 2:
        values *= 2
    return tuple(values)


def _stroke_dash_offset(value, unit_context=None):
    percent_base = unit_context["dash"] if unit_context is not None else None
    offset = length(value, percent_base)
    if abs(offset) > 10000:
        raise ValueError("SVG dash offset must be between -10000 and 10000")
    return offset


def _polyline_geometry(points, max_points=32, closed=False):
    if (not 2 <= len(points) <= max_points
            or (closed and points[0] != points[-1])):
        raise ValueError(f"SVG polylines require 2 to {max_points} coordinate pairs")
    for index in range(1, len(points)):
        if points[index] == points[index - 1]:
            raise ValueError("SVG polylines cannot contain consecutive duplicate points")
    for first in range(len(points) - 1):
        for second in range(first + 2, len(points) - 1):
            if closed and first == 0 and second == len(points) - 2:
                continue
            if _segments_intersect(points[first], points[first + 1],
                                   points[second], points[second + 1]):
                raise ValueError("Self-intersecting SVG polylines are unsupported")

    directions = []
    lengths = []
    for start, end in zip(points, points[1:]):
        dx, dy = end[0] - start[0], end[1] - start[1]
        segment_length = math.hypot(dx, dy)
        if segment_length == 0:
            raise ValueError("SVG polylines cannot contain zero-length segments")
        lengths.append(segment_length)
        directions.append((dx / segment_length, dy / segment_length))
    direction_pairs = zip(directions, directions[1:] + (directions[:1] if closed else []))
    for previous, following in direction_pairs:
        turn = previous[0] * following[1] - previous[1] * following[0]
        dot = previous[0] * following[0] + previous[1] * following[1]
        if abs(turn) < 1e-12 and dot < 0:
            raise ValueError("SVG polylines cannot reverse direction at a join")
    return directions, lengths


def _polyline_dash_runs(points, dash_pattern, dash_offset, max_runs=16, closed=False):
    """Split one bounded polyline into visible dash runs."""
    directions, lengths = _polyline_geometry(points, max_points=257 if closed else 32,
                                             closed=closed)
    if dash_pattern is None:
        return [points]

    phase = dash_offset % sum(dash_pattern)
    pattern_index = 0
    while phase >= dash_pattern[pattern_index]:
        phase -= dash_pattern[pattern_index]
        pattern_index = (pattern_index + 1) % len(dash_pattern)
    remaining = dash_pattern[pattern_index] - phase
    runs = []
    current = None
    steps = 0

    def finish_run():
        nonlocal current
        if current is not None:
            if len(current) >= 2:
                runs.append(current)
                if len(runs) > max_runs:
                    raise ValueError("SVG dash pattern exceeds the 16-contour limit")
            current = None

    for segment_index, (start, end) in enumerate(zip(points, points[1:])):
        segment_length = lengths[segment_index]
        unit_x, unit_y = directions[segment_index]
        travelled = 0.0
        while travelled < segment_length:
            span = min(remaining, segment_length - travelled)
            if span <= 1e-12:
                raise ValueError("SVG dash pattern cannot advance across this polyline")
            next_travelled = travelled + span
            dash_start = (start if travelled <= 1e-12 else
                          (start[0] + unit_x * travelled,
                           start[1] + unit_y * travelled))
            dash_end = (end if next_travelled >= segment_length - 1e-12 else
                        (start[0] + unit_x * next_travelled,
                         start[1] + unit_y * next_travelled))
            if pattern_index % 2 == 0:
                if current is None:
                    current = [dash_start]
                elif current[-1] != dash_start:
                    current.append(dash_start)
                if current[-1] != dash_end:
                    current.append(dash_end)
            else:
                finish_run()
            travelled = next_travelled
            remaining -= span
            steps += 1
            if steps > 512:
                raise ValueError("SVG dash pattern exceeds the bounded work limit")
            if remaining <= 1e-12:
                if pattern_index % 2 == 0:
                    finish_run()
                pattern_index = (pattern_index + 1) % len(dash_pattern)
                remaining = dash_pattern[pattern_index]
    finish_run()
    return runs


def _closed_path_dash_runs(points, dash_pattern, dash_offset):
    """Split one closed contour while keeping a dash continuous across its seam."""
    path = [*points, points[0]]
    runs = _polyline_dash_runs(path, dash_pattern, dash_offset, max_runs=17, closed=True)
    if (len(runs) > 1 and runs[0][0] == path[0]
            and runs[-1][-1] == path[-1]):
        runs = [runs[-1] + runs[0][1:], *runs[1:-1]]
    if len(runs) > 16:
        raise ValueError("SVG dash pattern exceeds the 16-contour limit")
    return runs


def _closed_stroke_contours(points, stroke_width, join, miter_limit=4.0):
    """Create bounded outline contours around one closed SVG shape."""
    if not 3 <= len(points) <= 256 or len(set(points)) != len(points):
        raise ValueError("Closed SVG strokes require 3 to 256 distinct vertices")
    count = len(points)
    for first in range(count):
        first_end = (first + 1) % count
        for second in range(first + 1, count):
            second_end = (second + 1) % count
            if second == first_end or (first == 0 and second_end == 0):
                continue
            if _segments_intersect(points[first], points[first_end],
                                   points[second], points[second_end]):
                raise ValueError("Self-intersecting closed SVG strokes are unsupported")
    if abs(sum(points[index][0] * points[(index + 1) % count][1]
               - points[(index + 1) % count][0] * points[index][1]
               for index in range(count))) <= 1e-12:
        raise ValueError("Closed SVG strokes require non-zero contour area")
    join_type = {"miter": JoinType.Miter, "bevel": JoinType.Bevel,
                 "round": JoinType.Round}[join]
    radius = stroke_width / 2
    try:
        centerline = CrossSection([points], FillRule.EvenOdd)
        outer = centerline.offset(radius, join_type, miter_limit,
                                  circular_segments=24)
        inner = centerline.offset(-radius, join_type, miter_limit,
                                  circular_segments=24)
        contours = (outer - inner).to_polygons()
    except (RuntimeError, TypeError, ValueError):
        raise ValueError("Closed SVG stroke could not be composed safely") from None
    if not 1 <= len(contours) <= 16 or sum(map(len, contours)) > 512:
        raise ValueError("Closed SVG stroke exceeds the bounded contour limit")
    return contours


def _stroke_polyline_contours(points, stroke_width, cap, join, miter_limit=4.0,
                              max_points=32):
    """Create bounded closed stroke contours for one open SVG polyline."""
    directions, _ = _polyline_geometry(points, max_points=max_points)
    radius = stroke_width / 2

    sections = []
    for index, (start, end) in enumerate(zip(points, points[1:])):
        unit_x, unit_y = directions[index]
        normal_x, normal_y = -unit_y * radius, unit_x * radius
        extend_start = radius if index == 0 and cap == "square" else 0.0
        extend_end = radius if index == len(directions) - 1 and cap == "square" else 0.0
        first = (start[0] - unit_x * extend_start, start[1] - unit_y * extend_start)
        last = (end[0] + unit_x * extend_end, end[1] + unit_y * extend_end)
        sections.append([(first[0] + normal_x, first[1] + normal_y),
                         (last[0] + normal_x, last[1] + normal_y),
                         (last[0] - normal_x, last[1] - normal_y),
                         (first[0] - normal_x, first[1] - normal_y)])

    if cap == "round":
        sections.extend((CrossSection.circle(radius, circular_segments=24).translate(points[0]).to_polygons()[0],
                         CrossSection.circle(radius, circular_segments=24).translate(points[-1]).to_polygons()[0]))

    for index in range(1, len(points) - 1):
        previous, following = directions[index - 1], directions[index]
        turn = previous[0] * following[1] - previous[1] * following[0]
        dot = previous[0] * following[0] + previous[1] * following[1]
        if abs(turn) < 1e-12:
            if dot < 0:
                raise ValueError("SVG polylines cannot reverse direction at a join")
            continue
        vertex = points[index]
        if join == "round":
            sections.append(CrossSection.circle(radius, circular_segments=24)
                            .translate(vertex).to_polygons()[0])
            continue
        side = -1 if turn > 0 else 1
        first_normal = (-previous[1] * side, previous[0] * side)
        second_normal = (-following[1] * side, following[0] * side)
        first_outer = (vertex[0] + radius * first_normal[0],
                       vertex[1] + radius * first_normal[1])
        second_outer = (vertex[0] + radius * second_normal[0],
                        vertex[1] + radius * second_normal[1])
        if join == "miter":
            delta = (second_outer[0] - first_outer[0],
                     second_outer[1] - first_outer[1])
            distance = delta[0] * following[1] - delta[1] * following[0]
            along = distance / turn
            miter = (first_outer[0] + along * previous[0],
                     first_outer[1] + along * previous[1])
            if math.hypot(miter[0] - vertex[0], miter[1] - vertex[1]) / radius <= miter_limit:
                sections.append([vertex, first_outer, miter, second_outer])
                continue
        sections.append([vertex, first_outer, second_outer])

    try:
        result = CrossSection([sections[0]], FillRule.EvenOdd)
        for section in sections[1:]:
            result = result + CrossSection([section], FillRule.EvenOdd)
        contours = result.to_polygons()
    except (RuntimeError, TypeError, ValueError):
        raise ValueError("SVG polyline stroke could not be composed safely") from None
    if not 1 <= len(contours) <= 16 or sum(map(len, contours)) > 512:
        raise ValueError("SVG polyline stroke exceeds the bounded contour limit")
    return contours


def _line_stroke_contour(x1, y1, x2, y2, stroke_width, cap):
    delta_x, delta_y = x2 - x1, y2 - y1
    line_length = math.hypot(delta_x, delta_y)
    if line_length == 0:
        raise ValueError("SVG dash produced a zero-length line segment")
    radius = stroke_width / 2
    unit_x, unit_y = delta_x / line_length, delta_y / line_length
    normal_x, normal_y = -unit_y * radius, unit_x * radius
    if cap == "square":
        x1 -= unit_x * radius
        y1 -= unit_y * radius
        x2 += unit_x * radius
        y2 += unit_y * radius
    if cap == "round":
        angle = math.atan2(delta_y, delta_x)
        points = [(x1 + normal_x, y1 + normal_y),
                  (x2 + normal_x, y2 + normal_y)]
        points.extend((x2 + radius * math.cos(angle + math.pi / 2 - math.pi * step / 8),
                       y2 + radius * math.sin(angle + math.pi / 2 - math.pi * step / 8))
                      for step in range(1, 9))
        points.append((x1 - normal_x, y1 - normal_y))
        points.extend((x1 + radius * math.cos(angle - math.pi / 2 - math.pi * step / 8),
                       y1 + radius * math.sin(angle - math.pi / 2 - math.pi * step / 8))
                      for step in range(1, 9))
        points[-1] = points[0]
        points.pop()
        return points
    # Butt and square caps share one bounded closed quadrilateral.
    return [(x1 + normal_x, y1 + normal_y),
            (x2 + normal_x, y2 + normal_y),
            (x2 - normal_x, y2 - normal_y),
            (x1 - normal_x, y1 - normal_y)]


def _line_stroke_contours(x1, y1, x2, y2, stroke_width, cap, dash_pattern,
                          dash_offset=0.0):
    delta_x, delta_y = x2 - x1, y2 - y1
    line_length = math.hypot(delta_x, delta_y)
    if line_length == 0:
        raise ValueError("SVG lines must have two distinct endpoints")
    if (dash_pattern is not None and cap != "butt"
            and any(gap <= stroke_width for gap in dash_pattern[1::2])):
        raise ValueError("SVG dash gaps must exceed stroke width for square or round caps")
    if dash_pattern is None:
        intervals = [(0.0, line_length)]
    else:
        intervals = []
        position = 0.0
        pattern_index = 0
        phase = dash_offset % sum(dash_pattern)
        while phase >= dash_pattern[pattern_index]:
            phase -= dash_pattern[pattern_index]
            pattern_index = (pattern_index + 1) % len(dash_pattern)
        interval = dash_pattern[pattern_index] - phase
        steps = 0
        while position < line_length:
            next_position = min(line_length, position + interval)
            if next_position <= position:
                raise ValueError("SVG dash pattern cannot advance across this line")
            if pattern_index % 2 == 0:
                intervals.append((position, next_position))
                if len(intervals) > 16:
                    raise ValueError("SVG dash pattern exceeds the 16-contour limit")
            position = next_position
            pattern_index = (pattern_index + 1) % len(dash_pattern)
            interval = dash_pattern[pattern_index]
            steps += 1
            if steps > 512:
                raise ValueError("SVG dash pattern exceeds the bounded work limit")
    unit_x, unit_y = delta_x / line_length, delta_y / line_length
    return [_line_stroke_contour(x1 + unit_x * start, y1 + unit_y * start,
                                 x1 + unit_x * end, y1 + unit_y * end,
                                 stroke_width, cap)
            for start, end in intervals]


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


def _svg_font_id(family, weight):
    family = (family or "Aileron").strip().strip("\"'").casefold()
    weight = (weight or "400").strip().casefold()
    weights = {"normal": 400, "regular": 400, "400": 400,
               "medium": 500, "500": 500, "semibold": 600, "600": 600,
               "bold": 700, "700": 700}
    if weight not in weights:
        raise ValueError("SVG text uses an unsupported licensed-font weight")
    numeric_weight = weights[weight]
    if family in ("aileron", "aileron regular"):
        if numeric_weight != 400:
            raise ValueError("Aileron Regular only supports its bundled regular weight")
        return "aileron_regular"
    if family == "ibm plex sans":
        by_weight = {choice["weight"]: font_id
                     for font_id, choice in FONT_CHOICES.items()
                     if choice["family"].casefold().startswith("ibm plex sans")}
        if numeric_weight in by_weight:
            return by_weight[numeric_weight]
        raise ValueError("SVG text weight is not available in the licensed font catalog")
    raise ValueError("SVG text must choose Aileron or IBM Plex Sans from the licensed font catalog")


def _read_text_shape(shape, inherited_transform, inherited_paint,
                     class_styles, unit_context, cancelled):
    allowed = {"id", "class", "fill", "fill-rule", "style", "x", "y",
               "font-size", "font-family", "font-weight", "text-anchor",
               "transform"}
    if set(shape.attrib) - allowed:
        raise ValueError("SVG text uses unsupported attributes")
    paint = _paint_properties(shape, inherited_paint, class_styles)
    if any(name in paint for name in ("stroke", "stroke-width", "stroke-linecap",
                                      "stroke-linejoin")):
        raise ValueError("SVG stroke styling is only supported for line and open polyline elements")
    if paint.get("fill", "black").strip().lower() == "none":
        raise ValueError("SVG text requires a visible fill")
    font_id = _svg_font_id(shape.attrib.get("font-family", "Aileron"),
                           shape.attrib.get("font-weight", "400"))
    transform = " ".join(value for value in
                         (inherited_transform, shape.attrib.get("transform", "")) if value)
    if not len(shape):
        text = shape.text or ""
        font_size = _shape_length(shape.attrib.get("font-size", "16"), unit_context, "x")
        x = _shape_length(shape.attrib.get("x", "0"), unit_context, "x", True)
        y = _shape_length(shape.attrib.get("y", "0"), unit_context, "y", True)
        anchor = shape.attrib.get("text-anchor", "start")
        polygons = render_font_contours(text, font_id, font_size, x, y, anchor, cancelled)
        return [_transform_points(points, transform) for points in polygons], {font_id}

    if (shape.text and shape.text.strip()) or len(shape) > 4:
        raise ValueError("SVG text supports at most four tspan lines")
    polygons = []
    tspan_allowed = {"id", "class", "fill", "fill-rule", "style", "x", "y",
                     "font-size", "font-family", "font-weight", "text-anchor",
                     "transform"}
    font_ids = set()
    flow_baseline = _shape_length(shape.attrib.get("y", "0"), unit_context, "y", True)
    flow_x = _shape_length(shape.attrib.get("x", "0"), unit_context, "x", True)
    positioning_mode = None
    for tspan in shape:
        has_x, has_y = "x" in tspan.attrib, "y" in tspan.attrib
        mode = "explicit" if has_x and has_y else "flow" if not has_x and not has_y else "invalid"
        if (tspan.tag not in ("tspan", NS + "tspan") or len(tspan)
                or set(tspan.attrib) - tspan_allowed or mode == "invalid"
                or (positioning_mode is not None and positioning_mode != mode)
                or (tspan.tail and tspan.tail.strip())):
            raise ValueError("SVG tspan lines need paired x/y positions or consistent automatic flow")
        positioning_mode = mode
        line_paint = _paint_properties(tspan, paint, class_styles)
        if (any(name in line_paint for name in ("stroke", "stroke-width", "stroke-linecap",
                                                "stroke-linejoin"))
                or line_paint.get("fill", "black").strip().lower() == "none"):
            raise ValueError("SVG tspan lines require a visible fill and no stroke")
        font_size = _shape_length(
            tspan.attrib.get("font-size", shape.attrib.get("font-size", "16")),
            unit_context, "x")
        line_font_id = _svg_font_id(
            tspan.attrib.get("font-family", shape.attrib.get("font-family", "Aileron")),
            tspan.attrib.get("font-weight", shape.attrib.get("font-weight", "400")))
        if mode == "explicit":
            x = _shape_length(tspan.attrib["x"], unit_context, "x", True)
            y = _shape_length(tspan.attrib["y"], unit_context, "y", True)
        else:
            x, y = flow_x, flow_baseline
            flow_baseline += font_size * 1.2
        anchor = tspan.attrib.get("text-anchor", shape.attrib.get("text-anchor", "start"))
        line_transform = " ".join(value for value in (transform, tspan.attrib.get("transform", ""))
                                   if value)
        line_polygons = render_font_contours(
            tspan.text or "", line_font_id, font_size, x, y, anchor, cancelled)
        polygons.extend(_transform_points(points, line_transform) for points in line_polygons)
        font_ids.add(line_font_id)
    if not polygons:
        raise ValueError("SVG tspan text produced no visible glyph contours")
    return polygons, font_ids


def _read_shape(shape, inherited_transform="", inherited_paint=None,
                class_styles=None, unit_context=None):
    paint = _paint_properties(shape, inherited_paint, class_styles or {})
    is_polyline = shape.tag in ("polyline", NS + "polyline")
    has_polyline_stroke = is_polyline and any(
        name in paint for name in ("stroke", "stroke-width", "stroke-linecap",
                                   "stroke-linejoin", "stroke-dasharray", "stroke-dashoffset"))
    allowed = {"id", "class", "fill", "fill-rule", "style", "points", "d", "transform",
               "stroke", "stroke-width", "stroke-linecap", "stroke-linejoin",
               "stroke-dasharray", "stroke-dashoffset"}
    closed_shape = shape.tag in ("polygon", NS + "polygon", "path", NS + "path",
                                 "rect", NS + "rect", "circle", NS + "circle",
                                 "ellipse", NS + "ellipse")
    has_closed_stroke = closed_shape and any(
        name in paint for name in ("stroke", "stroke-width", "stroke-linecap",
                                   "stroke-linejoin", "stroke-dasharray",
                                   "stroke-dashoffset"))
    if shape.tag in ("line", NS + "line"):
        allowed = {"id", "class", "x1", "y1", "x2", "y2", "stroke",
                   "stroke-width", "stroke-linecap", "stroke-linejoin", "stroke-dasharray",
                   "stroke-dashoffset", "transform", "fill", "fill-rule", "style"}
    elif shape.tag in ("polyline", NS + "polyline"):
        allowed = {"id", "class", "points", "stroke", "stroke-width",
                   "stroke-linecap", "stroke-linejoin", "stroke-dasharray",
                   "stroke-dashoffset", "transform", "fill", "fill-rule", "style"}
    elif shape.tag in ("rect", NS + "rect"):
        allowed = {"id", "class", "fill", "fill-rule", "style", "x", "y", "width", "height", "rx", "ry", "transform"}
    elif shape.tag in ("circle", NS + "circle"):
        allowed = {"id", "class", "fill", "fill-rule", "style", "cx", "cy", "r", "transform"}
    elif shape.tag in ("ellipse", NS + "ellipse"):
        allowed = {"id", "class", "fill", "fill-rule", "style", "cx", "cy", "rx", "ry", "transform"}
    if closed_shape:
        allowed.update({"stroke", "stroke-width", "stroke-linecap", "stroke-linejoin",
                        "stroke-dasharray", "stroke-dashoffset"})
    if len(shape) or set(shape.attrib) - allowed:
        raise ValueError("SVG styles and nested shapes are unsupported")
    if (shape.tag not in ("line", NS + "line") and not has_polyline_stroke
            and not has_closed_stroke
            and paint.get("fill", "black").strip().lower() == "none"):
        raise ValueError("SVG filled shapes require a visible fill")
    if (shape.tag not in ("line", NS + "line") and not has_polyline_stroke
            and not has_closed_stroke
            and any(name in paint for name in ("stroke", "stroke-width", "stroke-linecap",
                                               "stroke-linejoin",
                                               "stroke-dasharray", "stroke-dashoffset"))):
        raise ValueError("SVG stroke styling is only supported for line and open polyline elements")
    if has_closed_stroke:
        stroke = paint.get("stroke", "").strip().lower()
        if not stroke or stroke == "none" or "url(" in stroke:
            raise ValueError("Closed SVG shapes require a visible solid stroke")
        fill = paint.get("fill", "black").strip().lower()
        if not fill or "url(" in fill:
            raise ValueError("Closed SVG shapes require a bounded solid fill")
        dash_pattern = _stroke_dash_pattern(paint.get("stroke-dasharray", "none"),
                                            unit_context)
        dash_offset = _stroke_dash_offset(paint.get("stroke-dashoffset", "0"),
                                          unit_context)
        stroke_width = _shape_length(paint.get("stroke-width", "1"),
                                     unit_context, "x")
        if not 0 < stroke_width <= 500:
            raise ValueError("Closed SVG stroke width must be greater than zero and at most 500")
        cap = paint.get("stroke-linecap", "butt").strip().lower()
        if cap not in ("butt", "square", "round"):
            raise ValueError("SVG line cap must be butt, square or round")
        join = paint.get("stroke-linejoin", "miter").strip().lower()
        if join not in ("miter", "bevel", "round"):
            raise ValueError("SVG line join must be miter, bevel or round")
        if (dash_pattern is not None
                and any(gap <= stroke_width for gap in dash_pattern[1::2])):
            raise ValueError("SVG dash gaps must exceed stroke width for closed shapes")
        if fill != "none" and dash_pattern is not None:
            raise ValueError("Filled closed SVG shapes with dashed strokes are unsupported")
    if shape.tag in ("line", NS + "line"):
        stroke = paint.get("stroke", "").strip().lower()
        if not stroke or stroke == "none" or "url(" in stroke:
            raise ValueError("SVG lines require a visible solid stroke")
        if "stroke-linejoin" in paint:
            raise ValueError("SVG line joins require an open polyline")
        x1 = _shape_length(shape.attrib.get("x1", "0"), unit_context, "x", True)
        y1 = _shape_length(shape.attrib.get("y1", "0"), unit_context, "y", True)
        x2 = _shape_length(shape.attrib.get("x2", "0"), unit_context, "x", True)
        y2 = _shape_length(shape.attrib.get("y2", "0"), unit_context, "y", True)
        stroke_width = _shape_length(paint.get("stroke-width", "1"),
                                     unit_context, "x")
        if not 0 < stroke_width <= 500:
            raise ValueError("SVG line stroke width must be greater than zero and at most 500")
        cap = paint.get("stroke-linecap", "butt").strip().lower()
        if cap not in ("butt", "square", "round"):
            raise ValueError("SVG line cap must be butt, square or round")
        join = paint.get("stroke-linejoin", "miter").strip().lower()
        if join not in ("miter", "bevel", "round"):
            raise ValueError("SVG line join must be miter, bevel or round")
        dash_pattern = _stroke_dash_pattern(paint.get("stroke-dasharray", "none"), unit_context)
        dash_offset = _stroke_dash_offset(paint.get("stroke-dashoffset", "0"), unit_context)
        contours = _line_stroke_contours(x1, y1, x2, y2, stroke_width, cap,
                                         dash_pattern, dash_offset)
        transform = " ".join(value for value in
                             (inherited_transform, shape.attrib.get("transform", ""))
                             if value)
        return [_transform_points(contour, transform) for contour in contours]
    elif has_polyline_stroke:
        stroke = paint.get("stroke", "").strip().lower()
        if not stroke or stroke == "none" or "url(" in stroke:
            raise ValueError("SVG polylines require a visible solid stroke")
        if paint.get("fill", "black").strip().lower() != "none":
            raise ValueError("Stroked SVG polylines require fill=none")
        stroke_width = _shape_length(paint.get("stroke-width", "1"),
                                     unit_context, "x")
        if not 0 < stroke_width <= 500:
            raise ValueError("SVG polyline stroke width must be greater than zero and at most 500")
        cap = paint.get("stroke-linecap", "butt").strip().lower()
        if cap not in ("butt", "square", "round"):
            raise ValueError("SVG line cap must be butt, square or round")
        join = paint.get("stroke-linejoin", "miter").strip().lower()
        if join not in ("miter", "bevel", "round"):
            raise ValueError("SVG line join must be miter, bevel or round")
        values = [number(token) for token in tokens(shape.attrib.get("points", ""))]
        if len(values) < 4 or len(values) % 2 or len(values) > 64:
            raise ValueError("SVG polylines require 2 to 32 coordinate pairs")
        points = list(zip(values[::2], values[1::2]))
        dash_pattern = _stroke_dash_pattern(paint.get("stroke-dasharray", "none"),
                                            unit_context)
        dash_offset = _stroke_dash_offset(paint.get("stroke-dashoffset", "0"),
                                          unit_context)
        if (dash_pattern is not None and cap != "butt"
                and any(gap <= stroke_width for gap in dash_pattern[1::2])):
            raise ValueError("SVG dash gaps must exceed stroke width for square or round caps")
        runs = _polyline_dash_runs(points, dash_pattern, dash_offset)
        contours = []
        for run in runs:
            run_contours = _stroke_polyline_contours(run, stroke_width, cap, join)
            if len(run_contours) != 1:
                raise ValueError("SVG polyline dash must form one connected contour")
            contours.extend(run_contours)
        if len(contours) > 16 or sum(map(len, contours)) > 512:
            raise ValueError("SVG polyline stroke exceeds the bounded contour limit")
        transform = " ".join(value for value in
                             (inherited_transform, shape.attrib.get("transform", ""))
                             if value)
        return [_transform_points(contour, transform) for contour in contours]
    elif shape.tag in ("circle", NS + "circle", "ellipse", NS + "ellipse"):
        center_x = _shape_length(shape.attrib.get("cx", "0"), unit_context, "x", True)
        center_y = _shape_length(shape.attrib.get("cy", "0"), unit_context, "y", True)
        if shape.tag in ("circle", NS + "circle"):
            if "r" not in shape.attrib:
                raise ValueError("SVG circles require a radius")
            radius = shape.attrib["r"]
            if radius.strip().endswith("%") and unit_context is not None:
                diagonal = math.hypot(unit_context["x"], unit_context["y"]) / math.sqrt(2)
                radius_x = radius_y = length(radius, diagonal)
            else:
                radius_x = radius_y = length(radius)
        else:
            if "rx" not in shape.attrib or "ry" not in shape.attrib:
                raise ValueError("SVG ellipses require horizontal and vertical radii")
            radius_x = _shape_length(shape.attrib["rx"], unit_context, "x")
            radius_y = _shape_length(shape.attrib["ry"], unit_context, "y")
        if radius_x <= 0 or radius_y <= 0:
            raise ValueError("SVG circle and ellipse radii must be positive")
        points = [(center_x + radius_x * math.cos(math.tau * step / 64),
                   center_y + radius_y * math.sin(math.tau * step / 64))
                  for step in range(64)]
    elif shape.tag in ("rect", NS + "rect"):
        if "width" not in shape.attrib or "height" not in shape.attrib:
            raise ValueError("SVG rectangles require width and height")
        x = _shape_length(shape.attrib.get("x", "0"), unit_context, "x", True)
        y = _shape_length(shape.attrib.get("y", "0"), unit_context, "y", True)
        width = _shape_length(shape.attrib["width"], unit_context, "x")
        height = _shape_length(shape.attrib["height"], unit_context, "y")
        if width <= 0 or height <= 0:
            raise ValueError("SVG rectangle dimensions must be positive")
        rx = _shape_length(shape.attrib.get("rx", shape.attrib.get("ry", "0")), unit_context, "x")
        ry = _shape_length(shape.attrib.get("ry", shape.attrib.get("rx", "0")), unit_context, "y")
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
    elif (
        shape.tag in ("polygon", NS + "polygon", "polyline", NS + "polyline")
        and "points" in shape.attrib
        and "d" not in shape.attrib
    ):
        values = [number(t) for t in tokens(shape.attrib["points"])]
        if len(values) % 2:
            raise ValueError("SVG point shapes require coordinate pairs")
        points = list(zip(values[::2],values[1::2]))
    elif shape.tag in ("path", NS+"path") and "d" in shape.attrib and "points" not in shape.attrib:
        values = _path_tokens(shape.attrib["d"])
        if not values or values[0].upper() != "M":
            raise ValueError("SVG path must begin with M or m")
        points, i, command, relative = [], 0, None, False

        def path_point(x, y):
            origin = points[-1] if relative and points else (0.0, 0.0)
            x_value = _shape_length(x, unit_context, "x", not relative)
            y_value = _shape_length(y, unit_context, "y", not relative)
            return (number(str(x_value + origin[0])),
                    number(str(y_value + origin[1])))

        while i < len(values):
            if values[i].isalpha():
                raw_command = values[i]
                i += 1
                if raw_command.upper() == "Z":
                    if i != len(values) or not points:
                        raise ValueError("Only one closed SVG path is supported")
                    break
                relative = raw_command.islower()
                command = raw_command.upper()
                if command not in ("M","L","H","V","Q","C","A") or (command == "M" and points):
                    raise ValueError("Only bounded absolute or relative SVG path commands are supported")
            if command in ("M","L") and i+1 < len(values):
                points.append(path_point(values[i], values[i+1]))
                i += 2
                command = "L"
            elif command in ("H","V") and points and i < len(values):
                axis = "x" if command == "H" else "y"
                v = _shape_length(values[i], unit_context, axis, not relative); i += 1
                if command == "H":
                    x = number(str(points[-1][0] + v)) if relative else v
                    points.append((x, points[-1][1]))
                else:
                    y = number(str(points[-1][1] + v)) if relative else v
                    points.append((points[-1][0], y))
            elif command == "Q" and points and i + 3 < len(values):
                start = points[-1]
                control = path_point(values[i], values[i+1])
                end = path_point(values[i+2], values[i+3])
                i += 4
                for step in range(1, 9):
                    t = step / 8
                    u = 1 - t
                    points.append((number(str(u*u*start[0] + 2*u*t*control[0] + t*t*end[0])),
                                   number(str(u*u*start[1] + 2*u*t*control[1] + t*t*end[1]))))
            elif command == "C" and points and i + 5 < len(values):
                start = points[-1]
                control_a = path_point(values[i], values[i+1])
                control_b = path_point(values[i+2], values[i+3])
                end = path_point(values[i+4], values[i+5])
                i += 6
                for step in range(1, 9):
                    t = step / 8
                    u = 1 - t
                    points.append((number(str(u**3*start[0] + 3*u*u*t*control_a[0]
                                               + 3*u*t*t*control_b[0] + t**3*end[0])),
                                   number(str(u**3*start[1] + 3*u*u*t*control_a[1]
                                               + 3*u*t*t*control_b[1] + t**3*end[1]))))
            elif command == "A" and points and i + 6 < len(values):
                rx = _shape_length(values[i], unit_context, "x")
                ry = _shape_length(values[i+1], unit_context, "y")
                rotation = number(values[i+2])
                large_value, sweep_value = number(values[i+3]), number(values[i+4])
                if large_value not in (0, 1) or sweep_value not in (0, 1):
                    raise ValueError("SVG arc flags must be zero or one")
                end = path_point(values[i+5], values[i+6])
                i += 7
                points.extend((number(str(x)), number(str(y))) for x, y in
                               _flatten_arc(points[-1], rx, ry, rotation,
                                            bool(large_value), bool(sweep_value), end))
            else:
                raise ValueError("Invalid SVG path command")
            if len(points) > 256:
                raise ValueError("SVG path exceeds 256 flattened vertices")
        if not values or values[-1].upper() != "Z":
            raise ValueError("SVG path must end with Z or z")
    else:
        raise ValueError("SVG must contain a supported filled shape, stroked line or closed path")
    if len(points) > 1 and points[0] == points[-1]:
        points.pop()
    if not 3 <= len(points) <= 256 or len(set(points)) != len(points):
        raise ValueError("SVG requires 3 to 256 distinct vertices")
    transform = " ".join(value for value in
                         (inherited_transform, shape.attrib.get("transform", "")) if value)
    if has_closed_stroke:
        if dash_pattern is None:
            contours = _closed_stroke_contours(points, stroke_width, join)
        else:
            dash_section = None
            for run in _closed_path_dash_runs(points, dash_pattern, dash_offset):
                if len(run) >= 4 and run[0] == run[-1]:
                    run_contours = _closed_stroke_contours(run[:-1], stroke_width, join)
                else:
                    run_contours = _stroke_polyline_contours(
                        run, stroke_width, cap, join, max_points=257)
                try:
                    run_section = CrossSection(run_contours, FillRule.EvenOdd)
                    dash_section = (run_section if dash_section is None
                                    else dash_section + run_section)
                except (RuntimeError, TypeError, ValueError):
                    raise ValueError("Dashed closed SVG stroke could not be composed safely") from None
            contours = dash_section.to_polygons() if dash_section is not None else []
            if (not 1 <= len(contours) <= 16
                    or sum(map(len, contours)) > 512):
                raise ValueError("Dashed closed SVG stroke exceeds the bounded contour limit")
        if fill != "none":
            fill_rule = paint.get("fill-rule", "nonzero").strip().lower()
            rule = FillRule.EvenOdd if fill_rule == "evenodd" else FillRule.NonZero
            try:
                filled = CrossSection([points], rule)
                outline = CrossSection(contours, FillRule.EvenOdd)
                contours = (filled + outline).to_polygons()
            except (RuntimeError, TypeError, ValueError):
                raise ValueError("Filled SVG stroke could not be composed safely") from None
            if not 1 <= len(contours) <= 16 or sum(map(len, contours)) > 512:
                raise ValueError("Filled SVG stroke exceeds the bounded contour limit")
        return [_transform_points(contour, transform) for contour in contours]
    return _transform_points(points, transform)


def _read_svg(source, cancelled=lambda: False):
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
        set(root.attrib) - {"width", "height", "viewBox", "version", "transform",
                                "fill", "fill-rule", "stroke", "stroke-width",
                                "stroke-linecap", "stroke-linejoin", "stroke-dasharray",
                                "stroke-dashoffset",
                                "style", "class"}):
        raise ValueError("SVG must contain supported elements and attributes")
    class_styles = _class_styles(root)
    unit_context = _unit_context(root)
    root_paint = _paint_properties(root, {}, class_styles)
    polygons, nodes, text_fonts = [], 0, {}

    def visit(element, inherited_transform, inherited_paint, depth):
        nonlocal nodes
        nodes += 1
        if nodes > 64 or depth > 8:
            raise ValueError("SVG group nesting exceeds supported limits")
        own_transform = element.attrib.get("transform", "")
        transform = " ".join(value for value in (inherited_transform, own_transform) if value)
        if element.tag in ("g", NS+"g"):
            if set(element.attrib) - {"id", "class", "fill", "fill-rule", "stroke",
                                      "stroke-width", "stroke-linecap", "stroke-linejoin",
                                      "stroke-dasharray",
                                      "stroke-dashoffset", "style", "transform"} or not len(element):
                raise ValueError("SVG groups must be non-empty and use supported attributes")
            paint = _paint_properties(element, inherited_paint, class_styles)
            for child in element:
                visit(child, transform, paint, depth + 1)
            return
        if element.tag in ("text", NS + "text"):
            text_polygons, font_ids = _read_text_shape(
                element, inherited_transform, inherited_paint,
                class_styles, unit_context, cancelled)
            polygons.extend(text_polygons)
            for font_id in sorted(font_ids):
                text_fonts[font_id] = {**font_info(font_id),
                                       "geometry_method": "4x_raster_contours"}
        else:
            shape_polygons = _read_shape(element, inherited_transform, inherited_paint,
                                         class_styles, unit_context)
            stroke_paint = _paint_properties(element, inherited_paint, class_styles)
            stroked_polyline = (
                element.tag in ("polyline", NS + "polyline")
                and any(name in stroke_paint for name in
                        ("stroke", "stroke-width", "stroke-linecap", "stroke-linejoin",
                         "stroke-dasharray", "stroke-dashoffset")))
            stroked_closed_shape = (
                element.tag in ("polygon", NS + "polygon", "path", NS + "path",
                                "rect", NS + "rect", "circle", NS + "circle",
                                "ellipse", NS + "ellipse")
                and any(name in stroke_paint for name in
                        ("stroke", "stroke-width", "stroke-linecap", "stroke-linejoin",
                         "stroke-dasharray", "stroke-dashoffset")))
            if (element.tag in ("line", NS + "line") or stroked_polyline
                    or stroked_closed_shape):
                polygons.extend(shape_polygons)
            else:
                polygons.append(shape_polygons)
        if len(polygons) > 16:
            raise ValueError("SVG must contain at most 16 contours")

    root_transform = root.attrib.get("transform", "")
    for child in root:
        if child.tag in ("style", NS + "style"):
            continue
        visit(child, root_transform, root_paint, 0)
    if not 1 <= len(polygons) <= 16:
        raise ValueError("SVG must contain 1 to 16 contours")
    if sum(map(len, polygons)) > 512:
        raise ValueError("SVG exceeds the total vertex limit")
    return polygons, list(text_fonts.values())


def read_polygons(source, cancelled=lambda: False):
    return _read_svg(source, cancelled)[0]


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


def _normalized_svg_geometry(source, width, cancelled):
    polygons, text_fonts = _read_svg(source, cancelled)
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
    return polygons, text_fonts


def normalized_polygons(source, width, cancelled):
    return _normalized_svg_geometry(source, width, cancelled)[0]


def inspect_svg_contours(source, width, cancelled=lambda: False):
    """Return bounded, normalized contours for a safe client-side editor."""
    if not math.isfinite(width) or not 1 <= width <= 500:
        raise ValueError("SVG preview width must be between 1 and 500 mm")
    polygons = normalized_polygons(source, width, cancelled)
    parents, depths = _contour_depths(polygons)
    maximum_y = max(point[1] for polygon in polygons for point in polygon)
    return {
        "width_mm": width,
        "height_mm": maximum_y,
        "contours": [
            {
                "points": [[round(x, 6), round(y, 6)] for x, y in polygon],
                "depth": depths[index],
                "parent": parents[index],
            }
            for index, polygon in enumerate(polygons)
        ],
    }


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


def _boundary_deviation(source_polygons, target_polygons, cancelled):
    """Return the directed four-sample-per-edge boundary deviation in mm."""
    target_segments = [
        (tuple(map(float, contour[index])), tuple(map(float, contour[(index + 1) % len(contour)])))
        for contour in target_polygons for index in range(len(contour))
    ]
    if not target_segments:
        return math.inf
    maximum = 0.0
    checked = 0
    for contour in source_polygons:
        for index, raw_start in enumerate(contour):
            raw_end = contour[(index + 1) % len(contour)]
            start_point, end_point = tuple(map(float, raw_start)), tuple(map(float, raw_end))
            for sample in range(4):
                if cancelled():
                    raise Cancelled()
                fraction = sample / 4
                point = (start_point[0] + (end_point[0] - start_point[0]) * fraction,
                         start_point[1] + (end_point[1] - start_point[1]) * fraction)
                nearest = math.inf
                for start, end in target_segments:
                    dx, dy = end[0] - start[0], end[1] - start[1]
                    length_squared = dx * dx + dy * dy
                    if length_squared == 0:
                        distance = math.dist(point, start)
                    else:
                        t = max(0.0, min(1.0,
                            ((point[0] - start[0]) * dx + (point[1] - start[1]) * dy)
                            / length_squared))
                        distance = math.hypot(point[0] - (start[0] + t * dx),
                                              point[1] - (start[1] + t * dy))
                    nearest = min(nearest, distance)
                maximum = max(maximum, nearest)
                checked += 1
                if checked % 32 == 0 and cancelled():
                    raise Cancelled()
    return maximum


def verify_minimum_feature_width(polygons, minimum_feature_width_mm, cancelled):
    """Check an outline by erosion and reopening at half the requested width.

    Mitered offsetting avoids classifying ordinary round corners as lost
    features. The check rejects vanished or split components, changed contour
    topology, and outlines that cannot be restored within 0.01 mm.
    """
    original = CrossSection(polygons, FillRule.EvenOdd)
    radius = minimum_feature_width_mm / 2
    eroded = original.offset(-radius, JoinType.Miter, 2.0)
    if cancelled():
        raise Cancelled()
    if eroded.is_empty() or len(eroded.decompose()) != len(original.decompose()):
        raise ValueError("SVG contains a feature narrower than the requested minimum width")
    opened = eroded.offset(radius, JoinType.Miter, 2.0)
    if cancelled():
        raise Cancelled()
    if (opened.is_empty() or len(opened.decompose()) != len(original.decompose())
            or opened.num_contour() != original.num_contour()):
        raise ValueError("SVG minimum-width offset changes component or hole topology")
    original_contours = original.to_polygons()
    opened_contours = opened.to_polygons()
    deviation = max(_boundary_deviation(original_contours, opened_contours, cancelled),
                    _boundary_deviation(opened_contours, original_contours, cancelled))
    if deviation > 0.01:
        raise ValueError("SVG contains a feature narrower than the requested minimum width")
    return {"minimum_feature_width_mm": minimum_feature_width_mm,
            "maximum_sampled_boundary_deviation_mm": deviation,
            "components": len(original.decompose()),
            "contours": original.num_contour(),
            "samples_per_contour_edge": 4,
            "offset_method": "mitered inward and outward 2D offset"}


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


def _keychain_attachment(polygons, body_width, height, minimum_feature_width_mm, hole_diameter_mm, cancelled):
    """Make one closed loop and a connector fused to a single line-art body."""
    if not math.isfinite(hole_diameter_mm) or not 3 <= hole_diameter_mm <= 8:
        raise ValueError("Keychain attachment hole must be 3–8 mm")
    section = CrossSection(polygons, FillRule.EvenOdd)
    if len(section.decompose()) != 1:
        raise ValueError("Keychain composition requires one connected line-art body")
    connector_width = max(3.0, minimum_feature_width_mm or 0.2)
    ring_radius = hole_diameter_mm / 2 + connector_width
    if body_width < 2 * ring_radius + 2:
        raise ValueError("Keychain body width must leave 1 mm clearance around its attachment loop")

    min_x, min_y, max_x, max_y = section.bounds()
    center_x = (min_x + max_x) / 2
    join_y = max_y + 0.5
    join_point = (center_x, join_y)
    contours = section.to_polygons()
    parents, depths = _contour_depths(contours)
    nearest = None
    examined = 0
    for contour_index, contour in enumerate(contours):
        if depths[contour_index] % 2:
            continue
        for index, start in enumerate(contour):
            if cancelled():
                raise Cancelled()
            end = contour[(index + 1) % len(contour)]
            dx, dy = end[0] - start[0], end[1] - start[1]
            length_squared = dx * dx + dy * dy
            if length_squared <= 1e-18:
                continue
            amount = max(0.0, min(1.0, ((join_point[0] - start[0]) * dx
                                        + (join_point[1] - start[1]) * dy) / length_squared))
            point = (start[0] + amount * dx, start[1] + amount * dy)
            distance = math.dist(join_point, point)
            if nearest is None or distance < nearest[0]:
                nearest = (distance, point)
            examined += 1
            if examined > 16_384:
                raise ValueError("Keychain contour exceeds the connector search limit")
    if nearest is None or nearest[0] > body_width:
        raise ValueError("Keychain attachment is too far from the line-art body")
    _, body_point = nearest
    dx, dy = join_point[0] - body_point[0], join_point[1] - body_point[1]
    distance = math.hypot(dx, dy)
    if distance <= 1e-6:
        raise ValueError("Keychain attachment connector has no measurable length")
    ux, uy = dx / distance, dy / distance
    half = connector_width / 2
    perpendicular = (-uy * half, ux * half)
    start = (body_point[0] - ux * 0.5, body_point[1] - uy * 0.5)
    end = (join_point[0] + ux * half, join_point[1] + uy * half)
    connector_polygon = [
        (start[0] + perpendicular[0], start[1] + perpendicular[1]),
        (end[0] + perpendicular[0], end[1] + perpendicular[1]),
        (end[0] - perpendicular[0], end[1] - perpendicular[1]),
        (start[0] - perpendicular[0], start[1] - perpendicular[1]),
    ]
    inner_radius = hole_diameter_mm / 2
    outer = CrossSection.circle(ring_radius, circular_segments=96).translate(
        (center_x, join_y + ring_radius))
    inner = CrossSection.circle(inner_radius, circular_segments=64).translate(
        (center_x, join_y + ring_radius))
    connector = CrossSection([connector_polygon], FillRule.EvenOdd)
    attachment = outer + connector - inner
    if cancelled():
        raise Cancelled()
    return attachment.extrude(height), {
        "hole_diameter_mm": hole_diameter_mm,
        "outer_diameter_mm": 2 * ring_radius,
        "minimum_ring_wall_mm": connector_width,
        "connector_width_mm": connector_width,
        "center_mm": [center_x, join_y + ring_radius],
    }


def _mirror_polygons_x(polygons):
    """Mirror closed contours around their shared vertical centerline."""
    min_x = min(point[0] for polygon in polygons for point in polygon)
    max_x = max(point[0] for polygon in polygons for point in polygon)
    axis_x = (min_x + max_x) / 2
    mirrored = [[(2 * axis_x - x, y) for x, y in polygon] for polygon in polygons]
    for polygon in mirrored:
        area = sum(polygon[index][0] * polygon[(index + 1) % len(polygon)][1]
                   - polygon[(index + 1) % len(polygon)][0] * polygon[index][1]
                   for index in range(len(polygon)))
        if area < 0:
            polygon.reverse()
    return mirrored, axis_x


def extrude_svg(source, destination, width, height, progress, cancelled, bridge_mm=0,
                minimum_feature_width_mm=None, composition="stencil", keychain_hole_diameter_mm=5,
                plaque_base_thickness_mm=1.6, stamp_head_thickness_mm=4.0,
                stamp_handle_height_mm=18.0):
    if not math.isfinite(bridge_mm) or not 0 <= bridge_mm <= 10:
        raise ValueError("Stencil bridge width must be between 0 and 10 mm")
    if composition not in ("stencil", "keychain", "plaque", "stamp"):
        raise ValueError("Unsupported T54 line-art composition")
    if (minimum_feature_width_mm is not None
            and (not math.isfinite(minimum_feature_width_mm)
                 or not 0.2 <= minimum_feature_width_mm <= 10)):
        raise ValueError("Minimum feature width must be between 0.2 and 10 mm")
    if composition in ("keychain", "plaque", "stamp") and minimum_feature_width_mm is None:
        raise ValueError("T54 composition requires the minimum feature width")
    if composition == "plaque" and (
            not math.isfinite(plaque_base_thickness_mm)
            or not 0.8 <= plaque_base_thickness_mm <= 5
            or not 0.2 <= height <= 5
            or plaque_base_thickness_mm + height > 10):
        raise ValueError("Plaque base and relief heights exceed supported bounds")
    if composition == "stamp" and (
            not 10 <= width <= 150 or not 0.2 <= height <= 2
            or not math.isfinite(stamp_head_thickness_mm)
            or not 3 <= stamp_head_thickness_mm <= 10
            or not math.isfinite(stamp_handle_height_mm)
            or not 8 <= stamp_handle_height_mm <= 40):
        raise ValueError("Stamp width, relief, head and handle are outside supported bounds")
    if composition != "stamp" and (
            stamp_head_thickness_mm != 4.0 or stamp_handle_height_mm != 18.0):
        raise ValueError("Stamp dimensions are only configurable for T54 stamps")
    extrusion_height = height + (0.02 if composition in ("plaque", "stamp") else 0)
    polygons, text_fonts = _normalized_svg_geometry(source, width, cancelled)
    feature_report = (verify_minimum_feature_width(polygons, minimum_feature_width_mm, cancelled)
                      if minimum_feature_width_mm is not None else None)
    stamp_mirror_axis_x = None
    if composition == "stamp":
        polygons, stamp_mirror_axis_x = _mirror_polygons_x(polygons)
    parents, depths = _contour_depths(polygons)
    shells = []
    for polygon_index, points in enumerate(polygons):
        if cancelled():
            raise Cancelled()
        shell, _ = _extruded_polygon(points, extrusion_height)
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
            bridge_solids.append(_extruded_polygon(bridge, extrusion_height)[0])
    if bridge_solids:
        if (minimum_feature_width_mm is not None
                and bridge_mm < minimum_feature_width_mm):
            raise ValueError("Stencil bridge is narrower than the requested minimum feature width")
        solid = union_closed_meshes((solid, *bridge_solids))
    attachment_report = None
    plaque_report = None
    stamp_report = None
    if composition == "keychain":
        section = CrossSection(polygons, FillRule.EvenOdd)
        for polygon in (_bridge_polygon(polygons[index], polygons[parent], polygons[parents[parent]], bridge_mm)
                        for index, parent in enumerate(parents)
                        if bridge_mm and parent is not None and depths[index] % 2 == 0
                        and parents[parent] is not None):
            section = section + CrossSection([polygon], FillRule.EvenOdd)
        attachment, attachment_report = _keychain_attachment(
            section.to_polygons(), width, height, minimum_feature_width_mm,
            keychain_hole_diameter_mm, cancelled)
        solid = union_closed_meshes((solid, attachment))
        if len(solid.decompose()) != 1:
            raise ValueError("Keychain attachment did not join the line-art body")
    elif composition == "plaque":
        if cancelled():
            raise Cancelled()
        min_x, min_y, max_x, max_y = CrossSection(polygons, FillRule.EvenOdd).bounds()
        margin = 2.0
        base_width = max_x - min_x + margin * 2
        base_depth = max_y - min_y + margin * 2
        base_contour = [
            (min_x - margin, min_y - margin),
            (max_x + margin, min_y - margin),
            (max_x + margin, max_y + margin),
            (min_x - margin, max_y + margin),
        ]
        base = CrossSection([base_contour], FillRule.EvenOdd).extrude(
            plaque_base_thickness_mm)
        overlap = 0.02
        raised_line_art = solid.translate((0, 0, plaque_base_thickness_mm - overlap))
        solid = union_closed_meshes((base, raised_line_art))
        if len(solid.decompose()) != 1:
            raise ValueError("Plaque line art did not fuse to the backing plate")
        plaque_report = {
            "base_footprint_mm": [base_width, base_depth],
            "base_thickness_mm": plaque_base_thickness_mm,
            "relief_height_mm": height,
            "border_margin_mm": margin,
            "total_height_mm": round(plaque_base_thickness_mm + height, 6),
        }
    elif composition == "stamp":
        section = CrossSection(polygons, FillRule.EvenOdd)
        min_x, min_y, max_x, max_y = section.bounds()
        margin = 2.0
        base_width = max_x - min_x + margin * 2
        base_depth = max_y - min_y + margin * 2
        handle_radius = min(6.0, min(base_width, base_depth) / 2 - 1.0)
        if handle_radius < 3.0:
            raise ValueError("Stamp line art needs at least 8 mm of head depth for a supported handle")
        base_contour = [
            (min_x - margin, min_y - margin),
            (max_x + margin, min_y - margin),
            (max_x + margin, max_y + margin),
            (min_x - margin, max_y + margin),
        ]
        head = CrossSection([base_contour], FillRule.EvenOdd).extrude(
            stamp_head_thickness_mm).translate((0, 0, height))
        handle = CrossSection.circle(handle_radius, circular_segments=64).extrude(
            stamp_handle_height_mm).translate(
                ((min_x + max_x) / 2, (min_y + max_y) / 2,
                 height + stamp_head_thickness_mm - 0.02))
        solid = union_closed_meshes((solid, head, handle))
        if len(solid.decompose()) != 1:
            raise ValueError("Stamp relief and handle did not fuse into one body")
        stamp_report = {
            "face_footprint_mm": [base_width, base_depth],
            "head_thickness_mm": stamp_head_thickness_mm,
            "relief_height_mm": height,
            "border_margin_mm": margin,
            "mirrored_x": True,
            "mirror_axis_x_mm": stamp_mirror_axis_x,
            "handle_diameter_mm": round(handle_radius * 2, 6),
            "handle_height_mm": stamp_handle_height_mm,
        }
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
    bounds = solid.bounding_box()
    dimensions_mm = [bounds[index + 3] - bounds[index] for index in range(3)]
    if stamp_report:
        stamp_report["total_height_mm"] = dimensions_mm[2]
    return {**result,"format":"stl","units":"mm","contours":len(polygons),
            "holes":sum(depth % 2 for depth in depths),
            "bridges":len(bridge_solids), "bridge_width_mm":bridge_mm,
            "components":len(solid.decompose()),
            "solid_volume_mm3":solid.volume(), "closed_manifold_output":True,
            "dimensions_mm":dimensions_mm,
            "composition":composition,
            **({"text_fonts": text_fonts} if text_fonts else {}),
            **({"plaque_report": plaque_report} if plaque_report else {}),
            **({"stamp_report": stamp_report} if stamp_report else {}),
            **({"keychain_attachment": attachment_report} if attachment_report else {}),
            **({"feature_width_check": feature_report} if feature_report else {})}
