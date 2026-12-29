"""Optional, bounded OpenCascade STEP tessellation for the X10 print workflow."""

import math
import os
import shutil
import struct
import subprocess
import tempfile
import time
from itertools import permutations
from pathlib import Path

import manifold3d

from .mesh import Cancelled, process_stl
from .mesh_boolean import from_triangles, to_triangles

MAX_STEP_BYTES = 64 * 1024 * 1024
MAX_STEP_TRIANGLES = 250_000
MAX_STEP_AXIS_NORMALS = 50_000
STEP_TIMEOUT_SECONDS = 120
MAX_SECTION_POINTS = 512


def _engine_paths():
    service_root = Path(__file__).resolve().parents[2]
    node = os.environ.get("MESHORY_NODE_EXECUTABLE") or shutil.which("node")
    package = os.environ.get("MESHORY_OCCT_IMPORT_JS") or str(
        service_root / "node_modules" / "occt-import-js")
    package_root = Path(package)
    if (not node or not package_root.is_dir()
            or not (package_root / "package.json").is_file()
            or not (package_root / "dist" / "occt-import-js.wasm").is_file()):
        return None, None
    return node, package_root


def step_import_status():
    """Return an explicit optional-engine capability record without starting it."""
    node, package = _engine_paths()
    if node is None:
        return {"available": False, "engine": "occt-import-js",
                "reason": "Node.js and the configured occt-import-js module are required"}
    return {"available": True, "engine": "occt-import-js", "version": "0.0.23"}


def convert_step_to_stl(source: Path, destination: Path, cancelled=lambda: False):
    """Tessellate one selected STEP file in a bounded child process."""
    node, package = _engine_paths()
    if node is None:
        raise ValueError("STEP conversion is unavailable: Node.js and occt-import-js are not configured")
    size = source.stat().st_size
    if not 128 <= size <= MAX_STEP_BYTES:
        raise ValueError("STEP profile size is outside the supported range")
    if cancelled():
        raise Cancelled()
    script = Path(__file__).with_name("step_worker.cjs")
    with subprocess.Popen([node, "--max-old-space-size=512", str(script),
                           str(source), str(destination), str(package)],
                          stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL,
                          stderr=subprocess.PIPE, shell=False) as process:
        deadline = time.monotonic() + STEP_TIMEOUT_SECONDS
        while True:
            try:
                _, stderr = process.communicate(timeout=0.2)
                break
            except subprocess.TimeoutExpired:
                if cancelled():
                    process.kill()
                    process.communicate()
                    raise Cancelled()
                if time.monotonic() >= deadline:
                    process.kill()
                    _, stderr = process.communicate()
                    raise ValueError("STEP conversion exceeded its 120 second limit: "
                                     + stderr.decode("utf-8", "replace")[-1000:])
    if process.returncode != 0:
        raise ValueError("STEP conversion failed: " + stderr.decode("utf-8", "replace")[-1000:])
    if not destination.is_file() or destination.stat().st_size > MAX_STEP_BYTES:
        raise ValueError("STEP conversion did not produce a bounded STL")
    result = process_stl(destination, None, 1, (0, 0, 0), lambda _: None, cancelled)
    if result["triangles"] > MAX_STEP_TRIANGLES or result["degenerate_triangles"]:
        raise ValueError("STEP conversion produced unsupported or degenerate geometry")
    return result


def _read_triangles(path: Path, expected_count: int, cancelled):
    triangles = []
    with path.open("rb") as source:
        source.seek(84)
        for index in range(expected_count):
            if index % 512 == 0 and cancelled():
                raise Cancelled()
            record = source.read(50)
            if len(record) != 50:
                raise ValueError("Converted STEP STL is truncated")
            values = struct.unpack("<12fH", record)
            triangles.append((tuple(values[3:6]), tuple(values[6:9]), tuple(values[9:12])))
    return triangles


def _signed_area(points):
    if len(points) < 3:
        return 0.0
    return sum(points[index][0] * points[(index + 1) % len(points)][1]
               - points[index][1] * points[(index + 1) % len(points)][0]
               for index in range(len(points))) / 2


