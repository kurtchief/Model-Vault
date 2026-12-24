"""Bounded Gridfinity bin with deterministic foot and optional stacking profiles.

Nominal dimensions follow the documented community profile. Printer and
baseplate fit still require external acceptance.
"""

import struct
from pathlib import Path
from typing import Annotated, Literal

from pydantic import BaseModel, ConfigDict, Field, model_validator
import manifold3d

from .mesh import Cancelled, process_stl
from .mesh_boolean import from_triangles, subtract_closed_meshes, to_triangles, union_closed_meshes
from .mesh_edit import normal

PITCH_MM = 42.0
FOOT_BOTTOM_MM = 35.6
FOOT_HEIGHT_MM = 4.75
BASE_HEIGHT_MM = 7.0
NOMINAL_BIN_GAP_MM = 0.5
BASEPLATE_SOCKET_HEIGHT_MM = 4.65


def _baseplate_socket_profile_mm() -> dict[str, float]:
    """Document the nominal socket envelope that the generated feet mate with."""
    return {"mouth_width": 42.0, "upper_chamfer_height": 0.7,
            "middle_width": 37.7, "vertical_band_height": 1.8,
            "bottom_width": 36.3, "lower_chamfer_height": 2.15,
            "height": BASEPLATE_SOCKET_HEIGHT_MM}


def _footprint_dimension(cells: int) -> float:
    """Gridfinity outer size keeps its nominal 0.5 mm inter-bin gap."""
    return cells * PITCH_MM - NOMINAL_BIN_GAP_MM


def _mating_footprint_dimension(cells: int, clearance_mm: float) -> float:
    """Envelope across mating feet; clearance tunes feet, not the bin body."""
    return (cells - 1) * PITCH_MM + PITCH_MM - 2 * clearance_mm


class GridfinityBin(BaseModel):
    model_config = ConfigDict(extra="forbid", allow_inf_nan=False)

    shape: Literal["gridfinity"]
    cells_x: Annotated[int, Field(ge=1, le=3)] = 1
    cells_y: Annotated[int, Field(ge=1, le=3)] = 1
    height_units: Annotated[int, Field(ge=2, le=8)] = 3
    xy_clearance_mm: Annotated[float, Field(ge=0.1, le=0.5)] = 0.25
    include_stacking_lip: bool = False
    include_screw_holes: bool = False
    compartments_x: Annotated[int, Field(ge=1, le=3)] = 1
    compartments_y: Annotated[int, Field(ge=1, le=3)] = 1
    wall_mm: Annotated[float, Field(ge=1.0, le=3.0)] = 1.2
    floor_mm: Annotated[float, Field(ge=0.8, le=3.0)] = 0.8

    @model_validator(mode="after")
    def validate_layout(self):
        if self.compartments_x > self.cells_x or self.compartments_y > self.cells_y:
            raise ValueError("Compartment counts cannot exceed grid cell counts")
        if self.cells_x * self.cells_y > 9:
            raise ValueError("A bin may cover at most nine grid cells")
        width = _footprint_dimension(self.cells_x)
        depth = _footprint_dimension(self.cells_y)
        if width <= (self.compartments_x + 1) * self.wall_mm:
            raise ValueError("Wall thickness leaves no usable compartment width")
        if depth <= (self.compartments_y + 1) * self.wall_mm:
            raise ValueError("Wall thickness leaves no usable compartment depth")
        if self.floor_mm >= self.height_units * 7.0:
            raise ValueError("Floor thickness leaves no usable bin height")
        return self


def _axis_partitions(low: float, high: float, wall: float, count: int) -> list[float]:
    values = {low, high, low + wall, high - wall}
    inner_low, inner_high = low + wall, high - wall
    for index in range(1, count):
        center = inner_low + (inner_high - inner_low) * index / count
        values.add(center - wall / 2)
        values.add(center + wall / 2)
    return sorted(values)


def _inside_open_compartment(value: float, low: float, high: float,
                             count: int, wall: float) -> bool:
    if not low < value < high:
        return False
    for index in range(1, count):
        center = low + (high - low) * index / count
        if abs(value - center) < wall / 2:
            return False
    return True


def _axes(recipe: dict) -> tuple[list[float], list[float], list[float]]:
    width = _footprint_dimension(recipe["cells_x"])
    depth = _footprint_dimension(recipe["cells_y"])
    half_x, half_y = width / 2, depth / 2
    wall = recipe["wall_mm"]
    xs = _axis_partitions(-half_x, half_x, wall, recipe["compartments_x"])
    ys = _axis_partitions(-half_y, half_y, wall, recipe["compartments_y"])
    cavity_floor = max(BASE_HEIGHT_MM, FOOT_HEIGHT_MM + recipe["floor_mm"])
    zs = [FOOT_HEIGHT_MM, cavity_floor, recipe["height_units"] * BASE_HEIGHT_MM]
    return xs, ys, zs


