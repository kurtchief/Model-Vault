"""Shared, bounded text rendering with explicit font and license provenance."""

import re
from pathlib import Path
from typing import Literal

from PIL import Image, ImageDraw, ImageFont

FontId = Literal[
    "aileron_regular",
    "ibm_plex_sans_regular",
    "ibm_plex_sans_medium",
    "ibm_plex_sans_semibold",
    "ibm_plex_sans_bold",
]

FONT_CHOICES = {
    "aileron_regular": {
        "id": "aileron_regular",
        "name": "Aileron Regular",
        "family": "Aileron Regular (Pillow bundled subset)",
        "license": "CC0 1.0",
        "source": "Pillow bundled font subset; Aileron by dotcolon",
        "weight": 400,
    },
    "ibm_plex_sans_regular": {
        "id": "ibm_plex_sans_regular",
        "name": "IBM Plex Sans Regular",
        "family": "IBM Plex Sans",
        "license": "SIL Open Font License 1.1",
        "source": "Google Fonts IBM Plex Sans variable font",
        "weight": 400,
    },
    "ibm_plex_sans_medium": {
        "id": "ibm_plex_sans_medium",
        "name": "IBM Plex Sans Medium",
        "family": "IBM Plex Sans",
        "license": "SIL Open Font License 1.1",
        "source": "Google Fonts IBM Plex Sans variable font",
        "weight": 500,
    },
    "ibm_plex_sans_semibold": {
        "id": "ibm_plex_sans_semibold",
        "name": "IBM Plex Sans SemiBold",
        "family": "IBM Plex Sans",
        "license": "SIL Open Font License 1.1",
        "source": "Google Fonts IBM Plex Sans variable font",
        "weight": 600,
    },
    "ibm_plex_sans_bold": {
        "id": "ibm_plex_sans_bold",
        "name": "IBM Plex Sans Bold",
        "family": "IBM Plex Sans",
        "license": "SIL Open Font License 1.1",
        "source": "Google Fonts IBM Plex Sans variable font",
        "weight": 700,
    },
}

# Bound text to supported Latin, Greek and Cyrillic letter blocks. The actual
# glyph map is checked against the selected licensed font before a job starts.
TEXT_PATTERN = (
    r"^[A-Za-z0-9\u00C0-\u017F\u0370-\u03FF\u0400-\u052F"
    r"\u1F00-\u1FFF\u2DE0-\u2DFF\uA640-\uA69F ._-]+$"
)
TEXT_LINE_PATTERN = (
    r"[A-Za-z0-9\u00C0-\u017F\u0370-\u03FF\u0400-\u052F"
    r"\u1F00-\u1FFF\u2DE0-\u2DFF\uA640-\uA69F ._-]{1,24}"
)
MULTILINE_TEXT_PATTERN = rf"^{TEXT_LINE_PATTERN}(?:\n{TEXT_LINE_PATTERN}){{0,3}}$"
MULTILINE_TEXT_MAX_LENGTH = 99
OPTIONAL_MULTILINE_TEXT_PATTERN = rf"^(?:{TEXT_LINE_PATTERN}(?:\n{TEXT_LINE_PATTERN}){{0,3}})?$"
OPTIONAL_TEXT_PATTERN = TEXT_PATTERN.replace("+$", "*$")

# Backward-compatible constants for callers that do not select a font.
FONT_FAMILY = FONT_CHOICES["aileron_regular"]["family"]
FONT_LICENSE = FONT_CHOICES["aileron_regular"]["license"]
_FONT_PATH = Path(__file__).with_name("fonts") / "IBMPlexSans-Variable.ttf"


def font_info(font_id: str = "aileron_regular"):
    """Return public, path-free metadata for an explicitly supported font."""
    try:
        return FONT_CHOICES[font_id]
    except (KeyError, TypeError):
        raise ValueError("Choose a font from the supported licensed font catalog") from None


def font_catalog():
    """Return serializable catalog entries for user-facing selectors."""
    return [dict(choice) for choice in FONT_CHOICES.values()]


