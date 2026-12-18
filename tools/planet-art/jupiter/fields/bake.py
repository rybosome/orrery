"""Authoring build for Jupiter. See README.md for the OPAL input contract."""

import argparse
import json
import shutil
import struct
import subprocess
import sys
import time
import zlib
from pathlib import Path

import numpy as np
from PIL import Image

import atlas
import folds
import recover

source = Path(__file__).resolve().parent
style = json.loads((source / "weather.json").read_text())
circulation = json.loads((source / "circulation.json").read_text())
CEILING = style["limits"]["maxColor"]
positions = {
    "master": (8192, 4096, -180, 90, 360),
    "regions/wake": (4096, 2048, 40, -6, 48),
    "regions/hook": (4096, 2048, 48, -14, 12),
    "sketch-spot": (1080, 540, 40, -6, 48),
    "sketch-wake": (1080, 540, 46, -12, 16),
    "sketch-hook": (1080, 540, 52, -16, 4),
    "sketch-zone": (1080, 540, 140, 12, 48),
    "sketch-seam": (1080, 540, -180, 50, 48),
    "sketch-core": (960, 720, 64, -16, 18),
}


def clock():
    return round(time.perf_counter() - start, 2)


def prepare(dir, workers, observations):
    dir.mkdir(parents=True, exist_ok=True)
    exe = dir / "field"
    subprocess.run(
        [
            "clang++",
            "-O3",
            "-std=c++17",
            "-pthread",
            "-ffp-contract=off",
            "-Wall",
            str(source / "field.cpp"),
            "-o",
            str(exe),
        ],
        check=True,
    )
    with (dir / "controls.txt").open("w") as f:

        def put(*args):
            print(*args, file=f)

        g = style["gain"]
        put(
            style["seed"],
            g["measured_detail"],
            g["weather"],
            g["polar"],
            g["convection"],
            *style["limits"]["blendGraphicLatitudes"],
            g["eddy"],
            g["entrainment"],
            g["plumes"],
            style["samplesPerAxis"],
        )

        def emit(table):
            put(len(table))
            for row in table:
                put(*row)

        emit(style["jets"])
        emit(
            [
                [*a, *b, *jet["strength"]]
                for jet in style["envelope"]
                for a, b in zip(jet["knots"], jet["knots"][1:])
            ]
        )
        for table in ["cells", "north", "south"]:
            emit([x[1:] for x in style[table]])
        t = circulation
        scale = t["resolutionPerDegree"]
        n, m = scale * t["width"], scale * t["height"]
        put(scale, n, m, t["west"], t["north"], t["turns"], t["detail"], t["plumes"], t["seed"])
        for table in ["cells", "tufts"]:
            emit(t[table])
    recover.base(dir / "source", observations, style["gain"]["measured_detail"])
    folds.build(dir / "folds.f32")
    tracer = dir / "transport.f32"
    subprocess.run([str(exe), "--trace", str(dir / "controls.txt"), str(tracer), str(workers)], check=True)
    # Local eddies may redistribute pigment without changing the measured
    # broad color field. Subtract their integrated regional contribution.
    from scipy.ndimage import gaussian_filter

    a = np.memmap(tracer, dtype="<f4", mode="r+", shape=(m, n, 2))
    for band in a.transpose(2, 0, 1):
        band -= gaussian_filter(band, 0.41 * scale, mode="nearest")
    a.flush()
    del a
    print("preflight", clock(), flush=True)


def compute(dir, key, workers):
    w, h, west, north, size = positions[key]
    tmp = dir / "tmp.f32"
    subprocess.run(
        [
            str(dir / "field"),
            str(dir / "source/base.f32"),
            str(dir / "controls.txt"),
            str(tmp),
            *map(str, [w, h, west, north, size, workers]),
            str(dir / "folds.f32"),
            str(dir / "transport.f32"),
        ],
        check=True,
    )
    print(key, "sampled", clock(), flush=True)
    return np.memmap(tmp, dtype="<f4", mode="r", shape=(h, w, 6))


def srgb(x):
    return np.where(x < 0.0031308, 12.92 * x, 1.055 * x ** (1 / 2.4) - 0.055)


def display(x):
    return np.rint(255 * srgb(np.clip(x / CEILING, 0, 1))).astype("u1")


