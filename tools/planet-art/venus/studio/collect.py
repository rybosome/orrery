"""Export minimal camera records, omitting user interface and kernel metadata."""

import argparse
import json
import math
from pathlib import Path

FIELDS = ["eye", "up", "right", "sun", "rangeKm", "phase", "diameter"]
HERE = Path(__file__).resolve().parent


def read(path):
    return json.loads(path.read_text())


def save(path, data):
    path.write_text(json.dumps(data, indent=2, ensure_ascii=False) + "\n")


def collect(approved, stations):
    rows = {}
    base = read(approved / "stills/stations.json")
    for key in [
        "portrait",
        "glance",
        "focus",
        "near",
        "fold",
        "large",
        "full",
        "morning",
        "quarter",
        "dusk",
        "crescent",
        "thin",
        "uvi",
    ]:
        row = base[key]
        rows[key] = {k: row[k] for k in [*FIELDS, "canvas", "offsetRxy"]}
    for name, row in read(approved / "camera/cameras.json")["cases"].items():
        rows["study-" + name] = {k: row[k] for k in FIELDS} | {"canvas": [800, 800]}
    rows["clock"] = rows["portrait"] | {"canvas": [480, 480], "diameter": 420}
    for name, row in read(stations)["stations"].items():
        rows["sol-" + name] = {
            k: row[k] for k in [*FIELDS, "etSec", "sunDistanceKm"]
        } | {"canvas": [800, 800]}
    for phase in (0, 170, 175):
        row = rows["portrait"]
        a = math.radians(phase)
        sun = [
            x * math.cos(a) + y * math.sin(a) for x, y in zip(row["eye"], row["right"])
        ]
        rows[f"flux-{phase}"] = row | {
            "sun": sun,
            "phase": phase,
            "rangeKm": 395 * 6121.8,
            "diameter": 704,
            "canvas": [800, 800],
        }
    save(HERE / "stations.json", rows)
    passage = read(approved / "passage/passage.json")
    # Position and basis follow a great circle. A single phase angle recovers all
    # three basis vectors by rotating the base station about its fixed Up axis.
    track = [
        [f["phase"], f["rangeKm"], f["diameter"], *f["offsetRxy"]]
        for f in passage["frames"]
    ]
    text = ",\n".join("  " + json.dumps(row) for row in track)
    (HERE / "flight.json").write_text("[\n" + text + "\n]\n")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("approved", type=Path)
    parser.add_argument("stations", type=Path)
    args = parser.parse_args()
    collect(args.approved, args.stations)
