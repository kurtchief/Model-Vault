"""Dimension-driven, closed binary STL primitives in millimeters."""

import math
import re
import struct
from pathlib import Path
from typing import Annotated, Literal

import manifold3d
from pydantic import BaseModel, ConfigDict, Field, model_validator

from .mesh import Cancelled, process_stl
from .mesh_edit import normal
from .phone_stand import PhoneStand, stand_triangles
from .nameplate import Nameplate, create_nameplate
from .text_geometry import write_text_relief
from .decorative_insert import DecorativeInsert, create_insert
from .multicolor_sign import MulticolorSign, create_multicolor_sign
from .gridfinity import GridfinityBin, create_gridfinity
from .trophy import Trophy, create_trophy
from .mesh_boolean import from_triangles, subtract_closed_meshes, to_triangles, union_closed_meshes
from .text_overlay import add_text_overlay, subtract_text_cut
from .font_masks import (FontId, MULTILINE_TEXT_MAX_LENGTH,
                         MULTILINE_TEXT_PATTERN, TEXT_PATTERN,
                         validate_font_text)
from .image_overlay import add_image_relief

Dimension = Annotated[float, Field(gt=0, le=500)]
Height = Annotated[float, Field(gt=0, le=100)]
Color = Annotated[str, Field(pattern=r"^#[0-9A-Fa-f]{6}$")]


class LayerMaterials(BaseModel):
    model_config = ConfigDict(extra="forbid", allow_inf_nan=False)
    base_color: Color
    top_color: Color
    top_height: Height

    def validate_height(self, height):
        if self.top_height >= height or self.base_color.lower() == self.top_color.lower():
            raise ValueError("Material layers need distinct colors and positive base height")


class Plate(BaseModel):
    model_config = ConfigDict(extra="forbid", allow_inf_nan=False)
    shape: Literal["plate"]
    width: Dimension
    depth: Dimension
    height: Height
    materials: LayerMaterials | None = None

    @model_validator(mode="after")
    def material_layers(self):
        if self.materials:
            self.materials.validate_height(self.height)
        return self


class Disc(BaseModel):
    model_config = ConfigDict(extra="forbid", allow_inf_nan=False)
    shape: Literal["disc"]
    diameter: Dimension
    height: Height
    hole_diameter: Annotated[float, Field(ge=0, le=500)] = 0
    materials: LayerMaterials | None = None

    @model_validator(mode="after")
    def hole_fits(self):
        if self.hole_diameter >= self.diameter:
            raise ValueError("Hole diameter must be smaller than the disc")
        if self.materials:
            self.materials.validate_height(self.height)
        return self


class Coaster(BaseModel):
    model_config = ConfigDict(extra="forbid", allow_inf_nan=False)
    shape: Literal["coaster"]
    diameter: Annotated[float, Field(ge=50, le=150)]
    height: Annotated[float, Field(ge=2, le=8)]
    rim_height: Annotated[float, Field(ge=0, le=3)] = 1.2
    rim_width: Annotated[float, Field(ge=1, le=12)] = 2.5
    text: Annotated[str, Field(max_length=24, pattern=TEXT_PATTERN)] | None = None
    font: FontId = "aileron_regular"
    text_height: Annotated[float, Field(ge=0.4, le=2)] = 0.8
    text_style: Literal["raised", "recessed"] = "raised"
    image_sha256: Annotated[str | None, Field(pattern=r"^[0-9a-f]{64}$")] = None
    art_relief: Annotated[float, Field(ge=0.4, le=2)] = 1.0

    @model_validator(mode="after")
    def rim_fits(self):
        if self.height + self.rim_height > 10:
            raise ValueError("Coaster rim and total height exceed the supported bounds")
        if self.text is None and self.text_height != 0.8:
            raise ValueError("Text height requires coaster text")
        if self.text is None and self.font != "aileron_regular":
            raise ValueError("Font selection requires coaster text")
        if self.text is None and self.text_style != "raised":
            raise ValueError("Text style requires coaster text")
        if self.text is not None and not any(character.isalnum() for character in self.text):
            raise ValueError("Coaster text needs at least one letter or digit")
        if self.text is not None:
            validate_font_text(self.text, self.font)
        if self.image_sha256 is None and self.art_relief != 1.0:
            raise ValueError("Art relief depth requires a coaster image")
        return self


class Token(Coaster):
    shape: Literal["token"]
    diameter: Annotated[float, Field(ge=20, le=100)]
    height: Annotated[float, Field(ge=2, le=6)]
    rim_height: Annotated[float, Field(ge=0.3, le=2)] = 0.6
    rim_width: Annotated[float, Field(ge=0.8, le=6)] = 1.5

    @model_validator(mode="after")
    def token_has_one_design(self):
        if (self.image_sha256 is None) == (self.text is None):
            raise ValueError("Choose exactly one token design: an image or a short inscription")
        return self


