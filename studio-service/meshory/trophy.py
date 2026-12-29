"""Bounded, dimensioned single-piece trophy-cup geometry."""

import math
import struct
from pathlib import Path
from typing import Annotated, Literal

from pydantic import BaseModel, ConfigDict, Field, model_validator

from .mesh import Cancelled, process_stl
from .mesh_edit import normal
from .font_masks import (FontId, MULTILINE_TEXT_MAX_LENGTH,
                         OPTIONAL_MULTILINE_TEXT_PATTERN, validate_font_text)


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
    handles: bool = False
    handle_projection: Annotated[float, Field(ge=8, le=24)] = 14
    handle_tube_diameter: Annotated[float, Field(ge=3, le=6)] = 4
    inscription: Annotated[str, Field(max_length=MULTILINE_TEXT_MAX_LENGTH,
                                      pattern=OPTIONAL_MULTILINE_TEXT_PATTERN)] = ""
    inscription_font: FontId = "aileron_regular"
    inscription_style: Literal["raised", "recessed"] = "raised"
    inscription_height: Annotated[float, Field(ge=0.4, le=1.0)] = 0.6

    @model_validator(mode="after")
    def validate_trophy(self):
        if not self.inscription and self.inscription_font != "aileron_regular":
            raise ValueError("Font selection requires a trophy inscription")
        if self.stem_diameter + 2 * self.wall_thickness >= min(self.base_diameter, self.cup_diameter):
            raise ValueError("Trophy stem and cup wall must fit within the base and cup diameters")
        if self.cup_height <= 3 * self.wall_thickness:
            raise ValueError("Trophy cup height must allow a printable floor and bowl wall")
        if self.base_height + self.stem_height + self.cup_height > 120:
            raise ValueError("Trophy height exceeds the supported 120 mm limit")
        if self.inscription and self.base_diameter < 44:
            raise ValueError("Trophy base needs at least 44 mm diameter for its inscription plaque")
        if self.inscription and not any(character.isalnum() for character in self.inscription):
            raise ValueError("Trophy inscription must include a letter or digit")
        if self.inscription:
            validate_font_text(self.inscription, self.inscription_font, multiline=True)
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


def _box_triangles(x0, x1, y0, y1, z0, z1):
    vertices = ((x0,y0,z0),(x1,y0,z0),(x1,y1,z0),(x0,y1,z0),
                (x0,y0,z1),(x1,y0,z1),(x1,y1,z1),(x0,y1,z1))
    faces = ((0,2,1),(0,3,2),(4,5,6),(4,6,7),(0,1,5),(0,5,4),
             (1,2,6),(1,6,5),(2,3,7),(2,7,6),(3,0,4),(3,4,7))
    for face in faces:
        yield tuple(vertices[index] for index in face)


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


def _handle_triangles(recipe, side, cancelled):
    """Closed swept half-ellipse handle; its capped roots overlap the cup wall."""
    cup_bottom = recipe["base_height"] + recipe["stem_height"]
    center_z = cup_bottom + recipe["cup_height"] * 0.58
    vertical_radius = min(recipe["cup_height"] * 0.32, 12.0)
    outer_radius = recipe["cup_diameter"] / 2
    tube = recipe.get("handle_tube_diameter", 4) / 2
    projection = recipe.get("handle_projection", 14)
    path_count, ring_count = 32, 12
    rings = []
    for index in range(path_count + 1):
        if index % 8 == 0 and cancelled():
            raise Cancelled()
        angle = -math.pi / 2 + math.pi * index / path_count
        # Both endpoints start one tube radius inside the cup surface.
        center_x = side * (outer_radius - tube + projection * math.cos(angle))
        center_y = 0.0
        center_z_at = center_z + vertical_radius * math.sin(angle)
        tangent_x = -side * projection * math.sin(angle)
        tangent_z = vertical_radius * math.cos(angle)
        length = math.hypot(tangent_x, tangent_z)
        nx, nz = tangent_z / length, -tangent_x / length
        ring = []
        for radial in range(ring_count):
            around = math.tau * radial / ring_count
            ring.append((center_x + tube * math.cos(around) * nx,
                         center_y + tube * math.sin(around),
                         center_z_at + tube * math.cos(around) * nz))
        rings.append(ring)
    for path in range(path_count):
        for radial in range(ring_count):
            nxt = (radial + 1) % ring_count
            yield rings[path][radial], rings[path][nxt], rings[path + 1][nxt]
            yield rings[path][radial], rings[path + 1][nxt], rings[path + 1][radial]
    # Close each root with a fan; the cap is consumed by the cup union.
    for endpoint in (0, path_count):
        center = tuple(sum(point[axis] for point in rings[endpoint]) / ring_count
                       for axis in range(3))
        for radial in range(ring_count):
            nxt = (radial + 1) % ring_count
            if endpoint == 0:
                yield center, rings[endpoint][nxt], rings[endpoint][radial]
            else:
                yield center, rings[endpoint][radial], rings[endpoint][nxt]


