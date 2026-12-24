"""Deterministic, image-derived PBR maps for local material preparation."""

import io
import json
import math
from zipfile import ZIP_DEFLATED, ZipFile, ZipInfo

from PIL import Image, ImageOps

from .mesh import Cancelled


def make_texture_package(image, destination, size, strength, progress, cancelled):
    if not 16 <= size <= 1024:
        raise ValueError("Texture size must be between 16 and 1024 pixels")
    color = ImageOps.fit(image.convert("RGB"), (size,size), method=Image.Resampling.LANCZOS)
    pixels = color.load()
    band = max(2, size // 8)
    # Blend opposing borders toward the same value, keeping the center unchanged.
    for vertical in (False, True):
        for distance in range(band):
            if cancelled():
                raise Cancelled()
            weight = (1-distance/(band-1)) * 0.5
            for axis in range(size):
                a = (axis,distance) if vertical else (distance,axis)
                b = (axis,size-1-distance) if vertical else (size-1-distance,axis)
                first, second = pixels[a], pixels[b]
                pixels[a] = tuple(round(x*(1-weight)+y*weight) for x,y in zip(first,second))
                pixels[b] = tuple(round(y*(1-weight)+x*weight) for x,y in zip(first,second))
        progress(0.15 if not vertical else 0.3)
    gray = color.convert("L")
    height = gray.load()
    normals = bytearray()
    roughness = bytearray()
    for y in range(size):
        if y % 32 == 0:
            if cancelled():
                raise Cancelled()
            progress(0.3 + 0.6*y/size)
        for x in range(size):
            nx = (height[(x-1)%size,y]-height[(x+1)%size,y]) * strength / 255
            ny = (height[x,(y+1)%size]-height[x,(y-1)%size]) * strength / 255
            length = math.sqrt(nx*nx + ny*ny + 1)
            normals.extend(round((v/length+1)*127.5) for v in (nx,ny,1))
            roughness.append(255-height[x,y])
    maps = {"color.png":color, "normal.png":Image.frombytes("RGB", (size,size), bytes(normals)),
            "roughness.png":Image.frombytes("L", (size,size), bytes(roughness))}
    with ZipFile(destination, "x", compression=ZIP_DEFLATED) as package:
        for name, image in maps.items():
            if cancelled():
                raise Cancelled()
            buffer = io.BytesIO()
            image.save(buffer, format="PNG")
            info = ZipInfo(name, (2000,1,1,0,0,0))
            info.compress_type = ZIP_DEFLATED
            package.writestr(info, buffer.getvalue())
        info = ZipInfo("manifest.json", (2000,1,1,0,0,0))
        info.compress_type = ZIP_DEFLATED
        package.writestr(info, json.dumps({"version":1, "size":size, "normal_strength":strength,
            "normal_convention":"OpenGL", "height_source":"color luminance",
            "roughness_source":"inverse luminance", "seam_method":"opposing border blend"}, sort_keys=True))
    progress(1)
    return {"format":"zip", "dimensions_px":[size,size], "maps":["color","normal","roughness"]}
