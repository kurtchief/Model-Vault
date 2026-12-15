"""Core 3MF assembly with two closed, stacked material solids."""

from pathlib import Path
from xml.etree import ElementTree as ET
from zipfile import ZIP_DEFLATED, ZipFile, ZipInfo

from .mesh import Cancelled
from .mesh_edit import normal
from .print_primitives import primitive_triangles

NS = "http://schemas.microsoft.com/3dmanufacturing/core/2015/02"
CONTENT_TYPES = b'''<?xml version="1.0" encoding="UTF-8"?>
<Types xmlns="http://schemas.openxmlformats.org/package/2006/content-types">
<Default Extension="rels" ContentType="application/vnd.openxmlformats-package.relationships+xml"/>
<Default Extension="model" ContentType="application/vnd.ms-package.3dmanufacturing-3dmodel+xml"/>
</Types>'''
RELATIONSHIPS = b'''<?xml version="1.0" encoding="UTF-8"?>
<Relationships xmlns="http://schemas.openxmlformats.org/package/2006/relationships">
<Relationship Target="/3D/3dmodel.model" Id="rel0" Type="http://schemas.microsoft.com/3dmanufacturing/2013/01/3dmodel"/>
</Relationships>'''


def create_material_3mf(recipe: dict, destination: Path, progress, cancelled):
    materials = recipe["materials"]
    base_height = recipe["height"] - materials["top_height"]
    model = ET.Element("model", {"xmlns": NS, "unit": "millimeter", "xml:lang": "en-US"})
    resources = ET.SubElement(model, "resources")
    palette = ET.SubElement(resources, "basematerials", {"id": "1"})
    for name, color in (("Base", materials["base_color"]), ("Top", materials["top_color"])):
        ET.SubElement(palette, "base", {"name": name, "displaycolor": color.upper() + "FF"})

    for layer, (height, offset) in enumerate(((base_height, 0), (materials["top_height"], base_height))):
        obj = ET.SubElement(resources, "object", {"id": str(layer + 2), "type": "model", "pid": "1", "pindex": str(layer)})
        mesh = ET.SubElement(obj, "mesh")
        vertices = ET.SubElement(mesh, "vertices")
        triangles = ET.SubElement(mesh, "triangles")
        indices = {}
        for i, points in enumerate(primitive_triangles({**recipe, "height": height})):
            if i % 64 == 0:
                if cancelled():
                    raise Cancelled()
                progress(0.4 * layer + 0.35 * min(i / 768, 1))
            moved = tuple((x, y, z + offset) for x, y, z in points)
            normal(moved)
            face = []
            for point in moved:
                if point not in indices:
                    indices[point] = len(indices)
                    ET.SubElement(vertices, "vertex", dict(zip(("x", "y", "z"), map(repr, point))))
                face.append(indices[point])
            ET.SubElement(triangles, "triangle", dict(zip(("v1", "v2", "v3"), map(str, face))))

    assembly = ET.SubElement(resources, "object", {"id": "4", "type": "model"})
    components = ET.SubElement(assembly, "components")
    for object_id in ("2", "3"):
        ET.SubElement(components, "component", {"objectid": object_id})
    ET.SubElement(ET.SubElement(model, "build"), "item", {"objectid": "4"})
    if cancelled():
        raise Cancelled()
    with ZipFile(destination, "x", compression=ZIP_DEFLATED) as package:
        # Fixed ZIP timestamps keep identical recipes reproducible.
        for name, data in (("[Content_Types].xml", CONTENT_TYPES), ("_rels/.rels", RELATIONSHIPS),
                           ("3D/3dmodel.model", ET.tostring(model, encoding="utf-8", xml_declaration=True))):
            entry = ZipInfo(name, (2000, 1, 1, 0, 0, 0))
            entry.compress_type = ZIP_DEFLATED
            package.writestr(entry, data)
    progress(1)
    return {"format": "3mf", "units": "mm", "material_layers": 2}