class Keychain(BaseModel):
    model_config = ConfigDict(extra="forbid", allow_inf_nan=False)
    shape: Literal["keychain"]
    width: Annotated[float, Field(ge=15, le=150)]
    depth: Annotated[float, Field(ge=8, le=80)]
    height: Annotated[float, Field(ge=1, le=15)]
    hole_diameter: Annotated[float, Field(ge=2, le=12)]
    edge: Annotated[float, Field(ge=0.8, le=10)]
    text: Annotated[str, Field(max_length=24, pattern=TEXT_PATTERN)] | None = None
    font: FontId = "aileron_regular"
    text_height: Annotated[float, Field(ge=0.4, le=2)] = 0.8
    text_style: Literal["raised", "recessed"] = "raised"
    image_sha256: Annotated[str | None, Field(pattern=r"^[0-9a-f]{64}$")] = None
    art_relief: Annotated[float, Field(ge=0.4, le=2)] = 1.0

    @model_validator(mode="after")
    def hole_fits(self):
        if self.hole_diameter + 2*self.edge >= self.depth or self.hole_diameter + 2*self.edge >= self.width:
            raise ValueError("Attachment hole and edge clearance must fit inside the body")
        if self.text is None and self.text_height != 0.8:
            raise ValueError("Text height requires keychain text")
        if self.text is None and self.font != "aileron_regular":
            raise ValueError("Font selection requires keychain text")
        if self.text is None and self.text_style != "raised":
            raise ValueError("Text style requires keychain text")
        if self.image_sha256 is None and self.art_relief != 1.0:
            raise ValueError("Art relief depth requires keychain artwork")
        if self.image_sha256 is not None and self.text is not None:
            raise ValueError("Use either a keychain logo image or an inscription")
        if self.image_sha256 is not None and (
            self.width - (self.hole_diameter + 2 * self.edge + 4) < 8
            or self.depth - 2 * (self.edge + 2) < 5
        ):
            raise ValueError("Keychain artwork needs a bounded clear area away from the hole")
        if self.text is not None:
            available_width = self.width - (self.hole_diameter + 2 * self.edge + 4)
            if (not any(character.isalnum() for character in self.text)
                    or available_width < 8 or self.depth - 2 * (self.edge + 2) < 5):
                raise ValueError("Keychain text needs a printable region clear of the attachment hole")
            validate_font_text(self.text, self.font)
        return self


class Spacer(BaseModel):
    model_config = ConfigDict(extra="forbid", allow_inf_nan=False)
    shape: Literal["spacer"]
    outer_diameter: Annotated[float, Field(ge=4, le=150)]
    nominal_bore: Annotated[float, Field(ge=1, le=100)]
    clearance: Annotated[float, Field(ge=-0.2, le=1.5)]
    height: Annotated[float, Field(ge=1, le=100)]
    flange_diameter: Annotated[float, Field(ge=0, le=200)] = 0
    flange_height: Annotated[float, Field(ge=0.8, le=10)] = 2
    profile_svg_sha256: Annotated[str | None, Field(pattern=r"^[0-9a-f]{64}$")] = None
    profile_step_sha256: Annotated[str | None, Field(pattern=r"^[0-9a-f]{64}$")] = None
    profile_step_axis: Literal["automatic", "x", "y", "z"] = "automatic"

    @model_validator(mode="after")
    def wall_fits(self):
        bore = self.nominal_bore + self.clearance
        if bore < 1 or (self.outer_diameter - bore)/2 < 0.8:
            raise ValueError("Spacer needs a bore of at least 1 mm and a wall of at least 0.8 mm")
        if self.flange_diameter and self.flange_diameter < self.outer_diameter + 2:
            raise ValueError("Flange diameter must exceed spacer diameter by at least 2 mm")
        if self.flange_diameter and (self.flange_diameter - bore)/2 < 1:
            raise ValueError("Flange needs at least 1 mm of radial material around the bore")
        if self.profile_svg_sha256 is not None and self.profile_step_sha256 is not None:
            raise ValueError("Choose either an SVG or STEP spacer profile")
        if self.profile_step_axis != "automatic" and self.profile_step_sha256 is None:
            raise ValueError("A STEP source axis can be selected only with a STEP profile")
        if (self.profile_svg_sha256 is not None or self.profile_step_sha256 is not None) and self.flange_diameter:
            raise ValueError("Custom spacer profiles do not support an additional flange")
        return self


class TextMesh(BaseModel):
    model_config = ConfigDict(extra="forbid", allow_inf_nan=False)
    shape: Literal["text_3d"]
    text: Annotated[str, Field(min_length=1, max_length=MULTILINE_TEXT_MAX_LENGTH,
                               pattern=MULTILINE_TEXT_PATTERN)]
    width: Annotated[float, Field(ge=10, le=300)]
    depth: Annotated[float, Field(ge=8, le=150)]
    base: Annotated[float, Field(ge=0.8, le=20)]
    relief: Annotated[float, Field(ge=0.4, le=10)]
    font: FontId = "aileron_regular"

    @model_validator(mode="after")
    def check_text(self):
        validate_font_text(self.text, self.font, multiline=True)
        return self