def create_trophy(recipe: dict, destination: Path, progress, cancelled):
    profile = _profile(recipe)
    count = _triangle_count(profile, 96)
    created = False
    try:
        with destination.open("xb") as output:
            created = True
            triangles = trophy_triangles(recipe, cancelled)
            text_report = None
            if recipe.get("handles") or recipe.get("inscription"):
                from .mesh_boolean import from_triangles, to_triangles, union_closed_meshes
                solid = from_triangles(triangles)
                if recipe.get("inscription"):
                    plaque_width = recipe["base_diameter"] * 0.4
                    plaque_depth = recipe["base_diameter"] * 0.12
                    center_x = -recipe["base_diameter"] * 0.29
                    plaque = _box_triangles(center_x - plaque_width / 2,
                                            center_x + plaque_width / 2,
                                            -plaque_depth / 2, plaque_depth / 2,
                                            recipe["base_height"], recipe["base_height"] + 1.2)
                    solid = union_closed_meshes((solid, from_triangles(plaque)))
                    from .text_overlay import add_text_overlay, subtract_text_cut
                    text_operation = (subtract_text_cut if recipe.get("inscription_style", "raised") == "recessed"
                                      else add_text_overlay)
                    lettered, text_report = text_operation(
                        to_triangles(solid), recipe["inscription"], plaque_width - 2,
                        plaque_depth - 1, recipe["base_height"] + 1.2,
                        recipe.get("inscription_height", 0.6), center_x, 0,
                        cancelled, lambda value: progress(0.2 + value * 0.2),
                        recipe.get("inscription_font", "aileron_regular"),
                        multiline=True)
                    solid = from_triangles(lettered)
                if recipe.get("handles"):
                    left = from_triangles(_handle_triangles(recipe, -1, cancelled))
                    right = from_triangles(_handle_triangles(recipe, 1, cancelled))
                    solid = union_closed_meshes((solid, left, right))
                count = solid.num_tri()
                if count > 100_000:
                    raise ValueError("Trophy handle result exceeds the triangle limit")
                triangles = to_triangles(solid)
            output.write(b"Meshory trophy cup mm".ljust(80, b"\0") + struct.pack("<I", count))
            for index, points in enumerate(triangles):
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

    overall_envelope = [
        result["bounds_max"][axis] - result["bounds_min"][axis]
        for axis in range(3)
    ]

    return {
        **result,
        "format": "stl",
        "units": "mm",
        "template": "X09",
        "dimensions_mm": overall_envelope,
        "fit_report": {
            "base_diameter_mm": recipe["base_diameter"],
            "stem_diameter_mm": recipe["stem_diameter"],
            "cup_opening_diameter_mm": recipe["cup_diameter"] - 2 * recipe["wall_thickness"],
            "cup_wall_mm": recipe["wall_thickness"],
            "overall_envelope_mm": overall_envelope,
            "overall_width_mm": overall_envelope[0],
            "overall_depth_mm": overall_envelope[1],
            "overall_height_mm": overall_envelope[2],
            "handles": bool(recipe.get("handles")),
            "handle_projection_mm": recipe.get("handle_projection", 14) if recipe.get("handles") else None,
            "handle_tube_diameter_mm": recipe.get("handle_tube_diameter", 4) if recipe.get("handles") else None,
            "inscription_style": recipe.get("inscription_style", "raised") if recipe.get("inscription") else None,
            "raised_inscription": bool(recipe.get("inscription")) and recipe.get("inscription_style", "raised") == "raised",
            "inscription_text": recipe.get("inscription") or None,
            "inscription_line_count": text_report.get("text_line_count") if text_report else None,
            "inscription_font": text_report["font"] if text_report else None,
            "inscription_font_id": text_report.get("font_id") if text_report else None,
            "inscription_font_license": text_report.get("font_license") if text_report else None,
            "inscription_depth_mm": text_report.get("cut_depth_mm") if text_report else None,
            "inscription_solid_volume_mm3": text_report.get("volume_mm3") if text_report else None,
            "engraving": bool(recipe.get("inscription")) and recipe.get("inscription_style", "raised") == "recessed",
        },
    }
