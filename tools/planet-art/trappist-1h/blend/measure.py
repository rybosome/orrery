"""Read-only checks in 8-bit display space for M1d and R2 versus Cycles.

Rectangles are upper-left pixel coordinates in each benchmark. Each sample
uses native rendered pixels in the corresponding rectangle. These statistics
compare tonal design, not literal pixel agreement with an illustration.
"""

import json
import sys
from pathlib import Path

import numpy as np
from PIL import Image

GLOBE = {
    "highland": (419, 148, 290, 108),
    "outcrops": (543, 376, 114, 31),
    "bite": (729, 534, 196, 196),
    "floor": (365, 469, 304, 360),
    "east": (946, 475, 168, 252),
    "edge": (1147, 510, 34, 220),
    "sweep": (468, 904, 205, 77),
    "western wall": (205, 548, 38, 106),
    "upper": (291, 501, 29, 25),
    "middle": (244, 597, 41, 55),
    "foot": (247, 634, 14, 16),
    "south": (261, 730, 26, 28),
}
WINDOW = {
    "plain": (1131, 319, 306, 514),
    "rim": (688, 392, 152, 292),
    "hold": (495, 632, 148, 191),
    "head": (771, 258, 81, 66),
    "shelf": (542, 570, 132, 24),
    "outboard": (100, 325, 198, 338),
    "large patch": (518, 771, 33, 22),
    "spur": (599, 654, 44, 36),
}


def examine(path, zones, render):
    with Image.open(path) as src:
        w, h = src.size
        pixels = np.asarray(src.convert("RGB"))
    data = {}
    for key, (x, y, dx, dy) in zones.items():
        if zones is GLOBE:
            gain = w * 0.91 / 1140.778 if render else 1.0
            if render:
                x, y = (x - 627.394) * gain + w / 2, (y - 628.197) * gain + h / 2
        else:
            gain = w / 1536
            x, y = x * gain, y * gain
        area = pixels[round(y) : round(y + dy * gain), round(x) : round(x + dx * gain)].astype(
            float
        )
        if not area.size:
            continue
        yvals = area @ [0.2126, 0.7152, 0.0722]
        data[key] = dict(
            medianRGB=np.round(np.median(area, axis=(0, 1)), 1).tolist(),
            Y_p10_p50_p90_p99_max=np.round(np.percentile(yvals, [10, 50, 90, 99, 100]), 1).tolist(),
        )
    return data


def run(ref, folder, stream):
    result = {"units": "Display code (0 to 255), Y' = 0.2126R' + 0.7152G' + 0.0722B'."}
    for zones, name, rendered in [(GLOBE, "M1d", "matched"), (WINDOW, "R2", "window")]:
        path = folder / (rendered + ".png")
        if not path.is_file():
            continue
        column = result[rendered] = {}
        for key, obj in ((name, ref / (name + ".png")), (rendered, path)):
            column[key] = examine(obj, zones, key == rendered)
        for k in column[name]:
            if k not in column[rendered]:
                continue
            print(
                k.ljust(15),
                *[str(column[c][k]["Y_p10_p50_p90_p99_max"]).ljust(40) for c in column],
                file=sys.stderr,
            )
    json.dump(result, stream, indent=2)
    stream.write("\n")


if __name__ == "__main__":
    run(Path(sys.argv[1]), Path(sys.argv[2]), sys.stdout)
