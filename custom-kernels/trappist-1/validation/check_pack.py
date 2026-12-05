"""Read the release through CSPICE and compare it to an independently sampled integration."""

import argparse
import csv
import json
import math
from pathlib import Path

import numpy as np
import spiceypy as spice
from dynamics import CLOCK, DAY, EPOCH, HERE, KM, MODEL, NAMES, nominal, state

SYSTEM = HERE.parent
PACK = json.loads((SYSTEM / "pack.json").read_text())
PUBLIC = SYSTEM.parents[1] / "public/static/kernels"
POS_LIMIT_KM = 1.0
VEL_LIMIT_KM_S = 1e-5
FRAME = PACK["frame"]["name"]
CENTER = PACK["barycenter"]["name"]


def et(reduced_date):
    return (reduced_date - (CLOCK["j2000_jd"] - CLOCK["jd_offset"])) * DAY


def geometry(target, observer, instant):
    return spice.spkezr(target, instant, FRAME, "NONE", observer)[0]


def check_checkpoints():
    with (HERE / "epoch-checkpoints.csv").open() as source:
        rows = list(csv.DictReader(source))
    worst = np.zeros(2)
    assert len(rows) == 40
    for row in rows:
        name = PACK["bodies"][NAMES.index(row["body"])]["name"]
        t = et(float(row["bjd_tdb_minus_2450000"]))
        actual = geometry(name, CENTER, t)
        ref = [
            float(row[k])
            for k in ("x_km", "y_km", "z_km", "vx_km_s", "vy_km_s", "vz_km_s")
        ]
        pos, vel = np.linalg.norm((actual - ref).reshape(2, 3), axis=1)
        worst = np.maximum(worst, [pos, vel])
    print(f"40 checkpoints: {worst[0]:.8g} km, {worst[1]:.8g} km/s")
    return worst


def check_frames(start, instants):
    initial = state(nominal())[:, :3]
    pole = np.array(MODEL["spin"]["pole_in_model_frame"])
    for i, body in enumerate(PACK["bodies"][1:], 1):
        prime = initial[0] - initial[i]
        prime /= np.linalg.norm(prime)
        east = np.cross(pole, prime)
        period = MODEL["spin"]["period_days"][body["modelBody"]] * DAY
        # Quarter turns establish sign and rate separately from the model epoch.
        for t in [start, start + period / 4, *instants]:
            angle = math.tau * ((t - start) / period)
            x = math.cos(angle) * prime + math.sin(angle) * east
            expected = np.column_stack((x, np.cross(pole, x), pole))
            actual = spice.pxform(body["fixedFrame"], FRAME, t)
            np.testing.assert_allclose(actual, expected, rtol=0, atol=1e-10)


def check_release(directory):
    lsk, *local = PACK["kernels"]
    files = [PUBLIC / lsk, *(directory / Path(p).name for p in local)]
    with spice.KernelPool([str(f) for f in files]):
        start = et(EPOCH)
        duration = 1600
        finish = start + duration * DAY
        playback = [
            spice.str2et(MODEL["playback"][k]) for k in ("start_utc", "end_utc")
        ]
        assert start < playback[0] < playback[1] < finish
        assert spice.bodn2c(CENTER) == PACK["barycenter"]["id"]
        assert set(spice.spkobj(str(files[-1]))) == {b["id"] for b in PACK["bodies"]}
        for body in PACK["bodies"]:
            assert spice.bodn2c(body["name"]) == body["id"]
            coverage = spice.spkcov(str(files[-1]), body["id"])
            assert spice.wncard(coverage) == 1
            assert spice.wnfetd(coverage, 0) == (start, finish)
        check_frames(start, [*playback, (start + finish) / 2, finish])
        checkpoint_error = check_checkpoints()

        # Every integer-day boundary and its adjacent seconds, plus four
        # jittered times per day. The integration never uses the writer's nodes.
        rng = np.random.default_rng(2021)
        held_out = (
            np.arange(duration)[:, None]
            + (np.arange(4) + rng.random((duration, 4))) / 4
        )
        edges = np.arange(duration + 1)[:, None] + np.array([-1, 0, 1]) / DAY
        dates = np.unique(
            np.clip(
                np.r_[
                    held_out.ravel(), edges.ravel(), (np.array(playback) - start) / DAY
                ],
                0,
                duration,
            )
        )
        worst = np.zeros((len(NAMES), 2))
        sim = nominal(1e-12)
        for day in dates:
            instant = start + day * DAY
            # Use the representable ET passed to SPICE, including its rounding.
            sim.integrate((instant - start) / DAY)
            reference = state(sim)
            reference[:, :3] *= KM
            reference[:, 3:] *= KM / DAY
            actual = np.array(
                [
                    spice.spkez(
                        body["id"], instant, FRAME, "NONE", PACK["barycenter"]["id"]
                    )[0]
                    for body in PACK["bodies"]
                ]
            )
            errors = np.linalg.norm((actual - reference).reshape(-1, 2, 3), axis=2)
            worst = np.maximum(worst, errors)

        print(f"{len(dates)} independent epochs per body; max Euclidean errors")
        for body, (pos, vel) in zip(NAMES, worst):
            print(f"{body:>4} {pos:.8g} km  {vel:.8g} km/s")
        if not np.all(
            np.maximum(worst.max(axis=0), checkpoint_error)
            <= [POS_LIMIT_KM, VEL_LIMIT_KM_S]
        ):
            raise ValueError("Pack exceeds the packaging error budget")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "directory", type=Path, nargs="?", default=PUBLIC / "trappist-1"
    )
    check_release(parser.parse_args().directory)
