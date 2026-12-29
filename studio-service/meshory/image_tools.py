"""Bounded, deterministic image edits and printable height fields."""

import struct
import warnings
import re
import math
import hashlib
from pathlib import Path
from typing import Annotated, Literal

from PIL import Image, ImageChops, ImageEnhance, ImageOps
from pydantic import BaseModel, ConfigDict, Field, model_validator
import manifold3d

from .mesh import Cancelled, process_stl
from .mesh_edit import normal
from .textures import make_texture_package
from .layered_relief import create_layered_relief
from .multicolor_logo import create_multicolor_logo
from .mesh_boolean import from_triangles, subtract_closed_meshes, to_triangles, union_closed_meshes
from .font_masks import FontId, TEXT_PATTERN, font_info, render_text_mask, validate_font_text

MAX_PIXELS = 4_194_304


class ImageRecipe(BaseModel):
    model_config = ConfigDict(extra="forbid", allow_inf_nan=False)
    operation: Literal["resize", "adjust", "chroma_key", "relief", "texture", "remove_background", "upscale"]
    width: Annotated[int, Field(ge=2, le=2048)] = 512
    scale_factor: Literal[2, 4] = 2
    brightness: Annotated[float, Field(ge=0.1, le=3)] = 1
    contrast: Annotated[float, Field(ge=0.1, le=3)] = 1
    saturation: Annotated[float, Field(ge=0.1, le=3)] = 1
    key_color: Annotated[str, Field(pattern=r"^#[0-9A-Fa-f]{6}$")] = "#00FF00"
    tolerance: Annotated[int, Field(ge=0, le=255)] = 30
    width_mm: Annotated[float, Field(ge=1, le=500)] = 100
    base_mm: Annotated[float, Field(ge=0.1, le=50)] = 2
    relief_mm: Annotated[float, Field(ge=0.1, le=50)] = 3
    resolution: Annotated[int, Field(ge=2, le=96)] = 64
    invert: bool = False
    normal_strength: Annotated[float, Field(ge=0.1, le=5)] = 1
    template_id: Literal["P11", "P15", "P16", "T55", "X01", "X06", "X07", "X13"] | None = None
    border_mm: Annotated[float, Field(ge=3, le=20)] = 6
    mounting_holes: bool = False
    mount_hole_diameter_mm: Annotated[float, Field(ge=2, le=4)] = 2.4
    enclosure_depth_mm: Annotated[float, Field(ge=0, le=80)] = 0
    enclosure_wall_mm: Annotated[float, Field(ge=1.2, le=5)] = 2.4
    cable_exit_width_mm: Annotated[float, Field(ge=0, le=25)] = 0
    cable_exit_height_mm: Annotated[float, Field(ge=0, le=20)] = 0
    light_strip_width_mm: Annotated[float, Field(ge=0, le=15)] = 0
    light_strip_thickness_mm: Annotated[float, Field(ge=0, le=4)] = 0
    service_access_width_mm: Annotated[float, Field(ge=0, le=100)] = 0
    service_access_height_mm: Annotated[float, Field(ge=0, le=40)] = 0
    base_color: Annotated[str, Field(pattern=r"^#[0-9A-Fa-f]{6}$")] = "#303030"
    palette: Annotated[list[str], Field(min_length=2, max_length=4)] = Field(
        default_factory=lambda: ["#282828", "#E65B3D", "#F4D35E"]
    )
    magnet_diameter_mm: Annotated[float, Field(ge=3, le=12)] = 6
    magnet_depth_mm: Annotated[float, Field(ge=0.5, le=5)] = 1.5
    magnet_count: Annotated[int, Field(ge=1, le=4)] = 2
    overlay_text: Annotated[str, Field(max_length=24, pattern=TEXT_PATTERN)] | None = None
    overlay_font: FontId = "aileron_regular"
    logo_sha256: Annotated[str | None, Field(pattern=r"^[0-9a-f]{64}$")] = None

    @model_validator(mode="after")
    def texture_size(self):
        if self.operation == "texture" and not 16 <= self.width <= 1024:
            raise ValueError("Texture size must be between 16 and 1024 pixels")
        if self.template_id == "P11" and (self.operation != "relief" or not self.invert):
            raise ValueError("Lithophane requires an inverted relief")
        if self.template_id == "P15" and (
            self.operation != "relief"
            or self.invert
            or not 20 <= self.width_mm <= 300
            or not 1 <= self.base_mm <= 10
            or not 0.4 <= self.relief_mm <= 20
            or not 32 <= self.resolution <= 96
        ):
            raise ValueError(
                "P15 relief wall art requires non-inverted grayscale relief, 20–300 mm width, "
                "a 1–10 mm base, 0.4–20 mm relief, and a 32–96 cell grid"
            )
        if self.template_id == "P16" and (
            self.operation != "relief"
            or self.invert
            or not 30 <= self.width_mm <= 200
            or not 1 <= self.base_mm <= 10
            or not 0.4 <= self.relief_mm <= 20
            or not 32 <= self.resolution <= 96
        ):
            raise ValueError(
                "P16 photo ornament requires non-inverted relief, 30–200 mm width, "
                "a 1–10 mm base, 0.4–20 mm relief, and a 32–96 cell grid"
            )
        if self.template_id == "X01" and (
            self.operation != "relief"
            or self.invert
            or self.width_mm > 150
            or not 1 <= self.base_mm <= 10
            or self.relief_mm > 5
        ):
            raise ValueError(
                "Custom magnet requires a non-inverted relief up to 150 mm wide, "
                "with a 1–10 mm base and no more than 5 mm relief"
            )
        if self.template_id == "X01" and (
            self.magnet_depth_mm >= self.base_mm
            or self.width_mm < self.magnet_count * (self.magnet_diameter_mm + 4)
        ):
            raise ValueError("Magnet pockets need a thinner depth than the base and bounded spacing")
        if self.template_id != "X01" and (
            self.magnet_diameter_mm != 6 or self.magnet_depth_mm != 1.5 or self.magnet_count != 2
        ):
            raise ValueError("Magnet pocket settings are supported only by the custom magnet template")
        if self.overlay_text is not None and (self.template_id != "X01" or self.resolution < 24
                                               or not any(c.isalnum() for c in self.overlay_text)):
            raise ValueError("Magnet text requires X01, 24 or more grid cells and supported letters or digits")
        if self.overlay_text is not None:
            validate_font_text(self.overlay_text, self.overlay_font)
        if self.overlay_text is None and self.overlay_font != "aileron_regular":
            raise ValueError("Font selection requires magnet text")
        if self.logo_sha256 is not None and (self.template_id != "X01" or self.operation != "relief"):
            raise ValueError("Logo composition is supported only for X01 photo relief")
        if self.template_id == "X06" and (
            self.operation != "relief"
            or not self.invert
            or not 80 <= self.width_mm <= 300
            or not 1 <= self.base_mm <= 10
            or not 0.2 <= self.relief_mm <= 3
            or self.width_mm <= 2 * self.border_mm + 10
            or self.resolution < 32
            or (self.mounting_holes and self.border_mm < self.mount_hole_diameter_mm + 1)
            or (self.enclosure_depth_mm and self.enclosure_depth_mm < self.enclosure_wall_mm + 3)
            or ((self.cable_exit_width_mm == 0) != (self.cable_exit_height_mm == 0))
            or (self.cable_exit_width_mm and self.enclosure_depth_mm == 0)
            or (self.cable_exit_width_mm and self.cable_exit_width_mm < 2)
            or (self.cable_exit_height_mm and self.cable_exit_height_mm < 2)
            or (self.cable_exit_height_mm and
                self.cable_exit_height_mm > self.enclosure_depth_mm - self.enclosure_wall_mm - 1)
            or ((self.light_strip_width_mm == 0) != (self.light_strip_thickness_mm == 0))
            or (self.light_strip_width_mm and (
                self.enclosure_depth_mm == 0
                or self.light_strip_width_mm < 2
                or self.light_strip_thickness_mm < 0.5
                or self.light_strip_thickness_mm + 0.4 > self.enclosure_wall_mm - 0.8
            ))
            or ((self.service_access_width_mm == 0) != (self.service_access_height_mm == 0))
            or (self.service_access_width_mm and (
                self.enclosure_depth_mm == 0
                or self.service_access_width_mm < 10
                or self.service_access_height_mm < 5
                or self.service_access_height_mm
                    > self.enclosure_depth_mm - self.enclosure_wall_mm - 1
            ))
        ):
            raise ValueError(
                "Lightbox panel requires inverted relief, 80–300 mm width, "
                "a 1–10 mm base, up to 3 mm relief, and paired cable, channel and service-opening dimensions within the enclosure"
            )
        if self.template_id != "X06" and (
            self.mounting_holes or self.mount_hole_diameter_mm != 2.4
            or self.enclosure_depth_mm != 0 or self.enclosure_wall_mm != 2.4
            or self.cable_exit_width_mm != 0 or self.cable_exit_height_mm != 0
            or self.light_strip_width_mm != 0 or self.light_strip_thickness_mm != 0
            or self.service_access_width_mm != 0 or self.service_access_height_mm != 0
        ):
            raise ValueError("Mounting and enclosure settings are supported only by the lightbox template")
        if self.template_id == "X07":
            colors = [self.base_color, *self.palette]
            if (
                self.operation != "relief"
                or self.invert
                or not 20 <= self.width_mm <= 200
                or not 1 <= self.base_mm <= 10
                or not 0.4 <= self.relief_mm <= 20
                or not 32 <= self.resolution <= 64
                or len({color.lower() for color in colors}) != len(colors)
                or any(not re.fullmatch(r"#[0-9A-Fa-f]{6}", color) for color in colors)
            ):
                raise ValueError(
                    "Layered filament relief requires 20–200 mm width, a 1–10 mm base, "
                    "0.4–20 mm relief, 32–64 grid cells, and two to four distinct palette colors"
                )
        if self.template_id == "X13":
            colors = [self.base_color, *self.palette]
            if (
                self.operation != "relief"
                or self.invert
                or not 20 <= self.width_mm <= 200
                or not 1 <= self.base_mm <= 10
                or not 0.4 <= self.relief_mm <= 3
                or not 32 <= self.resolution <= 96
                or len({color.lower() for color in colors}) != len(colors)
                or any(not re.fullmatch(r"#[0-9A-Fa-f]{6}", color) for color in colors)
            ):
                raise ValueError(
                    "Multicolor logo requires 20–200 mm width, a 1–10 mm base, "
                    "0.4–3 mm relief, a 32–96 cell grid, and two to four distinct palette colors"
                )
        if self.template_id == "T55" and (
            self.operation != "relief"
            or self.invert
            or not 20 <= self.width_mm <= 300
            or not 1 <= self.base_mm <= 10
            or not 0.4 <= self.relief_mm <= 20
            or not 32 <= self.resolution <= 96
        ):
            raise ValueError(
                "T55 grayscale relief requires 20–300 mm width, a 1–10 mm base, "
                "0.4–20 mm relief, and a 32–96 cell grid"
            )
        return self


