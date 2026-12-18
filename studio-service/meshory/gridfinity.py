"""Bounded, flat-bottomed organizer dimensions using the Gridfinity grid.

This first local adapter uses the public 42 mm pitch and 7 mm height units. It
does not include the mating feet, stacking socket, or magnet/screw recesses, so
it is not advertised as baseplate-compatible. A small fit test is still needed
for the target drawer and printer.
"""

import struct
from pathlib import Path
from typing import Annotated, Literal

from pydantic import BaseModel, ConfigDict, Field, model_validator

from .mesh import Cancelled, process_stl
from .mesh_edit import normal


class GridfinityBin(BaseModel):
    model_config = ConfigDict(extra="forbid", allow_inf_nan=False)

    shape: Literal["gridfinity"]
    cells_x: Annotated[int, Field(ge=1, le=3)] = 1
    cells_y: Annotated[int, Field(ge=1, le=3)] = 1
    height_units: Annotated[int, Field(ge=2, le=8)] = 3
    compartments_x: Annotated[int, Field(ge=1, le=3)] = 1
    compartments_y: Annotated[int, Field(ge=1, le=3)] = 1
    wall_mm: Annotated[float, Field(ge=1.0, le=3.0)] = 1.2
    floor_mm: Annotated[float, Field(ge=0.8, le=3.0)] = 0.8

    @model_validator(mode="after")
    def validate_layout(self):
        if self.compartments_x > self.cells_x or self.compartments_y > self.cells_y:
            raise ValueError("Compartment counts cannot exceed grid cell counts")
        if self.cells_x * self.cells_y > 4:
            raise ValueError("A bin may cover at most four grid cells")
        width = self.cells_x * 42.0 - 0.5
        depth = self.cells_y * 42.0 - 0.5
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
    width = recipe["cells_x"] * 42.0 - 0.5
    depth = recipe["cells_y"] * 42.0 - 0.5
    half_x, half_y = width / 2, depth / 2
    wall = recipe["wall_mm"]
    xs = _axis_partitions(-half_x, half_x, wall, recipe["compartments_x"])
    ys = _axis_partitions(-half_y, half_y, wall, recipe["compartments_y"])
    zs = [0.0, recipe["floor_mm"], recipe["height_units"] * 7.0]
    return xs, ys, zs


def _occupancy(recipe: dict, xs: list[float], ys: list[float], zs: list[float],
               cancelled) -> bytearray:
    nx, ny, nz = len(xs) - 1, len(ys) - 1, len(zs) - 1
    width = recipe["cells_x"] * 42.0 - 0.5
    depth = recipe["cells_y"] * 42.0 - 0.5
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
                if z < recipe["floor_mm"]:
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
    nx, ny, nz = len(xs) - 1, len(ys) - 1, len(zs) - 1
    occupied = _occupancy(validated, xs, ys, zs, cancelled)
    face_count = sum(
        sum(_exposed(occupied, i, j, k, nx, ny, nz))
        for k in range(nz) for j in range(ny) for i in range(nx)
        if occupied[(k * ny + j) * nx + i]
    )
    triangle_count = face_count * 2
    if not triangle_count or triangle_count > 100_000:
        raise ValueError("Organizer output exceeds the bounded triangle limit")

    with destination.open("xb") as output:
        output.write(b"Meshory grid organizer mm".ljust(80, b"\0"))
        output.write(struct.pack("<I", 0))
        written = 0
        for k in range(nz):
            if cancelled():
                raise Cancelled()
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
                        for a, b, c in ((points[0], points[1], points[2]),
                                        (points[0], points[2], points[3])):
                            output.write(struct.pack(
                                "<12fH", *normal((a, b, c)), *a, *b, *c, 0
                            ))
                        written += 1
            progress(0.2 + 0.7 * (k + 1) / nz)
        if written != face_count:
            raise RuntimeError("Organizer surface count changed during export")
        output.seek(80)
        output.write(struct.pack("<I", written * 2))

    result = process_stl(destination, None, 1, (0, 0, 0), progress, cancelled)
    if result["degenerate_triangles"]:
        raise ValueError("Organizer output contains degenerate triangles")
    progress(1.0)
    return {
        **result,
        "format": "stl",
        "units": "mm",
        "template": "X11",
        "fit_report": {
            "grid_pitch_mm": 42.0,
            "footprint_mm": [validated["cells_x"] * 42.0 - 0.5,
                             validated["cells_y"] * 42.0 - 0.5],
            "height_mm": validated["height_units"] * 7.0,
            "height_units": validated["height_units"],
            "cells": [validated["cells_x"], validated["cells_y"]],
            "compartments": [validated["compartments_x"],
                             validated["compartments_y"]],
            "wall_mm": validated["wall_mm"],
            "floor_mm": validated["floor_mm"],
            "mating_feet": False,
            "stacking_lip": False,
            "magnet_and_screw_recesses": False,
            "compatibility_note": "Uses Gridfinity pitch and height units only. It does not mate with a Gridfinity baseplate. Verify drawer and printer fit before use.",
        },
    }
