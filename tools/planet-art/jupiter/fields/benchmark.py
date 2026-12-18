"""Reproduce and verify the B3 approval plates from five original OPAL bands."""

import argparse
import json
from pathlib import Path

import numpy as np
from PIL import Image
from scipy.ndimage import gaussian_filter, map_coordinates

from fetch import OPAL, sha256
from recover import W, Y, bound, controls, core_delta, data, manifest

benchmark = json.loads(Path(__file__).with_name("benchmark.json").read_text())


def srgb(rgb):
    x = np.clip(rgb, 0, 1)
    return np.rint(255 * np.where(x < 0.0031308, 12.92 * x, 1.055 * x ** (1 / 2.4) - 0.055)).astype(np.uint8)


def measurement(obs):
    bands = OPAL["matrixFilters"]
    k = np.array([manifest["2019a-" + b + ".fits"]["k"] for b in bands], "f")
    a = np.stack([data(obs, b) for b in bands], axis=2)
    # Preserve the observed chromatic centroid as the landmark in this study.
    i = 742
    red = np.maximum(0, a[1040:1210, i - 110 : i + 110, 3] - a[1040:1210, i - 110 : i + 110, 1] - 0.21) ** 2
    _, uu = np.average(np.indices(red.shape).reshape(2, -1), weights=red.ravel(), axis=1)
    meridian = (360 - (i - 110 + uu + 0.5) / 10) % 360
    rgb = a @ W
    luma = rgb @ Y
    # A modest tonal expansion centered on Jovian mid cloud. Luminance gain depends only on the field in angular coordinates.
    fine = gaussian_filter(luma, 0.98, mode=("nearest", "wrap"))
    large = gaussian_filter(luma, 21, mode=("nearest", "wrap"))
    relative = (np.maximum(luma, 0.06) / 0.77) ** 0.54
    detail = (fine - large) * 1.04 + (luma - fine) * 0.39
    gain = np.clip(relative + detail / np.maximum(luma, 0.15), 0.58, 1.16)

    return a, k, gain, meridian


aspectPolar = 66854 / 71492
# Coordinates in equatorial radii. Observer (0,0,D), +x projected east, +y north.
D = benchmark["distanceA"]
phase = np.deg2rad(benchmark["phase"])
off = 14.0


def geometry(x, y, west):
    dx = x / np.sqrt(D * D - 1)
    dy = y / np.sqrt(D * D - 1)
    A = 1 + dx * dx + (dy / aspectPolar) ** 2
    disc = D * D - A * (D * D - 1)
    t = (D - np.sqrt(np.maximum(0, disc))) / A
    px = dx * t
    py = dy * t
    pz = D - t
    # Ellipsoid gradient gives planetographic latitude for the OPAL lookup.
    N = np.stack([px, py / (aspectPolar**2), pz], axis=-1)
    N /= np.linalg.norm(N, axis=-1, keepdims=True)
    lat = np.rad2deg(np.arcsin(N[:, :, 1]))
    dlon = np.rad2deg(np.arctan2(px, pz))
    ij = np.stack([899.5 - lat * 10, ((dlon - west) * 10 - 0.5) % 3600])
    mu0 = N[:, :, 0] * np.sin(phase) + N[:, :, 2] * np.cos(phase)
    mu = (N[:, :, 2] - dx * N[:, :, 0] - dy * N[:, :, 1]) / np.sqrt(1 + dx * dx + dy * dy)
    return ij, mu0, mu, disc >= 0


def station(src, k, gain, cues, west, settings):
    nx, ny, ss, x0, y0, width = settings
    frame = np.zeros((ny, nx, 3), "f")
    for b in range(0, ny, 72):
        e = min(b + 72, ny)
        j, i = np.mgrid[b * ss : e * ss, : nx * ss].astype("f")
        step = width / nx
        ij, mu0, mu, disk = geometry(
            x0 + ((i + 0.5) / ss - nx / 2) * step, y0 - ((j + 0.5) / ss - ny / 2) * step, west
        )

        def sample(field, ij=ij):
            return map_coordinates(field, ij, order=1, mode="grid-wrap")

        spec = np.stack([sample(field) for field in np.moveaxis(src, 2, 0)], axis=2)
        assert (spec[disk] > 0).all()
        direct = np.maximum(mu0[:, :, None], 0) ** k * np.maximum(mu[:, :, None], 0.06) ** (k - 1)
        rgb = (spec * direct) @ W
        rgb[~disk] = 0
        gray = (rgb @ Y)[:, :, None]
        treatment = (gray + 1.32 * (rgb - gray)) * sample(gain)[:, :, None]
        treatment *= np.array([1.0, 0.973, 1.015], "f")
        local = ij - np.array([z.start for z in bound], "f")[:, None, None]
        pigment, edges = [
            map_coordinates(q, local, order=1, mode="constant")[:, :, None] for q in np.moveaxis(cues, 2, 0)
        ]
        red = treatment * (1 + pigment * core_delta)

        frame[b:e] = (red * (1 + edges)).reshape(e - b, ss, nx, ss, 3).mean(axis=(1, 3))
    return frame


def render(obs, out):
    src, k, gain, meridian = measurement(obs)
    west = meridian + off
    if abs(west - benchmark["centralMeridianW"]) > 1e-8:
        raise ValueError("Unexpected red-spot centroid")
    cues = controls(src)
    if any((out / name).exists() for name in benchmark["hashes"]):
        raise FileExistsError(
            f"Choose a new destination for the benchmark images, found existing files in {out}"
        )
    out.mkdir(exist_ok=True, parents=True)
    for key, settings in benchmark["stations"].items():
        frame = station(src, k, gain, cues, west, settings)
        plates = {key: frame}
        if key == "thumb":
            plates["gray"] = frame @ Y
        for view, plane in plates.items():
            path = out / f"B3-{view}.png"
            Image.fromarray(srgb(plane * benchmark["exposure"])).save(path)
    errors = []
    for name, expected in benchmark["hashes"].items():
        digest = sha256(out / name)
        print(digest, name)
        if digest != expected:
            errors.append(name)
    if errors:
        raise SystemExit("B3 byte mismatch for " + ", ".join(errors))


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("out", type=Path)
    parser.add_argument("--observations", type=Path, required=True)
    args = parser.parse_args()
    render(args.observations, args.out)