def read_image(source: Path):
    with warnings.catch_warnings():
        warnings.simplefilter("error", Image.DecompressionBombWarning)
        try:
            with Image.open(source, formats=("PNG", "JPEG")) as image:
                w, h = image.size
                if w < 2 or h < 2 or max(w, h) > 4096 or w * h > MAX_PIXELS or getattr(image, "is_animated", False):
                    raise ValueError("Image exceeds dimensions or contains multiple frames")
                return ImageOps.exif_transpose(image).convert("RGBA")
        except (OSError, SyntaxError, Image.DecompressionBombError, Image.DecompressionBombWarning):
            raise ValueError("Expected a supported bounded PNG or JPEG") from None


def relief_triangles(image, recipe):
    depth_mm = recipe.get("depth_mm", recipe["width_mm"] * image.height / image.width)
    if depth_mm > 500:
        raise ValueError("Relief depth exceeds 500 mm")
    width = recipe["resolution"]
    height = max(2, min(recipe.get("max_rows", 96), round(width * image.height / image.width)))
    field = image.convert("L").resize((width, height), Image.Resampling.LANCZOS)
    pixels = field.load()
    dx = recipe["width_mm"] / (width - 1)
    dy = depth_mm / (height - 1)

    def vertex(x, y, top):
        value = pixels[x, height-1-y] / 255
        if recipe["invert"]:
            value = 1 - value
        return (x*dx, y*dy, recipe["base_mm"] + recipe["relief_mm"]*value if top else 0)

    for y in range(height-1):
        for x in range(width-1):
            corners = ((x,y),(x+1,y),(x+1,y+1),(x,y+1))
            for top, order in ((True, ((0,1,2),(0,2,3))), (False, ((0,2,1),(0,3,2)))):
                for a,b,c in order:
                    yield tuple(vertex(*corners[i], top) for i in (a,b,c))
    boundary = ([(x,0) for x in range(width-1)] + [(width-1,y) for y in range(height-1)] +
                [(x,height-1) for x in range(width-1,0,-1)] + [(0,y) for y in range(height-1,0,-1)])
    for i, (x,y) in enumerate(boundary):
        nx,ny = boundary[(i+1) % len(boundary)]
        a,b,c,d = vertex(x,y,False),vertex(nx,ny,False),vertex(nx,ny,True),vertex(x,y,True)
        yield a,b,c
        yield a,c,d


