"""Pack the continuous surfaces for Cycles and Three. Raw meters and masks survive."""

import json
import math
import sys
from pathlib import Path

import numpy as np
from PIL import Image

Image.MAX_IMAGE_PIXELS = 2**30
R = 4817
charts = {
    "maps": (0.0, 0.0, 0.0),
    "region": (-83.6, 0.3, 1500.0),
    "upper": (-80.6, 9.3, 500.0),
    "south": (-83.8, -10.1, 440.0),
}


def byte(a):
    return np.clip(np.rint(a), 0, 255).astype("uint8")


def png(path, a):
    Image.fromarray(a).save(path, compress_level=3)


def normals(a, w, h, chart, gain):
    lon, lat, span = charts[chart]
    out = np.empty((h, w, 3), np.uint8)
    du = (span or math.tau * R) / w
    if span:
        l, b = np.radians([lon, lat])
        origin = np.array([np.cos(l) * np.cos(b), np.sin(l) * np.cos(b), np.sin(b)], np.float32)
        east = np.array([-np.sin(l), np.cos(l), 0], np.float32)
        north = np.cross(origin, east)
        u = ((np.arange(w, dtype="f") + 0.5) / w - 0.5) * span / R
    # Compute every gradient in the same local east/north tangent frame.
    for row in range(0, h, 96):
        rows = np.arange(row, min(h, row + 96))
        center = a[row : row + len(rows)]
        prev = a[np.maximum(0, rows - 1)]
        after = a[np.minimum(h - 1, rows + 1)]
        gx = (np.roll(center, -1, 1) - np.roll(center, 1, 1)) / (2000 * du)
        gy = (prev - after) / (2000 * du)
        if span:
            gx[:, 0] = gx[:, 1]
            gx[:, -1] = gx[:, -2]
            v = ((0.5 - (rows.astype("f") + 0.5) / h) * span / R)[:, None]
            xx, yy, zz = [origin[i] + u * east[i] + v * north[i] for i in range(3)]
            r = np.sqrt(xx**2 + yy**2)
            k = np.sqrt(1 + u * u + v * v)
            grad = [
                k * ((east[i] - u * origin[i]) * gx + (north[i] - v * origin[i]) * gy)
                for i in range(3)
            ]
            gx = (-yy * grad[0] + xx * grad[1]) / r
            gy = (grad[2] * r - zz * (grad[0] * xx + grad[1] * yy) / r) / k
        else:
            gx /= np.sin(np.pi * (rows + 0.5) / h)[:, None]
        length = np.sqrt(1 + gain * gain * (gx * gx + gy * gy))
        out[rows] = byte(
            127.5 + 127.5 * np.stack([-gain * gx / length, -gain * gy / length, 1 / length], -1)
        )
    return out


# Adapted from the g bake. The extra layers retain screened frost, exposed wall and surviving plain.
def bake(root, chart, w, field):
    p = root / chart
    p.mkdir(exist_ok=True, parents=True)
    h = w // 2 if chart == "maps" else w
    a = np.memmap(field, "<f4", "r", shape=(h, w, 8))
    heights = np.array(a[:, :, 3])
    assert heights.min() > -8192 and heights.max() < 8192
    png(p / "height.png", np.rint((heights + 8192) * 65535 / 16384).astype("<u2"))
    png(p / "normal.png", normals(heights, w, h, chart, 4.0))
    png(p / "albedo.png", byte(a[:, :, :3]))
    png(p / "roughness.png", byte(a[:, :, 4] * 255))
    png(p / "layers.png", byte(a[:, :, 5:8] * 255))
    data = dict(
        size=[w, h],
        chart=charts[chart],
        gain=4.0,
        extrema=[float(heights.min()), float(heights.max())],
        height_m="16384*(code/65535-0.5)",
        normal="east north outward",
        layers="frost wall plain",
    )
    (p / "bake.json").write_text(json.dumps(data, indent=2) + "\n")
    print(chart, data, flush=True)


if __name__ == "__main__":
    bake(Path(sys.argv[1]), sys.argv[2], int(sys.argv[3]), Path(sys.argv[4]))
