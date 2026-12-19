"""Read the actual kernels through CSPICE, independently of the Chebyshev grid."""

import argparse
import csv
import json
from pathlib import Path

import numpy as np
import spiceypy as spice

from dynamics import BOUNDS, DAY, EPOCH, HERE, MODEL, NAMES, PHYSICAL, ROOT, ZERO, track

PUBLIC = ROOT.parents[1] / "public/static/kernels"
PACK = json.loads((ROOT / "pack.json").read_text())
BODIES = PACK["bodies"]
CENTER = PACK["barycenter"]["name"]
FRAME = PACK["frame"]["name"]
START, END = ZERO + (np.array(PACK["coverageDaysFromEpoch"], dtype=float) + EPOCH) * DAY


def samples():
    # Every integer day covers all joins in all candidate layouts. Include both
    # adjacent representable doubles and +/- 1 second.
    rng = np.random.default_rng(47)
    edges = np.arange(START, END + 1, DAY)
    jitter = (
        edges[:-1, None] + (np.arange(4) + rng.random((len(edges) - 1, 4))) * DAY / 4
    ).ravel()
    guides = []
    for obj in BODIES:
        offsets = np.linspace(0, DAY * obj["guideDays"], 129)
        guides.extend([BOUNDS[0] + offsets, BOUNDS[1] - offsets])
    return np.unique(
        np.clip(
            np.concatenate(
                [
                    edges,
                    np.nextafter(edges, -np.inf),
                    np.nextafter(edges, np.inf),
                    edges - 1,
                    edges + 1,
                    jitter,
                    *guides,
                ]
            ),
            START,
            END,
        )
    )


def check(directory, dates, reference):
    lsk, *local = PACK["kernels"]
    files = [PUBLIC / lsk, *(directory / Path(p).name for p in local)]
    with spice.KernelPool([str(f) for f in files]):
        assert all(f.stat().st_size < 25 * 1024**2 for f in files)
        assert (
            FRAME == MODEL["frame"]["name"]
            and spice.namfrm(FRAME) == PACK["frame"]["id"]
        )
        assert spice.bodn2c(CENTER) == PACK["barycenter"]["id"]
        assert set(spice.spkobj(str(files[-1]))) == {obj["id"] for obj in BODIES}
        for obj in BODIES:
            assert spice.bodn2c(obj["name"].lower()) == obj["id"]
            coverage = spice.spkcov(str(files[-1]), obj["id"])
            assert spice.wncard(coverage) == 1 and spice.wnfetd(coverage, 0) == (
                START,
                END,
            )
        assert START < BOUNDS[0] < BOUNDS[1] < END
        for t in (START, *BOUNDS, END):
            np.testing.assert_array_equal(spice.sxform(FRAME, "J2000", t), np.eye(6))
            star, planet = [
                spice.spkezr("Kepler-47 " + suffix, t, FRAME, "NONE", CENTER)[0]
                for suffix in ("star B", "planet b")
            ]
            assert np.linalg.norm(star[:3] - planet[:3]) > 1e7

        with (HERE / "epoch-checkpoints.csv").open() as f:
            frozen = list(csv.reader(f))[1:]
        assert {float(r[0]) for r in frozen} >= {*BOUNDS, ZERO + EPOCH * DAY}
        assert len(frozen) == 30
        print(directory, len(dates), "epochs plus checkpoints. Worst km and m/s")
        worst = np.zeros(2)
        for i, obj in enumerate(BODIES):
            assert NAMES[i] == obj["modelBody"]

            def state(t):
                return spice.spkezr(obj["name"], t, FRAME, "NONE", CENTER)[0]

            delta = np.array([state(t) for t in dates]) - reference[:, i]
            checks = [
                state(float(et)) - np.array(x, dtype=float)
                for et, n, *x in frozen
                if n == NAMES[i]
            ]
            assert len(checks) == 6

            def maxima(err):
                return np.linalg.norm(np.reshape(err, (-1, 2, 3)), axis=2).max(
                    axis=0
                ) * [1, 1000]

            err, ck = maxima(delta), maxima(checks)
            worst = np.maximum(worst, np.maximum(err, ck))
            print(NAMES[i], *err, "frozen", *ck)
        print("worst", *worst)
        return bool((worst <= [1, 0.01]).all())


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "directories", type=Path, nargs="*", default=[PUBLIC / "kepler-47"]
    )
    dates = samples()
    reference = track((dates - ZERO) / DAY) * PHYSICAL
    if not all([check(d, dates, reference) for d in parser.parse_args().directories]):
        raise ValueError("At least one pack exceeds the 1 km or 0.01 m/s budget")
