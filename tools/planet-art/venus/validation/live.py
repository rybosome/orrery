"""Track the cloud bands on ordinary Sol endpoint replays with a stationary J2000 camera."""

import json
import sys
from pathlib import Path

import numpy as np
from PIL import Image

from track import POINTS, advect, project, track

root = Path(sys.argv[1])
directory = root / "timing"
data = json.loads((directory / "capture.json").read_text())
assert data["complete"]
s = json.loads((root / "stations.json").read_text())["stations"]["tilted"]
s["canvas"] = [800, 800]
series = data["clock"]["series"]
sec = data["clock"]["simulatedSec"]
elapsed = data["clock"]["elapsedSec"]
rate = sec / elapsed
spin = -1.4813688 / 24  # IAU Venus degrees per hour
start, end = [
    (row["et"] - 535760153.36768335) / 3600 for row in [series[0], series[-1]]
]
t0 = (s["etSec"] - 535760153.36768335) / 3600
first, last = [
    np.asarray(Image.open(directory / "crops/live" / f"fixed-{tag}.png"))[:, :, 1]
    for tag in ["start", "end"]
]
features = {}
for name, (lon, lat) in POINTS.items():

    def xyz(time, lon=lon, lat=lat):
        l, b = advect(lon, lat, time, False)
        return project(l + spin * (time - t0), b, s)

    xy = xyz(start)
    expected = xyz(end) - xy
    match = track(first, last, xy, expected, elongated=name == "ribbon")
    features[name] = dict(start=xy.tolist(), predictedPx=expected.tolist(), **match)

# Each whole-frame-bloom render sends two Venus draw calls (bloom + radiance).
# Verify close pairing before using their timestamps as a frame interval proxy.
draws = np.array(json.loads((directory / "live/draw-times.json").read_text()))
draws = draws[(draws >= series[0]["ms"]) & (draws <= series[-1]["ms"])]
pairs = draws.reshape(-1, 2)
gap = np.diff(pairs, axis=1)
dt = np.diff(pairs[:, 0])
assert gap.max() < dt.min(), "Draw pairs were ambiguous in this run"
report = {
    "measuredRate": rate,
    "simulatedSec": sec,
    "realSec": elapsed,
    "atmosphereWestDeg": sec / 3600 * 3.325,
    "solidWestDeg": -sec / 3600 * spin,
    "projectedTracking": features,
    "units": "Pixels in a centered 800-square crop, right and down positive. Time in milliseconds.",
    "drawPairs": len(pairs),
    "maxGapInsidePairMs": float(gap.max()),
    "shortestIntervalMs": float(dt.min()),
    "medianMs": float(np.median(dt)),
    "p95Ms": float(np.percentile(dt, 95)),
    "maxMs": float(dt.max()),
}
report["cadence"] = {}
for folder in ["cadence", "swiftshader"]:
    record = json.loads((root / folder / "capture.json").read_text())
    assert record["complete"] and record["hashes"] == data["hashes"]
    samples = np.array(record["cadence"]["samples"])
    changed = np.diff(samples[:, 1]) > 0
    render_intervals = np.diff(samples[1:, 0][changed])
    elapsed_ms = samples[-1, 0] - samples[0, 0]
    count = int(changed.sum())
    report["cadence"][folder] = {
        "renderer": record["hardware"]["gpu"],
        "sampleMs": elapsed_ms,
        "intervalsWithDraws": count,
        "activeHz": count * 1000 / elapsed_ms,
        "p50Ms": float(np.median(render_intervals)),
        "p95Ms": float(np.percentile(render_intervals, 95)),
    }
assert abs(rate - 60) < 0.5
assert all(m["ncc"] > 0.9 and m["error"] < 1 for m in features.values())
assert data["clock"]["reverse"][1]["et"] < data["clock"]["reverse"][0]["et"]
(root / "live.json").write_text(json.dumps(report, indent=2) + "\n")
print(json.dumps(report, indent=2))
