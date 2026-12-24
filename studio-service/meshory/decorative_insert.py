"""Dimensioned rectangular insert with a sampled decorative surface."""

import math
import struct
from typing import Annotated, Literal

from PIL import Image
from pydantic import BaseModel, ConfigDict, Field, model_validator

from .image_tools import relief_triangles
from .mesh import Cancelled, process_stl
from .mesh_edit import normal


class DecorativeInsert(BaseModel):
    model_config = ConfigDict(extra="forbid", allow_inf_nan=False)
    shape: Literal["decorative_insert"]
    opening_width: Annotated[float, Field(ge=10, le=300)]
    opening_depth: Annotated[float, Field(ge=10, le=300)]
    clearance: Annotated[float, Field(ge=0.1, le=2)]
    base: Annotated[float, Field(ge=1, le=20)]
    relief: Annotated[float, Field(ge=0.4, le=5)]
    pattern: Literal["diamond", "ribs"] = "diamond"
    repeats: Annotated[int, Field(ge=2, le=10)] = 4

    @model_validator(mode="after")
    def clearance_fits(self):
        if min(self.opening_width, self.opening_depth) - 2*self.clearance < 5:
            raise ValueError("Insert must be at least 5 mm across after clearance")
        return self


def create_insert(recipe, destination, progress, cancelled):
    width = recipe["opening_width"] - 2*recipe["clearance"]
    depth = recipe["opening_depth"] - 2*recipe["clearance"]
    size = 64
    image = Image.new("L", (size,size))
    values = []
    for y in range(size):
        if cancelled():
            raise Cancelled()
        for x in range(size):
            u,v = math.tau*recipe["repeats"]*x/(size-1), math.tau*recipe["repeats"]*y/(size-1)
            value = (1+math.cos(u))/2 if recipe["pattern"] == "ribs" else (1+math.cos(u+v)*math.cos(u-v))/2
            values.append(round(255*value))
    image.putdata(values)
    triangles = list(relief_triangles(image, {"resolution":size,"max_rows":size,"width_mm":width,
        "depth_mm":depth,"base_mm":recipe["base"],"relief_mm":recipe["relief"],"invert":False}))
    created = False
    try:
        with destination.open("xb") as output:
            created = True
            output.write(b"Meshory decorative insert mm".ljust(80,b"\0") + struct.pack("<I",len(triangles)))
            for i, points in enumerate(triangles):
                if i % 1024 == 0:
                    if cancelled():
                        raise Cancelled()
                    progress(0.8*i/len(triangles))
                output.write(struct.pack("<12fH", *normal(points), *(v for p in points for v in p), 0))
        result = process_stl(destination, None, 1, (0,0,0), lambda p: progress(0.8+0.2*p), cancelled)
        if result["degenerate_triangles"]:
            raise ValueError("Insert dimensions exceed STL precision")
    except BaseException:
        if created:
            destination.unlink(missing_ok=True)
        raise
    return {**result,"format":"stl","units":"mm","template":"X15",
            "fit_report":{"width_mm":width,"depth_mm":depth,"clearance_per_side_mm":recipe["clearance"]}}
