"""Prepare the portable Cycles atlas. Keep metric height in its 16-bit encoding."""

import json
import shutil
import sys
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

import numpy as np
from PIL import Image

Image.MAX_IMAGE_PIXELS = 1024**3
src, dst = map(Path, sys.argv[1:3])
dst.mkdir(parents=True, exist_ok=True)
shutil.copyfile(src / "controls.json", dst / "controls.json")
for name, side in [
    ("maps", 8192),
    ("strait", 3072),
    ("south", 2048),
    ("summits", 4096),
    ("pinch", 4096),
    ("sky", 8192),
    ("sky/strait", 3072),
]:
    sky = name.startswith("sky")
    directory = dst / name
    directory.mkdir(parents=True, exist_ok=True)
    header = "weather.json" if sky else "bake.json"
    info = json.loads((src / name / header).read_text())
    width = info["width"]
    h = side * info["height"] // width
    info["pitch_km" if sky else "km_step"] *= width / side
    info.update(width=side, height=h, source_width=width)
    (directory / header).write_text(json.dumps(info, indent=2) + "\n")

    def prepare(channel):
        source = src / name / (channel + ".png")
        target = directory / source.name
        if width == side:
            shutil.copyfile(source, target)
            return
        with Image.open(source) as im:
            if channel == "height":
                im = im.convert("F")
            data = im.resize(
                (side, h), Image.Resampling.BOX if width % side == 0 else Image.Resampling.BILINEAR
            )
        if channel == "height":
            data = Image.fromarray(np.rint(np.asarray(data)).astype("uint16"))
        if "normal" in channel:
            pixels = np.array(data)
            for y in range(0, len(pixels), 80):
                vec = pixels[y : y + 80].astype("f") - 127.5
                pixels[y : y + 80] = (
                    (128 + 127.5 * vec / np.linalg.norm(vec, axis=-1, keepdims=True))
                    .clip(0, 255)
                    .astype("u1")
                )
            data = Image.fromarray(pixels)
        data.save(target, compress_level=2)

    print(name, side, flush=True)
    with ThreadPoolExecutor(max_workers=2) as pool:
        list(
            pool.map(
                prepare,
                ["low", "low-normal", "high", "high-normal"]
                if sky
                else ["albedo", "ice", "water", "roughness", "height", "normal"],
            )
        )
