"""Dimensioned embossed nameplate using Pillow's bundled Aileron font."""

import re
from typing import Annotated, Literal

from pydantic import BaseModel, ConfigDict, Field, model_validator

from .text_geometry import write_text_relief
from .font_masks import FontId


class Nameplate(BaseModel):
    model_config = ConfigDict(extra="forbid", allow_inf_nan=False)
    shape: Literal["nameplate"]
    text: Annotated[str, Field(min_length=1, max_length=24, pattern=r"^[A-Za-z0-9 ._-]+$")]
    width: Annotated[float, Field(ge=10, le=300)]
    depth: Annotated[float, Field(ge=8, le=150)]
    base: Annotated[float, Field(ge=0.8, le=20)]
    relief: Annotated[float, Field(ge=0.4, le=10)]
    recessed: bool = False
    font: FontId = "aileron_regular"

    @model_validator(mode="after")
    def check_text(self):
        if not re.search(r"[A-Za-z0-9]", self.text):
            raise ValueError("Nameplate text needs at least one letter or digit")
        return self


def create_nameplate(recipe, destination, progress, cancelled):
    return write_text_relief(recipe, destination, progress, cancelled, "X03")