def _circle_from_contour(points):
    """Return a robust polygonal circle estimate, or None for other contours."""
    if len(points) < 8:
        return None
    twice_area = 2 * _signed_area(points)
    if abs(twice_area) < 1e-9:
        return None
    center_x = center_y = 0.0
    for index, point in enumerate(points):
        following = points[(index + 1) % len(points)]
        cross = point[0] * following[1] - following[0] * point[1]
        center_x += (point[0] + following[0]) * cross
        center_y += (point[1] + following[1]) * cross
    center_x /= 3 * twice_area
    center_y /= 3 * twice_area
    radii = [math.hypot(point[0] - center_x, point[1] - center_y)
             for point in points]
    radius = sum(radii) / len(radii)
    if radius <= 0 or max(radii) - min(radii) > max(0.12, radius * 0.025):
        return None
    # Corner radii alone accept regular polygons (a square's four vertices
    # share a circumcircle). A tessellated circle's chords sit close to that
    # circle, while polygon edges have a much larger radial sagitta.
    radial_tolerance = max(0.12, radius * 0.025)
    center = (center_x, center_y)
    if any(abs(_point_segment_distance(center, points[index], points[(index + 1) % len(points)])
               - radius) > radial_tolerance
           for index in range(len(points))):
        return None
    return center_x, center_y, radius, max(abs(value - radius) for value in radii)


def _point_segment_distance(point, start, end):
    delta_x = end[0] - start[0]
    delta_y = end[1] - start[1]
    length_squared = delta_x * delta_x + delta_y * delta_y
    if length_squared == 0:
        return math.hypot(point[0] - start[0], point[1] - start[1])
    amount = max(0.0, min(1.0, ((point[0] - start[0]) * delta_x
                                + (point[1] - start[1]) * delta_y) / length_squared))
    closest = (start[0] + amount * delta_x, start[1] + amount * delta_y)
    return math.hypot(point[0] - closest[0], point[1] - closest[1])


def _step_section_profile(contours, cancelled):
    """Return one bounded outer contour plus classified circular and other holes."""
    outers = []
    holes = []
    non_circular = []
    for index, contour in enumerate(contours):
        if index % 8 == 0 and cancelled():
            raise Cancelled()
        area = _signed_area(contour)
        if area > 0:
            if len(contour) > MAX_SECTION_POINTS:
                return None
            outers.append(contour)
        elif area < 0:
            if len(contour) > MAX_SECTION_POINTS:
                return None
            circle = _circle_from_contour(contour)
            if circle is None:
                non_circular.append(contour)
            else:
                holes.append(circle)
        else:
            return None
    if len(outers) != 1 or not 1 <= len(holes) + len(non_circular) <= 4:
        return None
    return outers[0], holes, non_circular


def _match_section_holes(reference, candidates):
    """Assign contours to reference bores without relying on slicer ordering."""
    if len(reference) != len(candidates):
        return None
    assignments = []
    for candidate_order in permutations(candidates):
        cost = sum((left[0] - right[0]) ** 2 + (left[1] - right[1]) ** 2
                   for left, right in zip(reference, candidate_order))
        assignments.append((cost, candidate_order))
    assignments.sort(key=lambda assignment: assignment[0])
    if len(assignments) > 1 and assignments[1][0] - assignments[0][0] <= 1e-10:
        return None
    return assignments[0][1]


