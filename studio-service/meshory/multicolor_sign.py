"""Bounded two-material wall sign with separately assigned 3MF facet colors."""

from typing import Annotated, Literal

from PIL import Image
from pydantic import BaseModel, ConfigDict, Field, model_validator

from .image_tools import relief_triangles
from .mesh import Cancelled
from .text_geometry import render_text_mask
from .font_masks import (FontId, MULTILINE_TEXT_MAX_LENGTH,
                         MULTILINE_TEXT_PATTERN, font_info, validate_font_text)

Color = Annotated[str, Field(pattern=r"^#[0-9A-Fa-f]{6}$")]


class MulticolorSign(BaseModel):
    model_config = ConfigDict(extra="forbid", allow_inf_nan=False, str_strip_whitespace=True)
    shape: Literal["multicolor_sign"]
    text: Annotated[str, Field(min_length=1, max_length=MULTILINE_TEXT_MAX_LENGTH,
                               pattern=MULTILINE_TEXT_PATTERN)]
    width: Annotated[float, Field(ge=30, le=300)]
    depth: Annotated[float, Field(ge=15, le=150)]
    base: Annotated[float, Field(ge=0.8, le=10)]
    relief: Annotated[float, Field(ge=0.4, le=3)]
    base_color: Color = "#25324A"
    text_color: Color = "#F3C969"
    font: FontId = "aileron_regular"

    @model_validator(mode="after")
    def validate_sign(self):
        validate_font_text(self.text, self.font, multiline=True)
        if self.base_color.lower() == self.text_color.lower():
            raise ValueError("Sign body and lettering need different material colors")
        return self


def create_multicolor_sign(recipe, destination, progress, cancelled):
    from .print_3mf import create_material_mesh_3mf

    font_id = recipe.get("font", "aileron_regular")
    info = font_info(font_id)
    image = render_text_mask(recipe["text"], recipe["width"], recipe["depth"],
                             font_id=font_id, multiline=True)
    width, depth = image.size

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
        "font": info["family"],
        "font_id": font_id,
        "font_license": info["license"],
        "text_line_count": len(recipe["text"].split("\n")),
        "fit_report": {
            "width_mm": recipe["width"],
            "depth_mm": recipe["depth"],
            "base_mm": recipe["base"],
            "raised_lettering_mm": recipe["relief"],
            "colors_are_assigned_to_mesh_facets": True,
        },
    }
