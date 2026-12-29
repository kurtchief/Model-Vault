"""Bounded vector contours from the shared licensed-font catalog."""

import math

from .font_masks import _load_font, validate_font_text

PIXELS_PER_UNIT = 4
PADDING_PX = 8
MAX_MASK_PIXELS = 2_000_000


def render_font_contours(text, font_id, font_size, x, y, anchor="start",
                         cancelled=lambda: False):
    """Rasterize one licensed text run and trace reviewable closed outlines.

    The 4x mask scale keeps contours finer than 0.25 SVG user units. The
    returned geometry is still raster-derived; it is not the font's original
    Bézier outline data.
    """
    from PIL import Image, ImageDraw

    from .raster_vector import _simplify_ring, _trace

    validate_font_text(text, font_id)
    if (not math.isfinite(font_size) or not 4 <= font_size <= 128
            or not math.isfinite(x) or not math.isfinite(y)
            or anchor not in ("start", "middle", "end")):
        raise ValueError("SVG text position, size or anchor is outside supported bounds")
    if cancelled():
        from .mesh import Cancelled
        raise Cancelled()

    pixel_size = round(font_size * PIXELS_PER_UNIT)
    font = _load_font(font_id, pixel_size)
    left, top, right, bottom = font.getbbox(text, anchor="ls")
    width = max(1, right - left) + PADDING_PX * 2
    height = max(1, bottom - top) + PADDING_PX * 2
    if width * height > MAX_MASK_PIXELS:
        raise ValueError("SVG licensed-font mask exceeds the bounded pixel area")

    image = Image.new("L", (width, height), 0)
    draw = ImageDraw.Draw(image)
    draw.text((PADDING_PX - left, PADDING_PX - top), text, fill=255,
              font=font, anchor="ls")
    mask = bytearray(value >= 128 for value in image.tobytes())
    loops = _trace(mask, width, height, cancelled)
    if not loops:
        raise ValueError("SVG text produced no visible glyph contours")

    polygons = None
    for tolerance in (0.75, 1.0, 1.5, 2.0, 3.0, 4.0, 6.0):
        candidate = [_simplify_ring(loop, tolerance) for loop in loops]
        if (all(3 <= len(points) <= 256 for points in candidate)
                and sum(map(len, candidate)) <= 512):
            polygons = candidate
            break
    if polygons is None:
        raise ValueError("SVG licensed-font outlines exceed contour limits")

    scale = pixel_size / font_size
    if not math.isfinite(scale) or scale <= 0:
        raise ValueError("SVG text scale is outside supported bounds")
    advance = font.getlength(text) / scale
    anchor_offset = {"start": 0.0, "middle": advance / 2,
                     "end": advance}[anchor]
    origin_x = x - anchor_offset
    return [[(origin_x + (point_x - PADDING_PX + left) / scale,
              y + (point_y - PADDING_PX + top) / scale)
             for point_x, point_y in polygon]
            for polygon in polygons]