def _box_triangles(x0, x1, y0, y1, z0, z1):
    vertices = ((x0,y0,z0),(x1,y0,z0),(x1,y1,z0),(x0,y1,z0),
                (x0,y0,z1),(x1,y0,z1),(x1,y1,z1),(x0,y1,z1))
    faces = ((0,2,1),(0,3,2),(4,5,6),(4,6,7),(0,1,5),(0,5,4),
             (1,2,6),(1,6,5),(2,3,7),(2,7,6),(3,0,4),(3,4,7))
    for face in faces:
        yield tuple(vertices[index] for index in face)


def lightbox_panel(image, destination: Path, recipe: dict, progress, cancelled):
    """Build a grayscale backlit panel with a continuous, thick perimeter."""
    resolution = recipe["resolution"]
    border_pixels = max(1, round(recipe["border_mm"] * resolution / recipe["width_mm"]))
    photo_width = resolution - 2 * border_pixels
    if photo_width < 8:
        raise ValueError("Lightbox border leaves too little image area")

    background = Image.new("RGBA", image.size, (255, 255, 255, 255))
    background.alpha_composite(image.convert("RGBA"))
    grayscale = background.convert("L")
    photo_height = max(2, round(photo_width * image.height / image.width))
    canvas_height = photo_height + 2 * border_pixels
    if canvas_height > 96:
        raise ValueError("Image aspect ratio exceeds the bounded lightbox panel height")
    # The relief mesh spans resolution - 1 by canvas_height - 1 intervals.
    # Use one physical pitch on both axes so the panel is not subtly stretched.
    pixel_pitch_mm = recipe["width_mm"] / (resolution - 1)
    height_mm = pixel_pitch_mm * (canvas_height - 1)
    if height_mm > 300:
        raise ValueError("Lightbox panel height exceeds 300 mm")
    service_access_width = recipe.get("service_access_width_mm", 0)
    service_access_height = recipe.get("service_access_height_mm", 0)
    enclosure_wall = recipe.get("enclosure_wall_mm", 2.4)
    if service_access_width and service_access_width > height_mm - 2 * (enclosure_wall + 1):
        raise ValueError("Service access width does not leave a bounded margin in the rear enclosure side wall")

    photo = grayscale.resize((photo_width, photo_height), Image.Resampling.LANCZOS)
    field = Image.new("L", (resolution, canvas_height), 0)
    field.paste(photo, (border_pixels, border_pixels))
    panel_recipe = {
        "resolution": resolution,
        "max_rows": canvas_height,
        "width_mm": recipe["width_mm"],
        "depth_mm": height_mm,
        "base_mm": recipe["base_mm"],
        "relief_mm": recipe["relief_mm"],
        "invert": True,
    }
    triangles = list(relief_triangles(field, panel_recipe))
    border_actual = border_pixels * pixel_pitch_mm
    enclosure_depth = recipe.get("enclosure_depth_mm", 0)
    enclosure_wall = recipe.get("enclosure_wall_mm", 2.4)
    if enclosure_depth:
        if cancelled():
            raise Cancelled()
        from .mesh_boolean import from_triangles, subtract_closed_meshes, to_triangles, union_closed_meshes
        outer = from_triangles(_box_triangles(0, recipe["width_mm"], 0, height_mm,
                                              -enclosure_depth, 0.25))
        cavity = from_triangles(_box_triangles(enclosure_wall,
                                               recipe["width_mm"] - enclosure_wall,
                                               enclosure_wall, height_mm - enclosure_wall,
                                               -enclosure_depth + enclosure_wall, 0.35))
        shell = subtract_closed_meshes(outer, (cavity,))
        panel = from_triangles(triangles)
        triangles = list(to_triangles(union_closed_meshes((panel, shell))))
    cable_width = recipe.get("cable_exit_width_mm", 0)
    cable_height = recipe.get("cable_exit_height_mm", 0)
    light_strip_width = recipe.get("light_strip_width_mm", 0)
    light_strip_thickness = recipe.get("light_strip_thickness_mm", 0)
    channel_width = light_strip_width + 0.6 if light_strip_width else 0
    channel_depth = light_strip_thickness + 0.4 if light_strip_width else 0
    if cable_width and cable_width > height_mm - 2 * enclosure_wall:
        raise ValueError("Cable exit width does not fit within the rear enclosure side wall")
    if light_strip_width and channel_width > min(recipe["width_mm"], height_mm) - 2 * (enclosure_wall + 1):
        raise ValueError("Light strip width does not fit inside the rear enclosure cavity")
    if recipe.get("mounting_holes") or cable_width or light_strip_width or service_access_width:
        if cancelled():
            raise Cancelled()
        from .mesh_boolean import from_triangles, subtract_closed_meshes, to_triangles

        segments = 32
        hole_radius = recipe.get("mount_hole_diameter_mm", 2.4) / 2
        cutter_bottom = -enclosure_depth - 1
        cutter_top = recipe["base_mm"] + recipe["relief_mm"] + 1
        cutter_height = cutter_top - cutter_bottom
        def through_hole(center_x, center_y):
            bottom = [(center_x + hole_radius * math.cos(math.tau * i / segments),
                       center_y + hole_radius * math.sin(math.tau * i / segments), cutter_bottom)
                      for i in range(segments)]
            top = [(x, y, cutter_top) for x, y, _ in bottom]
            for index in range(segments):
                nxt = (index + 1) % segments
                yield (bottom[index], bottom[nxt], top[nxt])
                yield (bottom[index], top[nxt], top[index])
                yield ((center_x, center_y, -1), bottom[nxt], bottom[index])
                yield ((center_x, center_y, cutter_height - 1), top[index], top[nxt])

        inset = border_actual / 2
        locations = ((inset, inset), (recipe["width_mm"] - inset, inset),
                     (inset, height_mm - inset),
                     (recipe["width_mm"] - inset, height_mm - inset))
        solid = from_triangles(triangles)
        cutters = ([from_triangles(through_hole(x, y)) for x, y in locations]
                   if recipe.get("mounting_holes") else [])
        if cable_width:
            # A rectangular opening through the right side wall into the cavity.
            center_y = height_mm / 2
            center_z = -enclosure_depth + enclosure_wall + cable_height / 2
            cutters.append(from_triangles(_box_triangles(
                recipe["width_mm"] - enclosure_wall - 0.1,
                recipe["width_mm"] + 0.1,
                center_y - cable_width / 2, center_y + cable_width / 2,
                center_z - cable_height / 2, center_z + cable_height / 2)))
        if service_access_width:
            # A bounded left-side opening gives access to the cavity while
            # preserving the enclosure floor and the opposite cable exit.
            center_y = height_mm / 2
            center_z = -enclosure_depth + enclosure_wall + service_access_height / 2
            cutters.append(from_triangles(_box_triangles(
                -0.1, enclosure_wall + 0.1,
                center_y - service_access_width / 2,
                center_y + service_access_width / 2,
                center_z - service_access_height / 2,
                center_z + service_access_height / 2)))
        if light_strip_width:
            # A shallow channel in the inside face of the enclosure floor. The
            # channel is dimensioned from the declared strip and leaves at
            # least 0.8 mm of floor; no hardware compatibility is implied.
            if recipe["width_mm"] >= height_mm:
                x0, x1 = enclosure_wall + 1, recipe["width_mm"] - enclosure_wall - 1
                y0, y1 = (height_mm - channel_width) / 2, (height_mm + channel_width) / 2
                orientation, channel_length = "horizontal", x1 - x0
            else:
                x0, x1 = (recipe["width_mm"] - channel_width) / 2, (recipe["width_mm"] + channel_width) / 2
                y0, y1 = enclosure_wall + 1, height_mm - enclosure_wall - 1
                orientation, channel_length = "vertical", y1 - y0
            floor_inside_z = -enclosure_depth + enclosure_wall
            cutters.append(from_triangles(_box_triangles(
                x0, x1, y0, y1, floor_inside_z - channel_depth, floor_inside_z + 0.05)))
        triangles = list(to_triangles(subtract_closed_meshes(solid, cutters)))
    with destination.open("xb") as output:
        output.write(b"Meshory lightbox panel mm".ljust(80, b"\0") + struct.pack("<I", len(triangles)))
        for index, points in enumerate(triangles):
            if index % 1024 == 0:
                if cancelled():
                    raise Cancelled()
                progress(0.8 * index / len(triangles))
            output.write(struct.pack("<12fH", *normal(points), *(value for point in points for value in point), 0))
    result = process_stl(destination, None, 1, (0, 0, 0), lambda value: progress(0.8 + 0.2 * value), cancelled)
    if result["degenerate_triangles"]:
        raise ValueError("Lightbox dimensions exceed STL precision")
    return {
        **result,
        "format": "stl",
        "units": "mm",
        "template": "X06",
        "fit_report": {
            "width_mm": recipe["width_mm"],
            "height_mm": height_mm,
            "image_width_mm": (photo_width - 1) * pixel_pitch_mm,
            "image_height_mm": (photo_height - 1) * pixel_pitch_mm,
            "perimeter_border_mm": border_actual,
            "minimum_thickness_mm": recipe["base_mm"],
            "maximum_thickness_mm": recipe["base_mm"] + recipe["relief_mm"],
            "mounting_holes": 4 if recipe.get("mounting_holes") else 0,
            "mount_hole_diameter_mm": recipe.get("mount_hole_diameter_mm", 2.4)
                if recipe.get("mounting_holes") else None,
            "enclosure_depth_mm": enclosure_depth,
            "enclosure_wall_mm": enclosure_wall if enclosure_depth else None,
            "cable_exit": ({"side": "right", "width_mm": cable_width,
                            "height_mm": cable_height}
                           if cable_width else None),
            "light_strip_channel": ({
                "orientation": orientation,
                "strip_width_mm": light_strip_width,
                "strip_thickness_mm": light_strip_thickness,
                "channel_width_mm": channel_width,
                "channel_depth_mm": channel_depth,
                "channel_length_mm": channel_length,
                "remaining_floor_mm": enclosure_wall - channel_depth,
            } if light_strip_width else None),
            "service_access": ({
                "side": "left",
                "width_mm": service_access_width,
                "height_mm": service_access_height,
                "cover_included": False,
            } if service_access_width else None),
        },
        "limitations": [
            *(["The output is a grayscale diffuser panel, not an enclosure"] if not enclosure_depth
              else ["The rear enclosure is generic; internal lighting and cable fit are unverified"]),
            *(["An internal light-strip channel is sized from the declared dimensions; verify it against the actual strip and wiring"]
              if light_strip_width else []),
            *(["The left-side service opening has no cover; check access clearance and enclosure strength"]
              if service_access_width else []),
            "Light source, power supply, cable routing, and mounting hardware are not included",
            "Verify the panel in the intended enclosure and with the intended light source",
        ],
    }