def _foot_polygon(center_x: float, center_y: float, width: float) -> list[tuple[float, float]]:
    half, corner = width / 2, 0.8
    return [
        (center_x-half+corner, center_y-half), (center_x+half-corner, center_y-half),
        (center_x+half, center_y-half+corner), (center_x+half, center_y+half-corner),
        (center_x+half-corner, center_y+half), (center_x-half+corner, center_y+half),
        (center_x-half, center_y+half-corner), (center_x-half, center_y-half+corner),
    ]


def _foot_triangles(center_x: float, center_y: float, clearance_mm: float = 0.25):
    # Profile bands: 0.8 mm lower 45-degree chamfer, 1.8 mm vertical,
    # and 2.15 mm upper 45-degree chamfer.
    offset = clearance_mm - 0.25
    layers = ((0.0, FOOT_BOTTOM_MM - 2*offset), (0.8, 37.2 - 2*offset),
              (2.6, 37.2 - 2*offset), (FOOT_HEIGHT_MM, PITCH_MM - 2*clearance_mm))
    rings = [[(x, y, z) for x, y in _foot_polygon(center_x, center_y, width)]
             for z, width in layers]
    for ring_index in range(len(rings)-1):
        lower, upper = rings[ring_index], rings[ring_index+1]
        for index in range(8):
            nxt = (index + 1) % 8
            yield lower[index], lower[nxt], upper[nxt]
            yield lower[index], upper[nxt], upper[index]
    # Bottom cap faces down; the top cap closes the mating surface at the body.
    for index in range(1, 7):
        yield rings[0][0], rings[0][index+1], rings[0][index]
        yield rings[-1][0], rings[-1][index], rings[-1][index+1]


def _stacking_lip_triangles(width: float, depth: float, z_base: float):
    """Emit a closed, truncated rectangular stacking socket/lip ring."""
    outer_x, outer_y = width / 2, depth / 2
    layers = ((0.0, 5.2), (0.7, 3.8), (2.5, 3.8), (4.4, 0.6))

    def ring(half_x, half_y, z):
        return ((-half_x, -half_y, z), (half_x, -half_y, z),
                (half_x, half_y, z), (-half_x, half_y, z))

    outer = [ring(outer_x, outer_y, z_base + z) for z, _ in layers]
    inner = [ring((width-inset) / 2, (depth-inset) / 2, z_base + z)
             for z, inset in layers]
    for level in range(len(layers)-1):
        for index in range(4):
            nxt = (index + 1) % 4
            a, b = outer[level][index], outer[level][nxt]
            c, d = outer[level+1][nxt], outer[level+1][index]
            yield a, b, c
            yield a, c, d
            a, b = inner[level][index], inner[level][nxt]
            c, d = inner[level+1][nxt], inner[level+1][index]
            yield b, a, d
            yield b, d, c
    for index in range(4):
        nxt = (index + 1) % 4
        # Bottom annulus faces down; top annulus faces up.
        yield outer[0][index], inner[0][index], inner[0][nxt]
        yield outer[0][index], inner[0][nxt], outer[0][nxt]
        yield outer[-1][index], outer[-1][nxt], inner[-1][nxt]
        yield outer[-1][index], inner[-1][nxt], inner[-1][index]


def _occupancy(recipe: dict, xs: list[float], ys: list[float], zs: list[float],
               cancelled) -> bytearray:
    nx, ny, nz = len(xs) - 1, len(ys) - 1, len(zs) - 1
    width = _footprint_dimension(recipe["cells_x"])
    depth = _footprint_dimension(recipe["cells_y"])
    half_x, half_y = width / 2, depth / 2
    wall = recipe["wall_mm"]
    inner_x0, inner_x1 = -half_x + wall, half_x - wall
    inner_y0, inner_y1 = -half_y + wall, half_y - wall
    occupied = bytearray(nx * ny * nz)
    for k, (z0, z1) in enumerate(zip(zs, zs[1:])):
        if cancelled():
            raise Cancelled()
        z = (z0 + z1) / 2
        for j, (y0, y1) in enumerate(zip(ys, ys[1:])):
            py = (y0 + y1) / 2
            for i, (x0, x1) in enumerate(zip(xs, xs[1:])):
                px = (x0 + x1) / 2
                inside = -half_x < px < half_x and -half_y < py < half_y
                if not inside:
                    continue
                if z < zs[1]:
                    solid = True
                else:
                    open_x = _inside_open_compartment(
                        px, inner_x0, inner_x1, recipe["compartments_x"], wall
                    )
                    open_y = _inside_open_compartment(
                        py, inner_y0, inner_y1, recipe["compartments_y"], wall
                    )
                    solid = not (open_x and open_y)
                if solid:
                    occupied[(k * ny + j) * nx + i] = 1
    return occupied


