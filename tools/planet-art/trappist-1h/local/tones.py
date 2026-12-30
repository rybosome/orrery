"""Encoded display luminance in fixed windows, for a qualitative check against L3."""

import json
import sys
from pathlib import Path

import numpy as np
from PIL import Image

root, source = map(Path, sys.argv[1:])


def read(path):
    return np.asarray(Image.open(path).convert("RGB"), dtype="f")


def survey(path):
    rgb = read(path)
    assert rgb.shape == (1024, 1536, 3)
    grey = rgb @ np.array([0.2126, 0.7152, 0.0722])
    boxes = {
        "upper_silver": (547, 586, 657, 625),
        "lower_silver": (676, 689, 748, 705),
        "stone_inside_fork": (841, 616, 932, 642),
        "lit_right_shoulder": (1252, 604, 1480, 767),
        "dark_rear_slope": (322, 179, 667, 326),
    }
    values = {}
    for k, (x, y, u, v) in boxes.items():
        a = grey[y:v, x:u]
        values[k] = [round(float(s), 1) for s in np.percentile(a, [10, 50, 90, 99])]
    values["thin_edge_peak_p95"] = round(
        float(np.percentile(grey[487:585, 946:1115].max(axis=0), 95)), 1
    )
    return values


def white(path):
    rgb = read(path)
    return round(float(100 * np.mean(np.any(rgb == 255, axis=2))), 3)


details = {
    "values": "Encoded Y, 10th / 50th / 90th / 99th percentiles unless noted",
    "L3": survey(source),
    "matched": survey(root / "matched.png"),
    "percent_pixels_at_255_in_one_or_more_channels": {
        name: white(root / (name + ".png"))
        for name in ["matched", "reverse", "high", "overhead", "close"]
    },
}
(root / "tones.json").write_text(json.dumps(details, indent=2) + "\n")
print(details)
