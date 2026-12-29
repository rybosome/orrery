"""Build an unlit, registered weather master and the three paired PNG tiers."""

import hashlib
import json
import platform
import time
from argparse import ArgumentParser
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

import numpy as np
import PIL
import scipy
from drawing import study
from PIL import Image
from scipy.ndimage import map_coordinates as lookup
from scipy.ndimage import spline_filter

src = Path(__file__).resolve().parent
spec = json.loads((src / "portrait.json").read_text())
W = spec["width"]
H = W // 2


def sha(path):
    with path.open("rb") as f:
        return hashlib.file_digest(f, "sha256").hexdigest()


def save(path, m):
    path.write_text(json.dumps(m, indent=2, ensure_ascii=False) + "\n")


def blend(t):
    t = np.clip(t, 0, 1)
    return (3 - 2 * t) * t * t


def wrap(x):
    return (x + 180) % 360 - 180


def g(t):
    return np.exp(-0.5 * t * t)


def basis():
    # Retain the approved phase relations, gaps and faint color residuals in float.
    a = study(spec["samples_per_degree"])
    for i in range(4):
        a[i] = spline_filter(a[i], order=3, mode="grid-wrap")
    return a


# Jet-like motion in arbitrary transport units, slowing and changing sign toward
# the poles. These are drawing controls, not retrieved wind velocities.
def parcel(x, y):
    cap = blend((88 - np.abs(y)) / 17)
    jet = (-1.24 * g(y / 25) + 0.64 * g((np.abs(y) - 56) / 14)) * cap
    dx = jet * 1.72 + 0 * x
    dy = np.zeros_like(dx)
    # Streamlines around both tilted anticyclonic ovals. Scale by the
    # angular radii of each system to follow the outer pressure contours.
    for X, Y, a, b, tilt, speed in [
        (0, -22, 16.3, 7.15, 0.122, 0.094),
        (173, -54, 11.8, 3.85, -0.025, 0.069),
    ]:
        u = wrap(x - X) / a
        v = (y - Y - tilt * u * a) / b
        s = speed * np.exp(-0.75 * (u * u + v * v))
        dx += a * v * s
        dy += (-b * u + tilt * a * v) * s
    return dx * spec["flow"], dy * spec["flow"], cap


def generate(fields):
    print("Preparing the V89b control drawing", flush=True)
    ref = basis()
    master = np.lib.format.open_memmap(
        fields / "weather.npy", mode="w+", dtype="<f4", shape=(H, W, 8)
    )
    east = (np.arange(W, dtype="f")[None, :] + 0.5) * 360 / W - 180
    x = wrap(east - spec["storm_meridian_E"])
    # Longitudinal lattice spacing is rounded to an integer number per turn.
    # Wrap every level, including the small-scale deformation of the filaments.
    rng = np.random.default_rng(spec["seed"])
    lattices = []
    for sx, sy in [
        (5.1, 1.35),
        (1.32, 0.30),
        (0.44, 0.133),
        (0.195, 0.090),
        (0.124, 0.092),
        (2.45, 0.139),
    ]:
        lattices.append(
            rng.standard_normal((round(180 / sy) + 1, round(360 / sx)), dtype="f")
        )

    def noise(i, u, v):
        a = lattices[i]
        return (
            lookup(
                a,
                [(v + 90) * ((len(a) - 1) / 180), (u + 180) * (a.shape[1] / 360)],
                order=3,
                prefilter=False,
                mode="grid-wrap",
            )
            * 2.07
        )

    def stripe(j):
        y = 90 - (np.arange(j, min(j + 96, H), dtype="f")[:, None] + 0.5) * 180 / H
        u, v, cap = parcel(x, y)
        X = x - u
        Y = y - v
        slow = noise(0, X, Y)
        warp = noise(1, X + 0.22 * slow, Y + 0.081 * slow)
        U = X + 0.35 * slow + 0.085 * warp
        V = Y + 0.083 * slow + 0.035 * warp
        fray = noise(2, U, V)
        silk = noise(3, U + 0.046 * warp, V + 0.025 * fray)
        grain = noise(4, U, V)
        thread = noise(5, U, V + 0.022 * silk)
        S = spec["samples_per_degree"]
        # Preserve major contours. Distort only the upper ribbon at sub-cloud scales.
        xx = (x + 180) * S
        yy = (y + 90) * S
        pos = [np.broadcast_to(yy, slow.shape), np.broadcast_to(xx, slow.shape)]

        def at(f, coords=pos):
            return lookup(f, coords, mode="grid-wrap", order=3, prefilter=False)

        # Author finer, sheared veils within the disturbed southern jet.
        shear = g((y + 27) / 9) * g(wrap(x) / 32) + 0.55 * g((y + 54) / 6) * g(
            wrap(x - 173) / 22
        )
        fibers = (
            (0.0027 * thread + 0.0026 * fray + 0.0021 * silk + 0.001 * grain)
            * cap
            * (0.78 + 1.18 * shear)
            * spec["jet_texture"]
        )
        band = master[j : j + len(y)]
        for i, k in enumerate([1.15, 1.0, 0.83]):
            band[:, :, i] = at(ref[i]) + fibers * k
        # End the zonal fluctuations continuously before the pole.
        poles = blend((np.abs(y) - 81) / 8)
        if np.any(poles):
            m = band[:, :, :3]
            m[:] = m + (m.mean(axis=1, keepdims=True) - m) * poles[..., None]
        sh = spec["breakup"] * cap
        q = at(
            ref[3],
            [
                yy + S * sh * (0.025 * fray + 0.018 * silk + 0.009 * grain),
                xx + S * sh * (0.047 * warp + 0.022 * fray),
            ],
        )
        flecks = np.maximum(0, q)
        breakup = 0.090 * fray + 0.074 * silk + 0.037 * grain + 0.061 * thread
        weight = blend((np.abs(x) - 100) / 30)
        light = flecks * spec["cirrus"] * (1 + (spec["quiet_strength"] - 1) * weight)
        light *= np.maximum(0.24, 1 + sh * breakup)
        # Continuous height proxy follows the bright, wind-stretched cloud crowns.
        coverage = 1 - np.exp(-light * 2.4)
        height = np.clip(
            0.24 + 0.57 * coverage + 0.051 * warp + 0.052 * fray + 0.028 * silk,
            0.08,
            1.0,
        )
        height = height * cap + 0.24 * (1 - cap)
        haze = np.clip(
            0.50
            + 0.088 * g((y + 40) / 14)
            - 0.045 * g(y / 20)
            + (0.027 * slow + 0.025 * warp) * cap
            - 0.051 * coverage,
            0.15,
            0.85,
        )
        band[:, :, 3] = np.minimum(2.49, light)
        band[:, :, 4] = height * spec["height_scale_km"]
        band[:, :, 5] = haze
        band[:, :, 6] = u
        band[:, :, 7] = v

    with ThreadPoolExecutor(max_workers=3) as pool:
        for i, _ in enumerate(pool.map(stripe, range(0, H, 96))):
            if i % 10 == 0:
                print("Master row", 96 * i, flush=True)
    master.flush()
    return master


