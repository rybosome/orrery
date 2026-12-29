"""Offline audit. Direction-registration, true height, materials and codec checks."""

import json
import os
import sys
from pathlib import Path

import numpy as np
from PIL import Image

from bake import R, charts
from runtime import filter_map

Image.MAX_IMAGE_PIXELS = 2**30


def stats(x):
    return [round(float(n), 6) for n in np.percentile(np.abs(x), [50, 95, 99, 100])]


def field(root, name):
    p = root / name
    w, h = json.loads((p / "bake.json").read_text())["size"]
    assert (p / "field.bin").stat().st_size == h * w * 36
    return np.memmap(p / "field.bin", "<f4", mode="r", shape=(h, w, 9))


def basis(name):
    lon, lat, span = charts[name]
    l, b = np.radians([lon, lat])
    c = np.array([np.cos(l) * np.cos(b), np.sin(l) * np.cos(b), np.sin(b)])
    e = np.array([-np.sin(l), np.cos(l), 0])
    return np.array([c, e, np.cross(c, e)])


def join(root, kid, base):
    """Read the center and four sides of the same overlap from the parent survey."""
    child = field(root, kid)
    parent = field(root, base)
    w = len(child)
    h, pw = parent.shape[:2]
    u, v = np.meshgrid(np.arange(3, w, 11), np.arange(5, w, 11))
    x = (u + 0.5) / w - 0.5
    y = 0.5 - (v + 0.5) / w
    boundary = np.maximum(abs(x), abs(y))
    span = charts[kid][2]
    pos = np.stack([np.ones_like(x), x * (span / R), y * (span / R)], axis=-1) @ basis(kid)
    pos /= np.linalg.norm(pos, axis=-1, keepdims=True)
    if base == "maps":
        i = pw * (0.5 + np.arctan2(pos[:, :, 1], pos[:, :, 0]) / (2 * np.pi)) - 0.5
        j = h * (0.5 - np.arcsin(pos[:, :, 2]) / np.pi) - 0.5
    else:
        q = pos @ basis(base).T
        i = pw * (0.5 + q[:, :, 1] / q[:, :, 0] * R / charts[base][2]) - 0.5
        j = h * (0.5 - q[:, :, 2] / q[:, :, 0] * R / charts[base][2]) - 0.5
    a = i.astype("i")
    b = j.astype("i")
    assert min(i.min(), j.min()) >= 0 and a.max() < pw - 1 and b.max() < h - 1
    z = np.zeros((*i.shape, 5))
    for di in (0, 1):
        for dj in (0, 1):
            weight = (1 - abs(i - a - di)) * (1 - abs(j - b - dj))
            z += weight[:, :, None] * parent[b + dj, a + di, :5]
    delta = abs(child[v, u, :5] - z)
    result = {}
    for key, m in {
        "middle": boundary < 0.385,
        "left": x < -0.385,
        "right": x > 0.385,
        "top": y > 0.385,
        "bottom": y < -0.385,
    }.items():
        d = delta[m & (boundary < 0.495)]
        result[key] = {
            "samples": len(d),
            "height_m": stats(d[:, 3]),
            "srgb": stats(d[:, :3]),
            "roughness": stats(d[:, 4]),
        }
        # Keep the original 9 m alert visible. Large relief can have appreciable
        # differences in raw high-frequency content between sampling resolutions.
        result[key]["raw_median_over_9m"] = bool(np.median(d[:, 3]) >= 9)
        assert np.median(d[:, :3]) < 5
        if key != "middle":
            # dH from blending itself, distinct from the facets' own physical slope.
            # The two endpoints have zero blend slope and zero residual weight.
            t = np.clip((boundary[m & (boundary < 0.495)] - 0.385) / 0.11, 0, 1)
            slope = 30 * t * t * (1 - t) * (1 - t) * d[:, 3] / (1000 * span * 0.11)
            result[key]["additional_blend_slope_deg"] = stats(np.degrees(np.arctan(slope)))
            assert np.max(slope) < np.tan(np.radians(1.0))
    return result