def _measure_step_bore(solid, bounds, center_x, center_y, radial_scale,
                       target_bore, cancelled):
    """Sample one to four circular through-bores at five interior Z sections.

    The result is an estimate from the tessellated mesh, not analytic CAD
    geometry. Ambiguous, tilted, tapered, non-circular or changing sections
    remain explicitly unverified.
    """
    height = bounds[5] - bounds[2]
    samples = []
    end_bore_count = None
    for fraction in (0.02, 0.98):
        if cancelled():
            raise Cancelled()
        profile = _step_section_profile(
            solid.slice(bounds[2] + height * fraction).to_polygons(), cancelled)
        if profile is None:
            return None
        if profile[2]:
            return None
        if end_bore_count is not None and len(profile[1]) != end_bore_count:
            return None
        end_bore_count = len(profile[1])
    reference = None
    for fraction in (0.2, 0.35, 0.5, 0.65, 0.8):
        if cancelled():
            raise Cancelled()
        profile = _step_section_profile(
            solid.slice(bounds[2] + height * fraction).to_polygons(), cancelled)
        if profile is None or profile[2]:
            return None
        outer, holes, _non_circular = profile
        if len(holes) != end_bore_count:
            return None
        if reference is None:
            holes.sort(key=lambda circle: (round(circle[0], 6), round(circle[1], 6)))
            reference = holes
            matched_holes = holes
        else:
            matched_holes = _match_section_holes(reference, holes)
            if matched_holes is None:
                return None

        walls = []
        for index, circle in enumerate(matched_holes):
            if index % 2 == 0 and cancelled():
                raise Cancelled()
            x, y, radius, _ = circle
            outer_wall = min(
                _point_segment_distance((x, y), outer[edge], outer[(edge + 1) % len(outer)])
                for edge in range(len(outer))
            ) - radius
            walls.append(outer_wall)
        for index, circle in enumerate(matched_holes):
            for other_index in range(index + 1, len(matched_holes)):
                other = matched_holes[other_index]
                inter_bore_wall = (math.dist(circle[:2], other[:2])
                                   - circle[2] - other[2]) / 2
                walls[index] = min(walls[index], inter_bore_wall)
                walls[other_index] = min(walls[other_index], inter_bore_wall)
        samples.append((matched_holes, walls))

    measurements = []
    center_tolerance = max(0.15, target_bore * 0.005)
    for bore_index in range(len(reference)):
        circles = [section[0][bore_index] for section in samples]
        centers = [(circle[0], circle[1]) for circle in circles]
        mean_center = (sum(point[0] for point in centers) / len(centers),
                       sum(point[1] for point in centers) / len(centers))
        axis_shift = max(math.dist(point, mean_center) for point in centers) * radial_scale
        diameters = [2 * circle[2] * radial_scale for circle in circles]
        diameter = sum(diameters) / len(diameters)
        diameter_spread = max(diameters) - min(diameters)
        if axis_shift > 0.2 or diameter_spread > center_tolerance:
            return None
        if abs(diameter - target_bore) > center_tolerance:
            raise ValueError(
                f"STEP bore {bore_index + 1} measures about {diameter:.3f} mm after scaling; "
                f"requested bore is {target_bore:.3f} mm (tolerance {center_tolerance:.3f} mm)"
            )
        radial_wall = min(section[1][bore_index] for section in samples) * radial_scale
        if radial_wall < 0.8:
            raise ValueError("STEP profile leaves less than 0.8 mm material between bores or at its outer wall")
        measurements.append({
            "bore_diameter_mm": diameter,
            "bore_center_mm": [(mean_center[0] - center_x) * radial_scale,
                                (mean_center[1] - center_y) * radial_scale],
            "bore_diameter_spread_mm": diameter_spread,
            "bore_axis_shift_mm": axis_shift,
            "radial_wall_mm": radial_wall,
        })

    diameters = [measurement["bore_diameter_mm"] for measurement in measurements]
    centers = [measurement["bore_center_mm"] for measurement in measurements]
    return {
        "bore_check": "measured_from_tessellation_at_five_sections",
        "bore_count": len(measurements),
        "bore_diameter_mm": sum(diameters) / len(diameters),
        "bore_diameters_mm": diameters,
        "bore_center_mm": centers[0] if len(centers) == 1 else None,
        "bore_centers_mm": centers,
        "bore_measurements": measurements,
        "radial_wall_mm": min(measurement["radial_wall_mm"] for measurement in measurements),
        "bore_section_count": len(samples),
        "bore_end_openings_checked": 2,
        "bore_diameter_spread_mm": max(
            measurement["bore_diameter_spread_mm"] for measurement in measurements),
        "bore_axis_shift_mm": max(
            measurement["bore_axis_shift_mm"] for measurement in measurements),
    }


