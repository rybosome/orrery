"""Verify the original 10 km reference before building the fine profile."""

import json
from pathlib import Path

import numpy as np

from fetch import SOURCES

REG = json.loads(Path(__file__).with_name("registration.json").read_text())
LO, HI = 66500, 141500
X = np.arange(LO + 0.5, HI)


def regions():
    labels = np.zeros_like(X, dtype=int)
    for i, (a, b) in enumerate(
        (
            (74491, 91975),
            (91975, 117570),
            (117570, 122050),
            (122050, 136770),
            (139600, 140840),
            (66900, 74491),
            (136770, 139380),
        ),
        1,
    ):
        labels[(X >= a) & (X < b)] = i
    return labels


REGIONS = regions()
REGIONS.setflags(write=False)


def scan(inputs):
    checks = {}
    depth = None
    for name, meta in REG["scans"].items():
        tab = inputs / (name + ".TAB")
        r, t, m, flag = np.loadtxt(
            tab, delimiter=",", usecols=(0, 4, 5, 11), unpack=True
        )
        k = (r >= 74491) & (r < 136770)
        assert (
            np.all(flag[k] == meta["noteFlag"])
            and np.all(t[k] != -1)
            and np.all(m[k] > 0)
        )
        assert sum(k) == 6227 and sum(t[k] >= m[k]) == meta["atOrAboveCeiling"]
        tau = np.clip(t, 0, np.maximum(0, m))
        checks[name] = {
            "file": SOURCES[tab.name],
            "flags": meta["noteFlag"],
            "saturated": meta["atOrAboveCeiling"],
            "regions": {},
        }
        for region, (a, b) in dict(
            **REG["nominalRangesKm"], In=[132900, 133400], Out=[133770, 134250]
        ).items():
            p = tau[(r >= a) & (r < b)]
            c = {
                e: float(-np.mean(np.expm1(-p / np.sin(np.deg2rad(e)))))
                for e in (90, 18, 5, 1)
            }
            checks[name]["regions"][region] = c
            if region in REG["nominalRangesKm"]:
                assert abs(c[90] - meta["meanBlockedFractionProxy"][region]) < 0.000006
        assert sum((r >= 133423) & (r < 133745) & (tau < 0.1)) == 31
        if meta["noteFlag"] == 0:
            assert np.all(flag[(r >= LO) & (r < HI)] == 0)
            j = np.searchsorted((r[:-1] + r[1:]) * 0.5, X)
            depth = np.where((REGIONS > 0) & (REGIONS < 5), tau[j], 0.0)
            # Remove the local baseline under F's extended wings, preserving both cores.
            f = (r > 139500) & (r < 140450)
            center = r[f][np.argmax(tau[f])]
            # Preserve the 140,220 km reference of the historical 10 km scan.
            # The final 1 km mask centers F at 140,224 km in material.recover.
            df = X[REGIONS == 5] - 140220
            at = np.interp(df + center, r, t)
            base = np.interp(
                df,
                [-330, 330],
                [
                    np.median(at[(df > -480) & (df < -240)]),
                    np.median(at[(df > 240) & (df < 480)]),
                ],
            )
            depth[REGIONS == 5] = np.maximum(0, at - base - 0.0017) * np.clip(
                (460 - abs(df)) / 190, 0, 1
            )
            checks["F"] = {
                "peakKm": float(center),
                "translatedBy": float(140220 - center),
                "EWkm": float(depth[REGIONS == 5].sum()),
            }
    if depth is None:
        raise ValueError("No unflagged scan available for fallback")
    return depth, checks
