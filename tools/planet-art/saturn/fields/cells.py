"""Local circulation guides for unresolved cloud tracers. Strength, direction and radius are reconstructions."""

import json

import numpy as np


def cells(out, seed=290825):
    rng = np.random.default_rng(seed)
    markers = np.loadtxt(out / "triggers.csv", delimiter=",")
    cells = []
    for lon, lat, signal, cc, _support, _drift in markers:
        # Weaken ordinary belt edge fluctuations. Preserve the strong isolated high-latitude complexes.
        strength = np.clip((abs(signal) - 0.007) / 0.007, 0.18, 1.3)
        if abs(lat) < 22 or cc < 0.22:
            strength *= 0.68
        if strength < 0.24 and rng.random() < 0.62:
            continue
        sy = rng.uniform(0.26, 0.67) * (0.83 + 0.42 * strength)
        sx = sy * rng.uniform(1.16, 2.42) * (1.24 if abs(lat) < 22 else 1.0)
        turns = rng.choice([-1.0, 1.0]) * rng.uniform(0.52, 2.64)
        cells.append([lon, lat, sx, sy, np.sign(signal), turns, strength])
    measured = len(cells)
    # Use synthetic ensembles outside observed polar coverage.
    for sign, n in [(1, 30), (-1, 17)]:
        for lon in rng.uniform(0.0, 360.0, n):
            r = rng.uniform(4.1, 14.87) if sign > 0 else rng.uniform(4.05, 10.3)
            sy = rng.uniform(0.16, 0.51)
            sx = sy * rng.uniform(1.02, 1.66)
            cells.append(
                [
                    lon,
                    sign * (90 - r),
                    sx,
                    sy,
                    rng.choice([-1.0, 1.0, 1.0, 1.0]),
                    rng.uniform(-2.9, 2.9),
                    rng.uniform(0.26, 0.88),
                ]
            )
    np.savetxt(out / "work/cells.txt", cells, fmt="%.9f")
    (out / "cells.json").write_text(
        json.dumps(
            {
                "header": "lonE,graphicLat,along,across,sign,turnRadians,strength",
                "anchoredCount": measured,
                "syntheticPolarCount": len(cells) - measured,
                "cells": np.round(cells, 9).tolist(),
            },
            indent=1,
        )
        + "\n"
    )
