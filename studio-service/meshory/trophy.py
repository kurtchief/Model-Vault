"""Bounded, dimensioned single-piece trophy-cup geometry."""

import math
import struct
from pathlib import Path
from typing import Annotated, Literal

from pydantic import BaseModel, ConfigDict, Field, model_validator

from .mesh import Cancelled, process_stl
from .mesh_edit import normal


class Trophy(BaseModel):
    model_config = ConfigDict(extra="forbid", allow_inf_nan=False)
    shape: Literal["trophy"]
    base_diameter: Annotated[float, Field(ge=30, le=80)] = 48
    base_height: Annotated[float, Field(ge=2, le=8)] = 4
    stem_diameter: Annotated[float, Field(ge=5, le=18)] = 9
    stem_height: Annotated[float, Field(ge=8, le=50)] = 24
    cup_diameter: Annotated[float, Field(ge=24, le=100)] = 38
    cup_height: Annotated[float, Field(ge=12, le=60)] = 28
    wall_thickness: Annotated[float, Field(ge=1, le=4)] = 1.6

    @model_validator(mode="after")
    def validate_trophy(self):
        if self.stem_diameter + 2 * self.wall_thickness >= min(self.base_diameter, self.cup_diameter):
            raise ValueError("Trophy stem and cup wall must fit within the base and cup diameters")
        if self.cup_height <= 3 * self.wall_thickness:
            raise ValueError("Trophy cup height must allow a printable floor and bowl wall")
        if self.base_height + self.stem_height + self.cup_height > 120:
            raise ValueError("Trophy height exceeds the supported 120 mm limit")
        return self


def _profile(recipe: dict):
    base_radius = recipe["base_diameter"] / 2
    stem_radius = recipe["stem_diameter"] / 2
    outer_radius = recipe["cup_diameter"] / 2
    wall = recipe["wall_thickness"]
    base_top = recipe["base_height"]
    cup_bottom = base_top + recipe["stem_height"]
    cup_top = cup_bottom + recipe["cup_height"]
    return [
        (0.0, 0.0),
        (base_radius, 0.0),
        (base_radius, base_top),
        (stem_radius, base_top),
        (stem_radius, cup_bottom),
        (stem_radius + wall, cup_bottom),
        (outer_radius, cup_top),
        (outer_radius - wall, cup_top),
        (stem_radius, cup_bottom + wall),
        (0.0, cup_bottom + wall),
    ]


def _triangle_count(profile, segments):
    total = 0
    for (first_radius, _), (second_radius, _) in zip(profile, profile[1:]):
        if first_radius == 0 and second_radius == 0:
            continue
        total += segments if first_radius == 0 or second_radius == 0 else 2 * segments
    return total


def _ring(radius, height, segments):
    if radius == 0:
        return [(0.0, 0.0, height)] * segments
    return [
        (radius * math.cos(math.tau * index / segments),
         radius * math.sin(math.tau * index / segments), height)
        for index in range(segments)
    ]


def trophy_triangles(recipe: dict, cancelled=lambda: False):
    segments = 96
    profile = _profile(recipe)
    rings = [_ring(radius, height, segments) for radius, height in profile]
    for edge_index, ((first_radius, _), (second_radius, _)) in enumerate(zip(profile, profile[1:])):
        if first_radius == 0 and second_radius == 0:
            continue
        first, second = rings[edge_index], rings[edge_index + 1]
        for index in range(segments):
            if index % 16 == 0 and cancelled():
                raise Cancelled()
            next_index = (index + 1) % segments
            if first_radius == 0:
                yield first[index], second[next_index], second[index]
            elif second_radius == 0:
                yield first[index], first[next_index], second[index]
            else:
                yield first[index], first[next_index], second[next_index]
                yield first[index], second[next_index], second[index]


def create_trophy(recipe: dict, destination: Path, progress, cancelled):
    profile = _profile(recipe)
    count = _triangle_count(profile, 96)
    created = False
    try:
        with destination.open("xb") as output:
            created = True
            output.write(b"Meshory trophy cup mm".ljust(80, b"\0") + struct.pack("<I", count))
            for index, points in enumerate(trophy_triangles(recipe, cancelled)):
                if index % 64 == 0:
                    if cancelled():
                        raise Cancelled()
                    progress(0.5 * index / count)
                output.write(struct.pack("<12fH", *normal(points), *(value for point in points for value in point), 0))
        result = process_stl(destination, None, 1, (0, 0, 0), progress, cancelled)
        if result["degenerate_triangles"] or result["triangles"] != count:
            raise ValueError("Trophy dimensions produce invalid STL precision")
    except Exception:
        if created:
            destination.unlink(missing_ok=True)
        raise

    return {
        **result,
        "format": "stl",
        "units": "mm",
        "template": "X09",
        "fit_report": {
            "base_diameter_mm": recipe["base_diameter"],
            "stem_diameter_mm": recipe["stem_diameter"],
            "cup_opening_diameter_mm": recipe["cup_diameter"] - 2 * recipe["wall_thickness"],
            "cup_wall_mm": recipe["wall_thickness"],
            "overall_height_mm": recipe["base_height"] + recipe["stem_height"] + recipe["cup_height"],
            "handles": False,
            "engraving": False,
        },
    }