def _exposed(occupied: bytearray, i: int, j: int, k: int,
             nx: int, ny: int, nz: int) -> tuple[bool, ...]:
    index = (k * ny + j) * nx + i
    return (
        i + 1 == nx or not occupied[index + 1],
        i == 0 or not occupied[index - 1],
        j + 1 == ny or not occupied[index + nx],
        j == 0 or not occupied[index - nx],
        k + 1 == nz or not occupied[index + nx * ny],
        k == 0 or not occupied[index - nx * ny],
    )


def _face_vertices(direction: int, x0: float, x1: float,
                   y0: float, y1: float, z0: float, z1: float):
    return (
        ((x1,y0,z0),(x1,y1,z0),(x1,y1,z1),(x1,y0,z1)),
        ((x0,y0,z0),(x0,y0,z1),(x0,y1,z1),(x0,y1,z0)),
        ((x0,y1,z0),(x0,y1,z1),(x1,y1,z1),(x1,y1,z0)),
        ((x0,y0,z0),(x1,y0,z0),(x1,y0,z1),(x0,y0,z1)),
        ((x0,y0,z1),(x1,y0,z1),(x1,y1,z1),(x0,y1,z1)),
        ((x0,y0,z0),(x0,y1,z0),(x1,y1,z0),(x1,y0,z0)),
    )[direction]


