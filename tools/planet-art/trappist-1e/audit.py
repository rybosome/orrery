"""Ground registration, materials and physical-height checks. Run against fresh bakes."""

import json
import sys
from pathlib import Path

import numpy as np
from PIL import Image

Image.MAX_IMAGE_PIXELS = 1024**3
root = Path(sys.argv[1])
fields = ["roughness", "water", "ice", "rock", "snow", "ground", "shallow", "drift", "stress"]
spec = np.dtype([("km", "<f4"), ("bed", "<f4"), ("albedo", "u1", (3,))] + [(s, "u1") for s in fields])
sheets = {}
out = {"rasters": {}, "joins": {}}
R = 5868


def frame(lon, lat):
    x, y = np.radians([lon, lat])
    v = np.array([np.cos(x) * np.cos(y), np.sin(x) * np.cos(y), np.sin(y)])
    e = np.array([-np.sin(x), np.cos(x), 0])
    return np.stack((e, np.cross(v, e), v))


for name in ["maps", "strait", "south", "summits", "pinch"]:
    base = root / name
    b = json.loads((base / "bake.json").read_text())
    H, W = b["height"], b["width"]
    a = np.memmap(base / "surface.bin", mode="r", dtype=spec, shape=(H, W))
    globe = name == "maps"
    sheets[name] = (a, None if globe else frame(b["tile_east"] - 90, b["tile_lat"]), W * b["km_step"])
    t = out["rasters"][name] = {"pitch_km": b["km_step"], "shape": [W, H]}
    with Image.open(base / "height.png") as f:
        code = np.array(f)
    with Image.open(base / "normal.png") as f:
        normal = np.array(f)
    row = np.zeros(H)
    bed = np.inf
    high = dz = vector = 0
    counts = {
        k: 0
        for k in [
            "nonfinite",
            "sea_above_zero",
            "ice_glint",
            "rock_glint",
            "seafloor_breach",
            "bed_through_surface",
            "nonunit_water_normals",
            "reversed_normals",
            "partial_class",
            "unclassified",
        ]
    }
    for i in range(0, H, 96):
        sl = slice(i, min(i + 96, H))
        p = a[sl]
        z = p["km"]
        floor = p["bed"]
        n = normal[sl]
        water = p["water"] > 0
        row[sl] = np.mean(water, axis=1)
        counts["nonfinite"] += int(np.count_nonzero(~np.isfinite(z + floor)))
        counts["sea_above_zero"] += int(np.count_nonzero(water & (z != 0)))
        counts["ice_glint"] += int(np.count_nonzero(water & ((p["ice"] > 0) | (p["snow"] > 0))))
        counts["rock_glint"] += int(np.count_nonzero(water & (p["rock"] > 0)))
        counts["seafloor_breach"] += int(np.count_nonzero(water & (floor >= 0)))
        counts["bed_through_surface"] += int(np.count_nonzero(floor > z + 0.000001))
        counts["nonunit_water_normals"] += int(
            np.count_nonzero(water & ((n[:, :, 0] != 128) | (n[:, :, 1] != 128) | (n[:, :, 2] != 255)))
        )
        counts["reversed_normals"] += int(np.count_nonzero(n[:, :, 2] < 128))
        counts["partial_class"] += int(np.count_nonzero(water & (p["water"] != 255)))
        counts["unclassified"] += int(
            np.count_nonzero((p["water"].astype(int) + p["ice"] + p["snow"] + p["rock"]) < 254)
        )
        dz = max(dz, float(np.max(np.abs((code[sl].astype(float) / 65535 * 40 - 20) - z))))
        vector = max(
            vector, float(np.max(np.abs(np.linalg.norm((n.astype("f") - 127.5) / 127.5, axis=-1) - 1)))
        )
        high = max(high, float(z.max()))
        bed = min(bed, float(floor.min()))
    del code, normal
    t.update(
        counts=counts,
        maximum_displacement_error_m=dz * 1000,
        normal_length_max_error=vector,
        deepest_bed_km=bed,
        highest_surface_km=high,
    )
    if globe:
        t["liquid_area_fraction"] = float(np.average(row, weights=np.sin(np.pi * (np.arange(H) + 0.5) / H)))
        t["first_last_column_mean_abs_km"] = float(abs(a["km"][:, 0] - a["km"][:, -1]).mean())
        t["interior_two_neighbours_mean_abs_km"] = float(
            (abs(a["km"][:, 1] - a["km"][:, 0]) + abs(a["km"][:, -2] - a["km"][:, -1])).mean() * 0.5
        )
        t["first_last_row_range_m"] = [float(np.ptp(a["km"][i]) * 1000) for i in [0, -1]]
        t["first_last_row_albedo_std"] = [np.std(a["albedo"][i], axis=0).tolist() for i in [0, -1]]