class DiceTray(BaseModel):
    model_config = ConfigDict(extra="forbid", allow_inf_nan=False)
    shape: Literal["dice_tray"]
    width: Annotated[float, Field(ge=60, le=240)] = 120
    depth: Annotated[float, Field(ge=60, le=240)] = 90
    height: Annotated[float, Field(ge=8, le=35)] = 16
    floor_mm: Annotated[float, Field(ge=1.2, le=6)] = 2
    wall_mm: Annotated[float, Field(ge=1.2, le=6)] = 2
    compartments_x: Annotated[int, Field(ge=1, le=4)] = 2
    compartments_y: Annotated[int, Field(ge=1, le=4)] = 2
    theme: Literal["plain", "brick", "rune", "panel", "chevron",
                   "scales", "wave", "rivets"] = "plain"
    theme_prompt: Annotated[str, Field(max_length=160,
        pattern=r"^[^\r\n\x00-\x1f\x7f]*$")] | None = None
    text: Annotated[str, Field(min_length=1, max_length=MULTILINE_TEXT_MAX_LENGTH,
                               pattern=MULTILINE_TEXT_PATTERN)] | None = None
    font: FontId = "aileron_regular"
    text_height: Annotated[float, Field(ge=0.4, le=1.5)] = 0.8
    text_style: Literal["raised", "recessed"] = "raised"

    @model_validator(mode="after")
    def dimensions_and_label(self):
        resolve_dice_tray_theme(self.theme, self.theme_prompt)
        inner_width = self.width - 2 * self.wall_mm
        inner_depth = self.depth - 2 * self.wall_mm
        cell_width = (inner_width - (self.compartments_x - 1) * self.wall_mm) / self.compartments_x
        cell_depth = (inner_depth - (self.compartments_y - 1) * self.wall_mm) / self.compartments_y
        if self.height - self.floor_mm < 4 or min(cell_width, cell_depth) < 20:
            raise ValueError("Dice tray needs a 4 mm cavity and compartments at least 20 mm wide")
        if self.text is None:
            if self.font != "aileron_regular" or self.text_height != 0.8 or self.text_style != "raised":
                raise ValueError("Font and lettering settings require a dice tray label")
        else:
            if (self.compartments_x != 1 or self.compartments_y != 1
                    or cell_width < 28 or cell_depth < 24
                    or (self.text_style == "recessed" and self.floor_mm - self.text_height < 0.8)):
                raise ValueError("Dice tray labels require one spacious compartment and at least 0.8 mm floor")
            validate_font_text(self.text, self.font, multiline=True)
        return self


Primitive = Annotated[Plate | Disc | Coaster | Token | PhoneStand | Nameplate | Keychain | Spacer | TextMesh | DecorativeInsert | MulticolorSign | GridfinityBin | Trophy | DiceTray, Field(discriminator="shape")]


def dice_tray_cell_dimensions(recipe: dict) -> tuple[float, float]:
    columns, rows = recipe["compartments_x"], recipe["compartments_y"]
    width, depth, wall = recipe["width"], recipe["depth"], recipe["wall_mm"]
    return ((width - 2 * wall - (columns - 1) * wall) / columns,
            (depth - 2 * wall - (rows - 1) * wall) / rows)


_DICE_TRAY_PROMPT_TERMS = {
    "plain": ("plain", "smooth", "unadorned"),
    "brick": ("brick", "masonry", "castle", "stonework"),
    "rune": ("rune", "runes", "runic", "glyph", "sigil"),
    "panel": ("panel", "sci-fi", "science fiction", "starship"),
    "chevron": ("chevron", "arrow", "zigzag", "v-shaped"),
    "scales": ("scale", "scales", "dragon", "reptile", "fish"),
    "wave": ("wave", "waves", "ocean", "water", "current"),
    "rivets": ("rivet", "rivets", "bolt", "bolts", "industrial", "mechanical"),
}


def resolve_dice_tray_theme(theme: str, prompt: str | None):
    """Resolve a bounded natural-language motif request without external inference."""
    if prompt is None:
        return theme, None
    source_prompt = prompt.strip()
    normalized = source_prompt.casefold()
    if not source_prompt:
        raise ValueError("Dice-tray theme prompt must not be blank")
    if re.search(r"\b(?:no|not|without|avoid|exclude|excluding|except|instead\s+of)\b",
                 normalized):
        raise ValueError("Negative theme wording is unsupported; describe only motifs to add")
    if theme != "plain":
        raise ValueError("Choose a theme prompt or a wall theme, not both")
    matches = set()
    for style, terms in _DICE_TRAY_PROMPT_TERMS.items():
        if any(re.search(r"(?<!\w)" + re.escape(term) + r"(?!\w)", normalized)
               for term in terms):
            matches.add(style)
    if not matches or len(matches) > 3:
        raise ValueError("Theme prompt must identify one to three supported motifs: brick, rune, panel, chevron, scales, wave or rivets")
    return "+".join(sorted(matches)), source_prompt