def transfer(t):
    x = np.clip(t, 0, 1)
    return np.where(x <= 0.0031308, 12.92 * x, 1.055 * x ** (1 / 2.4) - 0.055)


def pack(master, web, tier, w):
    enc = spec["encoding"]
    d = W // w
    h = w // 2
    color = np.empty((h, w, 3), dtype="uint8")
    optics = np.empty_like(color)
    # Average in linear space. No tone map, composited light, gamma or alpha on data.
    for j in range(0, h, 64):
        a = master[j * d : (j + 64) * d, :, :6]
        a = a.reshape(len(a) // d, d, w, d, 6).mean((1, 3))
        deep = (a[:, :, :3] + enc["offset"]) / enc["deep_span"]
        assert np.isfinite(a).all() and deep.min() >= 0 and deep.max() <= 1
        color[j : j + len(a)] = np.rint(255 * transfer(deep))
        a[:, :, 3] /= enc["cloud_span"]
        a[:, :, 4] /= spec["height_scale_km"]
        optics[j : j + len(a)] = np.rint(255 * a[:, :, 3:6])
    # R is never quantized again. Height is unused without cloud light.
    # 16-code height/haze steps are small relative to their slant coefficients.
    # Preserve v01's four-bit height code. The rounded top bin wraps to 0
    # in 11 texels of the full map. See audit.py and the release notes.
    optics[:, :, 1] = np.where(
        optics[:, :, 0] > 0, (np.rint(optics[:, :, 1] / 16) % 16) * 16, 64
    )
    optics[:, :, 2] = np.rint(optics[:, :, 2] / 16) * 16
    result = {}
    for name, data in [("color", color), ("optics", optics)]:
        dest = web / tier / f"{name}.png"
        dest.parent.mkdir(parents=True, exist_ok=True)
        Image.fromarray(data).save(dest, compress_level=6)
        assert np.array_equal(data, np.asarray(Image.open(dest)))
        result[dest.relative_to(web).as_posix()] = {
            "width": w,
            "height": h,
            "bytes": dest.stat().st_size,
            "sha256": sha(dest),
            "rgb": hashlib.sha256(data).hexdigest(),
            "range": [data.min((0, 1)).tolist(), data.max((0, 1)).tolist()],
        }
        print(dest.relative_to(web), dest.stat().st_size, flush=True)
    return result


if __name__ == "__main__":
    parser = ArgumentParser(description=__doc__)
    parser.add_argument(
        "out", type=Path, help="Fresh output directory outside the repository"
    )
    args = parser.parse_args()
    fields = args.out / "fields"
    web = args.out / "neptune-1989"
    fields.mkdir(parents=True, exist_ok=False)
    t = time.monotonic()
    widths = spec["export_widths"]
    if len(widths) != 3 or any(w <= 0 or w % 2 or W % w for w in widths):
        parser.error("Choose three even export widths that divide the master width")
    master = generate(fields)
    maps = {}
    tiers = ["preview", "medium", "full"]
    with ThreadPoolExecutor(max_workers=2) as pool:
        for m in pool.map(lambda tier, w: pack(master, web, tier, w), tiers, widths):
            maps.update(m)
    save(
        fields / "record.json",
        {
            "settings": spec,
            "encoding": "float32 HWC, west to east from -180, north to south, pixel centers, planetographic",
            "channels": [
                "deep_R",
                "deep_G",
                "deep_B",
                "cloudlight",
                "height_km_proxy",
                "haze",
                "flow_E_relative",
                "flow_N_relative",
            ],
            "master_sha256": sha(Path(master.filename)),
            "maps": maps,
            "source": {
                str(f.relative_to(src)): sha(f)
                for f in [
                    src / "weather.py",
                    src / "portrait.json",
                    src / "drawing.py",
                    src / "clouds.py",
                ]
            },
            "python": platform.python_version(),
            "numpy": np.__version__,
            "scipy": scipy.__version__,
            "pillow": PIL.__version__,
        },
    )
    print("seconds", time.monotonic() - t)