def _non_circular_hole_signature(contour):
    """Summarize a bounded polygon hole without treating it as a circular bore."""
    twice_area = sum(
        contour[index][0] * contour[(index + 1) % len(contour)][1]
        - contour[(index + 1) % len(contour)][0] * contour[index][1]
        for index in range(len(contour)))
    if abs(twice_area) <= 1e-10:
        return None
    center_x = sum(
        (contour[index][0] + contour[(index + 1) % len(contour)][0])
        * (contour[index][0] * contour[(index + 1) % len(contour)][1]
           - contour[(index + 1) % len(contour)][0] * contour[index][1])
        for index in range(len(contour))) / (3 * twice_area)
    center_y = sum(
        (contour[index][1] + contour[(index + 1) % len(contour)][1])
        * (contour[index][0] * contour[(index + 1) % len(contour)][1]
           - contour[(index + 1) % len(contour)][0] * contour[index][1])
        for index in range(len(contour))) / (3 * twice_area)
    perimeter = sum(math.dist(contour[index], contour[(index + 1) % len(contour)])
                    for index in range(len(contour)))
    xs = [point[0] for point in contour]
    ys = [point[1] for point in contour]
    return (center_x, center_y, abs(twice_area) / 2, perimeter,
            max(xs) - min(xs), max(ys) - min(ys), "non_circular")


def _step_opening_signatures(profile):
    """Return comparable section measurements for circular and polygon holes."""
    signatures = [
        (center_x, center_y, math.pi * radius * radius, 2 * math.pi * radius,
         2 * radius, 2 * radius, "circular")
        for center_x, center_y, radius, _spread in profile[1]]
    signatures.extend(_non_circular_hole_signature(contour) for contour in profile[2])
    if any(signature is None for signature in signatures):
        return None
    return signatures


def _inspect_non_circular_step_openings(solid, bounds, center_x, center_y,
                                        radial_scale, cancelled):
    """Report stable polygon openings while leaving nominal circular fit unverified."""
    height = bounds[5] - bounds[2]
    end_profiles = []
    for fraction in (0.02, 0.98):
        if cancelled():
            raise Cancelled()
        profile = _step_section_profile(
            solid.slice(bounds[2] + height * fraction).to_polygons(), cancelled)
        if profile is None:
            return None
        signatures = _step_opening_signatures(profile)
        if not signatures:
            return None
        end_profiles.append(signatures)

    sections = []
    for fraction in (0.2, 0.35, 0.5, 0.65, 0.8):
        if cancelled():
            raise Cancelled()
        profile = _step_section_profile(
            solid.slice(bounds[2] + height * fraction).to_polygons(), cancelled)
        if profile is None:
            return None
        signatures = _step_opening_signatures(profile)
        if not signatures:
            return None
        sections.append(signatures)

    hole_count = len(sections[0])
    if not 1 <= hole_count <= 4 or any(len(section) != hole_count for section in sections):
        return None
    if any(len(profile) != hole_count for profile in end_profiles):
        return None
    reference = sorted(sections[0], key=lambda signature: (signature[0], signature[1]))
    for end_profile in end_profiles:
        matched_end = _match_section_holes(reference, end_profile)
        if matched_end is None or any(reference[index][6] != matched_end[index][6]
                                      for index in range(hole_count)):
            return None
    matched_sections = [reference]
    for section in sections[1:]:
        matched = _match_section_holes(reference, section)
        if matched is None:
            return None
        matched_sections.append(matched)

    center_tolerance = 0.2
    dimension_tolerance = 0.2
    bore_reports = []
    max_axis_shift = 0.0
    for bore_index in range(hole_count):
        measurements = [section[bore_index] for section in matched_sections]
        opening_type = measurements[0][6]
        if any(measurement[6] != opening_type for measurement in measurements):
            return None
        centers = [(measurement[0], measurement[1]) for measurement in measurements]
        mean_center = (sum(point[0] for point in centers) / len(centers),
                       sum(point[1] for point in centers) / len(centers))
        axis_shift = max(math.dist(point, mean_center) for point in centers) * radial_scale
        max_axis_shift = max(max_axis_shift, axis_shift)
        mean_shape = [sum(measurement[index] for measurement in measurements) / len(measurements)
                      for index in range(2, 6)]
        if axis_shift > center_tolerance:
            return None
        if any(max(abs(measurement[index + 2] - mean_shape[index]) * radial_scale
                   for measurement in measurements) > dimension_tolerance
               for index in (2, 3)):
            return None
        if max(abs(measurement[3] - mean_shape[1]) * radial_scale
               for measurement in measurements) > 0.5:
            return None
        area_tolerance = max(0.25, mean_shape[0] * radial_scale * radial_scale * 0.01)
        if max(abs(measurement[2] - mean_shape[0]) * radial_scale * radial_scale
               for measurement in measurements) > area_tolerance:
            return None
        bore_reports.append({
            "opening_type": opening_type,
            "center_mm": [(mean_center[0] - center_x) * radial_scale,
                          (mean_center[1] - center_y) * radial_scale],
            "area_mm2": mean_shape[0] * radial_scale * radial_scale,
            "perimeter_mm": mean_shape[1] * radial_scale,
            "width_mm": mean_shape[2] * radial_scale,
            "depth_mm": mean_shape[3] * radial_scale,
            "axis_shift_mm": axis_shift,
        })
    return {
        "bore_check": "non_circular_openings_unverified_for_fit",
        "bore_measurement_status": "section_shape_only",
        "bore_count": hole_count,
        "circular_opening_count": sum(report["opening_type"] == "circular"
                                       for report in bore_reports),
        "non_circular_bore_count": sum(report["opening_type"] == "non_circular"
                                        for report in bore_reports),
        "openings": bore_reports,
        "bore_section_count": len(sections),
        "bore_end_openings_checked": len(end_profiles),
        "bore_axis_shift_mm": max_axis_shift,
    }


