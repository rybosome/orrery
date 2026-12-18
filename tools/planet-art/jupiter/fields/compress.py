"""Packing study. v03 transfer in linear light, no camera or phase curve."""

import json
import sys
from pathlib import Path

import numpy as np
from PIL import Image


def disk(color, p, f, angle):
    mu = np.float32(p)
    mu0 = np.float32(angle)
    path = 1 / np.sqrt(0.0016 + 0.9984 * mu * mu) + 1 / np.sqrt(0.0016 + 0.9984 * mu0 * mu0)
    cover = f[:, :, 0:1]
    tau = np.array([0.032, 0.043, 0.061], "f") * (0.4 + 1.15 * f[:, :, 1:2])
    source = np.minimum(np.array([0.70, 0.694, 0.69], "f"), color * 4)
    base = color + (color - source) * (np.exp(tau * 2.36) - 1)
    sep = np.minimum(0.08 + 0.11 * (0.82 - color) + 0.1 * (f[:, :, 2:] - 0.5), 0.65 * base)
    deep = base - cover * sep
    top = base + (1 - cover) * sep
    t = 1 - (1 - cover) ** (1 + 0.086 * (path - 2))
    trans = np.exp(-path * tau)
    diffuse = (1 - trans) * source
    angular = mu0 ** np.array([1, 0.98, 0.94], "f") * (1 / np.sqrt(0.0016 + 0.9984 * mu * mu)) ** np.array(
        [0, 0.02, 0.06], "f"
    )
    return 255 * np.clip(((deep * (1 - t) + top * t) * trans + diffuse) * angular * 0.855, 0, 1)


def write(infile, path, kind, level):
    c = Image.open(infile)
    opts = {"quality": level, "subsampling": 0, "optimize": True} if kind == "jpg" else {"compress_level": 6}
    c.save(path, **opts)


def read(p, width):
    im = Image.open(p)
    if im.width != width:
        im = im.resize((width, width // 2), Image.Resampling.BILINEAR)
    return np.asarray(im).astype("f") / 255


def error(ref, test):
    d = np.abs(test - ref)
    return [
        round(float(np.sqrt(np.mean(d * d))), 4),
        round(float(np.quantile(d, 0.99)), 4),
        round(float(d.max()), 4),
    ]


def study(root, out):
    out.mkdir(exist_ok=True, parents=True)
    color = read(root / "4k/color.jpg", 4096)
    color = 1.2 * ((color + 0.055) / 1.055) ** 2.4
    optics = root / "4k/optics.png"
    orig = read(optics, 4096)
    # Deterministic stratified sample, all longitudes and graphic latitudes.
    rng = np.random.default_rng(26)
    y, x = rng.integers(0, 2048, (2, 420, 561))
    x *= 2
    x += y % 2
    color = color[y, x]
    loc = orig[y, x]
    del orig
    labels = ["zenith", "limb", "lowSun"]
    views = [(1, 1), (0.12, 0.76), (0.8, 0.06)]
    ref = [disk(color, p, loc, q) for p, q in views]
    data = {}
    for w in ["4k", "2k"]:
        for level in [0, 96, 91, 85, 75]:
            name = w + (".png" if not level else f"-q{level}.jpg")
            base = root / w / "optics.png"
            path = base
            if level:
                path = out / name
                write(base, path, "jpg", level)
            c = read(path, 4096)[y, x]
            m = {
                "bytes": path.stat().st_size,
                "fields_rms": (np.sqrt(((c - loc) ** 2).mean(axis=(0, 1)))).tolist(),
            }
            for v, (p, q), label in zip(ref, views, labels):
                z = disk(color, p, c, q)
                m[label] = error(v, z)
            data[name] = m
            print(name, m["bytes"], m["zenith"], m["limb"], flush=True)
    (out / "metrics.json").write_text(json.dumps(data, indent=2) + "\n")


if __name__ == "__main__":
    study(Path(sys.argv[1]), Path(sys.argv[2]))
