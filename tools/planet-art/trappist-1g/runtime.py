"""Three-channel export. Adapted from the wrap filter in Orrery d/runtime.py."""

import json
import math
import shutil
import sys
from pathlib import Path

import numpy as np
from PIL import Image

from workspace import external

Image.MAX_IMAGE_PIXELS = 2**30


def filter_map(path, w):
    with Image.open(path) as image:
        width, h = image.size
        if width == w:
            return image.copy()
        assert width > w and width == 2 * h
        pad = math.ceil(4 * width / w)
        repeat = Image.new(image.mode, (width + 2 * pad, h))
        repeat.paste(image, (pad, 0))
        repeat.paste(image.crop((width - pad, 0, width, h)), (0, 0))
        repeat.paste(image.crop((0, 0, pad, h)), (width + pad, 0))
        return repeat.resize((w, w // 2), Image.Resampling.LANCZOS, box=(pad, 0, width + pad, h))


def write(root, w):
    path = root / "web" / f"{w // 1024}k"
    path.mkdir(parents=True, exist_ok=False)
    for name in ["albedo", "roughness", "normal"]:
        im = filter_map(root / "maps" / (name + ".png"), w)
        if name == "roughness":
            a = np.asarray(im)
            Image.fromarray((np.rint(a / 5) * 5).astype("u1")).save(path / "roughness.png", compress_level=7)
        else:
            if name == "normal":
                a = np.array(im)
                for i in range(0, len(a), 128):
                    t = a[i : i + 128].astype("f") - 127.5
                    a[i : i + 128] = np.rint(127.5 + 127.5 * t / np.linalg.norm(t, axis=2, keepdims=True))
                im = Image.fromarray(a)
            im.save(
                path / (name + ".jpg"), quality=95 if name == "albedo" else 97, subsampling=0, optimize=True
            )
    print(path, sum(x.stat().st_size for x in path.iterdir()), flush=True)


if __name__ == "__main__":
    root = external(Path(sys.argv[1]))
    for w in [4096, 2048, 8192]:
        if w <= json.loads((root / "maps/bake.json").read_text())["size"][0]:
            write(root, w)
    p = root / "web/mixed"
    p.mkdir()
    for name in ("albedo.jpg", "normal.jpg", "roughness.png"):
        source = "4k" if name != "roughness.png" else "2k"
        shutil.copyfile(root / "web" / source / name, p / name)
    lean = root / "web/lean"
    lean.mkdir()
    for name in ("albedo.jpg", "normal.jpg", "roughness.png"):
        source = "4k" if name == "albedo.jpg" else "2k"
        shutil.copyfile(root / "web" / source / name, lean / name)
