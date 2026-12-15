"""Core 3MF assembly with two closed, stacked material solids."""

from pathlib import Path
import math
import struct
from xml.etree import ElementTree as ET
from zipfile import ZIP_DEFLATED, ZipFile, ZipInfo

from .mesh import Cancelled
from .mesh_edit import normal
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


def stl_to_3mf(source: Path, destination: Path, progress, cancelled):
    """Package a closed binary STL as a single millimeter 3MF mesh."""
    vertices, lookup, faces, edges, seen = [], {}, [], {}, set()
    with source.open("rb") as stream:
        header = stream.read(84)
        if len(header) != 84:
            raise ValueError("Expected a binary STL")
        count = struct.unpack_from("<I",header,80)[0]
        if not 0 < count <= 100_000 or source.stat().st_size != 84 + count*50:
            raise ValueError("3MF conversion supports up to 100,000 binary STL triangles")
        for i in range(count):
            if i % 1024 == 0:
                if cancelled():
                    raise Cancelled()
                progress(0.5*i/count)
            record = struct.unpack("<12fH",stream.read(50))
            if not all(math.isfinite(v) for v in record[:12]):
                raise ValueError("STL contains non-finite coordinates")
            face = []
            for j in range(3):
                point = tuple(record[3+3*j:6+3*j])
                if point not in lookup:
                    lookup[point] = len(vertices)
                    vertices.append(point)
                face.append(lookup[point])
            if len(set(face)) != 3:
                raise ValueError("STL contains a degenerate face")
            normal([vertices[v] for v in face])
            face_key = frozenset(face)
            if face_key in seen:
                raise ValueError("STL contains a duplicate face")
            seen.add(face_key)
            for a,b in ((face[0],face[1]),(face[1],face[2]),(face[2],face[0])):
                key = (min(a,b),max(a,b))
                number, winding = edges.get(key,(0,0))
                edges[key] = (number+1,winding+(1 if a < b else -1))
            faces.append(face)
    if any(count != 2 or winding != 0 for count,winding in edges.values()):
        raise ValueError("3MF export requires closed, consistently wound edges")
    with ZipFile(destination,"x",compression=ZIP_DEFLATED) as package:
        for name,data in (("[Content_Types].xml",CONTENT_TYPES),("_rels/.rels",RELATIONSHIPS)):
            info = ZipInfo(name,(2000,1,1,0,0,0)); info.compress_type = ZIP_DEFLATED
            package.writestr(info,data)
        info = ZipInfo("3D/3dmodel.model",(2000,1,1,0,0,0)); info.compress_type = ZIP_DEFLATED
        with package.open(info,"w") as stream:
            stream.write(f'<?xml version="1.0" encoding="UTF-8"?><model xmlns="{NS}" unit="millimeter" xml:lang="en-US"><resources><object id="1" type="model"><mesh><vertices>'.encode())
            for i,(x,y,z) in enumerate(vertices):
                if i % 1024 == 0 and cancelled():
                    raise Cancelled()
                stream.write(f'<vertex x="{x!r}" y="{y!r}" z="{z!r}"/>'.encode())
            stream.write(b"</vertices><triangles>")
            for i,(a,b,c) in enumerate(faces):
                if i % 1024 == 0:
                    if cancelled():
                        raise Cancelled()
                    progress(0.5+0.5*i/count)
                stream.write(f'<triangle v1="{a}" v2="{b}" v3="{c}"/>'.encode())
            stream.write(b'</triangles></mesh></object></resources><build><item objectid="1"/></build></model>')
    progress(1)
    return {"format":"3mf","units":"mm","triangles":len(faces)}
