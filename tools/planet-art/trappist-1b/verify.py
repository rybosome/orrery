"""Independent checks on exported terrain and runtime maps. No post-processing."""

import argparse
import json
from pathlib import Path

import numpy as np
import tifffile
from PIL import Image

Image.MAX_IMAGE_PIXELS = 1024**3
ap = argparse.ArgumentParser()
ap.add_argument("folder", type=Path)
args = ap.parse_args()
base = args.folder
report = {}
for directory in ["maps", "tile", "crest"]:
    folder = base / directory
    meta = json.loads((folder / "bake.json").read_text())
    h = tifffile.memmap(folder / "elevation-km.tif", mode="r")
    assert h.dtype == np.float32 and h.shape == (meta["height"], meta["width"])
    assert np.isfinite(h).all() and np.max(np.abs(h)) < 20
    height = np.asarray(Image.open(folder / "height.png"))
    assert height.dtype == np.uint16
    km = height[::9, ::5].astype(float) * 40.0 / 65535.0 - 20.0
    err = np.max(abs(km - h[::9, ::5]))
    assert err < 0.00032, err
    del height
    normal = np.asarray(Image.open(folder / "normal.png"))[::11, ::11].astype(float) / 127.5 - 1
    assert np.abs(np.linalg.norm(normal, axis=2) - 1).max() < 0.008 and normal[:, :, 2].min() >= 0
    report[directory] = dict(meta, quantization_max_m=round(1000 * err, 5))
    if directory == "maps":
        k = 32
        strip = np.hstack([h[:, -k:], h[:, :k]])
        delta = np.abs(np.diff(strip, axis=1))
        report[directory]["across_seam_p99_km"] = float(np.percentile(delta[:, k - 1], 99))
        report[directory]["adjacent_p99_km"] = float(np.percentile(delta, 99))
        assert report[directory]["across_seam_p99_km"] < report[directory]["adjacent_p99_km"] * 1.5
        # Check direction of north/east tangent normals away from the poles
        step = meta["km_step"]
        ii = np.arange(len(h) // 4, 3 * len(h) // 4, 7)[:, None]
        jj = np.arange(1, h.shape[1] - 1, 13)[None, :]
        nx = (h[ii, jj - 1] - h[ii, jj + 1]) / (2 * step * np.cos(np.pi * ((ii + 0.5) / len(h) - 0.5)))
        ny = (h[ii + 1, jj] - h[ii - 1, jj]) / (2 * step)
        n = np.asarray(Image.open(folder / "normal.png"))[ii, jj].astype(float) / 127.5 - 1
        for i, slope in enumerate([nx, ny]):
            correlation = float(np.corrcoef((n[:, :, i] / n[:, :, 2]).ravel(), slope.ravel())[0, 1])
            assert correlation > 0.996
            report[directory]["slope_correlation_" + ("east", "north")[i]] = round(correlation, 6)
    for mask in [
        "crust",
        "ejecta",
        "fracture",
        "front",
        "flow-age",
        "young",
        "ring",
        "minerals",
        "roughness",
        "albedo",
    ]:
        with Image.open(folder / (mask + ".png")) as im:
            assert im.size == (meta["width"], meta["height"])
            im.verify()
for key, width in [("4k", 4096), ("8k", 8192)]:
    folder = base / "web" / key
    props = json.loads((folder / "material.json").read_text())
    assert (props["width"], props["height"]) == (width, width // 2)
    for fname in ("albedo.jpg", props["normal"], "roughness.png"):
        with Image.open(folder / fname) as i:
            assert i.size == (props["width"], props["height"])
            i.load()  # Decode every file, including the normal and roughness channels.
            if fname == "albedo.jpg":
                a = np.asarray(i)
                delta = abs(np.diff(np.hstack((a[:, -26:], a[:, :26])).astype("f"), axis=1))
                props["seam_99"] = float(np.percentile(delta[:, 25], 99))
                props["adjacent_99"] = float(np.percentile(delta, 99))
                assert props["seam_99"] < props["adjacent_99"] * 1.5
    report[folder.name] = props
(base / "checks.json").write_text(json.dumps(report, indent=2))
print(json.dumps(report["maps"], indent=2))
