"""Bounded, deterministic image edits and printable height fields."""

import struct
import warnings
from pathlib import Path
from typing import Annotated, Literal

from PIL import Image, ImageChops, ImageEnhance, ImageOps
from pydantic import BaseModel, ConfigDict, Field, model_validator

from .mesh import Cancelled, process_stl
from .mesh_edit import normal
from .textures import make_texture_package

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
    template_id: Literal["P11", "X01"] | None = None

    @model_validator(mode="after")
    def texture_size(self):
        if self.operation == "texture" and not 16 <= self.width <= 1024:
            raise ValueError("Texture size must be between 16 and 1024 pixels")
        if self.template_id == "P11" and (self.operation != "relief" or not self.invert):
            raise ValueError("Lithophane requires an inverted relief")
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


def process_image(source: Path, destination: Path, recipe: dict, progress, cancelled):
    image = read_image(source)
    if cancelled():
        raise Cancelled()
    operation = recipe["operation"]
    if operation == "texture":
        return make_texture_package(image, destination, recipe["width"], recipe["normal_strength"], progress, cancelled)
    if operation == "relief":
        triangles = list(relief_triangles(image, recipe))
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
        return {**result, "format":"stl", "units":"mm", "template":recipe.get("template_id")}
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