def create_gridfinity(recipe: dict, destination: Path, progress, cancelled) -> dict:
    validated = GridfinityBin.model_validate(recipe).model_dump(mode="json")
    xs, ys, zs = _axes(validated)
    cavity_floor = zs[1]
    nx, ny, nz = len(xs) - 1, len(ys) - 1, len(zs) - 1
    occupied = _occupancy(validated, xs, ys, zs, cancelled)
    face_count = sum(
        sum(_exposed(occupied, i, j, k, nx, ny, nz))
        for k in range(nz) for j in range(ny) for i in range(nx)
        if occupied[(k * ny + j) * nx + i]
    )
    foot_count = validated["cells_x"] * validated["cells_y"]
    width = _footprint_dimension(validated["cells_x"])
    depth = _footprint_dimension(validated["cells_y"])
    mating_width = _mating_footprint_dimension(validated["cells_x"],
                                                validated["xy_clearance_mm"])
    mating_depth = _mating_footprint_dimension(validated["cells_y"],
                                                validated["xy_clearance_mm"])
    lip_count = 64 if validated["include_stacking_lip"] else 0
    triangle_count = face_count * 2 + foot_count * 60 + lip_count
    if not triangle_count or triangle_count > 100_000:
        raise ValueError("Organizer output exceeds the bounded triangle limit")

    if cancelled():
        raise Cancelled()
    body: list[tuple] = []
    for k in range(nz):
        for j in range(ny):
            for i in range(nx):
                index = (k * ny + j) * nx + i
                if not occupied[index]:
                    continue
                for direction, exposed in enumerate(_exposed(occupied, i, j, k, nx, ny, nz)):
                    if not exposed:
                        continue
                    points = _face_vertices(direction, xs[i], xs[i + 1],
                                            ys[j], ys[j + 1], zs[k], zs[k + 1])
                    body.extend(((points[0], points[1], points[2]),
                                 (points[0], points[2], points[3])))
        progress(0.2 + 0.5 * (k + 1) / nz)

    solids = [from_triangles(body)]
    for cell_y in range(validated["cells_y"]):
        for cell_x in range(validated["cells_x"]):
            if cancelled():
                raise Cancelled()
            center_x = (cell_x - (validated["cells_x"] - 1) / 2) * PITCH_MM
            center_y = (cell_y - (validated["cells_y"] - 1) / 2) * PITCH_MM
            solids.append(from_triangles(_foot_triangles(
                center_x, center_y, validated["xy_clearance_mm"]
            )))
    if validated["include_stacking_lip"]:
        solids.append(from_triangles(_stacking_lip_triangles(
            width, depth, validated["height_units"] * BASE_HEIGHT_MM
        )))
    progress(0.75)
    combined = union_closed_meshes(solids)
    magnet_centers = []
    for cell_y in range(validated["cells_y"]):
        for cell_x in range(validated["cells_x"]):
            center_x = (cell_x - (validated["cells_x"] - 1) / 2) * PITCH_MM
            center_y = (cell_y - (validated["cells_y"] - 1) / 2) * PITCH_MM
            magnet_centers.extend((center_x + dx, center_y + dy)
                                  for dx in (-13.0, 13.0) for dy in (-13.0, 13.0))
    cutters = [manifold3d.Manifold.cylinder(2.4, 3.25, circular_segments=48)
               .translate((x, y, 0)) for x, y in magnet_centers]
    screw_centers = magnet_centers if validated["include_screw_holes"] else []
    cutters.extend(manifold3d.Manifold.cylinder(6.0, 1.5, circular_segments=48)
                   .translate((x, y, 0)) for x, y in screw_centers)
    combined = subtract_closed_meshes(combined, cutters)
    if combined.num_tri() > 1_000_000:
        raise ValueError("Boolean output exceeds the bounded triangle limit")
    if cancelled():
        raise Cancelled()
    with destination.open("xb") as output:
        output.write(b"Meshory grid organizer mm".ljust(80, b"\0"))
        output.write(struct.pack("<I", combined.num_tri()))
        for triangle in to_triangles(combined):
            output.write(struct.pack("<12fH", *normal(triangle),
                                     *(value for point in triangle for value in point), 0))
        output.flush()
    progress(0.9)

    result = process_stl(destination, None, 1, (0, 0, 0), progress, cancelled)
    if result["degenerate_triangles"]:
        raise ValueError("Organizer output contains degenerate triangles")
    progress(1.0)
    return {
        **result,
        "solid_volume_mm3": combined.volume(),
        "boolean_triangles": combined.num_tri(),
        "format": "stl",
        "units": "mm",
        "template": "X11",
        "fit_report": {
            "grid_pitch_mm": PITCH_MM,
            "footprint_mm": [width, depth],
            "mating_footprint_mm": [mating_width, mating_depth],
            "overall_footprint_mm": [max(width, mating_width), max(depth, mating_depth)],
            "inter_bin_gap_mm": NOMINAL_BIN_GAP_MM,
            "height_mm": validated["height_units"] * BASE_HEIGHT_MM +
                         (4.4 if validated["include_stacking_lip"] else 0),
            "height_units": validated["height_units"],
            "cells": [validated["cells_x"], validated["cells_y"]],
            "compartments": [validated["compartments_x"],
                             validated["compartments_y"]],
            "wall_mm": validated["wall_mm"],
            "floor_mm": cavity_floor - FOOT_HEIGHT_MM,
            "requested_floor_mm": validated["floor_mm"],
            "xy_clearance_mm_per_side": validated["xy_clearance_mm"],
            "mating_feet": True,
            "foot_profile_mm": {"bottom_width": FOOT_BOTTOM_MM - 2*(validated["xy_clearance_mm"]-0.25),
                                "middle_width": 37.2 - 2*(validated["xy_clearance_mm"]-0.25),
                                "top_width": PITCH_MM - 2*validated["xy_clearance_mm"],
                                "lower_chamfer": 0.8, "vertical_band": 1.8,
                                "upper_chamfer": 2.15, "height": FOOT_HEIGHT_MM,
                                "center_spacing": PITCH_MM},
            "baseplate_socket_profile_mm": _baseplate_socket_profile_mm(),
            "nominal_fit_clearance_mm_per_side": 0.25,
            "stacking_lip": validated["include_stacking_lip"],
            "stacking_lip_profile_mm": {"lower_chamfer": 0.7,
                                        "vertical_band": 1.8,
                                        "upper_chamfer": 1.9,
                                        "height": 4.4,
                                        "top_flat_mm": 0.6}
                                      if validated["include_stacking_lip"] else None,
            "magnet_pockets_present": True,
            "magnet_recesses": {"diameter_mm": 6.5, "depth_mm": 2.4,
                                "nominal_magnet_mm": {"diameter": 6.0, "thickness": 2.0},
                                "pocket_allowance_mm": {"diameter": 0.5, "depth": 0.4},
                                "centers_mm": magnet_centers,
                                "holes_per_cell": 4, "circle_segments": 48},
            "screw_recesses": bool(screw_centers),
            "screw_holes": {"diameter_mm": 3.0, "depth_mm": 6.0,
                            "centers_mm": screw_centers, "count": len(screw_centers),
                            "nominal_fastener": "M3"}
                           if screw_centers else None,
            "boolean_backend": "manifold3d 3.5.4",
            "closed_manifold_output": True,
            "compatibility_note": ("Grid pitch, feet, height units, optional stacking profile, and magnet pockets follow documented dimensions. Physical fit, slicer acceptance, and printer-specific tolerances remain unverified."),
        },
    }