def sample(field, x, y):
    u, v = np.floor(x).astype(int), np.floor(y).astype(int)
    s, t = x - u, y - v
    if field.ndim == 3:
        s = s[..., None]
        t = t[..., None]
    return (1 - t) * ((1 - s) * field[v, u] + s * field[v, u + 1]) + t * (
        (1 - s) * field[v + 1, u] + s * field[v + 1, u + 1]
    )


def project(name, p):
    a, M, w = sheets[name]
    H, W = a.shape
    if M is None:
        uv = np.stack((np.arctan2(p[:, 1], p[:, 0]) / (2 * np.pi), np.arcsin(p[:, 2]) / np.pi))
    else:
        q = p @ M.T
        uv = q[:, :2].T * (R / w) / q[:, 2]
    return (0.5 + uv[0]) * W - 0.5, (0.5 - uv[1]) * H - 0.5


def contour(name, edge):
    _, M, L = sheets[name]
    v = np.linspace(-1, 1, 2001)
    u = np.ones_like(v)
    xy = np.concatenate([np.stack(pair) for pair in [(u, v), (-u, v), (v, u), (v, -u)]], axis=1)
    p = M[2] + edge * L / R * (xy.T @ M[:2])
    return p / np.linalg.norm(p, axis=1, keepdims=True)


def merged(p, last, key, blend=True):
    result = None
    for name, (a, M, L) in sheets.items():
        x, y = project(name, p)
        if M is None:
            result = sample(a[key], x, y)
        else:
            h, w = a.shape
            b = np.maximum(abs((x + 0.5) / w - 0.5), abs((y + 0.5) / h - 0.5))
            m = b < 0.499
            t = np.clip((b[m] - 0.385) / 0.11, 0, 1)
            wgt = 1 - t**3 * (10 + t * (-15 + 6 * t)) if blend else np.ones_like(t)
            if key == "albedo":
                wgt = wgt[:, None]
            raw = sample(a[key], x[m], y[m])
            result[m] += (raw - result[m]) * wgt
        if name == last:
            return result


for name, parent in [("strait", "maps"), ("south", "strait"), ("summits", "south"), ("pinch", "summits")]:
    L = sheets[name][2]
    s = out["joins"][name] = {"probes_each_ring": 8004}
    for zone in [0.385, 0.44, 0.495]:
        c = contour(name, zone)
        s[str(zone)] = {}
        for key in ["km", "water", "albedo"]:
            raw = abs(merged(c, name, key, False) - merged(c, parent, key))
            diff = abs(
                merged(contour(name, zone + 0.0005 / L), name, key)
                - merged(contour(name, zone - 0.0005 / L), name, key)
            )
            s[str(zone)][key] = dict(
                unblended_mean=float(raw.mean()),
                unblended_p99=float(np.percentile(raw, 99)),
                blended_1m_max=float(diff.max()),
                blended_1m_p99=float(np.percentile(diff, 99)),
            )
print(json.dumps(out, indent=2), flush=True)
for check in out["rasters"].values():
    assert not any(check["counts"].values()), check
    assert check["maximum_displacement_error_m"] < 0.31 and check["normal_length_max_error"] < 0.007
