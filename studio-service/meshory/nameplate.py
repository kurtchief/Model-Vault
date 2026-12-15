"""Dimensioned embossed nameplate using Pillow's bundled Aileron font."""

import re
import struct
from typing import Annotated, Literal

from PIL import Image, ImageDraw, ImageFont
from pydantic import BaseModel, ConfigDict, Field, model_validator

from .image_tools import relief_triangles
from .mesh import Cancelled, process_stl
from .mesh_edit import normal


class Nameplate(BaseModel):
    model_config = ConfigDict(extra="forbid", allow_inf_nan=False)
    shape: Literal["nameplate"]
    text: Annotated[str, Field(min_length=1, max_length=24, pattern=r"^[A-Za-z0-9 ._-]+$")]
    width: Annotated[float, Field(ge=10, le=300)]
    depth: Annotated[float, Field(ge=8, le=150)]
    base: Annotated[float, Field(ge=0.8, le=20)]
    relief: Annotated[float, Field(ge=0.4, le=10)]
    recessed: bool = False

    @model_validator(mode="after")
    def check_text(self):
        if not re.search(r"[A-Za-z0-9]", self.text):
            raise ValueError("Nameplate text needs at least one letter or digit")
        return self


def create_nameplate(recipe, destination, progress, cancelled):
    width, depth = 152, max(2, round(152 * recipe["depth"] / recipe["width"]))
    if depth > 152:
        # Keep the grid bounded while preserving the physical aspect ratio.
        width, depth = max(2, round(152 * recipe["width"] / recipe["depth"])), 152
    image = Image.new("L", (width,depth), 0)
    draw = ImageDraw.Draw(image)
    font, bounds = None, None
    low, high = 6, min(152,depth)
    while low <= high:
        size = (low+high)//2
        candidate = ImageFont.load_default(size=size)
        left,top,right,bottom = draw.textbbox((0,0), recipe["text"], font=candidate)
        if right-left <= width*0.86 and bottom-top <= depth*0.75:
            font, bounds, low = candidate, (left,top,right,bottom), size+1
        else:
            high = size-1
    if font is None:
        raise ValueError("Text is too small for the selected nameplate dimensions")
    left,top,right,bottom = bounds
    x = (width-(right-left))/2-left
    y = (depth-(bottom-top))/2-top
    draw.text((x,y), recipe["text"], fill=255, font=font)
    triangles = list(relief_triangles(image, {"resolution":width,"width_mm":recipe["width"],
        "depth_mm":recipe["depth"],"max_rows":152,"base_mm":recipe["base"],"relief_mm":recipe["relief"],
        "invert":recipe.get("recessed", False)}))
    with destination.open("xb") as output:
        output.write(b"Meshory embossed nameplate mm".ljust(80,b"\0") + struct.pack("<I",len(triangles)))
        for i, points in enumerate(triangles):
            if i % 1024 == 0:
                if cancelled():
                    raise Cancelled()
                progress(0.8*i/len(triangles))
            output.write(struct.pack("<12fH", *normal(points), *(v for p in points for v in p), 0))
    result = process_stl(destination, None, 1, (0,0,0), lambda p: progress(0.8+0.2*p), cancelled)
    if result["degenerate_triangles"]:
        raise ValueError("Nameplate dimensions exceed STL precision")
    return {**result,"format":"stl","units":"mm","template":"X03","recessed":recipe.get("recessed", False)}
