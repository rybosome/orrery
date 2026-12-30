"""Survey starward along the generated grid. Use 57 m increments in X and interpolate Y at the crossings."""

import hashlib
import json
import math
import sys
from pathlib import Path

import numpy as np

raw, folder = map(Path, sys.argv[1:])
cfg = json.loads((folder / "settings.json").read_text())
assert hashlib.sha256(raw.read_bytes()).hexdigest() == cfg["mesh"]
with raw.open("rb") as f:
    nx, ny = map(int, np.fromfile(f, dtype="<u4", count=2))
    grid = np.fromfile(f, dtype="<f4").reshape(ny, nx, 7)
sx, sy = 106 / (nx - 1), 150 / (ny - 1)
y, x = np.nonzero(grid[:, :, 6] > 0.20)
stride = max(1, (len(x) + 3999) // 4000)
x, y = x[::stride], y[::stride]
p = grid[y, x]
angle = math.radians(62)
step_x = np.arange(1, nx)
dist = sx * step_x / math.cos(angle)
step_y = np.tan(angle) * sx * step_x / sy


def heights(xx, yy):
    ok = (xx + step_x < nx) & (yy + step_y < ny - 1)
    i = xx + step_x[ok]
    j = yy + step_y[ok]
    base = j.astype(int)
    z = grid[base, i, 2] * (1 - (j - base)) + grid[base + 1, i, 2] * (j - base)
    return z - grid[yy, xx, 2], dist[ok]


def summarize(v):
    return [round(a, 4) for a in np.percentile(v, [5, 50, 95])]


rows = []
for x0, y0 in zip(x, y):
    rise, d = heights(x0, y0)
    theta = np.rad2deg(np.arctan2(rise, d))
    idx = np.flatnonzero(theta > 6.70)[0]
    rows.append([d[idx], rise[idx], theta.max(), d[theta.argmax()]])
Q = np.array(rows)
mask = p[:, 0] > -23
result = {
    "columns_p05_median_p95": [
        "distance_to_first_screen_km",
        "rise_km",
        "max_elevation_deg",
        "distance_to_highest_elevation_km",
    ]
}
for name, take in [
    ("all", np.ones(len(p), bool)),
    ("fork", mask),
    ("near_arm", mask & (p[:, 0] > -9) & (p[:, 1] < -17.5)),
    ("other_arm", mask & (p[:, 0] > -9) & (p[:, 1] > -14)),
]:
    result[name] = {"N": int(take.sum()), "values": [summarize(c) for c in Q[take].T]}
(folder / "profiles.json").write_text(json.dumps(result, indent=2) + "\n")
print(result)
