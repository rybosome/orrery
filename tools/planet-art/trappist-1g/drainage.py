"""Sample every ice path from the baked numerical field, conserving endpoint positions."""

import json
import sys
from pathlib import Path

import numpy as np

from audit import R, basis, charts, field
from surface import centre


def sample(a, v, name):
    h, w = a.shape[:2]
    if name == "maps":
        i = w * (0.5 + np.arctan2(v[:, 1], v[:, 0]) / (2 * np.pi)) - 0.5
        j = h * (0.5 - np.arcsin(v[:, 2]) / np.pi) - 0.5
        valid = np.ones(len(v), bool)
    else:
        q = v @ basis(name).T
        i = w * (0.5 + q[:, 1] / q[:, 0] * R / charts[name][2]) - 0.5
        j = h * (0.5 - q[:, 2] / q[:, 0] * R / charts[name][2]) - 0.5
        valid = (q[:, 0] > 0) & (i > 2) & (j > 2) & (i < w - 3) & (j < h - 3)
    x = np.floor(i[valid]).astype(int) % w
    y = np.floor(j[valid]).astype(int)
    u = (i[valid] % 1)[:, None]
    z = (j[valid] % 1)[:, None]
    out = np.full((len(v), a.shape[2]), np.nan)
    out[valid] = (1 - z) * (a[y, x] * (1 - u) + a[y, (x + 1) % w] * u) + z * (
        a[y + 1, x] * (1 - u) + a[y + 1, (x + 1) % w] * u
    )
    return out


def profiles(root, step):
    zones = {k: field(root, k) for k in charts}
    results = {}
    for c in json.loads((root / "controls.json").read_text())["paths"]:
        if c["kind"] != "stream":
            continue
        p, d = centre(c["points"], 3)
        t = np.linspace(0, d[-1], max(3, round(d[-1] / step) + 1))
        v = np.stack([np.interp(t, d, y) for y in p.T], 1)
        v /= np.linalg.norm(v, axis=1, keepdims=True)
        stats = {}
        for zone, grid in zones.items():
            q = sample(grid, v, zone)
            valid = np.isfinite(q[:, 3])
            if np.count_nonzero(valid) < 2:
                continue
            z = q[valid, 3]
            dh = np.diff(q[:, 3])
            stats[zone] = dict(
                count=len(z),
                start_m=round(z[0], 2),
                finish_m=round(z[-1], 2),
                worstRise_m=round(np.nanmax(dh), 2),
                uphill=int((dh > 0).sum()),
                maxRock=round(np.nanmax(q[:, 7]), 4),
                profile_m=np.round(z, 2).tolist(),
            )
        results[c["id"]] = {"km": round(t[-1], 2), "stationGapKm": round(t[1], 2), "height": stats}
    return results


if __name__ == "__main__":
    p = profiles(Path(sys.argv[1]), float(sys.argv[2]) if len(sys.argv) > 2 else 20)
    for name, f in p.items():
        print(
            name,
            " ".join(
                "%s %.1f→%.1f m, %d↑ max %.2f m, %.2f rock"
                % (k, g["start_m"], g["finish_m"], g["uphill"], g["worstRise_m"], g["maxRock"])
                for k, g in f["height"].items()
            ),
            file=sys.stderr,
        )
    print(json.dumps(p, indent=2))