def _step_normal_directions(solid, cancelled):
    """Return bounded, deterministically ordered representative face normals."""
    normal_buckets = {}
    for index, triangle in enumerate(to_triangles(solid)):
        if index % 512 == 0 and cancelled():
            raise Cancelled()
        first = tuple(triangle[1][axis] - triangle[0][axis] for axis in range(3))
        second = tuple(triangle[2][axis] - triangle[0][axis] for axis in range(3))
        normal = (
            first[1] * second[2] - first[2] * second[1],
            first[2] * second[0] - first[0] * second[2],
            first[0] * second[1] - first[1] * second[0],
        )
        length = math.sqrt(sum(component * component for component in normal))
        if length <= 1e-10:
            continue
        normal = tuple(component / length for component in normal)
        for component in normal:
            if abs(component) > 1e-5:
                if component < 0:
                    normal = tuple(-value for value in normal)
                break
        key = tuple(round(component, 3) for component in normal)
        bucket = normal_buckets.get(key)
        if bucket is None:
            bucket = [0.0, 0.0, 0.0, 0]
            normal_buckets[key] = bucket
        for axis in range(3):
            bucket[axis] += normal[axis]
        bucket[3] += 1
        if len(normal_buckets) > MAX_STEP_AXIS_NORMALS:
            return None

    if len(normal_buckets) < 12:
        return []
    ordered_directions = []
    for key in sorted(normal_buckets):
        bucket = normal_buckets[key]
        average = [bucket[axis] / bucket[3] for axis in range(3)]
        length = math.sqrt(sum(component * component for component in average))
        ordered_directions.append(tuple(component / length for component in average))
    return ordered_directions


def _canonical_step_axis(axis):
    length = math.sqrt(sum(component * component for component in axis))
    if length <= 1e-12:
        return None
    axis = [component / length for component in axis]
    first_significant = next((component for component in axis if abs(component) > 1e-6), 1.0)
    if axis[2] < -1e-6 or (abs(axis[2]) <= 1e-6 and first_significant < 0):
        axis = [-component for component in axis]
    return axis


