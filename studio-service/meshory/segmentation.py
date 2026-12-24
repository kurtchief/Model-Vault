"""Split binary STL into edge-connected parts without changing triangles."""

import hashlib
import json
import math
import struct
from zipfile import ZipFile, ZipInfo, ZIP_DEFLATED

from .mesh import Cancelled
from .mesh_edit import MAX_EDIT_TRIANGLES, normal


def split_stl(source, destination, progress, cancelled):
    records, points = [], []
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
            normal(triangle)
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
            if edge in edges:
                parents[root(i)] = root(edges[edge])
            else:
                edges[edge] = i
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
            package.writestr(info,json.dumps({"version":1,"connectivity":"shared_exact_edge",
                                             "source_sha256":source_digest.hexdigest(),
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
            "source_sha256":source_digest.hexdigest()}
