"""Closed phone stand profile extruded across its width."""

import math
from typing import Annotated, Literal

from pydantic import BaseModel, ConfigDict, Field, model_validator


class PhoneStand(BaseModel):
    model_config = ConfigDict(extra="forbid", allow_inf_nan=False)
    shape: Literal["phone_stand"]
    width: Annotated[float, Field(gt=0, le=500)]
    depth: Annotated[float, Field(gt=0, le=500)]
    height: Annotated[float, Field(gt=0, le=100)]
    slot: Annotated[float, Field(gt=0, le=500)]
    base: Annotated[float, Field(gt=0, le=100)]
    wall: Annotated[float, Field(gt=0, le=100)]
    lip: Annotated[float, Field(gt=0, le=100)]
    tilt: Annotated[float, Field(ge=0, le=30)]
    device_width: Annotated[float, Field(gt=0, le=500)] | None = None
    device_thickness: Annotated[float, Field(gt=0, le=40)] | None = None
    fit_clearance: Annotated[float, Field(ge=0, le=2)] = 0.4
    cable_channel_width: Annotated[float, Field(ge=6, le=24)] | None = None

    @model_validator(mode="after")
    def fit(self):
        if not self.base < self.lip < self.height:
            raise ValueError("Stand height must exceed lip height, which must exceed the base")
        back = self.wall + self.slot + (self.height-self.base)*math.tan(math.radians(self.tilt))
        if back + self.wall >= self.depth:
            raise ValueError("Stand depth is too short for the slot and back support")
        if (self.device_width is None) != (self.device_thickness is None):
            raise ValueError("Device width and thickness must be provided together")
        if self.device_width is not None:
            if self.device_width + 2 * self.fit_clearance > self.width:
                raise ValueError("Device width plus fit clearance exceeds the stand width")
            if self.device_thickness + 2 * self.fit_clearance > self.slot:
                raise ValueError("Device thickness plus fit clearance exceeds the stand slot")
        if self.cable_channel_width is not None:
            if self.cable_channel_width > self.width - 10:
                raise ValueError("Cable channel must leave at least 5 mm of stand on each side")
            if self.lip - self.base < 3:
                raise ValueError("Cable channel requires at least 3 mm of lip above the base")
        return self


def stand_triangles(recipe):
    width, depth, height = recipe["width"], recipe["depth"], recipe["height"]
    base, wall, slot, lip = (recipe[key] for key in ("base", "wall", "slot", "lip"))
    back = wall + slot + (height-base)*math.tan(math.radians(recipe["tilt"]))
    # Counterclockwise cross section in the YZ plane.
    polygon = [(0,0),(depth,0),(depth,base),(back+wall,height),(back,height),
               (wall+slot,base),(wall,base),(wall,lip),(0,lip)]

    def cross(a,b,c):
        return (b[0]-a[0])*(c[1]-a[1]) - (b[1]-a[1])*(c[0]-a[0])

    def inside(p,a,b,c):
        return cross(a,b,p) >= 0 and cross(b,c,p) >= 0 and cross(c,a,p) >= 0

    remaining, caps = list(range(len(polygon))), []
    while len(remaining) > 3:
        for i, b in enumerate(remaining):
            a, c = remaining[i-1], remaining[(i+1) % len(remaining)]
            if cross(polygon[a],polygon[b],polygon[c]) <= 0:
                continue
            if any(inside(polygon[p],polygon[a],polygon[b],polygon[c]) for p in remaining if p not in (a,b,c)):
                continue
            caps.append((a,b,c))
            remaining.pop(i)
            break
        else:
            raise ValueError("Stand profile cannot be triangulated")
    caps.append(tuple(remaining))

    def point(x, i):
        y,z = polygon[i]
        return (x,y,z)

    for a,b,c in caps:
        yield point(width,a),point(width,b),point(width,c)
        yield point(0,c),point(0,b),point(0,a)
    for a in range(len(polygon)):
        b = (a+1) % len(polygon)
        yield point(0,a),point(0,b),point(width,b)
        yield point(0,a),point(width,b),point(width,a)
