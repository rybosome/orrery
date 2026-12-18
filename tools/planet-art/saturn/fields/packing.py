"""Runtime packing experiment. Deterministic positions at master texel centers, no viewport filtering."""

import argparse
import json
import time
from pathlib import Path
from statistics import median

import numpy as np
from bake import W, pack
from PIL import Image


def convert(a):
    return np.where(a < 0.04045, a / 12.92, ((a + 0.055) / 1.055) ** 2.4) * 1.2


def tone(rgb):
    a = np.clip(rgb, 0.0, 1.0)
    return np.where(a < 0.0031308, a * 12.92, 1.055 * a ** (1 / 2.4) - 0.055) * 255.0


def shade(p, a, mu, s):
    # Version 01 continuum model. This is an error transfer proxy, no postprocessing.
    r, g, b = np.split(a, 3, -1)
    path = 1 / np.sqrt(0.015 + mu**2) + 1 / np.sqrt(0.015 + s**2)
    h = 1 - np.exp(-0.066 * (1 + 0.4 * (g - 0.5)) * max(0, path - 2.1))
    f = (
        (s ** (0.83 - 0.08 * (r - 0.5) + 0.04 * (b - 0.5)))
        * (0.10 + 0.90 * mu) ** 0.158
        * (0.84 + 0.16 * 0.766)
        * 1.185
    )
    z = p + (0.065 + 0.045 * (b - 0.5)) * (1 - (1 - r) ** (1 + 0.035 * (path - 2)) - r)
    src = (p @ np.array([0.2126, 0.7152, 0.0722], "f"))[..., None] * np.array(
        [0.82, 0.96, 1.16], "f"
    )
    return tone(f * (z * (1 - h) + src * h))


def err(x, y):
    t = x - y
    return {
        "rms": round(float(np.sqrt(np.mean(t**2))), 5),
        "p99": round(float(np.quantile(abs(t), 0.99)), 5),
        "peak": round(float(np.max(abs(t))), 5),
    }


def sample(a, y, x, kind):
    f = a.shape[1] / W
    u = (x + 0.5) * f - 0.5
    v = np.clip((y + 0.5) * f - 0.5, 0, a.shape[0] - 1)
    i = np.floor(u).astype(int)
    j = v.astype(int)
    x0 = i % a.shape[1]
    x1 = (i + 1) % a.shape[1]
    y0 = j
    y1 = (j + 1).clip(0, a.shape[0] - 1)
    fx = (u - i)[..., None].astype("f")
    fy = (v - j)[..., None].astype("f")
    lut = np.arange(256, dtype="f") / 255.0
    if kind == "color":
        lut = convert(lut)

    def row(r):
        return lut[a[r, x0]] * (1 - fx) + lut[a[r, x1]] * fx

    return row(y0) * (1 - fy) + row(y1) * fy


def test(out):
    folder = out / "packing"
    folder.mkdir(exist_ok=True)
    r = np.random.default_rng(6331)
    y = r.integers(0, W // 2, size=250_000)
    x = r.integers(0, W, size=len(y))

    def master(kind):
        a = np.memmap(out / f"work/{kind}.raw", "<u2", "r", shape=(W // 2, W, 3))
        v = a[y, x].astype("f") / 65535.0
        return convert(v) if kind == "color" else v

    p, o = master("color"), master("optics")
    views = [(1, 0.9), (0.23, 0.6), (0.72, 0.12)]
    refs = [shade(p, o, *pose) for pose in views]
    result = {}
    for kind, choices in [
        (
            "color",
            [
                (2048, 96),
                (4096, 94),
                (4096, 97),
                (4096, 98),
                (4096, 99),
                (4096, 0),
                (8192, 94),
                (8192, 97),
                (8192, 99),
            ],
        ),
        ("optics", [(1024, 91), (2048, 88), (2048, 93), (4096, 93), (4096, 0), (8192, 93)]),
    ]:
        for w, q in choices:
            file = folder / (f"{kind}-{w}-{q}.jpg" if q else f"{kind}-{w}.png")
            pack(out / f"work/{kind}.raw", kind, W, w, file, q)
            speeds = []
            for _ in range(4):
                t = time.perf_counter()
                with Image.open(file) as im:
                    im.load()
                    speeds.append(1000 * (time.perf_counter() - t))
                    arr = np.array(im)
            cur = sample(arr, y, x, kind)
            c, f = (cur, o) if kind == "color" else (p, cur)
            record = {
                "bytes": file.stat().st_size,
                "decodeMsPillowMedian": round(median(speeds), 2),
                "mipRGBA8MiB": round(w * w / 2 * 4 * 4 / 3 / 2**20, 2),
                "dataUnits": err(cur, p if kind == "color" else o),
            }
            for label, pose, ref in zip(["near", "limb", "lowSun"], views, refs):
                record[label] = err(shade(c, f, *pose), ref)
            print(
                file.name,
                record["bytes"],
                record["decodeMsPillowMedian"],
                record["near"],
                record["lowSun"],
                flush=True,
            )
            result[file.name] = record
            (folder / "metrics.json").write_text(json.dumps(result, indent=2) + "\n")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("output", type=Path)
    test(parser.parse_args().output)
