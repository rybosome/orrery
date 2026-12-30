"""Probe the same visible grains in the displaced R2 view across the lighting tests.

The overhead illumination plate provides a conservative high-reflectance
interior sample. This image-space check cannot measure terrain shelter or
volatile stability. The terrain analysis uses the actual deposit mask.
"""

import json
import sys
from pathlib import Path

import numpy as np
from PIL import Image


def read(path):
    with Image.open(path) as image:
        return np.array(image.convert("RGB"), dtype=np.float32)


def check(root):
    groups = {
        name: json.loads((root / name / "cameras.json").read_text())
        for name in (".", "native", "direct")
    }
    keys = ("window", "windowFull", "windowLow", "windowReverse")
    camera_keys = ("location", "aspect", "fov", "shiftX", "shiftY", "distance", "lon", "lat")
    initial = groups["."]["stations"]["window"]
    for name, group in groups.items():
        for key in keys:
            station = group["stations"][key]
            assert all(station[k] == initial[k] for k in camera_keys)
        assert group["relief"] == 1
        assert group["wide_width"] == groups["."]["wide_width"]
        assert group["samples"] == groups["."]["samples"]
        assert abs(group["direct_energy"] - groups["."]["direct_energy"]) < 1.0e-6
    assert groups["direct"]["sky"] == 0
    assert groups["native"]["facet"] == groups["native"]["inset_facet"] == 1
    assert groups["native"]["frost"] == 0
    reference = read(root / "windowFull.png")
    # Use a blue excess to reject exposed warm rock, then sample only the
    # inner part of each selected patch to exclude partial coverage at edges.
    first = (reference[:, :, 2] > reference[:, :, 0] + 7) & (reference[:, :, 1] > 130)
    mask = np.logical_and.reduce(
        [np.roll(first, (i, j), (0, 1)) for i in range(-1, 2) for j in range(-1, 2)]
    )
    assert mask.sum() > 100
    x, y = np.nonzero(mask)[::-1]
    result = dict(
        selection="Same image positions from displaced windowFull, G > 130 and B-R > 7 in the surrounding 3x3 samples.",
        units="8-bit sRGB display codes, encoded luma Y' with 0.2126 / 0.7152 / 0.0722 weights.",
        count=int(mask.sum()),
        bounds_xyxy=[int(x.min()), int(y.min()), int(x.max()), int(y.max())],
        views={},
    )
    for k in (*keys, "native/window", "direct/window"):
        arr = read(root / (k + ".png"))
        assert arr.shape == reference.shape
        rgb = arr[mask]
        levels = rgb @ [0.2126, 0.7152, 0.0722]
        result["views"][k] = dict(
            median_rgb=np.median(rgb, axis=0).tolist(),
            y10_50_90=np.round(np.percentile(levels, [10, 50, 90]), 2).tolist(),
            nonzero=int(np.count_nonzero(levels)),
        )
    return result


if __name__ == "__main__":
    print(json.dumps(check(Path(sys.argv[1])), indent=2))
