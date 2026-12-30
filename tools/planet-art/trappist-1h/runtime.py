"""Three-channel export. Adapted from the wrap filter in Orrery d/runtime.py."""

import math

import numpy as np
from PIL import Image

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


def write(root, group, base):
    path = root / "web" / group
    path.mkdir(exist_ok=True, parents=True)
    for name in ["albedo", "normal", "roughness"]:
        w = base if name == "albedo" else base // 2
        im = filter_map(root / "maps" / (name + ".png"), w)
        if name == "albedo":
            # Constant material response curve for Orrery's warm scene light.
            a = np.arange(256.0)
            toe = np.clip((84.0 - a) / 25, 0, 1)
            high = np.clip((a - 96.0) / 50, 0, 1)
            lut = np.concatenate(
                [
                    np.clip(np.rint(v), 0, 255).astype("uint8")
                    for v in (
                        a + 9 * toe + 8 * high,
                        a + 7 + 12 * toe,
                        a + 10 + 12 * toe - 8 * high,
                    )
                ]
            )
            im = im.point(lut.tolist())
        if name == "normal":
            a = np.array(im)
            for i in range(0, len(a), 128):
                t = a[i : i + 128].astype("f") - 127.5
                a[i : i + 128] = np.rint(
                    127.5 + 127.5 * t / np.linalg.norm(t, axis=2, keepdims=True)
                )
            im = Image.fromarray(a)
        im.save(
            path / (name + ".jpg"),
            quality={"normal": 97, "roughness": 96, "albedo": 96}[name],
            subsampling=0,
            optimize=True,
        )
    print(path, sum(x.stat().st_size for x in path.iterdir()), flush=True)