def geometry(root, name):
    a = field(root, name)
    h, w, _ = a.shape
    p = root / name
    assert np.isfinite(a[::7, ::9]).all()
    for file in ["albedo", "normal", "roughness", "height", "events"]:
        with Image.open(p / (file + ".png")) as im:
            assert im.size == (w, h)
    hh = np.asarray(Image.open(p / "height.png"))
    assert hh.itemsize == 2
    err = stats(hh[::9, ::13] * np.float64(16384 / 65535) - 8192 - a[::9, ::13, 3])
    assert err[-1] < 0.126
    rgb = np.asarray(Image.open(p / "normal.png"))
    nt = rgb[::9, ::13].astype("f") / 127.5 - 1
    assert (nt[:, :, 2] > 0).all()
    norms = stats(np.linalg.norm(nt, axis=-1) - 1)
    assert norms[-1] < 0.0071
    # Invert the sampled tangent normals back into the original chart frame.
    row, col = np.mgrid[8 : h - 9 : 27, 8 : w - 9 : 31]
    gy = (a[row - 1, col, 3] - a[row + 1, col, 3]) / 2
    gx = (a[row, col + 1, 3] - a[row, col - 1, 3]) / 2
    n = rgb[row, col].astype("f") / 127.5 - 1
    scale = json.loads((p / "bake.json").read_text())["gain"]
    if name == "maps":
        pitch = 2 * np.pi * R / w
        dx = gx / (1000 * pitch * np.sin(np.pi * (row + 0.5) / h))
        dy = gy / (1000 * pitch)
    else:
        span = charts[name][2]
        pitch = span / w
        ax = basis(name)
        coords = np.stack(
            [np.ones_like(row), (col + 0.5 - w / 2) * pitch / R, (h / 2 - row - 0.5) * pitch / R], axis=-1
        )
        ray = coords @ ax
        mag = np.linalg.norm(ray, axis=2, keepdims=True)
        up = ray / mag
        east = np.cross([0, 0, 1], up)
        east /= np.linalg.norm(east, axis=2, keepdims=True)
        north = np.cross(up, east)
        J = np.stack(
            [
                (east @ ax[1]) / mag[:, :, 0],
                (east @ ax[2]) / mag[:, :, 0],
                (north @ ax[1]) / mag[:, :, 0],
                (north @ ax[2]) / mag[:, :, 0],
            ],
            axis=-1,
        ).reshape(*gx.shape, 2, 2)
        slopes = np.linalg.solve(J.swapaxes(-1, -2), np.stack([gx, gy], -1)[..., None])[..., 0] / (
            1000 * pitch
        )
        dx = slopes[:, :, 0]
        dy = slopes[:, :, 1]
    expected = np.stack([-dx * scale, -dy * scale, np.ones_like(dx)], axis=-1)
    expected /= np.linalg.norm(expected, axis=2, keepdims=True)
    deviation = stats(n - expected)
    assert deviation[-1] < 0.0041, deviation
    rr = np.asarray(Image.open(p / "roughness.png"))
    out = {
        "dimensions": [w, h],
        "center_pitch_km": pitch,
        "signed_m": [float(a[:, :, 3].min()), float(a[:, :, 3].max())],
        "height_error_m": err,
        "normal_length_error": norms,
        "normal_component_error": deviation,
        "roughness_range": [float(rr.min() / 255), float(rr.max() / 255)],
    }
    if name == "maps":
        for i, label in [(1, "green"), (3, "height_m")]:
            f = a[:, :, i]
            seam = stats(f[:, 0] - f[:, -1])
            adjacent = stats(np.concatenate([f[:, 1] - f[:, 0], f[:, -1] - f[:, -2]]))
            poles = [float(np.ptp(f[j])) for j in [0, -1]]
            out[label] = {"wrap": seam, "adjacent": adjacent, "pole_ring_ranges": poles}
            assert seam[2] < 4 * adjacent[2] + 3
        rows = np.cos(np.pi * ((np.arange(h) + 0.5) / h - 0.5))
        for i, label in enumerate(["flow", "snow", "rock", "fan"], 5):
            out[label + "_weighted_mean"] = float(np.average(np.mean(a[:, :, i], axis=1), weights=rows))
    return out


def codec(root, choice):
    result = {}
    for key, suffix in [("albedo", "jpg"), ("roughness", "png"), ("normal", "jpg")]:
        path = root / "web" / choice / (key + "." + suffix)
        b = Image.open(path)
        w, h = b.size
        a = filter_map(root / "maps" / (key + ".png"), w)
        a, b = [np.asarray(item)[::5, ::7].astype("f") for item in (a, b)]
        row = {"bytes": path.stat().st_size, "width": w, "height": h}
        if key == "normal":
            n1 = (a - 127.5) / 127.5
            n2 = (b - 127.5) / 127.5
            lengths = np.linalg.norm(n2, axis=-1)
            row["length_error"] = stats(lengths - 1)
            cs = np.sum(n1 * n2, axis=-1) / (np.linalg.norm(n1, axis=-1) * lengths)
            row["angular_error_deg"] = stats(np.rad2deg(np.arccos(np.clip(cs, -1, 1))))
            assert row["angular_error_deg"][2] < 3.0
        else:
            row["error_u8"] = stats(a - b)
            row["psnr_db"] = round(float(-10 * np.log10(np.mean((a - b) ** 2) / 255**2)), 3)
            if key == "roughness":
                assert row["error_u8"][-1] <= 2
            else:
                assert row["psnr_db"] > 36
        result[key] = row
    return result


def scalar_probes(root):
    import subprocess
    import tempfile

    with tempfile.TemporaryDirectory() as tmp:
        exe = str(Path(tmp) / "probe")
        subprocess.run(
            [
                os.environ.get("CXX", "clang++"),
                "-std=c++17",
                "-O3",
                "-ffp-contract=off",
                str(Path(__file__).with_name("probe.cpp")),
                "-o",
                exe,
            ],
            check=True,
        )
        return json.loads(subprocess.check_output([exe, str(root / "controls.txt"), str(root / "ice.bin")]))


if __name__ == "__main__":
    root = Path(sys.argv[1])
    record = {"percentiles": ["absolute median", "p95", "p99", "maximum"], "probes": scalar_probes(root)}
    record["geometry"] = {k: geometry(root, k) for k in charts}
    record["joins"] = {k: join(root, k, p) for k, p in [("region", "maps"), ("hook", "region")]}
    record["runtime"] = {
        k: codec(root, k) for k in ["lean", "mixed", "4k", "8k"] if (root / "web" / k).is_dir()
    }
    print(json.dumps(record, indent=2))
