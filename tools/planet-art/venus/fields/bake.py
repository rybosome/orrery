"""Bake v1 Venus atmosphere as two straight, linear RGB textures plus float masters."""

import argparse
import ctypes
import json
import subprocess
import tempfile
from hashlib import sha256
from pathlib import Path

import numpy as np
from PIL import Image
from scipy.ndimage import gaussian_filter, map_coordinates

from observed import observed, ramp

ROOT = Path(__file__).resolve().parent
SIZE = 4096


def infer():
    with tempfile.TemporaryDirectory() as scratch:
        lib = Path(scratch) / "circulation.so"
        subprocess.run(
            [
                "c++",
                "-std=c++17",
                "-O3",
                "-ffp-contract=off",
                "-shared",
                "-fPIC",
                str(ROOT / "circulation.cpp"),
                "-o",
                str(lib),
            ],
            check=True,
        )
        fn = ctypes.CDLL(str(lib)).circulation
        fn.argtypes = [ctypes.c_int, ctypes.c_int, ctypes.c_void_p]
        fn.restype = None
        result = np.empty((SIZE // 2, SIZE, 5), np.float32)
        fn(SIZE, SIZE // 2, result.ctypes.data)
    return np.moveaxis(result, -1, 0)


def expand(source):
    y = (np.arange(SIZE // 2, dtype="f") + 0.5) * 2880 / SIZE - 0.5
    x = (np.arange(SIZE, dtype="f") + 0.5) * 2880 / SIZE - 0.5
    coords = np.stack(np.broadcast_arrays(y[:, None], x[None, :]))
    return [map_coordinates(a, coords, order=3, mode="nearest") for a in source]


def assemble(source):
    red, green, blue, cover, soft, lower, confidence = expand(observed(source))
    tone, cool, veil, deep, micro = infer()
    support = ramp((confidence - 0.045) / 0.77)
    # Do not infer a second large structure across the central field. Only
    # deconvolve resolved wrinkles and introduce faint texture along active fronts.
    detail = green - gaussian_filter(green, 1.32)
    activity = ramp(gaussian_filter(abs(detail), 3.1) / 0.026)
    extra = (0.22 * detail + 0.011 * micro * activity) * support
    fields = (red, green, blue, cover, soft, lower)
    target = (
        0.981 + tone - 0.91 * cool,
        0.944 + tone,
        0.838 + tone + 1.21 * cool,
        veil,
        gaussian_filter(veil, 2.56, mode=("nearest", "wrap")),
        deep,
    )
    for i, (a, b) in enumerate(zip(fields, target)):
        a += (1 - support) * (b - a)
        if i < 3:
            a += extra
            # Smooth the shoulder of the rare bright residuals into the storage range.
            excess = np.maximum(a - 1.54, 0.0)
            a[:] = np.minimum(a, 1.54) + 0.06 * excess / (0.06 + excess)
        for row in (0, -1):
            a[row] = a[row].mean()
    return np.stack(fields, axis=-1), np.stack([confidence, support, activity])


def write_pair(data, out):
    report = {}
    web = out / "web"
    web.mkdir()
    for name, field, scale, bias in (
        ("weather", data[:, :, :3], 1 / 1.6, 0),
        ("optics", data[:, :, 3:], 0.8, 0.5),
    ):
        codes = field * scale + bias
        report[name] = {
            "minimum": field.min((0, 1)).tolist(),
            "maximum": field.max((0, 1)).tolist(),
            "clippedChannels": int(np.count_nonzero((codes < 0) | (codes > 1))),
            "tiers": {},
        }
        for suffix, step in [("", 1), ("-small", SIZE // 512)]:
            raw = (
                codes
                if step == 1
                else codes.reshape(256, step, 512, step, 3).mean((1, 3))
            )
            raw[[0, -1]] = raw[[0, -1]].mean(axis=1, keepdims=True)
            quant = np.uint8(np.rint(np.clip(raw, 0, 1) * 255))
            path = web / (name + suffix + ".png")
            Image.fromarray(quant).save(path, compress_level=6)
            assert np.array_equal(np.asarray(Image.open(path)), quant)
            report[name]["tiers"][str(quant.shape[1])] = {
                "file": path.name,
                "bytes": path.stat().st_size,
                "sha256": sha256(path.read_bytes()).hexdigest(),
                "pixelSHA256": sha256(quant.tobytes()).hexdigest(),
            }
    return report


def bake(source, out, compare=None):
    out.mkdir(parents=True, exist_ok=False)
    data, weights = assemble(source)
    for name, a in [("fields.npy", data), ("weights.npy", weights)]:
        assert np.isfinite(a).all()
        if compare is None:
            np.save(out / name, a)
        else:
            np.testing.assert_array_equal(a, np.load(compare / name, mmap_mode="r"))
            print("Matched", name, flush=True)
    report = write_pair(data, out)
    (out / "bake.json").write_text(json.dumps(report, indent=2) + "\n")
    print(json.dumps(report, indent=2))


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("source", type=Path, help="v1 fork.bin")
    parser.add_argument("output", type=Path)
    parser.add_argument(
        "--compare",
        type=Path,
        help="Compare to existing float masters in memory instead of storing a second copy",
    )
    args = parser.parse_args()
    bake(args.source, args.output, args.compare)