def process_image(source: Path, destination: Path, recipe: dict, progress, cancelled,
                  logo_source: Path | None = None):
    image = read_image(source)
    if cancelled():
        raise Cancelled()
    operation = recipe["operation"]
    logo_report = None
    logo_hash = recipe.get("logo_sha256")
    if logo_hash is not None:
        if recipe.get("template_id") != "X01" or logo_source is None:
            raise ValueError("X01 logo artifact is unavailable")
        if logo_source.stat().st_size > 64 * 1024 * 1024:
            raise ValueError("X01 logo exceeds the image size limit")
        digest = hashlib.sha256()
        with logo_source.open("rb") as stream:
            for chunk in iter(lambda: stream.read(1024 * 1024), b""):
                if cancelled():
                    raise Cancelled()
                digest.update(chunk)
        if digest.hexdigest() != logo_hash:
            raise ValueError("X01 logo content hash does not match its artifact id")
        logo = read_image(logo_source)
        if logo.getchannel("A").getbbox() is None:
            raise ValueError("X01 logo has no visible pixels")
        max_width, max_height = max(2, image.width * 3 // 10), max(2, image.height * 3 // 10)
        scale = min(max_width / logo.width, max_height / logo.height)
        logo_size = (max(2, round(logo.width * scale)), max(2, round(logo.height * scale)))
        logo = logo.resize(logo_size, Image.Resampling.LANCZOS)
        image = image.convert("RGBA")
        position = (max(1, image.width // 16), max(1, image.height // 16))
        image.alpha_composite(logo, dest=position)
        logo_report = {"image_sha256": logo_hash, "position": "top_left",
                       "x_pixels": position[0], "y_pixels": position[1],
                       "width_pixels": logo.width, "height_pixels": logo.height,
                       "max_photo_fraction": 0.3, "alpha_composited": True}
    if operation == "texture":
        return make_texture_package(image, destination, recipe["width"], recipe["normal_strength"], progress, cancelled)
    if operation == "relief":
        if recipe.get("template_id") == "X06":
            return lightbox_panel(image, destination, recipe, progress, cancelled)
        if recipe.get("template_id") == "X07":
            return create_layered_relief(image, destination, recipe, progress, cancelled)
        if recipe.get("template_id") == "X13":
            return create_multicolor_logo(image, destination, recipe, progress, cancelled)
        text_report = None
        overlay_text = recipe.get("overlay_text")
        if recipe.get("template_id") == "X01" and overlay_text:
            image_depth_mm = recipe["width_mm"] * image.height / image.width
            text_width_mm = min(recipe["width_mm"] * 0.75, 120)
            text_depth_mm = min(text_width_mm * 0.2, image_depth_mm * 0.3)
            if text_depth_mm < 2:
                raise ValueError("Photo is too short for a readable text overlay")
            text_width_mm = min(text_width_mm, text_depth_mm * 6)
            font_id = recipe.get("overlay_font", "aileron_regular")
            info = font_info(font_id)
            mask = render_text_mask(overlay_text, text_width_mm, text_depth_mm,
                                    max_dimension=96, font_id=font_id)
            pixel_width = max(8, round(recipe["resolution"] * text_width_mm / recipe["width_mm"]))
            pixel_depth = max(3, round(recipe["resolution"] * text_depth_mm / recipe["width_mm"]))
            if pixel_width > recipe["resolution"] or pixel_depth >= recipe["resolution"]:
                raise ValueError("Photo text overlay exceeds the relief grid")
            mask = mask.resize((pixel_width, pixel_depth), Image.Resampling.LANCZOS)
            text_layer = Image.new("L", image.size, 0)
            text_layer.paste(mask, ((image.width - pixel_width) // 2,
                                    image.height - pixel_depth - max(1, image.height // 32)))
            image = ImageChops.lighter(image.convert("L"), text_layer)
            text_report = {"text": overlay_text, "font": info["family"],
                           "font_id": font_id, "font_license": info["license"],
                           "raised_by_brightness": True,
                           "width_mm": text_width_mm, "height_mm": text_depth_mm}
        triangles = list(relief_triangles(image, recipe))
        magnet_report = None
        ornament_report = None
        if recipe.get("template_id") == "P16":
            if cancelled():
                raise Cancelled()
            width = recipe["width_mm"]
            depth = width * image.height / image.width
            outer_diameter, hole_diameter, connector_width = 12.0, 4.0, 4.0
            outer_radius, hole_radius = outer_diameter / 2, hole_diameter / 2
            body_overlap = 1.5
            center_x = width / 2
            center_y = depth + outer_radius - body_overlap
            connector_top = center_y - hole_radius - 0.5
            outer = manifold3d.CrossSection.circle(outer_radius, circular_segments=96).translate(
                (center_x, center_y)
            )
            inner = manifold3d.CrossSection.circle(hole_radius, circular_segments=64).translate(
                (center_x, center_y)
            )
            connector = manifold3d.CrossSection(
                [[
                    (center_x - connector_width / 2, depth - body_overlap),
                    (center_x + connector_width / 2, depth - body_overlap),
                    (center_x + connector_width / 2, connector_top),
                    (center_x - connector_width / 2, connector_top),
                ]],
                manifold3d.FillRule.EvenOdd,
            )
            hanger = (outer + connector - inner).extrude(
                recipe["base_mm"] + recipe["relief_mm"]
            )
            ornament = union_closed_meshes((from_triangles(triangles), hanger))
            if cancelled():
                raise Cancelled()
            triangles = list(to_triangles(ornament))
            ornament_report = {
                "loop_outer_diameter_mm": outer_diameter,
                "loop_hole_diameter_mm": hole_diameter,
                "connector_width_mm": connector_width,
                "body_overlap_mm": body_overlap,
                "loop_center_mm": [center_x, center_y],
                "closed_manifold": ornament.status() == manifold3d.Error.NoError,
            }
        if recipe.get("template_id") == "X01":
            if cancelled():
                raise Cancelled()
            body = from_triangles(triangles)
            width = recipe["width_mm"]
            depth = width * image.height / image.width
            diameter = recipe["magnet_diameter_mm"]
            count = recipe["magnet_count"]
            margin = diameter / 2 + 2
            positions = ([width / 2] if count == 1 else
                         [margin + (width - 2 * margin) * index / (count - 1)
                          for index in range(count)])
            cutters = [manifold3d.Manifold.cylinder(
                recipe["magnet_depth_mm"] + 0.02, diameter / 2, circular_segments=48
            ).translate((x, depth / 2, -0.01)) for x in positions]
            body = subtract_closed_meshes(body, cutters)
            if cancelled():
                raise Cancelled()
            triangles = list(to_triangles(body))
            magnet_report = {
                "count": count,
                "diameter_mm": diameter,
                "depth_mm": recipe["magnet_depth_mm"],
                "center_x_mm": positions,
                "center_y_mm": depth / 2,
                "closed_manifold": body.status() == manifold3d.Error.NoError,
                "volume_mm3": float(body.volume()),
            }
        with destination.open("xb") as output:
            output.write(b"Meshory image relief mm".ljust(80,b"\0") + struct.pack("<I",len(triangles)))
            for i, points in enumerate(triangles):
                if i % 1024 == 0:
                    if cancelled():
                        raise Cancelled()
                    progress(0.8*i/len(triangles))
                output.write(struct.pack("<12fH", *normal(points), *(v for p in points for v in p), 0))
        result = process_stl(destination, None, 1, (0,0,0), lambda p: progress(0.8+0.2*p), cancelled)
        if result["degenerate_triangles"]:
            raise ValueError("Relief dimensions exceed STL precision")
        relief_report = None
        if recipe.get("template_id") in ("P15", "P16", "T55"):
            rows = max(2, min(96, round(recipe["resolution"] * image.height / image.width)))
            depth_mm = recipe["width_mm"] * image.height / image.width
            if depth_mm > 500:
                raise ValueError("Relief depth exceeds 500 mm")
            luminance_min, luminance_max = image.convert("L").resize(
                (recipe["resolution"], rows), Image.Resampling.LANCZOS
            ).getextrema()
            relief_report = {
                "method": (
                    "deterministic grayscale relief plaque height field; hidden photo depth is not inferred"
                    if recipe.get("template_id") == "P15"
                    else "deterministic grayscale photo ornament plaque and hanger; hidden photo depth is not inferred"
                    if recipe.get("template_id") == "P16"
                    else "deterministic grayscale luminance height field; no inferred photo depth"
                ),
                "width_mm": recipe["width_mm"],
                "depth_mm": depth_mm,
                "base_thickness_mm": recipe["base_mm"],
                "relief_amplitude_mm": recipe["relief_mm"],
                "luminance_range": [luminance_min, luminance_max],
                "minimum_surface_height_mm": recipe["base_mm"] + recipe["relief_mm"] * luminance_min / 255,
                "maximum_height_mm": recipe["base_mm"] + recipe["relief_mm"] * luminance_max / 255,
                "configured_maximum_height_mm": recipe["base_mm"] + recipe["relief_mm"],
                "grid_cells": [recipe["resolution"], rows],
                "sample_pitch_mm": [recipe["width_mm"] / (recipe["resolution"] - 1),
                                    depth_mm / (rows - 1)],
                "invert": recipe["invert"],
            }
        return {**result, "format":"stl", "units":"mm", "template":recipe.get("template_id"),
                **({"magnet_pockets": magnet_report} if magnet_report else {}),
                **({"ornament_report": ornament_report} if ornament_report else {}),
                **({"logo_overlay": logo_report} if logo_report else {}),
                **({"text_overlay": text_report} if text_report else {}),
                **({"relief_report": relief_report} if relief_report else {})}
    if operation == "resize":
        height = max(2, round(recipe["width"] * image.height / image.width))
        if height > 2048 or recipe["width"] * height > MAX_PIXELS:
            raise ValueError("Resized image exceeds output limits")
        image = image.resize((recipe["width"], height), Image.Resampling.LANCZOS)
    elif operation == "upscale":
        width, height = (v * recipe["scale_factor"] for v in image.size)
        if max(width, height) > 4096 or width * height > MAX_PIXELS:
            raise ValueError("Upscaled image exceeds output limits")
        image = image.resize((width, height), Image.Resampling.LANCZOS)
    elif operation == "adjust":
        alpha = image.getchannel("A")
        image = image.convert("RGB")
        for enhancer, key in ((ImageEnhance.Brightness,"brightness"), (ImageEnhance.Contrast,"contrast"),
                              (ImageEnhance.Color,"saturation")):
            image = enhancer(image).enhance(recipe[key])
        image.putalpha(alpha)
    elif operation == "chroma_key":
        color = tuple(bytes.fromhex(recipe["key_color"][1:]))
        channels = ImageChops.difference(image.convert("RGB"), Image.new("RGB", image.size, color)).split()
        distance = ImageChops.lighter(ImageChops.lighter(channels[0], channels[1]), channels[2])
        mask = distance.point([0 if v <= recipe["tolerance"] else 255 for v in range(256)])
        image.putalpha(ImageChops.multiply(image.getchannel("A"), mask))
    else:
        raise ValueError("Unsupported image operation")
    if cancelled():
        raise Cancelled()
    with destination.open("xb") as output:
        image.info.clear()
        image.save(output, format="PNG")
    progress(1)
    return {"format":"png", "dimensions_px":list(image.size)}
