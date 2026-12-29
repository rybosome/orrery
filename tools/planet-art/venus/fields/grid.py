"""Reconstruct the v1 benchmark's 16-channel upper and lower optical proxies."""

import argparse
import hashlib
from pathlib import Path

import numpy as np
from astropy.io import fits
from scipy.ndimage import gaussian_filter as blur
from scipy.ndimage import shift

from observed import GRID_SHA256, ramp
from sources import acquire


def project(path):
    """Remove broad photometric variation before drawing any visible structure."""
    table = fits.getdata(path, 1)
    lon, lat, radiance, incidence, emission, _, _ = [table[key] for key in table.names]
    x = (lon * 8).astype(int)
    y = ((90 - lat) * 8).astype(int)
    if len(np.unique(x + 2880 * y)) != len(x):
        raise ValueError("Duplicate coordinates")
    mu0 = np.cos(np.radians(incidence))
    mu = np.cos(np.radians(emission))

    # Approximate Minnaert law, Lee et al. 2017, doi:10.3847/1538-3881/aa78a5.
    ok = (mu0 > 0.25) & (mu > 0.25) & (radiance > 0)
    u = np.log(mu0[ok] * mu[ok])
    v = np.log(mu[ok] * radiance[ok])
    projected = np.cos(np.radians(lat[ok])) * mu[ok]
    robust = np.ones_like(projected)
    for _ in range(4):
        slope, intercept = np.polyfit(u, v, deg=1, w=np.sqrt(projected * robust))
        err = v - slope * u - intercept
        robust = np.minimum(1, 1.5 * np.median(abs(err)) / np.maximum(1e-9, abs(err)))
    value = (
        radiance
        * np.exp(-intercept)
        * np.maximum(mu, 0.06) ** (1 - slope)
        * np.maximum(mu0, 0.06) ** -slope
    )
    confidence = ramp((80 - incidence) / 17) * ramp((79 - emission) / 18)
    ratio = np.ones((1440, 2880), dtype=np.float32)
    weight = np.zeros_like(ratio)
    ratio[y, x] = value
    weight[y, x] = confidence
    return ratio, weight


def bands(path, reject_spike=False):
    ratio, w = project(path)
    val = (ratio - 1).clip(-0.31, 0.31)

    def low(scale):
        return blur(w * val, scale) / (blur(w, scale) + 1e-5)

    # Only in the working 283 nm field, fill one isolated negative spike.
    if reject_spike:
        y, x = np.ogrid[:1440, :2880]
        bad = (x - 1437) ** 2 + (y - 801) ** 2 < 25
        original = w.copy()
        w[bad] = 0
    fallback = blur(np.sum(w * val, axis=1), 11) / (blur(w.sum(1), 11) + 35)
    if reject_spike:
        val = np.where(bad, low(6), val)
        w = original
    return [w * low(s) + (1 - w) * fallback[:, None] for s in (0.34, 2.7, 14)], w


def base(folder):
    (a, b, c), w = bands(folder / "uvi_20161223_101445_365_l3b_v21.fit")
    second, w2 = bands(
        folder / "uvi_20161223_101110_283_l3b_v21.fit", reject_spike=True
    )
    # The earlier filter preceded the other by 214.478 s. Shift it 0.2° west.
    e, f, g = [shift(v, (0, -1.6), order=1, mode="wrap") for v in second]
    broad = c * 0.80 + g * 0.2
    mid = 0.8 * (b - c) + 0.2 * (f - g)
    fine = 0.84 * (a - b) + 0.16 * (e - f) + 0.41 * (a - blur(a, 1.42))
    contrast = (a - e) * 0.48 + (b - f) * 0.52
    cover = blur((e - g) * 2.8 + (a - c) * 1.5, 0.8)
    soft = blur(cover, 1.8)
    return np.stack((broad, mid, fine, contrast, cover, soft, w, w2), axis=-1).astype(
        "<f4"
    )


def accents(grid):
    """Keep the observed northern strands and the return under them."""
    v, m, _, d, _, _, w, w2 = np.moveaxis(grid[:, :, :8], -1, 0)
    lat, lon = np.ogrid[:1440, :2880]
    lon = (lon + 0.5) / 8
    lat = 90 - (lat + 0.5) / 8
    x = lon - 216
    center = 51.1 - 0.138 * x - 0.00083 * x * x
    north = (
        ramp((14 - abs(lat - center)) / 10.5)
        * ramp((lon - 159) / 24)
        * ramp((289 - lon) / 24)
        * np.minimum(w, w2)
    )

    def smooth(a, sy, sx):
        return blur(a, (sy * 8, sx * 8), mode=("nearest", "wrap"))

    carrier = smooth(d, 0.28, 0.55)
    trough = carrier - smooth(d, 4.4, 4.4)
    band = (0.63 * trough + 0.37 * np.minimum(0, carrier)) * north
    focus = ramp((34 - abs(lon - 224)) / 19) * ramp((28 - abs(lat - 15)) / 17) * w
    crease = focus * (smooth(v + m, 0.20, 0.2) - smooth(v + m, 1.25, 1.25))
    for i, a in enumerate((north, band, focus, crease)):
        grid[:, :, 8 + i] = a


def fork(grid):
    """Resolve the hollow in the upper bank and its narrower broken edge."""
    area = np.s_[8 * (90 - 45) : 8 * (90 + 20), 8 * 185 : 8 * 266]
    v, m, _, d, cover, soft, w, w2 = np.moveaxis(grid[area][:, :, :8], -1, 0)

    def smooth(a, s):
        return blur(a, (s * 8, s * 8 / np.cos(np.deg2rad(13))))

    r, c = np.ogrid[area]
    northward = 90 - (r + 0.5) / 8 - 13.3
    eastward = ((c + 0.5) / 8 - 225.5) * np.cos(np.deg2rad(13))
    along = 0.86 * eastward - 0.51 * northward
    across = 0.51 * eastward + 0.86 * northward
    window = ramp((1 - (along / 19) ** 2 - (across / 11) ** 2) / 0.78) * np.minimum(
        w, w2
    )
    residual = 0.76 * (v + m) + 0.24 * (v + m - 0.2 * d)
    turn = smooth(residual, 0.38) - smooth(residual, 2.35)
    narrow = smooth(residual, 0.14) - smooth(residual, 0.63)
    underlap = smooth(0.62 * soft + 0.38 * cover, 0.26)
    for i, a in enumerate((window, turn, narrow, underlap)):
        grid[area + (12 + i,)] = a


def build(folder):
    acquire(folder)
    grid = np.zeros((1440, 2880, 16), dtype="<f4")
    grid[:, :, :8] = base(folder)
    accents(grid)
    fork(grid)
    digest = hashlib.sha256(grid).hexdigest()
    if digest != GRID_SHA256:
        raise ValueError(f"v1 source mismatch: {digest}")
    return grid


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("folder", type=Path)
    parser.add_argument("output", type=Path)
    args = parser.parse_args()
    source = build(args.folder)
    with args.output.open("xb") as f:
        source.tofile(f)
    print("Verified source", GRID_SHA256)
