"""Pack the continuous surfaces for Cycles and Three. Raw meters and masks survive."""

import json
import math
import os
import subprocess
from pathlib import Path

import numpy as np
from PIL import Image

from controls import save
from workspace import reserve

Image.MAX_IMAGE_PIXELS = 2**30
R = 6664
charts = {"maps": (0.0, 0.0, 0.0), "step": (-46.33, 5.397, 6100.0), "edge": (-47.3878, 6.0003, 1200.0)}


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
            grad = [k * ((east[i] - u * origin[i]) * gx + (north[i] - v * origin[i]) * gy) for i in range(3)]
            gx = (-yy * grad[0] + xx * grad[1]) / r
            gy = (grad[2] * r - zz * (grad[0] * xx + grad[1] * yy) / r) / k
        else:
            gx /= np.sin(np.pi * (rows + 0.5) / h)[:, None]
        length = np.sqrt(1 + gain * gain * (gx * gx + gy * gy))
        out[rows] = byte(127.5 + 127.5 * np.stack([-gain * gx / length, -gain * gy / length, 1 / length], -1))
    return out


def bake(path, w, chart, gain=10.0):
    h = w if chart != "maps" else w // 2
    a = np.memmap(path / "field.bin", "<f4", mode="r", shape=(h, w, 9))
    height = np.array(a[:, :, 3])
    if not (height.min() > -2048 and height.max() < 2048):
        raise ValueError([height.min(), height.max()])
    png(path / "height.png", np.rint((height + 2048) * (65535 / 4096)).astype("<u2"))
    png(path / "normal.png", normals(height, w, h, chart, gain))
    png(path / "albedo.png", byte(a[:, :, :3]))
    png(path / "roughness.png", byte(np.clip(a[:, :, 4], 0.32, 0.94) * 255))
    png(path / "events.png", byte(a[:, :, 5:9] * 255))
    data = {
        "size": [w, h],
        "chart": charts[chart],
        "gain": gain,
        "extrema": [float(height.min()), float(height.max())],
        "height_m": "4096*(code/65535-0.5)",
        "normal": "east north outward",
        "field": "<f4 r g b elevation_m roughness shear crush basalt cut",
    }
    (path / "bake.json").write_text(json.dumps(data, indent=2) + "\n")
    print(chart, data, flush=True)


if __name__ == "__main__":
    import argparse

    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("root", type=Path)
    p.add_argument("--controls", type=Path)
    p.add_argument("--sizes", nargs=3, default=[12288, 4096, 6144], type=int)
    p.add_argument("--threads", type=int, default=9)
    p.add_argument("--samples", choices=[1, 4], type=int, default=4)
    args = p.parse_args()
    if args.threads < 1 or any(w < 8 or w % 2 for w in args.sizes):
        p.error("Expected positive worker count and even dimensions of at least eight pixels")
    out = reserve(args.root)
    save(out / "controls.json", args.controls)
    subprocess.run(
        [
            os.getenv("CXX", "clang++"),
            "-std=c++17",
            "-ffp-contract=off",
            "-O3",
            str(Path(__file__).with_name("terrain.cpp")),
            "-o",
            str(out / "terrain"),
        ],
        check=True,
    )
    for name, w in zip(charts, args.sizes):
        target = out / name
        target.mkdir()
        subprocess.run(
            [
                str(out / "terrain"),
                str(out / "controls.txt"),
                str(target / "field.bin"),
                str(w),
                str(args.threads),
                *map(str, charts[name]),
                str(args.samples),
            ],
            check=True,
        )
        bake(target, w, name)