def png16(out, field, encoded):
    # Per-row Sub transform keeps streaming memory low and changes no bits.
    with out.open("wb") as f:

        def add(name, data):
            f.write(struct.pack(">I", len(data)) + name + data + struct.pack(">I", zlib.crc32(name + data)))

        h, w, _ = field.shape
        f.write(b"\x89PNG\r\n\x1a\n")
        add(b"IHDR", struct.pack(">IIBBBBB", w, h, 16, 2, 0, 0, 0))
        if encoded:
            add(b"sRGB", b"\x00")
        z = zlib.compressobj(2)
        for i in range(0, h, 32):
            rgb = field[i : i + 32]
            rgb = srgb(np.clip(rgb / CEILING, 0, 1)) if encoded else np.clip(rgb, 0, 1)
            raw = np.ascontiguousarray(np.rint(65535 * rgb).astype(">u2")).view("u1").reshape(len(rgb), -1)
            sub = np.empty((len(rgb), w * 6 + 1), "u1")
            sub[:, 0] = 1
            sub[:, 1:7] = raw[:, :6]
            sub[:, 7:] = raw[:, 6:] - raw[:, :-6]
            chunk = z.compress(sub.tobytes())
            if chunk:
                add(b"IDAT", chunk)
        add(b"IDAT", z.flush())
        add(b"IEND", b"")


def runtime(out, field, size):
    # Area averages in linear reflectance and linear proxy coordinates.
    h, w = field.shape[:2]
    step = w // size
    color = np.empty((h // step, size, 3), "u1")
    optics = np.empty_like(color)
    for i in range(0, h, 64):
        slab = field[i : i + 64]
        if step > 1:
            slab = slab.reshape(-1, step, size, step, 6).mean(axis=(1, 3))
        r = slice(i // step, (i + 64) // step)
        color[r] = display(slab[:, :, :3])
        optics[r] = np.rint(255 * np.clip(slab[:, :, 3:], 0, 1)).astype("u1")
    out.mkdir(exist_ok=True, parents=True)
    Image.fromarray(color).save(out / "color.jpg", quality=97, subsampling=0, optimize=True)
    if out.name not in ("hook", "wake"):
        Image.fromarray(optics).save(out / "optics.png", compress_level=2)
    quality = {256: 97, 2048: 96, 4096: 91, 8192: 91}
    Image.fromarray(optics).save(out / "optics.jpg", quality=quality[size], subsampling=0, optimize=True)
    rgb = np.asarray(Image.open(out / "color.jpg")).astype("f")
    delta = np.abs(rgb - color)
    return {
        "mae": float(delta.mean()),
        "rms": float(np.sqrt((delta * delta).mean())),
        "p95": float(np.percentile(delta, 95)),
    }


def stats(field):
    lo = np.full(6, 1e6)
    hi = -lo
    clips = np.zeros(6, "i8")
    bounds = np.array([CEILING] * 3 + [1] * 3, "f")
    for i in range(0, len(field), 128):
        flat = field[i : i + 128].reshape((-1, 6))
        assert np.isfinite(flat).all()
        clips += ((flat < 0) | (flat > bounds)).sum(axis=0)
        lo = np.minimum(lo, flat.min(axis=0))
        hi = np.maximum(hi, flat.max(axis=0))
    return {
        "min": lo.tolist(),
        "max": hi.tolist(),
        "clipped": clips.tolist(),
        "samples": int(np.prod(field.shape[:2])),
    }


def publish(out, key, field):
    path = out / key
    path.mkdir(exist_ok=True, parents=True)
    if key.startswith("sketch"):
        Image.fromarray(display(field[:, :, :3])).save(path / "color.png")
        Image.fromarray(np.uint8(np.clip(field[:, :, 3:] * 255, 0, 255))).save(path / "optics.png")
        return
    summary = {"window": positions[key], "field": stats(field)}
    if key == "master":
        for name, width in [("4k", 4096), ("2k", 2048), ("preview", 256), ("8k", 8192)]:
            summary[name] = runtime(out / name, field, width)
            print("saved", name, clock(), flush=True)
    else:
        summary["2k"] = runtime(path, field, 2048)
    png16(path / "color.png", field[:, :, :3], True)
    png16(path / "optics.png", field[:, :, 3:], False)
    (path / "measurement.json").write_text(json.dumps(summary, indent=2) + "\n")
    print("saved", key, clock(), flush=True)


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("out", type=Path)
    ap.add_argument(
        "--sets", nargs="+", choices=positions, default=["master", "regions/wake", "regions/hook"]
    )
    ap.add_argument("--observations", type=Path, required=True)
    ap.add_argument("--workers", type=int, default=6)
    args = ap.parse_args()
    if args.workers < 1:
        ap.error("workers must be positive")
    if sys.byteorder != "little":
        ap.error("the evaluator reads little-endian float32")
    out = args.out.resolve()
    if out.exists() and any(out.iterdir()):
        ap.error("choose an empty output directory for each pass")
    (out / "src").mkdir(parents=True)
    for name in ["weather.json", "filaments.json", "circulation.json"]:
        shutil.copyfile(source / name, out / "src" / name)
    start = time.perf_counter()
    bake = out / "build"
    prepare(bake, args.workers, args.observations.resolve())
    for key in args.sets:
        field = compute(bake, key, args.workers)
        publish(out, key, field)
        del field
        (bake / "tmp.f32").unlink()
    if {"regions/hook", "regions/wake"} <= set(args.sets):
        atlas.pack(out)
