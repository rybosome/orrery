"""Quantization, alignment, joins, seam and delivered-material checks."""

import argparse
import json
from pathlib import Path

import numpy as np
from PIL import Image

from runtime import filter_map
from shadows import R, basis, interp


def q(a):
    return np.round(np.percentile(a, [50, 95, 99, 100]), 5).tolist()


def picture(path):
    with Image.open(path) as image:
        return np.array(image)


def surface(root):
    z = (picture(root / "maps/height.png").astype("f") / 65535 - 0.5) * 16384
    field = picture(root / "maps/albedo.png")[:, :, 1].astype("f")
    seams = {}
    for k, A in [("height_m", z), ("green", field)]:
        seams[k] = dict(wrap=q(abs(A[:, 0] - A[:, -1])), neighbors=q(abs(A[:, 1:10] - A[:, :9])))
    chart = root / "region"
    tile = (picture(chart / "height.png").astype("f") / 65535 - 0.5) * 16384
    cfg = json.loads((chart / "bake.json").read_text())
    l, b, span = cfg["chart"]
    width = len(tile)
    c, e, n = basis(*np.deg2rad([l, b]))
    edges = {}
    for j, name in enumerate(["N", "E", "S", "W"]):
        x, y = np.meshgrid(np.arange(width), np.arange(25, 466, 9))
        for _ in range(j):
            x, y = width - 1 - y, x
        u = ((x + 0.5) / width - 0.5) * span / R
        v = (0.5 - (y + 0.5) / width) * span / R
        a = c + u[..., None] * e + v[..., None] * n
        lon = np.arctan2(a[:, :, 1], a[:, :, 0])
        lat = np.arctan2(a[:, :, 2], np.hypot(a[:, :, 0], a[:, :, 1]))
        gx = (lon / (2 * np.pi) + 0.5) * z.shape[1] - 0.5
        gy = (0.5 - lat / np.pi) * z.shape[0] - 0.5
        dz = abs(interp(z, gx, gy) - tile[y, x])
        # Fifth-order smootherstep. Report the extra grade from the mix alone
        # in the projection plane, excluding each map's own slope.
        t = np.clip((np.maximum(np.abs(u), np.abs(v)) * R / span - 0.385) / 0.11, 0, 1)
        grade = dz * 0.001 * 30 * t * t * (1 - t) ** 2 / (0.11 * span)
        edges[name] = dict(
            mismatch_m=q(dz),
            mix_contribution_deg=q(np.degrees(np.arctan(grade))),
            blend_slope_bound_deg=round(
                float(np.degrees(np.arctan(dz.max() * 0.001 * 1.875 / (0.11 * span)))), 5
            ),
        )
    return dict(seam=seams, overlap=edges)


def compression(root):
    data = {}
    for name in ("albedo", "normal", "roughness"):
        p = root / "web/lean" / (name + ".jpg")
        file = Image.open(p)
        orig = filter_map(root / "maps" / (name + ".png"), file.width)
        a = np.asarray(orig)
        b = np.asarray(file)
        if name == "albedo":
            v = np.arange(256.0)
            toe = np.clip((84.0 - v) / 25, 0, 1)
            high = np.clip((v - 96.0) / 50, 0, 1)
            lut = np.clip(
                np.rint([v + 9 * toe + 8 * high, v + 7 + 12 * toe, v + 10 + 12 * toe - 8 * high]),
                0,
                255,
            ).astype("u1")
            a = lut[np.arange(3), a]
        if name == "normal":

            def unit(q):
                vec = q.astype("f") - 127.5
                return vec / np.linalg.norm(vec, axis=-1, keepdims=True)

            err = np.degrees(np.arccos(np.clip((unit(a) * unit(b)).sum(-1), -1, 1)))
        else:
            err = abs(a.astype("i2") - b)
        data[name] = dict(
            encoded_bytes=p.stat().st_size, error=q(err), mean=round(float(err.mean()), 4)
        )
    return data


def registration(review):
    result = {}
    images = [
        picture(review / (n + ".png"))[:, :, :3].astype("f") @ np.array([0.2126, 0.7152, 0.0722])
        for n in ["M1d", "cycles", "orrery"]
    ]
    boxes = {
        "upperBreak": (494, 385, 38),
        "twoOutcrops": (601, 387, 49),
        "eastContact": (750, 607, 70),
        "southernWall": (582, 915, 60),
        "middleHollow": (267, 625, 38),
        "floorPit": (391, 595, 21),
    }
    for name, (x, y, r) in boxes.items():
        scores = []
        for key, (a, b) in zip(
            ["M1d_to_Cycles", "M1d_to_lean", "Cycles_to_lean"], [(0, 1), (0, 2), (1, 2)]
        ):

            def patch(i, u, v, r=r):
                p = images[i][v - r : v + r, u - r : u + r]
                return (p - p.mean()) / max(1e-6, p.std())

            start = patch(a, x, y)
            corr, dx, dy = max(
                (float((start * patch(b, x + i, y + j)).mean()), i, j)
                for i in range(-10, 11)
                for j in range(-10, 11)
            )
            scores.append(dict(pair=key, correlation=round(corr, 4), dx=dx, dy=dy))
        result[name] = dict(x=x, y=y, half=r, offsets=scores)
    return result


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("release", type=Path)
    parser.add_argument(
        "--registered", type=Path, help="Optional output directory from register.mjs"
    )
    args = parser.parse_args()
    root = args.release
    results = {
        "quantiles": "median, 95th, 99th, max. Absolute JPEG errors in code values for color/roughness and degrees for normal.",
        "terrain": surface(root),
        "compression": compression(root),
    }
    if args.registered:
        results["alignment"] = registration(args.registered)
    print(json.dumps(results, indent=2))
