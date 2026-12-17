"""Bake the terrain field to portable (north up) textures. Run after terrain."""

import argparse
import json
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

import numpy as np
import tifffile
from PIL import Image

ap = argparse.ArgumentParser()
ap.add_argument("dir", type=Path)
ap.add_argument("--strength", type=float, default=4)
ap.add_argument("--tile-km", type=float)
ap.add_argument("--tile-lat", type=float, default=0)
ap.add_argument("--tile-east", type=float, default=0)
ap.add_argument("--master", action="store_true")
args = ap.parse_args()
path = args.dir
fields = ["roughness", "crust", "ejecta", "mantle", "thrust", "talus", "relic", "young", "minerals"]
spec = np.dtype([("km", "<f4"), ("albedo", "u1", (3,))] + [(s, "u1") for s in fields])
raw = np.memmap(path / "surface.bin", dtype=spec, mode="r")
W = round(np.sqrt(raw.size * (1 if args.tile_km else 2)))
raw = raw.reshape(-1, W)
H = len(raw)
step = (args.tile_km or 2 * np.pi * 6995) / W


# Gradients are derivatives along *arc length*. Longitude wraps, north is up.
# Use a larger difference span near the poles so angular noise does not explode.
def lithology():
    # Fresh detritus and fracture surfaces are preferentially exposed on
    # scarps. Profile convexity selects broken crests, never a light direction.
    # Reference lengths are physical, sampled along meridians and parallels.
    c = raw["albedo"].copy()
    height = raw["km"].copy()
    for row in range(0, H, 80):
        a = height[row : row + 80]
        y = np.arange(row, row + len(a))
        lonStep = step * (np.cos(np.pi * ((y + 0.5) / H - 0.5)) if not args.tile_km else np.ones(len(y)))

        def neighbors(d, a=a, lonStep=lonStep, y=y):
            dy = max(1, round(d / step))
            dx = np.maximum(np.rint(d / lonStep), 1).astype(int)
            north = height[(y - dy).clip(0, H - 1)]
            south = height[(y + dy).clip(0, H - 1)]
            east = np.empty_like(a)
            west = np.empty_like(a)
            for k in np.unique(dx):
                pick = dx == k
                if args.tile_km:
                    east[pick] = a[pick][:, np.clip(np.arange(W) + k, 0, W - 1)]
                    west[pick] = a[pick][:, np.clip(np.arange(W) - k, 0, W - 1)]
                else:
                    east[pick] = np.roll(a[pick], -k, axis=1)
                    west[pick] = np.roll(a[pick], k, axis=1)
            s = np.hypot((east - west) / ((2 * lonStep * dx)[:, None]), (north - south) / (2 * step * dy))
            top = (a - (north + south + east + west) * 0.25) / max(d, step)
            return s, top

        slope, sharp = neighbors(3 if not args.tile_km else 0.85)
        flank, crest = neighbors(24 if not args.tile_km else 7)
        ridge = raw["thrust"][y].astype("f") / 255.0
        base = c[y].astype("f")
        land = raw["crust"][y].astype("f") / 255
        # Newly broken cap rock is light at crests. The most mobile
        # slopes shed their pale mantle, exposing darker, coherent units.
        breakage = np.clip(2.3 * slope + 0.6 * flank - 0.066, 0, 0.84)
        exposure = breakage * (0.25 + 0.33 * ridge + 0.15 * land)
        light = np.clip(2.8 * sharp + 1.6 * crest, 0, 0.66)
        scatter = 1 + np.clip(1.08 * sharp + 0.81 * crest, -0.145, 0.15)
        scree = np.array([220, 203, 181], dtype="f")
        scarp = np.array([105, 84, 72], dtype="f")
        result = base + (scarp - base) * exposure[:, :, None]
        result += (scree - result) * (0.73 * light[:, :, None])
        result *= scatter[:, :, None]
        c[y] = np.clip(result + 0.5, 0, 255)
    return c


def normals():
    h = raw["km"].copy()
    n = np.empty((H, W, 3), np.uint8)
    for r in range(0, H, 64):
        a = h[r : r + 64]
        y = np.arange(r, r + len(a))
        lat = np.cos(np.pi * ((y + 0.5) / H - 0.5)) if not args.tile_km else np.ones(len(y))
        stride = np.maximum(np.rint(0.75 / lat), 1).astype(np.int32)
        tx = np.empty_like(a)
        for s in np.unique(stride):
            sel = stride == s
            section = a[sel]
            dx = np.roll(section, s, axis=1) - np.roll(section, -s, axis=1)
            if args.tile_km:
                dx[:, 0] = dx[:, 1]
                dx[:, -1] = dx[:, -2]
            tx[sel] = dx / (2 * step * s * lat[sel, None])
        ty = (h[(y + 1).clip(0, H - 1)] - h[(y - 1).clip(0, H - 1)]) / (2 * step)
        if args.tile_km:
            # Covector transform from gnomonic grid partials to the true east
            # and north tangents. The local meridian lies in the XZ plane.
            phi = np.deg2rad(args.tile_lat)
            sn, cs = np.sin(phi), np.cos(phi)
            x = (np.arange(W)[None, :] + 0.5 - 0.5 * W) * step / 6995
            ygrid = (0.5 * H - y[:, None] - 0.5) * step / 6995
            px = cs - ygrid * sn
            pz = sn + ygrid * cs
            mag = np.sqrt(1 + x * x + ygrid * ygrid)
            rxy = np.sqrt(px * px + x * x)

            def project(u, v, w, cs=cs, sn=sn, mag=mag, tx=tx, x=x, ty=ty, ygrid=ygrid):
                along = u * cs + w * sn
                return (mag * (tx * (v - x * along) + ty * (w * cs - u * sn - ygrid * along))).astype("f")

            tx, ty = (
                project(-x / rxy, px / rxy, 0),
                project(-px * pz / (mag * rxy), -x * pz / (mag * rxy), rxy / mag),
            )
        tx *= args.strength
        ty *= args.strength
        z = 127.5 / np.sqrt(1 + tx**2 + ty**2)
        n[r : r + len(a)] = (
            np.stack((z * tx + 128, z * ty + 128, z + 128), axis=-1).clip(0, 255).astype("u1")
        )
    return n


def export(key):
    if key == "normal":
        arr = normals()
    elif key == "albedo":
        arr = lithology()
    elif key == "height":
        arr = ((raw["km"] + 20) * (65535 / 40) + 0.5).clip(0, 65535).astype("uint16")
    else:
        arr = raw[key].copy()
    Image.fromarray(arr).save(path / (key + ".png"), compress_level=2)
    print(key, arr.min(), arr.max(), flush=True)


with ThreadPoolExecutor(max_workers=5) as ex:
    list(ex.map(export, ["normal", "height", "albedo"] + fields))
if args.master:
    tifffile.imwrite(
        path / "elevation-km.tif",
        raw["km"].copy(),
        metadata={"unit": "km", "axes": "YX"},
        rowsperstrip=128,
    )
(path / "bake.json").write_text(
    json.dumps(
        {
            "width": W,
            "height": H,
            "km_step": step,
            "relief": args.strength,
            "radius_km": 6995,
            "tile_east": args.tile_east if args.tile_km else None,
            "tile_lat": args.tile_lat if args.tile_km else None,
            "minimum_km": float(raw["km"].min()),
            "maximum_km": float(raw["km"].max()),
            "coverage_old": float(raw["crust"].mean() / 255),
        },
        indent=2,
    )
)
