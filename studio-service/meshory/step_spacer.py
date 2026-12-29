"""Optional, bounded OpenCascade STEP tessellation for the X10 print workflow."""

import os
import shutil
import struct
import subprocess
import tempfile
import time
from pathlib import Path

import manifold3d

from .mesh import Cancelled, process_stl
from .mesh_boolean import from_triangles, to_triangles

MAX_STEP_BYTES = 64 * 1024 * 1024
MAX_STEP_TRIANGLES = 250_000
STEP_TIMEOUT_SECONDS = 120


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


def step_spacer_triangles(recipe: dict, source: Path, temporary_root: Path,
                          progress, cancelled):
    """Scale an imported closed STEP solid to the requested X10 width and height.

    The source must already have its intended bore axis aligned with Z. Bore
    diameter and wall fit are reported as unverified because tessellation alone
    does not establish those measurements.
    """
    with tempfile.TemporaryDirectory(prefix=".meshory-x10-step-", dir=temporary_root) as work:
        converted = Path(work) / "step-profile.stl"
        source_report = convert_step_to_stl(source, converted, cancelled)
        progress(0.2)
        triangles = _read_triangles(converted, source_report["triangles"], cancelled)
        solid = from_triangles(triangles)
        if solid.status() != manifold3d.Error.NoError or solid.is_empty():
            raise ValueError("STEP profile must tessellate to one closed, oriented solid")
        bounds = solid.bounding_box()
        source_dimensions = [bounds[axis + 3] - bounds[axis] for axis in range(3)]
        if min(source_dimensions) <= 0.01:
            raise ValueError("STEP profile needs positive width, depth and height")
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
            "source_dimensions_mm": source_dimensions,
            "profile_width_mm": recipe["outer_diameter"],
            "profile_depth_mm": source_dimensions[1] * radial_scale,
            "nominal_bore_mm": recipe["nominal_bore"],
            "target_bore_diameter_mm": bore_target,
            "diametral_clearance_mm": recipe["clearance"],
            "bore_check": "not_measured_from_step_tessellation",
        }
        return output_triangles, report
