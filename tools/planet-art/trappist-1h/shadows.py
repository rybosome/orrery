"""Independent geometric check on decoded relief, excluding any shader effects.
The stellar center extrema and maximum diameter come from 00-research/playback.txt.
The static mask is read only. Directions sample the bounding box of the finite star.
"""

import json
import sys
from pathlib import Path

import numpy as np
from PIL import Image

R = 4817.0
rad = np.deg2rad


def basis(l, b):
    zero = np.zeros_like(l)
    return (
        np.stack([np.cos(l) * np.cos(b), np.sin(l) * np.cos(b), np.sin(b) + zero], -1),
        np.stack([-np.sin(l), np.cos(l), zero], -1),
        np.stack([-np.cos(l) * np.sin(b), -np.sin(l) * np.sin(b), np.cos(b) + zero], -1),
    )


def interp(field, x, y):
    i = np.floor(x).astype(int)
    j = np.floor(y).astype(int)
    if i.min() < 0 or j.min() < 0 or i.max() + 1 >= field.shape[1] or j.max() + 1 >= field.shape[0]:
        raise ValueError("Outside chart")
    u = x - i
    v = y - j
    return ((1 - u) * field[j, i] + u * field[j, i + 1]) * (1 - v) + (
        (1 - u) * field[j + 1, i] + u * field[j + 1, i + 1]
    ) * v


def stats(a):
    return [round(v, 4) for v in np.percentile(a, [0, 5, 50, 95, 100]).tolist()]


def verify(root, name):
    p = root / name
    meta = json.loads((p / "bake.json").read_text())
    w, h = meta["size"]
    lon, lat, span = meta["chart"]
    geo = basis(rad(lon), rad(lat))
    z = (np.asarray(Image.open(p / "height.png"), dtype="f") / 65535 - 0.5) * 16.384
    mask = np.asarray(Image.open(p / "layers.png"))[:, :, 0]
    y, x = np.where(mask >= 1)
    if name == "region":
        ix = (y > h * 0.25) & (y < h * 0.75)
        x, y = x[ix], y[ix]
    if span:
        a = (
            geo[0]
            + (((x + 0.5) / w - 0.5) * span / R)[:, None] * geo[1]
            + ((0.5 - (y + 0.5) / h) * span / R)[:, None] * geo[2]
        )
        lo = np.arctan2(a[:, 1], a[:, 0])
        la = np.arctan2(a[:, 2], np.hypot(a[:, 0], a[:, 1]))
    else:
        lo = ((x + 0.5) / w - 0.5) * np.pi * 2
        la = (0.5 - (y + 0.5) / h) * np.pi
    # Extreme endpoint directions plus angular radius bound over the 36,025 time samples.
    d = rad(np.array([-0.864777, 0.945655])) - lo[:, None]
    star = np.rad2deg(np.arcsin(np.cos(la[:, None]) * np.cos(d)))
    az = np.rad2deg(np.arctan2(-np.sin(la[:, None]) * np.cos(d), np.sin(d)))
    radius = 1.030897 / 2
    edge = star.max(1) + radius
    pad = np.rad2deg(np.arcsin(np.sin(rad(radius)) / np.cos(rad(edge))))
    left = az.min(1) - pad
    right = az.max(1) + pad
    up, E, N = basis(lo, la)

    def skyline(angle):
        runs = np.arange(0.5, 88.01, 0.5)
        slopes = []
        walls = []
        for start in range(0, len(x), 800):
            k = slice(start, start + 800)
            aim = E[k] * np.cos(rad(angle[k]))[:, None] + N[k] * np.sin(rad(angle[k]))[:, None]
            s, t = runs / R, np.tan(runs / R)
            if span:

                def along(axis, k=k, aim=aim, t=t):
                    return (up[k] @ axis)[:, None] + (aim @ axis)[:, None] * t

                f = (w * R / span) / along(geo[0])
                u = w / 2 - 0.5 + f * along(geo[1])
                v = h / 2 - 0.5 - f * along(geo[2])
            else:
                xx, yy, zz = [up[k, i, None] + aim[:, i, None] * t for i in range(3)]
                u = (np.arctan2(yy, xx) / (2 * np.pi) + 0.5) * w - 0.5
                v = (0.5 - np.arctan2(zz, np.hypot(xx, yy)) / np.pi) * h - 0.5
            heights = interp(z, u, v)
            top = heights - z[y[k], x[k], None] + (np.cos(s) - 1) * (R + heights)
            values = top / ((R + heights) * np.sin(s))
            peak = np.argmax(values, axis=1)
            slopes.extend(np.rad2deg(np.arctan(values[np.arange(len(peak)), peak])))
            walls.extend(runs[peak])
        return np.array(slopes), np.array(walls)

    east, distance = skyline((right + left) / 2)
    west, _ = skyline(np.zeros_like(left) + 180)
    low = east.copy()
    for t in [0, 0.167, 0.333, 0.667, 0.833, 1]:
        low = np.minimum(low, skyline(left + t * (right - left))[0])
    frac = mask[y, x] / 255
    result = {}
    for region, choose in [
        ("upper", la > rad(4)),
        ("middle", abs(la) <= rad(4)),
        ("south", la < rad(-4)),
    ]:
        if not choose.any():
            continue
        data = {}
        for key, sel in [("trace", frac > 0), ("majority", frac >= 0.5)]:
            q = choose & sel

            def percent(test, q=q):
                return round(float(np.average(test[q], weights=frac[q])) * 100, 3)

            data[key] = dict(
                cells=int(q.sum()),
                upper_edge_deg=stats(edge[q]),
                min_horizon_deg=stats(low[q]),
                clearance_deg=stats((low - edge)[q]),
                run_to_east_lip_km=stats(distance[q]),
                pass_count=int((low[q] > edge[q]).sum()),
                weighted_screened_percent=percent(low > edge),
                visible_to_35deg_east_lamp_percent=percent(east < 35),
                visible_to_12deg_west_lamp_percent=percent(west < 12),
                visible_to_60deg_west_lamp_percent=percent(west < 60),
            )
        result[region] = data
    return result


if __name__ == "__main__":
    data = {
        "quantiles": "min, p05, median, p95, max",
        "star": "azimuth envelope sampled at seven bearings, upper edge max over longitude extrema plus max radius",
        "units": "distance in km, angles in degrees, percentages weighted by frost coverage within each chart without area correction.",
        "height_sampling": "decoded 16-bit, bilinear interpolation along great circles every 500 m through 88 km",
    }
    for name in ["upper", "region", "south", "maps"]:
        data[name] = verify(Path(sys.argv[1]), name)
        for patch, r in data[name].items():
            print(name, patch, r["majority"], flush=True)
    Path(sys.argv[2]).write_text(json.dumps(data, indent=2) + "\n")