def _load_font(font_id: str, size: int):
    info = font_info(font_id)
    if font_id == "aileron_regular":
        font = ImageFont.load_default(size=size)
        getname = getattr(font, "getname", None)
        if not getname or getname()[0].lower() != "aileron":
            raise ValueError("The expected bundled Aileron font is unavailable")
        return font
    if not _FONT_PATH.is_file():
        raise ValueError("The bundled IBM Plex Sans font asset is unavailable")
    font = ImageFont.truetype(str(_FONT_PATH), size=size)
    font.set_variation_by_axes([info["weight"], 100])
    if font.getname()[0] != "IBM Plex Sans":
        raise ValueError("The bundled IBM Plex Sans font asset is invalid")
    return font


def validate_font_text(text: str, font_id: str = "aileron_regular",
                       multiline: bool = False):
    """Validate the shared text repertoire and selected font glyph coverage.

    Basic Latin and precomposed Latin, Greek and Cyrillic letters are accepted
    when present in the selected font. Font substitution is never attempted.
    """
    info = font_info(font_id)
    lines = text.split("\n") if isinstance(text, str) and multiline else [text]
    max_lines = 4 if multiline else 1
    if (not isinstance(text, str) or not 1 <= len(lines) <= max_lines
            or any(not 1 <= len(line) <= 24 or not re.fullmatch(TEXT_PATTERN, line)
                   or not any(character.isalnum() for character in line)
                   or any(ord(character) > 127 and not character.isalpha()
                          for character in line)
                   for line in lines)):
        raise ValueError(
            "Text must contain one to four lines of 1 to 24 supported Latin, Greek "
            "or Cyrillic letters, digits, spaces, periods, underscores or hyphens"
            if multiline else
            "Text must contain 1 to 24 supported Latin, Greek or Cyrillic letters, "
            "digits, spaces, periods, underscores or hyphens"
        )

    # Pillow uses the same .notdef mask for code points missing from a font.
    # Compare each unique glyph once; spaces have no ink by design.
    font = _load_font(font_id, 32)
    missing = font.getmask("\0")
    missing_size, missing_bytes = missing.size, bytes(missing)
    for character in sorted(set(text), key=ord):
        if character.isspace():
            continue
        glyph = font.getmask(character)
        if glyph.size == missing_size and bytes(glyph) == missing_bytes:
            raise ValueError(
                f"{info['name']} does not contain U+{ord(character):04X}; "
                "choose a font with that glyph or change the text"
            )


def render_text_mask(text: str, width_mm: float, depth_mm: float,
                     max_dimension: int = 152, font_id: str = "aileron_regular",
                     multiline: bool = False):
    """Center bounded licensed-font text in a pixel field preserving aspect."""
    validate_font_text(text, font_id, multiline=multiline)
    if (not 2 <= max_dimension <= 256 or not 0 < width_mm <= 500
            or not 0 < depth_mm <= 500):
        raise ValueError("Text mask dimensions exceed the supported bounds")
    width = max_dimension
    depth = max(2, round(max_dimension * depth_mm / width_mm))
    if depth > max_dimension:
        width, depth = max(2, round(max_dimension * width_mm / depth_mm)), max_dimension
    image = Image.new("L", (width, depth), 0)
    draw = ImageDraw.Draw(image)
    line_spacing = 0
    font, bounds = None, None
    low, high = 6, min(max_dimension, depth)
    while low <= high:
        size = (low + high) // 2
        candidate = _load_font(font_id, size)
        if multiline:
            line_spacing = max(1, round(size * 0.2))
            left, top, right, bottom = draw.multiline_textbbox(
                (0, 0), text, font=candidate, spacing=line_spacing, align="center")
        else:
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
    if multiline:
        draw.multiline_text((x, y), text, fill=255, font=font,
                            spacing=line_spacing, align="center")
    else:
        draw.text((x, y), text, fill=255, font=font)
    return image
