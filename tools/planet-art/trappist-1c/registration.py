"""Measure continuity of two overlapping gnomonic surveys across the feather zone."""

import argparse
import json
from pathlib import Path

import numpy as np
import tifffile
from PIL import Image

cli = argparse.ArgumentParser(description=__doc__)
cli.add_argument("build", type=Path)
base = cli.parse_args().build
kid, parent = base / "notch", base / "tile"


def reference(folder):
    data = json.loads((folder / "bake.json").read_text())
    a, b = np.deg2rad([data["tile_east"] - 90, data["tile_lat"]])
    up = np.array([np.cos(a) * np.cos(b), np.sin(a) * np.cos(b), np.sin(b)])
    east = np.array([-np.sin(a), np.cos(a), 0])
    return data["km_step"] / data["radius_km"], data["width"], np.array([east, np.cross(up, east), up])


step, w, basis = reference(kid)
s, n, other = reference(parent)
j, i = np.mgrid[0:w:6, 0:w:6]
x, y = i + 0.5 - w / 2, w / 2 - j - 0.5
bounds = np.maximum(abs(x), abs(y)) / w
dirs = np.stack([x * step, y * step, np.ones_like(x)], axis=2) @ basis @ other.T
u, v = dirs[:, :, 0] / dirs[:, :, 2] / s + n / 2 - 0.5, n / 2 - 0.5 - dirs[:, :, 1] / dirs[:, :, 2] / s
assert min(u.min(), v.min()) > 0 and max(u.max(), v.max()) < n - 1
assert (np.maximum(abs(u + 0.5 - n / 2), abs(v + 0.5 - n / 2)) / n).max() < 0.385
x0, y0 = u.astype(int), v.astype(int)
a, b = u - x0, v - y0


def difference(lo, hi):
    vals = (lo[y0, x0] * (1 - a) + lo[y0, x0 + 1] * a) * (1 - b) + (
        lo[y0 + 1, x0] * (1 - a) + lo[y0 + 1, x0 + 1] * a
    ) * b
    return vals, hi[j, i].astype(float)


def load(p):
    return tifffile.memmap(p / "elevation-km.tif", mode="r")


h, t = difference(load(parent), load(kid))


def gray(p):
    with Image.open(p / "albedo.png") as img:
        return np.asarray(img.convert("L"))


al, at = difference(gray(parent), gray(kid))
out = {}
for name, m in [("inner", bounds <= 0.385), ("feather", (bounds > 0.385) & (bounds < 0.495))]:
    corr = np.corrcoef(h[m], t[m])[0, 1]
    assert corr > 0.99
    out[name] = {
        "samples": int(m.sum()),
        "elevation_correlation": float(corr),
        "abs_height_delta_median_p95_p99_m": np.percentile(abs(h[m] - t[m]) * 1000, [50, 95, 99]).tolist(),
        "abs_luma_delta_median_p95_p99_codes": np.percentile(abs(al[m] - at[m]), [50, 95, 99]).tolist(),
    }
text = json.dumps(out, indent=2)
(base / "review/registration.json").write_text(text + "\n")
print(text)
