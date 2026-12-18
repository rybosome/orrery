"""Independent diagnostic projections of linear pigment. Same camera angles as approved B2."""

import argparse
import json
from pathlib import Path

import numpy as np
from bake import W
from PIL import Image
from scipy.ndimage import gaussian_filter, map_coordinates

benchmark = Path(__file__).resolve().parents[4] / "docs/planet-art/saturn/benchmark/B2.json"


def vector(lon, lat):
    t, a = np.deg2rad([lon, lat])
    return np.array([np.cos(a) * np.cos(t), np.cos(a) * np.sin(t), np.sin(a)])


def rays(c):
    y, x = np.indices((c["height"], c["width"]), dtype=float)
    d = vector(c["lonE"], c["latCentric"])
    eye = c["distanceEquatorial"] * d
    right = vector(c["lonE"] + 90.0, 0.0)
    up = np.cross(d, right)
    rays = (
        (x + 0.5 - c["width"] / 2 + c["offsetX"])[..., None] * right
        + (c["height"] / 2 - y - 0.5 - c["offsetY"])[..., None] * up
        - d * c["focalPx"]
    )
    rays /= np.linalg.norm(rays, axis=-1, keepdims=True)
    shape = np.array([1.0, 1.0, 60268 / 54364])
    a = ((rays * shape) ** 2).sum(-1)
    b = (eye * rays * shape**2).sum(-1)
    disc = b * b - a * (np.sum((eye * shape) ** 2) - 1.0)
    t = (-b - np.sqrt(np.maximum(0.0, disc))) / a
    n = (eye + t[..., None] * rays) * shape**2
    n /= np.linalg.norm(n, axis=-1, keepdims=True)
    lon = np.rad2deg(np.arctan2(n[..., 1], n[..., 0]))
    lat = np.rad2deg(np.arcsin(n[..., 2]))
    sun = vector(c["sunLon"], c["sunLat"])
    s = (n * sun).sum(-1).clip(0, 1)
    return lon, lat, s, disc > 0


def mapsample(m, lon, lat):
    y = ((90 - lat) * m.shape[0] / 180.0 - 0.5).clip(0, m.shape[0] - 1)
    x = (180 + lon) * m.shape[1] / 360.0 - 0.5
    return (
        np.stack(
            [
                map_coordinates(m[..., i], [y, x], order=1, mode="grid-wrap", output="f")
                for i in range(3)
            ],
            axis=-1,
        )
        / 65535.0
    )


def img(a):
    return Image.fromarray(np.rint(np.clip(a, 0, 1) * 255.0).astype("u1"))


def visual(out):
    out = out.resolve()
    work = out / "work"
    dest = out / "review"
    dest.mkdir(exist_ok=True)
    m = np.memmap(work / "color.raw", mode="r", dtype="<u2", shape=(W // 2, W, 3))
    study = json.loads(benchmark.read_text())
    for name in ["clouds", "north", "pole"]:
        c = study["views"][name]
        lon, lat, s, valid = rays(c)
        p = ((mapsample(m, lon, lat) + 0.055) / 1.055) ** 2.4 * 1.2
        rgb = (p * s[..., None] * study["exposure"]) ** (1 / 2.4) * 1.055 - 0.055
        img(np.where(valid[..., None], rgb, 0.0)).save(dest / (name + "-lambert.png"))
    y, x = np.indices((720, 720))
    zoom = np.hypot(y - 359.5, x - 359.5) / 21.0
    north = np.rad2deg(np.arctan2(359.5 - y, x - 359.5))
    polar = mapsample(m, north, 90 - zoom)
    img(polar).save(dest / "polar.png")
    img(0.5 + 4.4 * (polar - np.mean(polar, axis=(0, 1)))).save(dest / "polar-x4.png")
    lon = np.arange(-960, 960) / 22.7555
    for lat, name in [(15, "amber"), (-35, "cells"), (-63, "wave"), (48, "jets")]:
        a = lat - np.arange(-300, 300) / 22.7555
        panel = mapsample(m, *np.meshgrid(lon, a))
        img(panel).save(dest / (name + ".png"))
        residual = (
            panel
            - gaussian_filter(panel.mean(-1), (25, 25))[..., None]
            - (panel - panel.mean(-1)[..., None])
        )
        img(0.5 + residual * 17.0).save(dest / (name + "-detail.png"))


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("output", type=Path)
    visual(parser.parse_args().output)