def _principal_step_axis(directions):
    if len(directions) < 12:
        return None
    covariance = [[sum(normal[row] * normal[column] for normal in directions)
                   for column in range(3)] for row in range(3)]
    eigenvectors = [[1.0 if row == column else 0.0 for column in range(3)]
                    for row in range(3)]
    for _ in range(32):
        p, q = max(((0, 1), (0, 2), (1, 2)),
                   key=lambda pair: abs(covariance[pair[0]][pair[1]]))
        off_diagonal = covariance[p][q]
        if abs(off_diagonal) <= 1e-12:
            break
        tau = (covariance[q][q] - covariance[p][p]) / (2 * off_diagonal)
        tangent = (1 if tau >= 0 else -1) / (abs(tau) + math.sqrt(1 + tau * tau))
        cosine = 1 / math.sqrt(1 + tangent * tangent)
        sine = tangent * cosine
        for index in range(3):
            if index in (p, q):
                continue
            left, right = covariance[index][p], covariance[index][q]
            covariance[index][p] = covariance[p][index] = cosine * left - sine * right
            covariance[index][q] = covariance[q][index] = sine * left + cosine * right
        covariance[p][p] -= tangent * off_diagonal
        covariance[q][q] += tangent * off_diagonal
        covariance[p][q] = covariance[q][p] = 0.0
        for index in range(3):
            left, right = eigenvectors[index][p], eigenvectors[index][q]
            eigenvectors[index][p] = cosine * left - sine * right
            eigenvectors[index][q] = sine * left + cosine * right

    eigenvalue_order = sorted(range(3), key=lambda index: covariance[index][index])
    smallest, middle = (covariance[index][index] for index in eigenvalue_order[:2])
    if middle <= 1e-10 or smallest / middle > 0.25:
        return None
    axis = [eigenvectors[row][eigenvalue_order[0]] for row in range(3)]
    return _canonical_step_axis(axis)


def _infer_step_axis_from_normals(solid, cancelled):
    """Estimate a dominant cylindrical axis from bounded tessellation normals."""
    return _principal_step_axis(_step_normal_directions(solid, cancelled))


def _candidate_step_axes_from_normals(solid, cancelled):
    """Generate bounded principal and competing cylindrical-axis hypotheses."""
    directions = _step_normal_directions(solid, cancelled)
    if not directions:
        return []
    hypotheses = []
    principal = _principal_step_axis(directions)
    if principal is not None:
        hypotheses.append(principal)

    sample_count = min(128, len(directions))
    if sample_count < 12:
        return hypotheses
    sample_indices = sorted({round(index * (len(directions) - 1) / (sample_count - 1))
                             for index in range(sample_count)})
    sample = [directions[index] for index in sample_indices]
    scored_axes = {}
    minimum_score = max(8, int(len(sample) * 0.12))
    for first_index, first in enumerate(sample):
        if first_index % 16 == 0 and cancelled():
            raise Cancelled()
        for second in sample[first_index + 1:]:
            axis = _canonical_step_axis((
                first[1] * second[2] - first[2] * second[1],
                first[2] * second[0] - first[0] * second[2],
                first[0] * second[1] - first[1] * second[0],
            ))
            if axis is None:
                continue
            score = sum(abs(sum(axis[component] * normal[component]
                                for component in range(3))) <= 0.08 for normal in sample)
            if score < minimum_score:
                continue
            key = tuple(round(component, 3) for component in axis)
            previous = scored_axes.get(key)
            if previous is None or score > previous[0]:
                scored_axes[key] = (score, axis)

    for _score, axis in sorted(scored_axes.values(), key=lambda value: (-value[0], value[1])):
        if any(abs(sum(axis[index] * existing[index] for index in range(3))) > 0.995
               for existing in hypotheses):
            continue
        hypotheses.append(axis)
        if len(hypotheses) == 8:
            break
    return hypotheses


