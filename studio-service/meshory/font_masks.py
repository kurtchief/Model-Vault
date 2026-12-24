"""Shared bounded rendering for the bundled Aileron font subset."""

import re

from PIL import Image, ImageDraw, ImageFont

FONT_FAMILY = "Aileron Regular (Pillow bundled subset)"
FONT_LICENSE = "CC0 1.0"


def render_text_mask(text: str, width_mm: float, depth_mm: float,
                     max_dimension: int = 152):
    """Center bounded Latin text in a pixel field preserving physical aspect."""
    if (not isinstance(text, str) or not 1 <= len(text) <= 24
            or not re.fullmatch(r"[A-Za-z0-9 ._-]+", text)
            or not any(character.isalnum() for character in text)):
        raise ValueError("Text must contain 1 to 24 supported Latin characters")
    if (not 2 <= max_dimension <= 256 or not 0 < width_mm <= 500
            or not 0 < depth_mm <= 500):
        raise ValueError("Text mask dimensions exceed the supported bounds")
    width = max_dimension
    depth = max(2, round(max_dimension * depth_mm / width_mm))
    if depth > max_dimension:
        width, depth = max(2, round(max_dimension * width_mm / depth_mm)), max_dimension
    image = Image.new("L", (width, depth), 0)
    draw = ImageDraw.Draw(image)
    font, bounds = None, None
    low, high = 6, min(max_dimension, depth)
    while low <= high:
        size = (low + high) // 2
        candidate = ImageFont.load_default(size=size)
        left, top, right, bottom = draw.textbbox((0, 0), text, font=candidate)
        if right - left <= width * 0.86 and bottom - top <= depth * 0.75:
            font, bounds, low = candidate, (left, top, right, bottom), size + 1
        else:
            high = size - 1
    if font is None:
        raise ValueError("Text does not fit the selected dimensions")
    left, top, right, bottom = bounds
    x = (width - (right - left)) / 2 - left
    y = (depth - (bottom - top)) / 2 - top
    draw.text((x, y), text, fill=255, font=font)
    getname = getattr(font, "getname", None)
    if getname and getname()[0].lower() != "aileron":
        raise ValueError("The expected bundled Aileron font is unavailable")
    return image
