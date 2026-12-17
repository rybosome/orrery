"""A few uncalibrated, shot-to-shot median color checks in display RGB.
Registration uses the visible limb. Values never enter the terrain evaluator.
"""

import argparse
from pathlib import Path

import numpy as np
from PIL import Image

cli = argparse.ArgumentParser(description=__doc__)
cli.add_argument("build", type=Path)
root = cli.parse_args().build
files = ("approved/mixed.png", "blender/matched.png", "orrery/matched.png", "orrery-warm/matched.png")
zones = {
    "old NW": (-0.37, 0.45, 0.14),
    "shelf NE": (0.41, 0.38, 0.157),
    "plains N": (0.04, 0.43, 0.092),
    "plains W": (-0.43, 0.02, 0.107),
    "plains SE": (0.39, -0.38, 0.14),
    "deep SW": (-0.21, -0.52, 0.17),
    "basin": (0.05, -0.18, 0.082),
    "spur": (0.09, 0.015, 0.06),
    "crest": (-0.46, 0.33, 0.051),
}
for name in files:
    p = root / name
    if not p.is_file():
        continue
    with Image.open(p) as im:
        a = np.asarray(im.convert("RGB"))
    print(name)
    x, y, r = (603, 627, 595) if name.startswith("approved") else (len(a) / 2, len(a) / 2, len(a) * 0.455)
    for z, (u, v, d) in zones.items():
        j, i = round(x + u * r), round(y - v * r)
        k = round(r * d)
        box = a[i - k : i + k, j - k : j + k]
        print(
            f"{z:11s}",
            np.median(box, axis=(0, 1)).astype(int),
            np.percentile(box[:, :, 1], [5, 95]).astype(int),
        )
