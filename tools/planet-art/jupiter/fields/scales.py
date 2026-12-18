"""Unlit spatial calibration against the unmodified 2019 A B3 algebra."""

import json
import sys
from pathlib import Path

import numpy as np
from PIL import Image
from scipy.ndimage import gaussian_filter, median_filter

import audit
import recover

STATIONS = {
    "core": (69.0, 77.0, -24.8, -20.4),
    "wake": (46.0, 58.0, -18.9, -14.4),
    "hook": (51.0, 56.0, -18.2, -16.1),
    "white": (42.0, 57.0, -25.0, -21.0),
    "equator": (53.0, 74.0, -2.0, 2.0),
    "oval": (-175.0, -168.0, -36.0, -31.0),
    "temperate": (48.0, 56.0, 34.0, 46.0),
}


def original(obs):
    a = np.stack([recover.data(obs, t) for t in recover.NAMES], axis=2)
    c = a[:, :, :5] @ recover.W
    luma = c @ recover.Y
    blur = lambda z, w: gaussian_filter(z, w, mode=("nearest", "wrap"))
    fine = blur(luma, 0.98)
    large = blur(luma, 21)
    gain = np.clip(
        (np.maximum(luma, 0.06) / 0.77) ** 0.54
        + ((fine - large) * 1.04 + (luma - fine) * 0.39) / np.maximum(luma, 0.15),
        0.58,
        1.16,
    )
    b = (
        (luma[:, :, None] + 1.32 * (c - luma[:, :, None]))
        * gain[:, :, None]
        * np.array([1, 0.973, 1.015], "f")
    )
    controls = recover.controls(a)
    b[recover.bound] *= (1 + controls[:, :, :1] * recover.core_delta) * (1 + controls[:, :, 1:])
    recover.correct(a)
    lines = {}
    for i, band in enumerate(recover.NAMES):
        d = np.abs(np.roll(a[220:1580, :, i], -1, axis=1) - a[220:1580, :, i])
        med = np.median(d, axis=0)
        ratio = med / median_filter(med, 51, mode="wrap")
        lines[band] = {"column": int(ratio.argmax()), "peak": float(ratio.max())}
    return np.roll(b, 1800, axis=1), lines


def patch(plane, bounds=(69.0, 77.0, -24.8, -20.4), placement=(-180, 90, 360)):
    l, r, s, n = bounds
    yy, xx = np.mgrid[n:s:-0.025, l:r:0.025].astype("f")
    left, up, span = placement
    factor = plane.shape[1] / span
    return audit.sample(plane, (xx - left) * factor - 0.5, (up - yy) * factor - 0.5)


def metrics(a, ref):
    v = a @ recover.Y
    t = ref @ recover.Y
    smooth = lambda z, s: gaussian_filter(z, s * 40)
    band = lambda low, high: float((smooth(v, low) - smooth(v, high)).std())
    return {
        "meanColor": a.mean(axis=(0, 1)).tolist(),
        "delta": (a - ref).mean(axis=(0, 1)).tolist(),
        "rms": float(np.sqrt(((a - ref) ** 2).mean())),
        "bias": float((v - t).mean()),
        "morphologyCorrelation": float(np.corrcoef(smooth(v, 0.2).ravel(), smooth(t, 0.2).ravel())[0, 1]),
        "fine": band(0.05, 0.15),
        "middle": band(0.15, 0.45),
        "broad": band(0.45, 1.35),
    }


def review(root, obs):
    (root / "review").mkdir(exist_ok=True)
    ref, seam = original(obs)
    record = {"spectralSteps": seam, "stations": {}}
    regions = {"regions/wake": (40, -6, 48), "regions/hook": (48, -14, 12)}
    for key in ["B3", "2k", "4k", "8k", "master", "regions/wake", "regions/hook"]:
        if key == "B3":
            arr = ref
        elif key in ("master", "regions/wake", "regions/hook"):
            arr = audit.decode(root / key / "color.png")
        else:
            arr = np.asarray(Image.open(root / key / "color.jpg"))
        for target, bounds in STATIONS.items():
            l, r, s, n = bounds
            x, y, width = regions.get(key, (-180, 90, 360))
            if l < x or r > x + width or s < y - width / 2 or n > y:
                continue
            src = patch(ref, bounds)
            image = patch(arr, bounds, (x, y, width))
            if key != "B3":
                image = audit.linear(image.astype("f") / np.iinfo(image.dtype).max)
            record["stations"].setdefault(target, {})[key] = metrics(image, src)
        del arr
    (root / "review/scales.json").write_text(json.dumps(record, indent=2) + "\n")
    for name, v in record["stations"].items():
        a, b = v["B3"], v["master"]
        print(
            f"{name:10s}  ΔL {b['bias']:+.4f}  correlation {b['morphologyCorrelation']:.4f}  fine {a['fine']:.4f} → {b['fine']:.4f}  middle {a['middle']:.4f} → {b['middle']:.4f}"
        )


if __name__ == "__main__":
    review(Path(sys.argv[1]), Path(sys.argv[2]))
