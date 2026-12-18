"""Orrery export. Seam-aware resampling from The Cleft. Normals are linear."""

import hashlib
import json
import math
import sys
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

import numpy as np
from PIL import Image

Image.MAX_IMAGE_PIXELS = 1024**3


def load(path, width):
    """Use Lanczos over the seam as well as the interior. Clamp at the poles."""
    with Image.open(path) as im:
        w, h = im.size
        if w != 2 * h or width > w:
            raise ValueError(f"Need a 2:1 {path} at least {width} pixels across")
        if w == width:
            return im.copy()
        size = (width, width // 2)
        # The left and right bands correspond to exact integer source/destination
        # pixel boundaries for power-of-two and other integer scale factors. The
        # box also permits fractional scale factors without moving the meridian.
        pad = math.ceil(4 * w / width)
        wider = Image.new(im.mode, (w + 2 * pad, h))
        wider.paste(im, (pad, 0))
        wider.paste(im.crop((w - pad, 0, w, h)), (0, 0))
        wider.paste(im.crop((0, 0, pad, h)), (pad + w, 0))
    return wider.resize(size, Image.Resampling.LANCZOS, box=(pad, 0, pad + w, h))


def unit(data):
    xyz = data.astype(np.float32) - 127.5
    return xyz / np.linalg.norm(xyz, axis=-1, keepdims=True)


def fingerprint(path):
    with path.open("rb") as f:
        return hashlib.file_digest(f, "sha256").hexdigest()


src, dst = map(Path, sys.argv[1:3])
w, cloud = map(int, sys.argv[3:5])
dst.mkdir(exist_ok=True, parents=True)


def convert(name):
    is_patch = name.startswith("strait-")
    tag = name
    name = name.removeprefix("strait-")
    sky = name.startswith(("low", "high"))
    side = cloud if sky else w
    file = src / ("sky" if sky else "maps") / (name + ".png")
    if is_patch:
        side = int(sys.argv[5])
        file = (src / "sky" if sky else src) / "strait" / (name + ".png")
        with Image.open(file) as im:
            original = im.resize((side, side), Image.Resampling.LANCZOS)
    else:
        original = load(file, side)
    photo = name == "albedo" or "normal" in name
    target = dst / (tag + (".jpg" if photo else ".png"))
    if "normal" in name:
        pixels = np.array(original)
        for y in range(0, len(pixels), 100):
            d = unit(pixels[y : y + 100])
            pixels[y : y + 100] = (128 + d * 127.5).clip(0, 255).astype("u1")
        original = Image.fromarray(pixels)
    if photo:
        original.save(target, quality=95 if name == "albedo" else 96, optimize=True, subsampling=0)
    elif name in ["roughness", "low", "high"]:
        step = 4 if name == "roughness" else 3
        a = np.asarray(original)
        codes = ((a.astype("u2") + step // 2) // step * step).clip(0, 255).astype("u1")
        if name in ["low", "high"]:
            codes[:, :, 0] = a[:, :, 0]
            # Suppress useless chromatic entropy in fully transparent cells.
            codes[a[:, :, 0] == 0] = 0
        Image.fromarray(codes).save(target, compress_level=6)
    else:
        original.save(target, compress_level=5)
    with Image.open(target) as back:
        # Sample from every third row and column at final resolution.
        d = np.asarray(original)[::3, ::3].astype("f") - np.asarray(back)[::3, ::3].astype("f")
    return dict(
        file=target.name,
        width=side,
        height=side if is_patch else side // 2,
        sha256=fingerprint(target),
        bytes=target.stat().st_size,
        MAE=float(abs(d).mean()),
        P99=float(np.percentile(abs(d), 99)),
        rmse=float(np.mean(d * d) ** 0.5),
        color="sRGB" if name == "albedo" else "linear",
        gpu_rgba_mips=sum(
            max(1, side // (2**i)) * max(1, side // (2 ** (i + (0 if is_patch else 1)))) * 4
            for i in range(int(math.log2(side)) + 1)
        ),
    )


patch = []
if len(sys.argv) > 5 and int(sys.argv[5]):
    patch = ["strait-albedo", "strait-normal", "strait-water"]
    if (src / "sky/strait/high.png").exists():
        patch += ["strait-high", "strait-high-normal", "strait-low"]
with ThreadPoolExecutor(max_workers=2) as ex:
    records = list(
        ex.map(
            convert,
            ["albedo", "water", "roughness", "normal", "low", "high", "low-normal", "high-normal"] + patch,
        )
    )
summary = dict(
    phase=52,
    longitude=-51.516908,
    radius_km=5868,
    atlas_rotation=0,
    normal_source=4,
    maps=records,
    transfer=sum(r["bytes"] for r in records),
    gpu_rgba_mips=sum(r["gpu_rgba_mips"] for r in records),
)
(dst / "material.json").write_text(json.dumps(summary, indent=2) + "\n")
print(dst, summary["transfer"], summary["gpu_rgba_mips"])
