"""Executable print presets and the schemas used by their processing routes."""

import copy

from .decorative_insert import DecorativeInsert
from .image_tools import ImageRecipe
from .nameplate import Nameplate
from .phone_stand import PhoneStand
from .multicolor_sign import MulticolorSign
from .print_primitives import Coaster, DiceTray, Keychain, Spacer, Token
from .gridfinity import GridfinityBin
from .trophy import Trophy
from .print_primitives import TextMesh


def print_gallery(cutter_schema, svg_schema):
    line_art_schema = copy.deepcopy(svg_schema)
    svg_schema = copy.deepcopy(svg_schema)
    svg_schema["properties"]["composition"] = {
        "type": "string", "enum": ["stencil"], "default": "stencil"
    }
    svg_schema["properties"].pop("plaque_base_thickness_mm", None)
    svg_schema["properties"].pop("stamp_head_thickness_mm", None)
    svg_schema["properties"].pop("stamp_handle_height_mm", None)
    line_art_schema["properties"]["template_id"] = {"const": "T54", "type": "string"}
    line_art_schema["properties"]["composition"] = {
        "type": "string", "enum": ["stencil", "keychain", "plaque", "stamp"], "default": "stencil"
    }
    line_art_schema["properties"]["minimum_feature_width_mm"].update({"minimum": 0.2, "maximum": 10})
    line_art_schema["required"] = sorted(set(line_art_schema.get("required", []))
                                         | {"template_id", "minimum_feature_width_mm"})
    photo_relief_schema = copy.deepcopy(ImageRecipe.model_json_schema())
    photo_relief_schema["properties"]["template_id"] = {"const": "T55", "type": "string"}
    photo_relief_schema["required"] = sorted(set(photo_relief_schema.get("required", [])) | {"template_id"})
    wall_art_schema = copy.deepcopy(ImageRecipe.model_json_schema())
    wall_art_schema["properties"]["template_id"] = {"const": "P15", "type": "string"}
    wall_art_schema["required"] = sorted(set(wall_art_schema.get("required", [])) | {"template_id"})
    ornament_schema = copy.deepcopy(ImageRecipe.model_json_schema())
    ornament_schema["properties"]["template_id"] = {"const": "P16", "type": "string"}
    ornament_schema["required"] = sorted(set(ornament_schema.get("required", [])) | {"template_id"})
    presets = [
        ("X08", "Single-image photo bust", "photo_bust", "Local TripoSR portrait reconstruction scaled to a declared width and fused to a round print base. Requires the optional TripoSR worker; texture is not preserved.", {"type": "object", "properties": {"width_mm": {"type": "number", "minimum": 30, "maximum": 100}, "base_width_mm": {"type": "number", "minimum": 40, "maximum": 130}, "base_height_mm": {"type": "number", "minimum": 2, "maximum": 10}, "output_format": {"type": "string", "enum": ["stl", "3mf"]}}, "additionalProperties": False}),
        ("P15", "Relief wall art", "wall_art", "Deterministic grayscale relief plaque with reported scale and sampled grid; hidden photo depth is not inferred.", wall_art_schema),
        ("P16", "Holiday photo ornament", "ornament", "Photo relief plaque with an integral 12 mm loop and 4 mm hanging hole; hidden photo depth is not inferred.", ornament_schema),
        ("P22", "D&D Token Maker", "token", "Print-prep-ready circular character token from a supplied image relief or short licensed-font inscription. Character depth is not inferred and no AI generation is implied.", Token.model_json_schema()),
        ("T55", "3D grayscale photo relief", "photo_relief", "Deterministic grayscale 2.5D height field with reported base thickness and scale; it does not infer hidden photo depth.", photo_relief_schema),
        ("P11", "Instant lithophane maker", "image", "Image relief with inverted luminance.", ImageRecipe.model_json_schema()),
        ("X01", "Custom photo magnet", "magnet", "Photo relief with optional composited PNG/JPEG logo or raised text and separately attached magnet inserts.", ImageRecipe.model_json_schema()),
        ("X06", "Lightbox diffuser panel", "lightbox", "Grayscale backlit image panel with a bounded thick perimeter. Enclosure and lighting hardware are separate.", ImageRecipe.model_json_schema()),
        ("X07", "Layered filament relief", "layered_relief", "Brightness-quantized relief with real 3MF material assignments on discrete height layers.", ImageRecipe.model_json_schema()),
        ("X13", "Multicolor logo", "multicolor_logo", "Raster logo plaque with bounded nearest-palette color regions and closed 3MF mesh shells.", ImageRecipe.model_json_schema()),
        ("P31", "Instant cookie cutter maker", "svg", "Bounded concave or nested SVG contours with tapered cutter walls.", cutter_schema),
        ("P21", "D&D Dice Tray", "dice_tray", "A dimensioned dice tray with one to four rows and columns of closed wells, optional shallow brick/rune/panel/chevron/scale/wave/rivet outer-wall relief or a bounded local theme description, and an optional licensed-font label in a single spacious compartment. Theme descriptions use a finite deterministic vocabulary; no AI inference is used.", DiceTray.model_json_schema()),
        ("X12", "Stencil", "stencil", "Up to 16 closed polygon/path contours extruded to STL or 3MF; nested contours become through-holes and nested islands follow even-odd fill.", svg_schema),
        ("T54", "3D line-art maker", "line_art", "Raster PNG/JPEG or editable SVG source to checked closed STL/3MF stencil geometry, a fused single-body keychain loop, a raised line-art plaque, or a mirrored hand stamp with an integrated handle. Keychain and stamp line art must meet the minimum feature width; the stamp head and handle fuse into one body.", line_art_schema),
        ("X02", "Keychain", "keychain", "Rectangular blank with an offset attachment hole.", Keychain.model_json_schema()),
        ("X03", "Nameplate", "nameplate", "Embossed text using a selectable licensed bundled font.", Nameplate.model_json_schema()),
        ("T28", "Font to 3D", "text", "Create a dimensioned text relief from the selectable licensed bundled font catalog; provenance and license are reported.", TextMesh.model_json_schema()),
        ("X04", "Multicolor wall sign", "multicolor_sign", "Raised lettering with separate 3MF facet-material assignments; use a compatible multicolor slicer.", MulticolorSign.model_json_schema()),
        ("X05", "Coaster", "coaster", "Circular body with a shallow raised rim.", Coaster.model_json_schema()),
        ("X09", "Trophy", "trophy", "Dimensioned cup with optional fused side handles and raised inscription plaque; recessed engraving and strength acceptance remain open.", Trophy.model_json_schema()),
        ("X10", "Dimension-driven spacer", "spacer", "Dimensioned spacer or flanged bushing, with bounded SVG profiles for one to four matched circular bores.", Spacer.model_json_schema()),
        ("X11", "Gridfinity organizer", "gridfinity", "42 mm pitch, per-cell mating feet, 6.5 × 2.4 mm magnet recesses and optional 4.4 mm stacking lip; configurable 0.1–0.5 mm per-side XY clearance (0.25 mm nominal). Physical fit is unverified.", GridfinityBin.model_json_schema()),
        ("X14", "Phone stand", "phone_stand", "Dimensioned stand with a device slot.", PhoneStand.model_json_schema()),
        ("X15", "Decorative insert", "decorative_insert", "Patterned insert with per-side clearance.", DecorativeInsert.model_json_schema()),
    ]
    return [{"id":id, "name":name, "version":1, "editor":editor, "description":description,
             "parameter_schema":schema} for id,name,editor,description,schema in presets]
