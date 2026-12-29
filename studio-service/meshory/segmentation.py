"""Split binary STL into exact-edge parts or angle-bounded geometric regions."""

import hashlib
import json
import math
import struct
from zipfile import ZipFile, ZipInfo, ZIP_DEFLATED

from .mesh import Cancelled
from .mesh_edit import MAX_EDIT_TRIANGLES, normal


def split_stl(source, destination, progress, cancelled, segmentation_angle_degrees=None,
              *, source_format="stl", source_sha256=None, source_conversion=None):
    """Write deterministic STL parts, optionally separating sharp geometric creases.

    An omitted angle retains exact shared-edge connectivity. With an angle, adjacent
    facets join only when their winding-corrected plane angle is at most the limit.
    This creates geometric regions and makes no semantic-label claim.
    """
    if source_format not in ("stl", "obj", "ply"):
        raise ValueError("Segmentation source format is unsupported")
    if source_format == "stl" and source_conversion is not None:
        raise ValueError("STL segmentation cannot declare a format conversion")
    if source_format != "stl" and (source_conversion is None or source_sha256 is None):
        raise ValueError("Converted segmentation inputs require source lineage")
    if segmentation_angle_degrees is not None and (
            isinstance(segmentation_angle_degrees, bool) or
            not isinstance(segmentation_angle_degrees, (int, float)) or
            not math.isfinite(segmentation_angle_degrees) or
            not 1 <= segmentation_angle_degrees <= 90):
        raise ValueError("Geometric region angle must be between 1 and 90 degrees")
    records, points, normals = [], [], []
    source_digest = hashlib.sha256()
    with source.open("rb") as stream:
        header = stream.read(84)
        source_digest.update(header)
        if len(header) != 84:
            raise ValueError("Expected a binary STL")
        count = struct.unpack_from("<I",header,80)[0]
        if not 0 < count <= MAX_EDIT_TRIANGLES or source.stat().st_size != 84 + count*50:
            raise ValueError("Segmentation supports up to 50,000 complete binary STL triangles")
        for i in range(count):
            if i % 1024 == 0:
                if cancelled():
                    raise Cancelled()
                progress(0.25*i/count)
            raw = stream.read(50)
            source_digest.update(raw)
            record = struct.unpack("<12fH",raw)
            if not all(math.isfinite(v) for v in record[:12]):
                raise ValueError("STL contains non-finite coordinates")
            triangle = tuple(tuple(record[3+3*j:6+3*j]) for j in range(3))
            normals.append(normal(triangle))
            records.append(raw)
            points.append(triangle)

    parents = list(range(count))
    def root(i):
        while parents[i] != i:
            parents[i] = parents[parents[i]]
            i = parents[i]
        return i

    edges = {}
    for i, triangle in enumerate(points):
        if i % 1024 == 0:
            if cancelled():
                raise Cancelled()
            progress(0.25+0.4*i/count)
        for a,b in ((triangle[0],triangle[1]),(triangle[1],triangle[2]),(triangle[2],triangle[0])):
            edge = tuple(sorted((a,b)))
            orientation = 1 if (a,b) == edge else -1
            if edge in edges:
                previous, previous_orientation = edges[edge]
                if segmentation_angle_degrees is None:
                    parents[root(i)] = root(previous)
                else:
                    dot = math.fsum(normals[previous][axis] * normals[i][axis]
                                    for axis in range(3))
                    if orientation == previous_orientation:
                        dot = -dot
                    angle = math.degrees(math.acos(max(-1.0, min(1.0, dot))))
                    if angle <= segmentation_angle_degrees + 1e-9:
                        parents[root(i)] = root(previous)
            else:
                edges[edge] = (i, orientation)
    groups = {}
    for i in range(count):
        groups.setdefault(root(i), []).append(i)
    parts = sorted(groups.values(), key=lambda group:group[0])
    if len(parts) > 128:
        raise ValueError("Segmentation produced more than 128 parts")
    manifest = []
    created = False
    try:
        with ZipFile(destination,"x",compression=ZIP_DEFLATED) as package:
            created = True
            for index,part in enumerate(parts):
                if cancelled():
                    raise Cancelled()
                name = f"part-{index+1:03d}.stl"
                data = b"Meshory segment".ljust(80,b"\0") + struct.pack("<I",len(part)) + b"".join(records[i] for i in part)
                info = ZipInfo(name,(2000,1,1,0,0,0))
                info.compress_type = ZIP_DEFLATED
                package.writestr(info,data)
                bounds = [[min(points[i][j][axis] for i in part for j in range(3)),
                           max(points[i][j][axis] for i in part for j in range(3))] for axis in range(3)]
                manifest.append({"file":name,"triangles":len(part),"sha256":hashlib.sha256(data).hexdigest(),"bounds":bounds})
                progress(0.65+0.34*(index+1)/len(parts))
            info = ZipInfo("manifest.json",(2000,1,1,0,0,0))
            info.compress_type = ZIP_DEFLATED
            mode = "shared_exact_edge" if segmentation_angle_degrees is None else "crease_angle_regions"
            package.writestr(info,json.dumps({"version":1,"connectivity":mode,
                                             "segmentation_mode":mode,
                                             "segmentation_angle_degrees":segmentation_angle_degrees,
                                             "source_format":source_format,
                                             "source_sha256":source_sha256 or source_digest.hexdigest(),
                                             "source_geometry_sha256":source_digest.hexdigest(),
                                             "source_conversion":source_conversion,
                                             "source_triangles":count,
                                             "output_triangles":sum(part["triangles"] for part in manifest),
                                             "parts":manifest},
                                             sort_keys=True,separators=(",",":")))
    except BaseException:
        if created:
            destination.unlink(missing_ok=True)
        raise
    progress(1)
    return {"format":"zip","parts":len(parts),"triangles":count,
            "segmentation_mode":mode,"segmentation_angle_degrees":segmentation_angle_degrees,
            "source_format":source_format,
            "source_conversion":source_conversion,
            "source_sha256":source_sha256 or source_digest.hexdigest()}
