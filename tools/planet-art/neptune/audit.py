"""Check the approved master, paired maps, registration and reconstruction."""

import hashlib
import json
from argparse import ArgumentParser
from pathlib import Path

import numpy as np
from PIL import Image

src = Path(__file__).resolve().parent
parser = ArgumentParser(description=__doc__)
parser.add_argument("out", type=Path, help="Output directory of weather.py")
out = parser.parse_args().out
rec = json.loads((src / "manifest.json").read_text())
shipped = src.parents[2] / "public/static/textures/planets/neptune-1989"
f = out / "fields/weather.npy"
with f.open("rb") as h:
    assert hashlib.file_digest(h, "sha256").hexdigest() == rec["master_sha256"], f
m = np.load(f, mmap_mode="r")
assert m.shape == (4096, 8192, 8) and m.dtype == np.dtype("<f4")
H, W, _ = m.shape


def lin(a):
    v = a.astype("f") / 255
    return np.where(v <= 0.04045, v / 12.92, ((v + 0.055) / 1.055) ** 2.4)


def stats(a):
    return {
        "mean": float(np.mean(a)),
        "p95": float(np.percentile(a, 95)),
        "p99": float(np.percentile(a, 99)),
        "peak": float(a.max()),
    }


r = {"landmarks": {}, "export": {}}
for name, e, n in [
    ("storm", 90, -22),
    ("small_oval", 263, -54),
    ("streak", 297.93, -30.44),
    ("fleck", 272.57, -41.24),
    ("streamer", 83.4, -29.1),
    ("isolated", 94.3, -37.8),
]:
    x = ((e + 180) % 360) * W / 360 - 0.5
    y = (90 - n) * H / 180 - 0.5
    j, i = round(y), round(x)
    grid = m[j - 9 : j + 10, i - 9 : i + 10]
    if name in ("storm", "small_oval"):
        assert grid[:, :, 1].mean() < -0.09
    else:
        assert grid[:, :, 3].max() > 0.2
    r["landmarks"][name] = {
        "east": e,
        "graphic": n,
        "uv": [(x + 0.5) / W, 1 - (y + 0.5) / H],
        "deep_mean": grid[:, :, :3].mean((0, 1)).tolist(),
        "peak_signal": float(grid[:, :, 3].max()),
        "peak_height_proxy_km": float(grid[:, :, 4].max()),
    }
# Pole checks are on the unlit signals, not a pole-facing photo with a terminator.
r["pole_spread"] = np.ptp(m[[0, -1]], axis=1).tolist()
assert np.max(r["pole_spread"]) < 0.00001
seam = np.abs(m[:, 0] - m[:, -1]).mean(0)
neighbors = np.abs(m[:, 1:16] - m[:, :15]).mean((0, 1))
r["seam"] = {"mean_abs_step": seam.tolist(), "mean_neighbor": neighbors.tolist()}
assert np.all(seam[:3] < neighbors[:3] * 1.25)
for file, info in rec["maps"].items():
    for folder in [shipped, out / "neptune-1989"]:
        p = folder / file
        with Image.open(p) as im:
            assert im.mode == "RGB" and im.size == (info["width"], info["height"]), p
            a = np.asarray(im)
        assert hashlib.sha256(a.tobytes()).hexdigest() == info["rgb"], (
            f"Decoded RGB mismatch in {p}"
        )
        assert hashlib.sha256(p.read_bytes()).hexdigest() == info["sha256"], (
            f"Encoded file mismatch in {p}"
        )
        assert p.stat().st_size == info["bytes"]
    # Independent spot checks of box averages in the original float master,
    # including both sides of the seam and both poles.
    h, w = a.shape[:2]
    d = W // w
    rng = np.random.default_rng(w)
    rows = rng.integers(0, h, 1050)
    cols = rng.integers(0, w, 1050)
    rows[:4] = [0, 0, h - 1, h - 1]
    cols[:4] = [0, w - 1, 0, w - 1]
    found = a[rows, cols]
    v = np.array(
        [
            m[y * d : (y + 1) * d, x * d : (x + 1) * d, :6].mean((0, 1))
            for x, y in zip(cols, rows)
        ]
    )
    if "color" in file:
        delta = np.abs(lin(found) * 0.68 - 0.36 - v[:, :3])
        assert delta.max() < 0.003
    else:
        delta = np.abs(found[:, 0] / 255 * 2.5 - v[:, 3])
        assert delta.max() < 0.005
        # Green and blue have an additional 16-code quantization step.
        top_bin = (a[:, :, 0] > 0) & (a[:, :, 1] == 0)
        assert top_bin.sum() == (11 if w == 4096 else 0)
        for y, x in np.argwhere(top_bin):
            height = m[y * d : (y + 1) * d, x * d : (x + 1) * d, 4].mean() / 60
            assert round(255 * height) >= 248
        active = (found[:, 0] > 0) & ~top_bin[rows, cols]
        assert np.all(found[found[:, 0] == 0, 1] == 64)
        assert np.all(np.abs(found[active, 1] / 255 - v[active, 4] / 60) < 0.034)
        assert np.all(np.abs(found[:, 2] / 255 - v[:, 5]) < 0.034)
    r["export"][file] = stats(delta)

(out / "weather-audit.json").write_text(json.dumps(r, indent=2) + "\n")
print("Verified master, both copies of six maps, six landmarks, seam and poles.")
