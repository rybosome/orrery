"""Variable-width filament sources at selected returning folds."""

import json
from pathlib import Path

import numpy as np
from scipy.interpolate import CubicSpline


def build(dst):
    marks = json.loads(Path(__file__).with_name("filaments.json").read_text())
    # 48° by 24°, 80 samples/degree, corresponding to wake region bounds.
    plane = np.zeros((1920, 3840), "f")
    for label, dye, radius, guide in marks["trails"]:
        xy = np.array(guide)
        s = np.r_[0, np.linalg.norm(np.diff(xy, axis=0), axis=1).cumsum()]
        t = np.linspace(0, s[-1], int(s[-1] * 100))
        xy = CubicSpline(s, xy, bc_type="natural")(t)
        px = (xy - [40, -6]) * [80, -80] - 0.5
        tail = np.minimum(t, s[-1] - t)
        u = np.minimum(1.0, tail / min(1.4, s[-1] / 3))
        env = u * u * (3 - 2 * u)
        half = np.ceil(80 * radius * 1.86).astype(int)
        y, x = np.mgrid[-half : half + 1, -half : half + 1].astype("f")
        stamp = np.zeros_like(plane)
        for (cx, cy), k in zip(px, env):
            ix, iy = round(cx), round(cy)
            slab = stamp[iy - half : iy + half + 1, ix - half : ix + half + 1]
            d = ((x + np.float32(ix - cx)) ** 2 + (y + np.float32(iy - cy)) ** 2) / (
                80 * radius * (0.55 + 0.45 * k)
            ) ** 2
            wave = (np.maximum(0, 1 - d * 0.31) ** 3) * k
            np.maximum(slab, wave, out=slab)
        plane += stamp * dye
    plane.astype("<f4").tofile(dst)
