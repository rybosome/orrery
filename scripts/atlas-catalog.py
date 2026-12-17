"""Build the two independent reference layers. See docs/star-atlas.md for sources."""

import csv
import gzip
import json
import math
from pathlib import Path
import sys

LY_PER_PC = 3.26156
OUTPUT = Path("public/static/atlas")
NAMES = {
    "Melotte_22": "Pleiades",
    "Melotte_25": "Hyades",
    "Melotte_111": "Coma Berenices",
    "IC_2602": "Southern Pleiades",
    "NGC_2632": "Beehive",
    "NGC_2516": "Southern Beehive",
    "NGC_3532": "Wishing Well",
    "NGC_4755": "Jewel Box",
    "NGC_6475": "Ptolemy Cluster",
    "NGC_6405": "Butterfly Cluster",
    "NGC_2682": "Messier 67",
    "NGC_2168": "Messier 35",
    "NGC_2287": "Messier 41",
    "NGC_1039": "Messier 34",
    "NGC_869": "NGC 869",
    "NGC_6530": "NGC 6530",
    "NGC_6611": "NGC 6611",
    "NGC_2244": "NGC 2244",
    "NGC_6231": "NGC 6231",
}


def stars(source):
    for row in csv.DictReader(source):
        distance = float(row["dist"]) * LY_PER_PC
        if not 0 < distance <= 1750 or row["comp"] != "1":
            continue

        # J2000 equatorial to Galactic, followed by screen axes (-Y, -X).
        a, b, c = [float(row[k]) * LY_PER_PC for k in "xyz"]
        x = -0.05487556 * a - 0.87343709 * b - 0.483835 * c
        y = 0.49410943 * a - 0.44482963 * b + 0.74698224 * c
        z = -0.86766615 * a - 0.19807637 * b + 0.45598378 * c
        name = row["proper"].strip()
        mag = float(row["mag"])
        # Thin the distant, faint background deterministically. Keep named stars.
        if not name and (abs(z) > max(29, distance * 0.22) or
                         (distance > 100 and mag > 7.1 and int(row["id"]) % 3)):
            continue
        label = name or ("HIP " + row["hip"] if row["hip"] else row["gl"] or "HD " + row["hd"])
        yield [round(-y, 3), round(-x, 3), round(distance, 2), round(mag, 1), label, bool(name)]


def clusters(source):
    for row in csv.reader(source, delimiter="\t"):
        if len(row) != 5 or not row[4].strip().isdigit():
            continue
        x, y, z = map(float, row[1:4])
        # Approximate heliocentric offsets from Galactocentric coordinates in pc.
        x += 8122
        z -= 20.8
        distance = math.hypot(x, y, z) * LY_PER_PC
        if distance > 23500 or abs(z) * LY_PER_PC > 2500:
            continue
        yield [round(-y * LY_PER_PC, 1), round(-x * LY_PER_PC, 1), round(distance),
               int(row[4]), NAMES.get(row[0].strip(), "")]


def build(layer, path):
    with open(path, encoding="utf-8", newline="") as source:
        rows = sorted(layer(source), key=lambda row: row[2])
    if not rows:
        raise ValueError(f"No {layer.__name__} found in {path}")
    data = json.dumps(rows, separators=(",", ":")).encode()
    (OUTPUT / (layer.__name__ + ".bin")).write_bytes(gzip.compress(data, mtime=0))
    print(len(rows), layer.__name__)


if __name__ == "__main__":
    build(stars, sys.argv[1])
    build(clusters, sys.argv[2])
