"""Reproject the approved V89b illustration at any of the benchmark camera poses."""

import hashlib
import json
from argparse import ArgumentParser
from pathlib import Path

import numpy as np
from drawing import bell, rad, smooth, study
from PIL import Image
from scipy.ndimage import gaussian_filter
from scipy.ndimage import map_coordinates as sample

root = Path(__file__).resolve().parent
catalog = root.parents[2] / "docs/planet-art/neptune/benchmark/V89b.json"
albedo = json.loads((root / "albedo.json").read_text())


# Perspective camera. The ellipse is ray-traced, including a rolled pole for the Sol control.
def project(X, Y, D, lat, roll, f, phase):
    a = lat * rad
    r = roll * rad
    s = np.sin(a)
    c = np.cos(a)
    i = X * np.cos(r) + Y * np.sin(r)
    j = Y * np.cos(r) - X * np.sin(r)
    xx, yy, zz = -c - j * s, i, -s + j * c
    A = xx**2 + yy**2 + (zz / f) ** 2
    B = -D * (xx * c + zz * s / f**2)
    C = D * D * (c * c + (s / f) ** 2) - 1
    delta = B * B - A * C
    ray = (B - np.sqrt(np.maximum(delta, 0))) / A
    px = D * c + ray * xx
    py = ray * yy
    pz = D * s + ray * zz
    nx, ny, nz = px, py, pz / f**2
    inv = 1 / np.sqrt(nx * nx + ny * ny + nz * nz)
    mu = (B - A * ray) * inv / np.sqrt(1 + i * i + j * j)
    sx = c * np.cos(40 * rad) + s * np.sin(40 * rad) * np.sin(r)
    sy = np.sin(40 * rad) * np.cos(r)
    sz = s * np.cos(40 * rad) - c * np.sin(40 * rad) * np.sin(r)
    mu0 = (nx * sx + ny * sy + nz * sz) * inv
    east = np.arctan2(py, px) / rad
    graphic = np.arcsin(np.clip(nz * inv, -1, 1)) / rad
    if phase != 40:
        # Oblique illumination for the additional polar and crescent checks.
        x, y, z = np.radians([lat, roll, phase])
        nx = np.cos(graphic * rad) * np.cos(east * rad)
        ny = np.cos(graphic * rad) * np.sin(east * rad)
        nz = np.sin(graphic * rad)
        along = nx * np.cos(x) + nz * np.sin(x)
        right = ny * np.cos(y) + (nx * np.sin(x) - nz * np.cos(x)) * np.sin(y)
        mu0 = along * np.cos(z) + right * np.sin(z)
    return east, graphic, mu, mu0, delta


def display(t):
    # Soft highlight rolloff. Then precondition once for the viewer's whole-frame curve.
    h = np.maximum(t - 0.86, 0)
    y = np.clip(t, 0, 0.86) + 0.132 * h / (0.132 + h)
    a = 2.51 - 2.43 * y
    b = 0.03 - 0.59 * y
    x = (np.sqrt(b * b + 0.56 * a * y) - b) / (3.0 * a)
    x *= 1.5
    return np.clip(x * (2.51 * x + 0.03) / (x * (2.43 * x + 0.59) + 0.14), 0, 1)


def paint(
    planet,
    field,
    phase,
    W=1120,
    H=1120,
    diam=1024,
    D=4.6,
    lat=-8,
    lon=-10,
    roll=0,
    dx=0,
    dy=0,
    ss=1,
    boost=1,
):
    scale = np.array(albedo[planet])
    f = 24341 / 24764 if planet != "uranus" else 24973 / 25559
    focal = 0.5 * diam * np.sqrt(D * D - 1 + (1 - f**2) * np.sin(lat * rad) ** 2)
    yy, xx = np.mgrid[0 : H * ss, 0 : W * ss].astype("f")
    x = (xx + 0.5 - W * ss * 0.5) / ss + dx
    y = (H * ss * 0.5 - yy - 0.5) / ss + dy
    a, b, mu, mu0, delta = project(x / focal, y / focal, D, lat, roll, f, phase)
    # Half-coverage transition at the geometric limb, softened by ~40 km.
    edge = np.sqrt(np.gradient(delta, axis=0) ** 2 + np.gradient(delta, axis=1) ** 2)
    cover = smooth(
        0.5
        + delta / (np.maximum(edge, 0.0000003) * np.hypot(1.25, 0.00165 * diam * ss))
    )
    sl = cover > 0
    mu = np.clip(mu[sl], 0, 1).astype("f")
    mu0 = mu0[sl].astype("f")
    # Approximate finite optical paths and attenuate deep contrast faster than the white clouds.
    lobe = np.sqrt(mu0**2 + 0.003)
    day = (mu0 + lobe) * 0.5 * smooth((mu0 + 0.07) / 0.125)
    path = 1 / np.sqrt(mu**2 + 0.004) + 1 / lobe - 2
    limb = np.exp(-0.155 * path)
    veil = np.exp(-0.102 * path)
    if field is not None:
        u = ((a[sl] + lon + 180) % 360) * field.shape[2] / 360
        v = (b[sl] + 90) * (field.shape[1] - 1) / 180
        residual = [sample(t, (v, u), order=1, mode="grid-wrap") for t in field]
    else:
        residual = [0] * 4
    # Matched disk light. Minnaert-inspired near opposition, regularized tangent and sunset.
    outpix = np.zeros((H * ss, W * ss, 3), dtype="f")
    for i, (k, swatch, w) in enumerate(
        zip([0.762, 0.81, 0.868], scale, [0.91, 0.485, 0.235])
    ):
        center = (2 * k + 1) / 2
        light = day**k * np.sqrt(0.035 + 0.965 * mu**2) ** (k - 1)
        light *= 1 - 0.43 * (1 - mu) ** 3
        light *= 1 - 0.63 * np.exp(-mu / 0.083)
        light += 0.0018 + 0.0065 * bell(mu0 / 0.061)
        y = light * float(swatch * center) * 1.015
        t = y * (1 + boost * (residual[i] * limb + residual[3] * w * veil))
        outpix[:, :, i][sl] = display(t) * cover[sl]
    if ss != 1:
        outpix = outpix.reshape(H, ss, W, ss, 3).mean(axis=(1, 3))
    # Apply small spatial diffusion in linear light and a fixed half-code dither.
    outpix = gaussian_filter(outpix, (0.43, 0.43, 0))
    encoded = np.where(
        outpix > 0.0031308, 1.055 * outpix ** (1 / 2.4) - 0.055, 12.92 * outpix
    )
    dither = np.random.default_rng(333).uniform(-0.49, 0.49, size=(H, W, 1))
    p = np.rint(encoded * 255 + dither).clip(0, 255).astype("uint8")
    return p


if __name__ == "__main__":
    parser = ArgumentParser(description=__doc__)
    parser.add_argument("out", type=Path)
    parser.add_argument(
        "views", nargs="*", help="Names from V89b.json, defaults to all"
    )
    args = parser.parse_args()
    args.out.mkdir(exist_ok=True, parents=True)
    views = json.loads(catalog.read_text())["views"]
    drawing = study()
    for key in args.views or views:
        v = views[key]
        planet = "uranus" if key == "uranus" else "neptune"
        data = paint(
            planet, None if planet == "uranus" else drawing, v["phase"], **v["camera"]
        )
        dest = args.out / (key + ".png")
        Image.fromarray(data).save(dest)
        assert hashlib.sha256(data.tobytes()).hexdigest() == v["rgb_sha256"], key
        assert hashlib.sha256(dest.read_bytes()).hexdigest() == v["sha256"], key
        print(key, flush=True)
