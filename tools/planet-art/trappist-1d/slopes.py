"""Report the steepest and typical slopes for each terrain grid."""

import argparse
import json
from pathlib import Path

import numpy as np
import tifffile

arg = argparse.ArgumentParser(description=__doc__)
arg.add_argument("build", type=Path)
args = arg.parse_args()
for name in ("maps", "tile", "crest", "notch", "outcrop"):
    folder = args.build / name
    grid = tifffile.memmap(folder / "elevation-km.tif")
    h, w = grid.shape
    meta = json.loads((folder / "bake.json").read_text())
    step = meta["km_step"]
    worst = []
    subsample = []
    for y in range(0, h - 1, 64):
        a = grid[y : y + 65]
        if name == "maps":
            lat = 90 - 180 * (y + 0.5 + np.arange(len(a) - 1)) / h
            scale = np.cos(np.radians(lat))[:, None]
        else:
            scale = 1
        grad = np.hypot(np.diff(a[:-1], axis=1) / scale, np.diff(a, axis=0)[:, :-1]) / step
        i, j = np.unravel_index(np.argmax(grad), grad.shape)
        worst.append((float(grad[i, j]), int(j), int(y + i)))
        subsample.append(grad[::4, ::4])
    vals = np.percentile(np.concatenate(subsample), [50, 95, 99, 99.95, 99.995])
    print(name, "Angle at percentiles", np.degrees(np.arctan(vals)).round(2))
    for slope, x, y in sorted(worst, reverse=True)[:5]:
        at = (
            (360 * (x + 0.5) / w - 90, 90 - 180 * (y + 0.5) / h)
            if name == "maps"
            else (step * (x + 0.5 - w / 2), step * (h / 2 - y - 0.5))
        )
        print("   %5.1f°  at (%8.2f, %8.2f)" % (np.degrees(np.arctan(slope)), *at))
