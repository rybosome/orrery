"""Prepare standard Orrery materials from a full sphere. Keep originals separate."""

import argparse
import json
from pathlib import Path

import numpy as np
from PIL import Image

Image.MAX_IMAGE_PIXELS = 1024**3
p = argparse.ArgumentParser()
p.add_argument("src", type=Path)
p.add_argument("dst", type=Path)
p.add_argument("width", type=int)
p.add_argument("--jpeg-normal", action="store_true")
p.add_argument("--quality", type=int, default=94)
a = p.parse_args()
a.dst.mkdir(parents=True, exist_ok=True)
w = a.width
record = {"width": w, "height": w // 2, "normal_scale": 1.7, "roughness": 1, "phase": 53}


def load(k):
    with Image.open(a.src / (k + ".png")) as im:
        assert im.width == 2 * im.height and im.width >= w
        return im.resize((w, w // 2), Image.Resampling.LANCZOS)


load("albedo").save(
    a.dst / "albedo.jpg", quality=a.quality, subsampling=0, optimize=True, progressive=True
)
rough = np.asarray(load("roughness"))
Image.fromarray(((rough.astype("u2") + 2) // 4 * 4).clip(0, 255).astype("u1")).save(
    a.dst / "roughness.png", compress_level=7
)
normal = np.array(load("normal"))


def unit(n):
    x = n.astype("f") - 127.5
    return x / np.sqrt((x * x).sum(axis=2, keepdims=True))


for r in range(0, w // 2, 128):
    normal[r : r + 128] = (128 + 127.499 * unit(normal[r : r + 128])).astype("u1")
file = a.dst / ("normal.jpg" if a.jpeg_normal else "normal.png")
if a.jpeg_normal:
    Image.fromarray(normal).save(file, quality=97, subsampling=0, optimize=True)
else:
    Image.fromarray(normal).save(file, compress_level=6)
stored = np.asarray(Image.open(file))
x = unit(normal[::3, ::3])
y = unit(stored[::3, ::3])
angle = np.rad2deg(np.arccos((x * y).sum(axis=2).clip(-1, 1)))
record.update(
    normal=file.name,
    normal_error_degrees_median_p95_p99=np.percentile(angle, [50, 95, 99]).tolist(),
    bytes={p.name: p.stat().st_size for p in a.dst.glob("*") if p.suffix in (".jpg", ".png")},
)
print(record, flush=True)
(a.dst / "material.json").write_text(json.dumps(record, indent=2))