def _rotation_to_print_z(axis):
    """Return an orthogonal affine matrix mapping an unoriented axis to print Z."""
    length = math.sqrt(sum(component * component for component in axis))
    if length <= 1e-12:
        raise ValueError("STEP bore axis must be a nonzero vector")
    axis = tuple(component / length for component in axis)
    if axis[2] < 0:
        axis = tuple(-component for component in axis)
    cross = (axis[1], -axis[0], 0.0)
    cross_squared = sum(component * component for component in cross)
    if cross_squared <= 1e-12:
        return ((1.0, 0.0, 0.0, 0.0),
                (0.0, 1.0, 0.0, 0.0),
                (0.0, 0.0, 1.0, 0.0))
    skew = ((0.0, -cross[2], cross[1]),
            (cross[2], 0.0, -cross[0]),
            (-cross[1], cross[0], 0.0))
    denominator = 1.0 + axis[2]
    rotation = [[(1.0 if row == column else 0.0) + skew[row][column]
                 + sum(skew[row][index] * skew[index][column] for index in range(3))
                 / denominator for column in range(3)] for row in range(3)]
    return tuple(tuple(rotation[row][column] for column in range(3)) + (0.0,)
                 for row in range(3))


def _orient_step_for_bore(solid, outer_diameter, target_bore, cancelled,
                          axis_hint="automatic"):
    """Find a uniquely measurable circular bore aligned to an inferred axis."""
    if axis_hint not in ("automatic", "x", "y", "z"):
        raise ValueError("STEP bore axis selection must be automatic, x, y or z")
    candidates = []
    measurements_rejected = []
    cardinal_axes = (("z", (0, 0, 0)), ("x", (0, -90, 0)), ("y", (-90, 0, 0)))
    if axis_hint != "automatic":
        cardinal_axes = tuple(item for item in cardinal_axes if item[0] == axis_hint)
    for axis, rotation in cardinal_axes:
        if cancelled():
            raise Cancelled()
        candidate = solid if axis == "z" else solid.rotate(rotation)
        bounds = candidate.bounding_box()
        dimensions = [bounds[index + 3] - bounds[index] for index in range(3)]
        if min(dimensions) <= 0.01:
            continue
        source_width = max(dimensions[0], dimensions[1])
        radial_scale = outer_diameter / source_width
        center_x = (bounds[0] + bounds[3]) / 2
        center_y = (bounds[1] + bounds[4]) / 2
        try:
            report = _measure_step_bore(
                candidate, bounds, center_x, center_y, radial_scale,
                target_bore, cancelled)
        except ValueError as error:
            measurements_rejected.append(error)
            continue
        if report is None:
            report = _inspect_non_circular_step_openings(
                candidate, bounds, center_x, center_y, radial_scale, cancelled)
        if report is not None:
            report["bore_axis_source"] = axis
            report["bore_axis_source_vector"] = {
                "x": [1.0, 0.0, 0.0], "y": [0.0, 1.0, 0.0],
                "z": [0.0, 0.0, 1.0],
            }[axis]
            report["bore_axis_reoriented"] = axis != "z"
            candidates.append((candidate, bounds, dimensions, report, axis))

    if len(candidates) == 1:
        return candidates[0]
    if len(candidates) > 1:
        return solid, solid.bounding_box(), None, None, "ambiguous"
    if axis_hint != "automatic":
        if measurements_rejected:
            raise measurements_rejected[0]
        raise ValueError("Selected STEP source axis has no stable measurable through-bore")
    for inferred_axis in _candidate_step_axes_from_normals(solid, cancelled):
        candidate = solid.transform(_rotation_to_print_z(inferred_axis))
        bounds = candidate.bounding_box()
        dimensions = [bounds[index + 3] - bounds[index] for index in range(3)]
        if min(dimensions) <= 0.01:
            continue
        source_width = max(dimensions[0], dimensions[1])
        radial_scale = outer_diameter / source_width
        center_x = (bounds[0] + bounds[3]) / 2
        center_y = (bounds[1] + bounds[4]) / 2
        try:
            report = _measure_step_bore(
                candidate, bounds, center_x, center_y, radial_scale,
                target_bore, cancelled)
        except ValueError as error:
            measurements_rejected.append(error)
        else:
            if report is None:
                report = _inspect_non_circular_step_openings(
                    candidate, bounds, center_x, center_y, radial_scale, cancelled)
            if report is not None:
                report["bore_axis_source"] = "arbitrary"
                report["bore_axis_source_vector"] = inferred_axis
                report["bore_axis_reoriented"] = True
                candidates.append((candidate, bounds, dimensions, report, "arbitrary"))
    if len(candidates) == 1:
        return candidates[0]
    if len(candidates) > 1:
        return solid, solid.bounding_box(), None, None, "ambiguous"
    if measurements_rejected:
        raise measurements_rejected[0]
    bounds = solid.bounding_box()
    return solid, bounds, [bounds[index + 3] - bounds[index] for index in range(3)], None, "unverified"