def dice_tray_theme_cutters(recipe: dict, cancelled=lambda: False):
    """Build shallow outer-wall motifs from a choice or bounded prompt vocabulary."""
    theme, prompt = resolve_dice_tray_theme(recipe.get("theme", "plain"),
                                           recipe.get("theme_prompt"))
    if "+" in theme:
        motifs = theme.split("+")
        if not 2 <= len(motifs) <= 3 or any(
                motif not in _DICE_TRAY_PROMPT_TERMS for motif in motifs):
            raise ValueError("Dice-tray theme combinations support at most three recognized motifs")
        cutters = []
        reports = []
        for motif in motifs:
            single_recipe = {**recipe, "theme":motif, "theme_prompt":None}
            motif_cutters, motif_report = dice_tray_theme_cutters(single_recipe, cancelled)
            cutters.extend(motif_cutters)
            reports.append({"style":motif, "feature_count":motif_report["feature_count"],
                            "relief_depth_mm":motif_report["relief_depth_mm"]})
        if len(cutters) > 512:
            raise ValueError("Combined dice-tray wall relief exceeds the feature limit")
        return cutters, {
            "style":"+".join(motifs), "surface":"outer_walls",
            "feature_count":sum(item["feature_count"] for item in reports),
            "relief_depth_mm":max((motif_report["relief_depth_mm"]
                                   for motif_report in reports), default=0.0),
            "motif_families":reports, "theme_prompt":prompt,
        }
    if theme not in ("plain", "brick", "rune", "panel", "chevron",
                     "scales", "wave", "rivets"):
        raise ValueError("Choose a supported dice-tray wall theme")
    if theme == "plain":
        report = {"style": theme, "surface": "outer_walls", "feature_count": 0,
                  "relief_depth_mm": 0.0}
        if prompt is not None:
            report["theme_prompt"] = prompt
        return [], report

    width, depth, height, wall = (recipe["width"], recipe["depth"],
                                  recipe["height"], recipe["wall_mm"])
    relief = min(0.35, (wall - 0.8) / 2)
    if relief <= 0:
        raise ValueError("Dice-tray wall theme needs at least 0.8 mm wall beneath its relief")
    cutters = []

    def cut(side, center_u, center_z, span_u, span_z, rotation_degrees=0):
        if cancelled():
            raise Cancelled()
        side_length = width if side in ("front", "back") else depth
        radians = math.radians(rotation_degrees)
        rotated_u = abs(span_u * math.cos(radians)) + abs(span_z * math.sin(radians))
        rotated_z = abs(span_z * math.cos(radians)) + abs(span_u * math.sin(radians))
        if (span_u <= 0 or span_z <= 0 or span_u > side_length - 3
                or abs(center_u) + rotated_u / 2 > side_length / 2 - 1.5
                or center_z - rotated_z / 2 < 1.5
                or center_z + rotated_z / 2 > height - 1.5):
            return
        outside = 0.01
        if rotation_degrees:
            if side in ("left", "right"):
                dimensions = (relief + outside, span_u, span_z)
                center_x = (-width / 2 + (relief - outside) / 2 if side == "left"
                            else width / 2 + (outside - relief) / 2)
                cutter = manifold3d.Manifold.cube(dimensions).translate(
                    tuple(-value / 2 for value in dimensions)
                ).rotate((rotation_degrees, 0, 0)).translate(
                    (center_x, center_u, center_z))
            else:
                dimensions = (span_u, relief + outside, span_z)
                center_y = (-depth / 2 + (relief - outside) / 2 if side == "front"
                            else depth / 2 + (outside - relief) / 2)
                cutter = manifold3d.Manifold.cube(dimensions).translate(
                    tuple(-value / 2 for value in dimensions)
                ).rotate((0, rotation_degrees, 0)).translate(
                    (center_u, center_y, center_z))
            cutters.append(cutter)
            return
        if side == "left":
            cutter = manifold3d.Manifold.cube((relief + outside, span_u, span_z)).translate(
                (-width / 2 - outside, center_u - span_u / 2, center_z - span_z / 2))
        elif side == "right":
            cutter = manifold3d.Manifold.cube((relief + outside, span_u, span_z)).translate(
                (width / 2 - relief, center_u - span_u / 2, center_z - span_z / 2))
        elif side == "front":
            cutter = manifold3d.Manifold.cube((span_u, relief + outside, span_z)).translate(
                (center_u - span_u / 2, -depth / 2 - outside, center_z - span_z / 2))
        else:
            cutter = manifold3d.Manifold.cube((span_u, relief + outside, span_z)).translate(
                (center_u - span_u / 2, depth / 2 - relief, center_z - span_z / 2))
        cutters.append(cutter)

    def cut_round(side, center_u, center_z, radius):
        if cancelled():
            raise Cancelled()
        side_length = width if side in ("front", "back") else depth
        if (radius <= 0 or abs(center_u) + radius > side_length / 2 - 1.5
                or center_z - radius < 1.5 or center_z + radius > height - 1.5):
            return
        cutter = manifold3d.Manifold.cylinder(relief + 0.02, radius,
                                               circular_segments=24)
        if side == "front":
            cutter = cutter.rotate((-90, 0, 0)).translate(
                (center_u, -depth / 2 - 0.01, center_z))
        elif side == "back":
            cutter = cutter.rotate((90, 0, 0)).translate(
                (center_u, depth / 2 + relief + 0.01, center_z))
        elif side == "left":
            cutter = cutter.rotate((0, 90, 0)).translate(
                (-width / 2 - 0.01, center_u, center_z))
        else:
            cutter = cutter.rotate((0, -90, 0)).translate(
                (width / 2 + relief + 0.01, center_u, center_z))
        cutters.append(cutter)

    for side in ("left", "right", "front", "back"):
        side_length = width if side in ("front", "back") else depth
        if theme == "brick":
            rows = max(2, min(5, int(height // 5)))
            seams = max(2, min(8, int(side_length // 28)))
            for row in range(1, rows):
                z = height * row / rows
                cut(side, 0, z, side_length - 4, 0.8)
                lower, upper = height * (row - 1) / rows, z
                offset = (0.25 if row % 2 else -0.25) * side_length / seams
                for seam in range(seams):
                    center = -side_length / 2 + side_length * (seam + 0.5) / seams + offset
                    seam_height = upper - lower - 3.0
                    if seam_height > 0:
                        cut(side, center, (lower + upper) / 2, 0.8, seam_height)
        elif theme == "rune":
            glyphs = max(1, min(8, int(side_length // 28)))
            half_bar = min(2.2, (side_length / (glyphs + 1) - 3) / 2)
            stem_height = min(5.0, height - 4)
            for index in range(glyphs):
                center_u = -side_length / 2 + side_length * (index + 1) / (glyphs + 1)
                center_z = height / 2
                cut(side, center_u, center_z, 0.8, stem_height)
                for delta_z in (-1.4, 1.4):
                    cut(side, center_u, center_z + delta_z, 2 * half_bar, 0.8)
                cut(side, center_u, center_z - 0.6, 1.4, 0.8)
        elif theme == "panel":
            panels = max(1, min(8, int(side_length // 30)))
            panel_width = min(18.0, side_length / (panels + 1) * 0.62)
            panel_height = min(8.0, height - 4)
            for index in range(panels):
                center_u = -side_length / 2 + side_length * (index + 1) / (panels + 1)
                cut(side, center_u, height / 2, panel_width, panel_height)
        elif theme == "chevron":
            motifs = max(1, min(8, int(side_length // 28)))
            rows = max(1, min(3, int(height // 10)))
            span_u = min(7.0, side_length / (motifs + 1) * 0.55,
                         (height - 3) * 0.65)
            for row in range(rows):
                center_z = height * (row + 1) / (rows + 1)
                for index in range(motifs):
                    center_u = -side_length / 2 + side_length * (index + 1) / (motifs + 1)
                    cut(side, center_u - span_u / 4, center_z + span_u / 4,
                        span_u, 0.8, 45)
                    cut(side, center_u + span_u / 4, center_z + span_u / 4,
                        span_u, 0.8, -45)
        elif theme == "scales":
            motifs = max(2, min(12, int(side_length // 13)))
            rows = max(1, min(3, int(height // 8)))
            span = min(6.0, side_length / (motifs + 1) * 0.85)
            for row in range(rows):
                center_z = height * (row + 1) / (rows + 1)
                offset = 0.5 if row % 2 else 0.0
                for index in range(motifs):
                    center_u = -side_length / 2 + side_length * (index + 1 + offset) / (motifs + 1 + offset)
                    cut(side, center_u - span / 4, center_z + span / 4,
                        span / 2, 0.7, 45)
                    cut(side, center_u + span / 4, center_z + span / 4,
                        span / 2, 0.7, -45)
        elif theme == "wave":
            wave_count = max(4, min(16, int(side_length // 8)))
            rows = max(1, min(3, int(height // 10)))
            amplitude = min(1.2, (height - 4) / 6)
            step = side_length / wave_count
            for row in range(rows):
                center_z = height * (row + 1) / (rows + 1)
                phase = row % 2
                for index in range(wave_count):
                    left = -side_length / 2 + index * step
                    right = left + step
                    z1 = center_z + amplitude * (1 if (index + phase) % 2 else -1)
                    z2 = center_z + amplitude * (1 if (index + phase + 1) % 2 else -1)
                    angle = math.degrees(math.atan2(z2 - z1, right - left))
                    cut(side, (left + right) / 2, (z1 + z2) / 2,
                        math.dist((left, z1), (right, z2)), 0.7, angle)
        else:
            count = max(3, min(12, int(side_length // 14)))
            row_heights = (height / 2,) if height < 12 else (height / 3, 2 * height / 3)
            for center_z in row_heights:
                for index in range(count):
                    center_u = -side_length / 2 + side_length * (index + 1) / (count + 1)
                    cut_round(side, center_u, center_z, min(1.25, relief + 0.65))

    report = {"style": theme, "surface": "outer_walls",
              "feature_count": len(cutters), "relief_depth_mm": relief}
    if prompt is not None:
        report["theme_prompt"] = prompt
    return cutters, report


def dice_tray_triangles(recipe: dict, cancelled=lambda: False, progress=lambda _: None):
    """Build a bounded rectangular dice tray with separated storage cells."""
    if cancelled():
        raise Cancelled()
    width, depth = recipe["width"], recipe["depth"]
    height, floor, wall = recipe["height"], recipe["floor_mm"], recipe["wall_mm"]
    columns, rows = recipe["compartments_x"], recipe["compartments_y"]
    cell_width, cell_depth = dice_tray_cell_dimensions(recipe)
    body = manifold3d.Manifold.cube((width, depth, height)).translate((-width / 2, -depth / 2, 0))
    cutters = []
    for row in range(rows):
        for column in range(columns):
            if cancelled():
                raise Cancelled()
            x = -width / 2 + wall + column * (cell_width + wall)
            y = -depth / 2 + wall + row * (cell_depth + wall)
            cutters.append(manifold3d.Manifold.cube(
                (cell_width, cell_depth, height - floor + 0.02)
            ).translate((x, y, floor)))
            progress(0.1 + 0.3 * len(cutters) / (columns * rows))
    theme_cutters, theme_report = dice_tray_theme_cutters(recipe, cancelled)
    solid = subtract_closed_meshes(body, (*cutters, *theme_cutters))
    if cancelled():
        raise Cancelled()
    triangles = list(to_triangles(solid))
    if not triangles or len(triangles) > 100_000:
        raise ValueError("Dice tray mesh exceeds the supported triangle limit")
    progress(0.5)
    return triangles, solid, theme_report


def keychain_triangles(recipe):
    # Cast rays from the offset hole to the rectangular boundary. Include corner
    # directions so the outer boundary follows the rectangle exactly.
    x, y, z = recipe["width"]/2, recipe["depth"]/2, recipe["height"]
    r = recipe["hole_diameter"]/2
    cx = -x + recipe["edge"] + r
    corners = [(-x,-y),(x,-y),(x,y),(-x,y)]
    angles = [math.atan2(b, a-cx) % math.tau for a,b in corners]
    angles.extend(a for i in range(96) for a in [math.tau*i/96]
                  if all(abs((a-c+math.pi)%math.tau-math.pi)>1e-7 for c in angles[:4]))
    angles.sort()
    outer, inner = [], []
    for angle in angles:
        dx, dy = math.cos(angle), math.sin(angle)
        tx = ((x-cx) if dx > 0 else (-x-cx))/dx if abs(dx)>1e-12 else math.inf
        ty = (y if dy > 0 else -y)/dy if abs(dy)>1e-12 else math.inf
        t = min(tx,ty)
        outer.append((cx+t*dx,t*dy))
        inner.append((cx+r*dx,r*dy))
    def at(points, i, h):
        return (*points[i],h)
    for i in range(len(angles)):
        j = (i+1)%len(angles)
        ob, oj, ot, tj = at(outer,i,0),at(outer,j,0),at(outer,i,z),at(outer,j,z)
        ib, ij, it, kj = at(inner,i,0),at(inner,j,0),at(inner,i,z),at(inner,j,z)
        yield ob,oj,tj
        yield ob,tj,ot
        yield ib,kj,ij
        yield ib,it,kj
        yield ot,tj,kj
        yield ot,kj,it
        yield ob,ij,oj
        yield ob,ib,ij


def coaster_triangles(recipe):
    count = 96
    radius = recipe["diameter"] / 2
    floor_z = recipe["height"]
    rim_z = floor_z + recipe["rim_height"]
    inner_radius = radius - recipe["rim_width"] if recipe["rim_height"] else radius

    def ring(r, z):
        return [(r * math.cos(math.tau * i / count),
                 r * math.sin(math.tau * i / count), z) for i in range(count)]

    outer_bottom, outer_top = ring(radius, 0), ring(radius, rim_z)
    inner_floor = ring(inner_radius, floor_z)
    inner_rim_top = ring(inner_radius, rim_z)
    bottom_center = (0, 0, 0)
    floor_center = (0, 0, floor_z)
    for i in range(count):
        j = (i + 1) % count
        yield bottom_center, outer_bottom[j], outer_bottom[i]
        yield outer_bottom[i], outer_bottom[j], outer_top[j]
        yield outer_bottom[i], outer_top[j], outer_top[i]
        yield floor_center, inner_floor[i], inner_floor[j]
        if recipe["rim_height"]:
            yield inner_floor[i], inner_rim_top[i], inner_rim_top[j]
            yield inner_floor[i], inner_rim_top[j], inner_floor[j]
            yield inner_rim_top[i], outer_top[i], outer_top[j]
            yield inner_rim_top[i], outer_top[j], inner_rim_top[j]


def primitive_triangles(recipe):
    if recipe["shape"] == "spacer":
        yield from primitive_triangles({"shape":"disc", "diameter":recipe["outer_diameter"],
                                        "hole_diameter":recipe["nominal_bore"] + recipe["clearance"],
                                        "height":recipe["height"]})
        return
    if recipe["shape"] == "keychain":
        yield from keychain_triangles(recipe)
        return
    if recipe["shape"] in ("coaster", "token"):
        yield from coaster_triangles(recipe)
        return
    if recipe["shape"] == "phone_stand":
        yield from stand_triangles(recipe)
        return
    if recipe["shape"] == "dice_tray":
        yield from dice_tray_triangles(recipe, lambda: False)[0]
        return
    if recipe["shape"] == "plate":
        x,y,z = recipe["width"]/2, recipe["depth"]/2, recipe["height"]
        v = [(-x,-y,0),(x,-y,0),(x,y,0),(-x,y,0),(-x,-y,z),(x,-y,z),(x,y,z),(-x,y,z)]
        for a,b,c in ((0,2,1),(0,3,2),(4,5,6),(4,6,7),(0,1,5),(0,5,4),
                      (1,2,6),(1,6,5),(2,3,7),(2,7,6),(3,0,4),(3,4,7)):
            yield v[a],v[b],v[c]
        return
    count, radius, height = 96, recipe["diameter"]/2, recipe["height"]
    hole = recipe["hole_diameter"]/2
    def circle(r,z):
        return [(r*math.cos(2*math.pi*i/count),r*math.sin(2*math.pi*i/count),z) for i in range(count)]
    bottom, top = circle(radius,0), circle(radius,height)
    inner_bottom, inner_top = circle(hole,0), circle(hole,height)
    for i in range(count):
        j = (i+1)%count
        yield bottom[i],bottom[j],top[j]
        yield bottom[i],top[j],top[i]
        if hole:
            yield inner_top[i],top[i],top[j]
            yield inner_top[i],top[j],inner_top[j]
            yield inner_bottom[i],bottom[j],bottom[i]
            yield inner_bottom[i],inner_bottom[j],bottom[j]
            yield inner_bottom[i],inner_top[j],inner_bottom[j]
            yield inner_bottom[i],inner_top[i],inner_top[j]
        else:
            yield (0,0,height),top[i],top[j]
            yield (0,0,0),bottom[j],bottom[i]


def create_primitive(recipe: dict, destination: Path, progress, cancelled,
                    image_source: Path | None = None,
                    profile_svg_source: Path | None = None,
                    profile_step_source: Path | None = None):
    if recipe["shape"] == "trophy":
        return create_trophy(recipe, destination, progress, cancelled)
    if recipe["shape"] == "gridfinity":
        return create_gridfinity(recipe, destination, progress, cancelled)
    if recipe["shape"] == "multicolor_sign":
        return create_multicolor_sign(recipe, destination, progress, cancelled)
    if recipe["shape"] == "nameplate":
        return create_nameplate(recipe, destination, progress, cancelled)
    if recipe["shape"] == "spacer" and recipe.get("profile_svg_sha256"):
        if profile_svg_source is None:
            raise ValueError("SVG spacer profile source is unavailable")
        from .svg_spacer import create_svg_spacer
        return create_svg_spacer(recipe, profile_svg_source, destination, progress, cancelled)
    if recipe["shape"] == "text_3d":
        return write_text_relief(recipe, destination, progress, cancelled, "T28")
    if recipe["shape"] == "decorative_insert":
        return create_insert(recipe, destination, progress, cancelled)
    step_profile_report = None
    if recipe["shape"] == "spacer" and recipe.get("profile_step_sha256"):
        if profile_step_source is None:
            raise ValueError("STEP spacer profile source is unavailable")
        from .step_spacer import step_spacer_triangles
        triangles, step_profile_report = step_spacer_triangles(
            recipe, profile_step_source, destination.parent, progress, cancelled)
        dice_tray_solid = None
        dice_tray_theme = None
    elif recipe["shape"] == "dice_tray":
        triangles, dice_tray_solid, dice_tray_theme = dice_tray_triangles(
            recipe, cancelled, progress)
    else:
        triangles = list(primitive_triangles(recipe))
        dice_tray_solid = None
        dice_tray_theme = None
    if recipe["shape"] == "phone_stand" and recipe.get("cable_channel_width") is not None:
        if cancelled():
            raise Cancelled()
        channel_width = recipe["cable_channel_width"]
        channel_depth = recipe["wall"] + recipe["slot"] + 0.2
        channel_height = recipe["lip"] - recipe["base"] + 0.02
        stand = from_triangles(triangles)
        channel = manifold3d.Manifold.cube(
            (channel_width, channel_depth, channel_height)
        ).translate(((recipe["width"] - channel_width) / 2, -0.1,
                     recipe["base"] - 0.01))
        triangles = list(to_triangles(subtract_closed_meshes(stand, (channel,))))
    coaster_art = None
    keychain_art = None
    if recipe["shape"] in ("coaster", "token") and recipe.get("image_sha256"):
        if image_source is None:
            raise ValueError("Coaster artwork source is unavailable")
        open_radius = recipe["diameter"] / 2 - (recipe["rim_width"] if recipe["rim_height"] else 0)
        image_side = max(2.0, (open_radius - 2.0) * math.sqrt(2))
        triangles, coaster_art = add_image_relief(
            triangles, image_source, recipe["image_sha256"], image_side, image_side,
            recipe["height"], recipe["art_relief"], cancelled,
            lambda value: progress(0.2 + 0.2 * value))
    elif recipe["shape"] == "keychain" and recipe.get("image_sha256"):
        if image_source is None:
            raise ValueError("Keychain artwork source is unavailable")
        available_width = recipe["width"] - (recipe["hole_diameter"] + 2 * recipe["edge"] + 4)
        start_x = -recipe["width"] / 2 + recipe["edge"] + recipe["hole_diameter"] + 2
        end_x = recipe["width"] / 2 - recipe["edge"]
        available_depth = recipe["depth"] - 2 * (recipe["edge"] + 2)
        triangles, keychain_art = add_image_relief(
            triangles, image_source, recipe["image_sha256"], available_width,
            available_depth, recipe["height"], recipe["art_relief"], cancelled,
            lambda value: progress(0.2 + 0.2 * value),
            center_x_mm=(start_x + end_x) / 2)
    if recipe["shape"] == "spacer" and recipe.get("flange_diameter", 0) > 0:
        flange_height = recipe.get("flange_height", 2)
        # Raise the spacer body onto the annular flange and union the touching solids.
        body_triangles = [tuple((x, y, z + flange_height) for x, y, z in tri)
                          for tri in triangles]
        bore = recipe["nominal_bore"] + recipe["clearance"]
        flange = primitive_triangles({"shape":"disc", "diameter":recipe["flange_diameter"],
                                      "hole_diameter":bore, "height":flange_height})
        solid = union_closed_meshes((from_triangles(body_triangles), from_triangles(flange)))
        triangles = list(to_triangles(solid))
    text_report = None
    if recipe["shape"] == "keychain" and recipe.get("text"):
        available_width = recipe["width"] - (recipe["hole_diameter"] + 2 * recipe["edge"] + 4)
        start_x = -recipe["width"] / 2 + recipe["edge"] + recipe["hole_diameter"] + 2
        end_x = recipe["width"] / 2 - recipe["edge"]
        overlay = (add_text_overlay if recipe["text_style"] == "raised"
                   else subtract_text_cut)
        triangles, text_report = overlay(
            triangles, recipe["text"], available_width,
            recipe["depth"] - 2 * (recipe["edge"] + 2), recipe["height"],
            recipe["text_height"], (start_x + end_x) / 2, 0,
            cancelled, lambda value: progress(0.4 + 0.4 * value),
            recipe.get("font", "aileron_regular"))
    elif recipe["shape"] in ("coaster", "token") and recipe.get("text"):
        open_radius = recipe["diameter"] / 2 - recipe["rim_width"]
        text_width = open_radius * 1.1
        text_depth = open_radius * 0.45
        overlay = (add_text_overlay if recipe["text_style"] == "raised"
                   else subtract_text_cut)
        triangles, text_report = overlay(
            triangles, recipe["text"], text_width, text_depth, recipe["height"],
            recipe["text_height"], 0, 0,
            cancelled, lambda value: progress(0.4 + 0.4 * value),
            recipe.get("font", "aileron_regular"))
    elif recipe["shape"] == "dice_tray" and recipe.get("text"):
        cell_width, cell_depth = dice_tray_cell_dimensions(recipe)
        text_width = cell_width - 6
        text_depth = min(cell_depth - 6, 18)
        overlay = (add_text_overlay if recipe["text_style"] == "raised"
                   else subtract_text_cut)
        triangles, text_report = overlay(
            triangles, recipe["text"], text_width, text_depth, recipe["floor_mm"],
            recipe["text_height"], 0, 0, cancelled,
            lambda value: progress(0.2 + 0.2 * value), recipe["font"],
            multiline=True)
    created = False
    try:
        with destination.open("xb") as output:
            created = True
            output.write(b"Meshory print primitive mm".ljust(80,b"\0") + struct.pack("<I",len(triangles)))
            for i, points in enumerate(triangles):
                if i % 64 == 0:
                    if cancelled():
                        raise Cancelled()
                    progress(0.5 * i/len(triangles))
                output.write(struct.pack("<12fH", *normal(points), *(x for p in points for x in p), 0))
        result = process_stl(destination, None, 1, (0,0,0), progress, cancelled)
        if result["degenerate_triangles"]:
            raise ValueError("Dimensions are too small for binary STL precision")
    except BaseException:
        if created:
            destination.unlink(missing_ok=True)
        raise
    details = {}
    if recipe["shape"] == "keychain":
        details = {"template":"X02", "fit_report":{"artwork":keychain_art}}
    elif recipe["shape"] in ("coaster", "token"):
        details = {"template":"P22" if recipe["shape"] == "token" else "X05", "fit_report":{
            "diameter_mm":recipe["diameter"], "body_thickness_mm":recipe["height"],
            "rim_height_mm":recipe["rim_height"], "rim_width_mm":recipe["rim_width"],
            "artwork":coaster_art}}
        if recipe["shape"] == "token":
            details["fit_report"].update({
                "design_kind":"image_relief" if recipe.get("image_sha256") else "licensed_font_inscription",
                "font_id":text_report.get("font_id") if text_report else None,
                "font_license":text_report.get("font_license") if text_report else None,
            })
            details["dimensions_mm"] = [
                result["bounds_max"][axis] - result["bounds_min"][axis]
                for axis in range(3)
            ]
    elif recipe["shape"] == "spacer":
        bore = recipe["nominal_bore"] + recipe["clearance"]
        envelope = [result["bounds_max"][axis] - result["bounds_min"][axis]
                    for axis in range(3)]
        fit_report = {
                   "fit_check":"dimension_only",
                   "outer_diameter_mm":recipe["outer_diameter"],
                   "nominal_bore_mm":recipe["nominal_bore"],
                   "bore_diameter_mm":bore,
                   "radial_wall_mm":(recipe["outer_diameter"]-bore)/2,
                   "diametral_clearance_mm":recipe["clearance"],
                   "flange_diameter_mm":recipe.get("flange_diameter", 0) or None,
                   "flange_height_mm":recipe.get("flange_height", 2) if recipe.get("flange_diameter", 0) else 0,
                   "overall_envelope_mm":envelope,
                   "overall_height_mm":envelope[2]}
        if step_profile_report is not None:
            fit_report.update(step_profile_report)
            fit_report["profile_step_sha256"] = recipe["profile_step_sha256"]
            if "bore_diameter_mm" not in step_profile_report:
                fit_report["bore_diameter_mm"] = None
            if "radial_wall_mm" not in step_profile_report:
                fit_report["radial_wall_mm"] = None
        details = {"template":"X10", "dimensions_mm":envelope, "fit_report":fit_report}
        if step_profile_report is not None:
            details["closed_manifold_output"] = True
    elif recipe["shape"] == "phone_stand":
        details = {"template":"X14", "fit_report":{
            "cable_channel":(
                {"side":"front_lip", "width_mm":recipe["cable_channel_width"],
                 "opening_height_mm":recipe["lip"] - recipe["base"],
                 "opens_to_slot":True}
                if recipe.get("cable_channel_width") is not None else None)}}
        if recipe.get("device_width") is not None:
            details["fit_report"].update({
                "device_width_mm":recipe["device_width"],
                "device_thickness_mm":recipe["device_thickness"],
                "stand_width_mm":recipe["width"], "slot_width_mm":recipe["slot"],
                "fit_clearance_per_side_mm":recipe["fit_clearance"],
                "width_clearance_per_side_mm":(recipe["width"]-recipe["device_width"])/2,
                "slot_clearance_per_side_mm":(recipe["slot"]-recipe["device_thickness"])/2,
                "fit_check":"dimension_only"})
    elif recipe["shape"] == "dice_tray":
        cell_width, cell_depth = dice_tray_cell_dimensions(recipe)
        details = {"template":"P21", "dimensions_mm":[recipe["width"], recipe["depth"], recipe["height"]],
                   "fit_report":{"fit_check":"dimension_only",
                       "width_mm":recipe["width"], "depth_mm":recipe["depth"],
                       "height_mm":recipe["height"], "floor_thickness_mm":recipe["floor_mm"],
                       "wall_thickness_mm":recipe["wall_mm"],
                       "compartments_x":recipe["compartments_x"],
                       "compartments_y":recipe["compartments_y"],
                       "cell_width_mm":cell_width, "cell_depth_mm":cell_depth,
                       "theme_label":recipe.get("text"),
                       "theme_style":dice_tray_theme["style"],
                       "theme_prompt":dice_tray_theme.get("theme_prompt"),
                       "theme_geometry":dice_tray_theme,
                       "font_id":text_report.get("font_id") if text_report else None,
                       "font_license":text_report.get("font_license") if text_report else None,
                       "volume_mm3":(text_report["volume_mm3"] if text_report else
                                     float(dice_tray_solid.volume()) if dice_tray_solid else None)}}
    if text_report:
        details["text_overlay"] = text_report
    return {**result, "format": "stl", "units": "mm", **details}
