"""Check atmospheric layers and gnomonic registration. Writes JSON to stdout."""

import argparse
import json
import subprocess
import tempfile
from pathlib import Path

import numpy as np
from PIL import Image

ap = argparse.ArgumentParser(description=__doc__)
ap.add_argument("sky", type=Path)
dest = ap.parse_args().sky
src = Path(__file__).resolve().parent
R = 5868
data = {}
with tempfile.TemporaryDirectory() as tmp:
    exe = Path(tmp) / "probe"
    subprocess.run(
        ["clang++", "-std=c++17", "-ffp-contract=off", "-O3", str(src / "probe.cpp"), "-o", str(exe)],
        check=True,
    )
    data["model"] = json.loads(subprocess.check_output([str(exe)]))


def read(path, regional):
    meta = json.loads((path / "weather.json").read_text())
    w, h = meta["width"], meta["height"]
    assert w == h if regional else w == 2 * h
    pitch = (meta["extent_km"] if regional else 2 * np.pi * R) / w
    assert abs(meta["pitch_km"] - pitch) < 1e-8
    assert (path / "fields.bin").stat().st_size == h * w * 6 * 4
    q = np.memmap(path / "fields.bin", dtype="<f4", mode="r", shape=(h, w, 2, 3))
    results = {"grid": [w, h], "pitch_km": pitch}
    for idx, name in enumerate(("low", "high")):
        a = q[:, :, idx, :]
        lo, hi = meta[name]["altitude_km"]
        assert [lo, hi] == [[0.5, 4], [5, 15]][idx]
        assert meta[name]["normal_gain"] == [11, 31][idx]
        extrema = (np.array([10.0, 20.0, 10.0]), np.array([-1.0, -1.0, -1.0]))
        largest = 0
        normal_error = 0
        area = 0
        mass = 0
        for suffix in ("", "-normal"):
            with Image.open(path / (name + suffix + ".png")) as im:
                assert im.mode == "RGB" and im.size == (w, h)
                decoded = np.asarray(im)
            for row in range(0, h, 96):
                b = a[row : row + 96]
                y = np.arange(row, row + len(b))
                v = decoded[row : row + 96].astype(np.float32)
                if suffix:
                    n = v * (2 / 255) - 1
                    assert n[..., 2].min() > 0
                    normal_error = max(normal_error, float(np.max(abs(np.linalg.norm(n, axis=-1) - 1))))
                    continue
                assert np.isfinite(b).all()
                np.minimum(extrema[0], b.min((0, 1)), out=extrema[0])
                np.maximum(extrema[1], b.max((0, 1)), out=extrema[1])
                v /= 255
                v[..., 1] = lo + v[..., 1] * (hi - lo)
                largest = max(largest, float(np.max(abs(v[..., 1] - b[..., 1]))))
                assert np.max(abs(v[..., [0, 2]] - b[..., [0, 2]])) <= 0.5001 / 255
                if not regional:
                    weights = np.sin(np.pi * (y + 0.5) / h)
                    mass += float(weights @ b[..., 0].mean(axis=1))
                    area += float(weights.sum())
            del decoded
        assert np.all(extrema[0] >= [0, lo, 0]) and np.all(extrema[1] <= [1, hi, 1])
        assert largest <= (hi - lo) * 0.5001 / 255 + 1e-6
        assert normal_error <= 0.007
        x = results[name] = {
            "min": extrema[0].tolist(),
            "max": extrema[1].tolist(),
            "max_altitude_quantization_m": 1000 * largest,
            "max_normal_length_error": normal_error,
        }
        if not regional:
            seam = np.abs(a[:, 0] - a[:, -1])
            inside = np.abs(np.diff(np.concatenate([a[:, -21:], a[:, :22]], axis=1), axis=1))
            x.update(
                seam_mean=seam.mean(0).tolist(),
                seam_max=seam.max(0).tolist(),
                nearby_mean=inside.mean((0, 1)).tolist(),
                mean_area_weighted_opacity=mass / area,
                max_polar_opacity=float(a[[0, -1], :, 0].max()),
            )
            assert x["max_polar_opacity"] == 0
    data["tile" if regional else "atlas"] = results
    return q, meta


sky, g = read(dest, False)
tile, t = read(dest / "strait", True)
assert [t["projection"], t["extent_km"], t["center_lon"], t["center_lat"]] == ["gnomonic", 3050, -44.85, -8.7]
h, w = sky.shape[:2]
m = len(tile)
pitch = t["pitch_km"]
lon, lat = np.deg2rad([t["center_lon"], t["center_lat"]])
up = np.array([np.cos(lon) * np.cos(lat), np.sin(lon) * np.cos(lat), np.sin(lat)])
east = np.array([-np.sin(lon), np.cos(lon), 0])
basis = np.array([east, np.cross(up, east), up])
assert abs(np.linalg.det(basis) - 1) < 1e-12


