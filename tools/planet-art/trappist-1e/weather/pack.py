"""Quantize the atmospheric simulation and derive its tangent-space normals."""

import json
import sys
from pathlib import Path

import numpy as np
from PIL import Image

dest = Path(sys.argv[1])
W = int(sys.argv[2])
tile = len(sys.argv) > 3
H = W if tile else W // 2
if tile:
    lon, lat, extent = map(float, sys.argv[3:])
field = np.memmap(dest / "fields.bin", dtype="<f4", mode="r", shape=(H, W, 2, 3))
assert np.isfinite(field).all()
step = (extent if tile else (5868 * 2 * np.pi)) / W
result = dict(width=W, height=H, pitch_km=step, longitude=[-180, 180], latitude=[90, -90])
if tile:
    result = dict(
        width=W,
        height=H,
        pitch_km=step,
        center_lon=lon,
        center_lat=lat,
        extent_km=extent,
        projection="gnomonic",
    )
for k, (name, start, end, gain) in enumerate([("low", 0.5, 4, 11), ("high", 5, 15, 31)]):
    raw = field[:, :, k]
    result[name] = dict(altitude_km=[start, end], normal_gain=gain)
    rgb = np.empty((H, W, 3), dtype=np.uint8)
    normal = np.empty_like(rgb)
    for j in range(0, H, 64):
        y = np.arange(j, min(H, j + 64))
        slab = raw[y].copy()
        z = slab[:, :, 1]
        east = (np.roll(z, -1, axis=1) - np.roll(z, 1, axis=1)) / (
            2 * step * np.maximum(0.09, np.cos((0.5 - (y + 0.5) / H) * np.pi))[:, None]
        )
        north = (raw[np.maximum(y - 1, 0), :, 1] - raw[np.minimum(y + 1, H - 1), :, 1]) / (2 * step)
        if tile:
            # Transform the local gnomonic height gradient to an east/north covector.
            x = (np.arange(W)[None, :] + 0.5 - 0.5 * W) * step / 5868
            v = (0.5 * H - y[:, None] - 0.5) * step / 5868
            sn, cs = np.sin(np.deg2rad(lat)), np.cos(np.deg2rad(lat))
            px, pz = cs - v * sn, sn + v * cs
            amp = np.sqrt(1 + x * x + v * v)
            xy = np.hypot(px, x)
            du = np.gradient(z, axis=1) / step

            def project(i, j, k):
                a = i * cs + k * sn
                return amp * (du * (j - x * a) + north * (k * cs - i * sn - v * a))

            east, north = (
                project(-x / xy, px / xy, 0),
                project(-px * pz / (amp * xy), -x * pz / (amp * xy), xy / amp),
            )
        # Cap slope response and fade high-frequency normal detail in optically thin veils.
        boost = gain * (0.26 + 0.74 * slab[:, :, 0])
        if k == 1:
            crown = np.clip((z - 7.6) / 3.43, 0, 1)
            boost *= 0.078 + 0.90 * crown * crown * (3.0 - 2 * crown)
            # Multi-scattering in near-vertical sides softens extreme slopes.
            tilt = np.hypot(east, north) * boost
            boost /= np.sqrt(1 + (tilt / (0.23 + 2 * crown)) ** 2)
        mag = np.hypot(east, north) * boost
        nz = 1 / np.sqrt(1 + mag**2)
        packed = np.stack([-east * boost * nz, -north * boost * nz, nz], axis=-1)
        normal[y] = np.clip(np.rint(127.5 * (1 + packed)), 0, 255)
        slab[:, :, 1] = (z - start) / (end - start)
        rgb[y] = np.clip(np.rint(slab * 255), 0, 255)
    Image.fromarray(rgb).save(dest / (name + ".png"), compress_level=3)
    Image.fromarray(normal).save(dest / (name + "-normal.png"), compress_level=3)
(dest / "weather.json").write_text(json.dumps(result, indent=2) + "\n")
