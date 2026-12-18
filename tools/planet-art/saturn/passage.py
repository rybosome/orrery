"""Recreate the 541 approved camera positions without baking a movie into Git."""

import argparse
import json
import math
from pathlib import Path

import numpy as np

HERE = Path(__file__).resolve().parent
record = json.loads(
    (HERE.parents[2] / "docs/planet-art/saturn/benchmark/stations.json").read_text()
)
columns = [
    "width",
    "height",
    "samples",
    "focalPx",
    "offsetX",
    "offsetY",
    "lonE",
    "latCentric",
    "distanceEquatorial",
    "sunLon",
    "sunLat",
    "rollFromNorthTowardEast",
]
target = {
    "surfaceIAUSaturnKm": [58658.187689756705, 4140.018348886102, 11909.256271142322],
    "solarPlaneIAUSaturnKm": [76836.4613830091, 29698.32393385925, 0.0],
    "solarRadiusKm": 82376.16307126162,
    "solarIncidenceCosine": 0.49080899007327505,
    "viewPlaneIAUSaturnKm": [84623.67095455887, -20194.90812493479, 0.0],
    "foregroundRadiusKm": 87000.00000000004,
    "foreground": "C",
    "focalLengthPx": 3900,
}
b2 = record["color"]
stations = {
    key: [entry[column] for column in columns] for key, entry in record["views"].items()
}


def xyz(e, b):
    a, t = np.deg2rad([e, b])
    return np.array([np.cos(a) * np.cos(t), np.sin(a) * np.cos(t), np.sin(t)])


def smooth(a, b, x):
    v = min(1, max(0, (x - a) / (b - a)))
    return v * v * (3 - 2 * v)


def mix(a, b, z):
    return a + (b - a) * z


def path():
    pt = np.array(target["surfaceIAUSaturnKm"]) / 60268
    x0, x1 = stations["threads"], stations["lit"]
    w, h = x1[:2]
    light = xyz(*x0[9:11])
    ray = pt - light * (pt[2] / light[2])
    assert np.allclose(ray * 60268, target["solarPlaneIAUSaturnKm"])
    result = []
    for frame in range(541):
        sec = frame / 30
        # Hold the same cloud point at screen center, widen into the lit portrait,
        # then move vertically across the plane with fixed azimuth.
        dolly = smooth(5, 11, sec)
        b = -10 - 14 * smooth(0, 5, sec) + 6 * dolly + 36 * smooth(11.4, 17.8, sec)
        if abs(b) < 1e-10:
            b = 0.0
        lon = mix(x0[6], x1[6], smooth(5.3, 11, sec))
        D = mix(x0[8], x1[8], dolly)
        f = D * math.exp(
            mix(math.log(x0[3] / x0[0] * w / x0[8]), math.log(x1[3] / x1[8]), dolly)
        )
        f = x1[3] if dolly == 1 else f
        axis = xyz(lon, b)
        east = xyz(lon + 90, 0)
        up = np.cross(axis, east)
        scale = f * (1 - smooth(5.3, 10, sec)) / (D - axis @ pt)
        dx, dy = scale * (east @ pt), -scale * (up @ pt)
        camera = D * axis
        if sec <= 5:
            projected = camera + (pt - camera) * camera[2] / (camera[2] - pt[2])
            radius = np.linalg.norm(projected) * 60268
        else:
            radius = None
        args = [w, h, 32, f, dx, dy, lon, b, D, *x0[9:11], 0]
        result.append(
            dict(
                index=frame,
                timeSec=sec,
                station=args,
                phaseDeg=np.rad2deg(np.arccos(axis @ light)),
                foregroundAtCenterKm=radius,
            )
        )
    for ix, k in [(330, "lit"), (534, "unlit")]:
        assert np.allclose(result[ix]["station"], stations[k], atol=1e-11, rtol=0)
    assert result[438]["station"][7] == 0
    return dict(
        frames=result,
        fps=30,
        target=target,
        etSec=0,
        treatment=b2,
        columns=columns,
        sun=light.tolist(),
        shadowKm=60268 * np.linalg.norm(ray),
    )


if __name__ == "__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("viewer", type=Path)
    viewer = cli.parse_args().viewer
    viewer.mkdir(exist_ok=True, parents=True)
    sequence = path()
    (viewer / "motion.json").write_text(json.dumps(sequence, indent=1) + "\n")
    print(
        len(sequence["frames"]),
        "poses with fixed light. Shadow radius (km)",
        sequence["shadowKm"],
    )
