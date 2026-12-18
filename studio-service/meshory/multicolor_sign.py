"""Bounded two-material wall sign with separately assigned 3MF facet colors."""

from typing import Annotated, Literal

from PIL import Image, ImageDraw, ImageFont
from pydantic import BaseModel, ConfigDict, Field, model_validator

from .image_tools import relief_triangles
from .mesh import Cancelled

Color = Annotated[str, Field(pattern=r"^#[0-9A-Fa-f]{6}$")]


class MulticolorSign(BaseModel):
    model_config = ConfigDict(extra="forbid", allow_inf_nan=False, str_strip_whitespace=True)
    shape: Literal["multicolor_sign"]
    text: Annotated[str, Field(min_length=1, max_length=24, pattern=r"^[A-Za-z0-9 ._-]+$")]
    width: Annotated[float, Field(ge=30, le=300)]
    depth: Annotated[float, Field(ge=15, le=150)]
    base: Annotated[float, Field(ge=0.8, le=10)]
    relief: Annotated[float, Field(ge=0.4, le=3)]
    base_color: Color = "#25324A"
    text_color: Color = "#F3C969"

    @model_validator(mode="after")
    def validate_sign(self):
        if self.base_color.lower() == self.text_color.lower():
            raise ValueError("Sign body and lettering need different material colors")
        if not any(character.isalnum() for character in self.text):
            raise ValueError("Sign text needs at least one letter or digit")
        return self


def create_multicolor_sign(recipe, destination, progress, cancelled):
    from .print_3mf import create_material_mesh_3mf

    width, depth = 152, max(2, round(152 * recipe["depth"] / recipe["width"]))
    if depth > 152:
        width, depth = max(2, round(152 * recipe["width"] / recipe["depth"])), 152
    image = Image.new("L", (width, depth), 0)
    draw = ImageDraw.Draw(image)
    font, bounds = None, None
    low, high = 6, min(width, depth)
    while low <= high:
        size = (low + high) // 2
        candidate = ImageFont.load_default(size=size)
        left, top, right, bottom = draw.textbbox((0, 0), recipe["text"], font=candidate)
        if right - left <= width * 0.86 and bottom - top <= depth * 0.75:
            font, bounds, low = candidate, (left, top, right, bottom), size + 1
        else:
            high = size - 1
    if font is None:
        raise ValueError("Sign text is too small for the selected dimensions")
    left, top, right, bottom = bounds
    x = (width - (right - left)) / 2 - left
    y = (depth - (bottom - top)) / 2 - top
    draw.text((x, y), recipe["text"], fill=255, font=font)

    panel_recipe = {
        "resolution": width,
        "max_rows": depth,
        "width_mm": recipe["width"],
        "depth_mm": recipe["depth"],
        "base_mm": recipe["base"],
        "relief_mm": recipe["relief"],
        "invert": False,
    }
    triangles = []
    expected = (width - 1) * (depth - 1) * 4 + 2 * (width - 1 + depth - 1) * 2
    for index, points in enumerate(relief_triangles(image, panel_recipe)):
        if index % 1024 == 0:
            if cancelled():
                raise Cancelled()
            progress(0.45 * index / expected)
        heights = [point[2] for point in points]
        # Only raised top facets receive the lettering material. The bottom and
        # perimeter remain body-colored so the result is printable geometry.
        material = int(min(heights) > 0 and sum(heights) / 3 >= recipe["base"] + recipe["relief"] * 0.5)
        triangles.append((points, material))

    result = create_material_mesh_3mf(
        triangles,
        destination,
        (("Sign body", recipe["base_color"]), ("Raised lettering", recipe["text_color"])),
        lambda value: progress(0.45 + 0.55 * value),
        cancelled,
    )
    return {
        **result,
        "template": "X04",
        "text": recipe["text"],
        "fit_report": {
            "width_mm": recipe["width"],
            "depth_mm": recipe["depth"],
            "base_mm": recipe["base"],
            "raised_lettering_mm": recipe["relief"],
            "colors_are_assigned_to_mesh_facets": True,
        },
    }