def step_spacer_triangles(recipe: dict, source: Path, temporary_root: Path,
                          progress, cancelled):
    """Scale an imported closed STEP solid to the requested X10 width and height.

    Circular through-bores aligned to a source cardinal or confidently inferred
    oblique axis are detected from tessellated sections and reoriented to Z.
    Competing axes and non-circular sections remain explicitly unverified.
    """
    with tempfile.TemporaryDirectory(prefix=".meshory-x10-step-", dir=temporary_root) as work:
        converted = Path(work) / "step-profile.stl"
        source_report = convert_step_to_stl(source, converted, cancelled)
        progress(0.2)
        triangles = _read_triangles(converted, source_report["triangles"], cancelled)
        solid = from_triangles(triangles)
        if solid.status() != manifold3d.Error.NoError or solid.is_empty():
            raise ValueError("STEP profile must tessellate to one closed, oriented solid")
        original_bounds = solid.bounding_box()
        original_dimensions = [
            original_bounds[axis + 3] - original_bounds[axis] for axis in range(3)]
        if min(original_dimensions) <= 0.01:
            raise ValueError("STEP profile needs positive width, depth and height")
        bore_target = recipe["nominal_bore"] + recipe["clearance"]
        solid, bounds, source_dimensions, bore_report, bore_axis = _orient_step_for_bore(
            solid, recipe["outer_diameter"], bore_target, cancelled,
            recipe.get("profile_step_axis", "automatic"))
        # Keep the transform used for inspection in the actual exported mesh.
        # Applying the measured bounds to the original triangles would scale
        # an X/Y bore without first bringing its axis to the print Z axis.
        triangles = list(to_triangles(solid))
        if not triangles or len(triangles) > MAX_STEP_TRIANGLES:
            raise ValueError("Oriented STEP profile exceeds the supported triangle limit")
        source_width = max(source_dimensions[0], source_dimensions[1])
        radial_scale = recipe["outer_diameter"] / source_width
        axial_scale = recipe["height"] / source_dimensions[2]
        center_x = (bounds[0] + bounds[3]) / 2
        center_y = (bounds[1] + bounds[4]) / 2
        output_triangles = [
            tuple(((point[0] - center_x) * radial_scale,
                   (point[1] - center_y) * radial_scale,
                   (point[2] - bounds[2]) * axial_scale) for point in triangle)
            for triangle in triangles
        ]
        output_solid = from_triangles(output_triangles)
        if output_solid.status() != manifold3d.Error.NoError or output_solid.is_empty():
            raise ValueError("Scaled STEP profile did not remain a closed solid")
        output_triangles = list(to_triangles(output_solid))
        if not output_triangles or len(output_triangles) > MAX_STEP_TRIANGLES:
            raise ValueError("Scaled STEP profile exceeds the supported triangle limit")
        progress(0.5)
        bore_target = recipe["nominal_bore"] + recipe["clearance"]
        report = {
            "fit_check": "dimension_only",
            "source_format": "step",
            "source_dimensions_mm": original_dimensions,
            "oriented_source_dimensions_mm": source_dimensions,
            "bore_axis_source": bore_axis,
            "bore_axis_reoriented": bore_axis in ("x", "y"),
            "profile_width_mm": recipe["outer_diameter"],
            "profile_depth_mm": source_dimensions[1] * radial_scale,
            "nominal_bore_mm": recipe["nominal_bore"],
            "target_bore_diameter_mm": bore_target,
            "diametral_clearance_mm": recipe["clearance"],
            "bore_check": "not_measured_from_step_tessellation",
        }
        if bore_report is not None:
            report.update(bore_report)
        return output_triangles, report