def sphere(x, y):
    """XY measured in fractions of the full tile size from its center."""
    ray = np.stack([x, y, np.full_like(x, R / (pitch * m))], axis=-1) @ basis
    ray /= np.linalg.norm(ray, axis=-1)[..., None]
    lng = np.arctan2(ray[..., 1], ray[..., 0])
    phi = np.arcsin(ray[..., 2])
    return w * (0.5 + lng / (2 * np.pi)) - 0.5, h * (0.5 - phi / np.pi) - 0.5


def interpolate(a, u, v):
    i, j = np.floor(u).astype(int), np.floor(v).astype(int)
    dx, dy = (u - i)[..., None, None], (v - j)[..., None, None]
    assert min(i.min(), j.min()) >= 0 and i.max() + 1 < a.shape[1] and j.max() + 1 < a.shape[0]
    return (1 - dy) * ((1 - dx) * a[j, i] + dx * a[j, i + 1]) + dy * (
        (1 - dx) * a[j + 1, i] + dx * a[j + 1, i + 1]
    )


# Separate intervals for coarse to fine comparisons, including the overlap.
j, i = np.mgrid[1:m:5, 1:m:5]
x, y = (i + 0.5) / m - 0.5, 0.5 - (j + 0.5) / m
edge = np.maximum(abs(x), abs(y))
u, v = sphere(x, y)
lng = (u + 0.5 - w / 2) * (2 * np.pi / w)
phi = (h / 2 - v - 0.5) * (np.pi / h)
ray = np.stack([np.cos(lng) * np.cos(phi), np.sin(lng) * np.cos(phi), np.sin(phi)], axis=-1) @ basis.T
back = ray[..., :2] / ray[..., 2, None] * (R / pitch)
err = float(np.max(abs(back - np.stack([x, y], axis=-1) * m)))
assert err < 1.0e-7
data["round_trip_tile_error_px"] = err
parent = interpolate(sky, u, v)
child = tile[j, i].astype(float)
for label, mask in (("interior", edge < 0.385), ("feather", (edge >= 0.385) & (edge <= 0.495))):
    d = data[label] = {"pairs": int(mask.sum())}
    for k, name in enumerate(("low", "high")):
        a, b = parent[mask][:, k, :], child[mask][:, k, :]
        corr = [float(np.corrcoef(a[:, i], b[:, i])[0, 1]) for i in range(3)]
        d[name] = {
            "correlations": corr,
            "opacity_delta_p50_95_99_max": np.percentile(abs(a[:, 0] - b[:, 0]), [50, 95, 99, 100]).tolist(),
            "height_delta_m_p50_95_99_max": np.percentile(
                1000 * abs(a[:, 1] - b[:, 1]), [50, 95, 99, 100]
            ).tolist(),
        }


# Probe across all four edges at both ends of the 335.5 km overlap using
# a separation of one meter. Evaluate bilinear source data and the quintic
# feather function used in Blender at both coordinates.
def blend(x, y):
    p = interpolate(sky, *sphere(x, y))
    c = interpolate(tile, (0.5 + x) * m - 0.5, (0.5 - y) * m - 0.5)
    f = np.clip((np.maximum(abs(x), abs(y)) - 0.385) / 0.11, 0.0, 1.0)
    return c + (p - c) * (f**3 * (10 + f * (6 * f - 15)))[..., None, None]


records = {}
for limit in (0.385, 0.495):
    line = np.linspace(-limit, limit, 2561)
    delta = 0.0005 / t["extent_km"]

    def edge_sample(scale):
        direct = np.full_like(line, scale)
        x = np.concatenate([line, direct, line, -direct])
        y = np.concatenate([direct, line, -direct, line])
        return blend(x, y)

    diff = abs(edge_sample(limit - delta) - edge_sample(limit + delta))
    records[str(limit)] = {"edge_pairs": len(diff), "max_delta_per_deck": diff.max(axis=0).tolist()}
    assert diff.max() < 0.04
data["crossing_1_m"] = records

marks = {
    "point": [-42.16, -7.24],
    "west": [-44.67, -12.28],
    "east": [-40.08, -11.69],
    "filament": [-42.26, -9.54],
    "convective": [-23.47, 11.6],
    "reflection_subpoint": [-28.764, 0],
    "noon": [0.483092, 0],
}
data["landmarks"] = {}
for key, (longitude, latitude) in marks.items():
    v = interpolate(
        sky, np.asarray(w * (0.5 + longitude / 360) - 0.5), np.asarray(h * (0.5 - latitude / 180) - 0.5)
    )
    data["landmarks"][key] = v.tolist()
print(json.dumps(data, indent=2, allow_nan=False))
