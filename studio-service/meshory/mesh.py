"""Bounded, deterministic binary STL processing. Inputs are never modified."""

import math
import struct
from collections.abc import Callable
from pathlib import Path

MAX_BYTES = 64 * 1024 * 1024
MAX_TRIANGLES = (MAX_BYTES - 84) // 50


class Cancelled(Exception):
    """Processing was cancelled at a safe boundary."""


def process_stl(
    source: Path,
    destination: Path | None,
    scale: float,
    translation: tuple[float, float, float],
    progress: Callable[[float], None],
    cancelled: Callable[[], bool],
) -> dict:
    size = source.stat().st_size
    if not 84 <= size <= MAX_BYTES:
        raise ValueError("STL size is outside the supported range")
    low = [math.inf] * 3
    high = [-math.inf] * 3
    degenerate = 0
    output = None
    try:
        with source.open("rb") as stream:
            header = stream.read(84)
            count = struct.unpack_from("<I", header, 80)[0]
            if not 0 < count <= MAX_TRIANGLES or 84 + count * 50 != size:
                raise ValueError("Expected a complete binary STL")
            if destination is not None:
                output = destination.open("xb")
                output.write(header)
            for index in range(count):
                if index % 1024 == 0:
                    if cancelled():
                        raise Cancelled()
                    progress(index / count)
                record = stream.read(50)
                if len(record) != 50:
                    raise ValueError("Truncated STL triangle")
                values = struct.unpack("<12fH", record)
                if not all(math.isfinite(v) for v in values[:12]):
                    raise ValueError("STL contains non-finite coordinates")
                points = [
                    tuple(values[3 + vertex * 3 + axis] * scale + translation[axis]
                          for axis in range(3))
                    for vertex in range(3)
                ]
                if any(not math.isfinite(v) or abs(v) > 1e30 for p in points for v in p):
                    raise ValueError("Transformed coordinates exceed supported bounds")
                for point in points:
                    for axis, value in enumerate(point):
                        low[axis] = min(low[axis], value)
                        high[axis] = max(high[axis], value)
                a = [points[1][i] - points[0][i] for i in range(3)]
                b = [points[2][i] - points[0][i] for i in range(3)]
                normal = (a[1]*b[2]-a[2]*b[1], a[2]*b[0]-a[0]*b[2], a[0]*b[1]-a[1]*b[0])
                length = math.hypot(*normal)
                if length == 0:
                    degenerate += 1
                    normal = (0.0, 0.0, 0.0)
                else:
                    normal = tuple(v / length for v in normal)
                if output is not None:
                    output.write(struct.pack("<12fH", *normal, *(v for p in points for v in p), values[12]))
            if cancelled():
                raise Cancelled()
            progress(1.0)
            return {"triangles": count, "degenerate_triangles": degenerate,
                    "bounds_min": low, "bounds_max": high}
    finally:
        if output is not None:
            output.close()
