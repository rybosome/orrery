"""Stress the angle-difference and equal-elevation branches of transmission."""

import numpy as np

from precision import exact, lut, stats, texture


def validate(source, power):
    W = 8192
    with np.load(source / "master/fields.npz") as master:
        t = master["tau"]
    r = 66500 + 75000 * (np.arange(W) + 0.5) / W
    main = (r > 74520) & (r < 136740)
    a = texture(W, source / "compact")
    err = []
    for obs in [0.03, 0.1, 0.3, 1, 3, 8, 12, 14.95, 18, 21, 23.73, 26.7, 30, 60, 85]:
        m = np.sin(np.deg2rad(obs))
        T = lut(a, r, m, 75000 / W, power)[:, 0]
        ray = exact(t, r, m, 75000 / W)
        for solar in [0.03, 0.1, 0.3, 1, 3, 8, 12, 14.95, 18, 21, 23.73, 26.7]:
            s = np.sin(np.deg2rad(solar))
            T0 = lut(a, r, s, 75000 / W, power)[:, 0]
            limit = lut(a, r, (m + s) * 0.5, 75000 / W, power)[:, 1] * (2 * s) / (s + m)
            delta = np.clip((abs(m - s) / (m + s) - 0.035) / (0.12 - 0.035), 0, 1)
            k = delta * delta * (3 - 2 * delta)
            result = (
                limit * (1 - k) + k * np.maximum(0.0, s * (T - T0) / (m - s))
                if m != s
                else limit
            )
            ref = (
                s * (ray[:, 0] - exact(t, r, s, 75000 / W)[:, 0]) / (m - s)
                if m != s
                else ray[:, 1]
            )
            assert np.all((result >= 0) & (result <= 1.0001))
            diff = result - ref
            err.append(
                {
                    "observer": obs,
                    "solar": solar,
                    "allRadii": stats(diff),
                    "main": stats(diff[main]),
                }
            )
    return {
        "pairs": len(err),
        "raysEach": W,
        "worstAllRms": max(err, key=lambda x: x["allRadii"]["rms"]),
        "worstMainRms": max(err, key=lambda x: x["main"]["rms"]),
        "worstIndividual": max(err, key=lambda x: x["allRadii"]["max"]),
    }
