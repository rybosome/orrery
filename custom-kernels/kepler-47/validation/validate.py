"""Whole-arc event discovery, comparisons, force tests and pre-SPK states."""

import argparse
from collections import Counter

import numpy as np
from scipy.integrate import solve_ivp

from dynamics import (
    BOUNDS,
    C,
    DAY,
    EPOCH,
    G,
    INITIAL,
    KM,
    NAMES,
    PHYSICAL,
    R,
    ZERO,
    retain,
    rows,
    track,
)
from events import Survey


def independent():
    """Independent DOP853 implementation, pair force in unit-vector form."""
    masses = INITIAL[:, 0]
    m = sum(masses[:2])
    eta = masses[0] * masses[1] / m**2

    def derivative(t, y):
        state = y.reshape(5, 6)
        p, v = state[:, :3], state[:, 3:]
        d = p[None, :, :] - p[:, None, :]
        distances = np.linalg.norm(d, axis=-1) + np.eye(5)
        acc = G * ((masses / distances**3)[:, :, None] * d).sum(axis=1)
        r = distances[0, 1]
        unit = d[0, 1] / r
        velocity = v[1] - v[0]
        speed = unit @ velocity
        f = (
            (1 + 3 * eta) * (velocity @ velocity)
            - 2 * (2 + eta) * G * m / r
            - 1.5 * eta * speed**2
        ) * unit
        relative = -G * m / (r * C) ** 2 * (f - 2 * (2 - eta) * speed * velocity)
        acc[1] += masses[0] / m * relative
        acc[0] -= masses[1] / m * relative
        return np.hstack((v, acc)).ravel()

    grid = np.arange(EPOCH, 1425)
    sol = solve_ivp(
        derivative,
        (EPOCH, 1424),
        INITIAL[:, 1:].ravel(),
        method="DOP853",
        t_eval=grid,
        rtol=3e-14,
        atol=1e-17,
    )
    assert sol.success
    return sol.y.T.reshape(-1, 5, 6) - track(grid)


def errors(delta):
    return np.linalg.norm((delta * PHYSICAL).reshape(-1, 5, 2, 3), axis=3).max(axis=0)


def summary(key, values):
    v = np.array(values)
    return [key, len(v), *np.round([v.mean(), np.median(abs(v)), max(abs(v))], 6)]


def planets(events):
    return [e for e in events if e.back == "A" and e.front in "bdc"]


def physics(reference, events, write):
    tests = []
    for label, options in [
        ("coarse", dict(epsilon=1e-9)),
        ("none", dict(gr="none")),
        ("four", dict(gr="four")),
        ("full", dict(gr="full")),
    ]:
        trial = Survey(steps=16, **options)
        found = list(trial.events())
        assert [(e.front, e.back) for e in found] == [(e.front, e.back) for e in events]
        dt = np.array([abs(a.time - b.time) * DAY for a, b in zip(found, events)])
        fit = [
            abs(e.time - float(r["fit"])) * DAY
            for e, r in zip(planets(found), rows("transits"), strict=True)
        ]
        diff = errors(trial.daily - reference.daily)
        print(
            label,
            "max km, km/s",
            diff.max(axis=0),
            "all events s",
            max(dt),
            "fit median/max s",
            np.median(fit),
            max(fit),
        )
        if label == "coarse":
            assert max(dt) < 0.001 and (diff.max(axis=0) < [0.1, 1e-6]).all()
        for body, (km, vel) in zip(NAMES, diff):
            tests.append(
                [
                    label,
                    body,
                    round(km, 6),
                    round(vel * 1000, 7),
                    round(max(dt), 6),
                    round(np.median(fit), 5),
                    round(max(fit), 5),
                ]
            )
    diff = errors(independent())
    print("DOP853 max km, km/s", diff.max(axis=0))
    assert (diff.max(axis=0) < [0.1, 1e-6]).all()
    for body, (km, vel) in zip(NAMES, diff):
        tests.append(["DOP853", body, round(km, 6), round(vel * 1000, 7), "", "", ""])
    retain("physics", "variant body km m_s seconds median_fit_s fit_s", tests, write)


def compare(survey, events, write):
    assert Counter((e.front, e.back) for e in events) == {
        ("A", "B"): 196,
        ("B", "A"): 196,
        ("b", "A"): 31,
        ("d", "A"): 8,
        ("c", "A"): 4,
        ("b", "B"): 8,
        ("c", "B"): 1,
    }
    stats = []
    transits = []
    for body in "bdc":
        subset = [r for r in rows("transits") if r["body"] == body]
        crossings = [e for e in planets(events) if e.front == body]
        for cycle, (e, r) in enumerate(zip(crossings, subset, strict=True), 1):
            assert float(r["cycle"]) == cycle
            dt = (e.time - float(r["fit"])) * DAY
            dh = e.hours - float(r["fit_h"])
            impact = e.impact / (1 + R[NAMES.index(body)] / R[0])
            db = impact - float(r["impact"])
            assert abs(dt) < 0.5 and abs(dh) < 0.01 and abs(db) < 0.006
            measured = ["", "", ""]
            if r["time"]:
                minutes = (float(r["time"]) - e.time) * 1440
                measured = np.round(
                    [
                        minutes,
                        minutes / float(r["error_min"]),
                        float(r["hours"]) - e.hours,
                    ],
                    6,
                )
            transits.append(
                [
                    body,
                    cycle,
                    round(e.time, 9),
                    round(e.hours, 6),
                    round(e.impact, 6),
                    round(impact, 6),
                    round(dt, 6),
                    round(dh, 6),
                    round(db, 6),
                    *measured,
                ]
            )
        for col, key in [
            (6, "fit_s"),
            (7, "fit_h"),
            (8, "impact"),
            (9, "sky_min"),
            (10, "sigma"),
            (11, "sky_h"),
        ]:
            stats.append(
                summary(
                    f"{body}_{key}",
                    [r[col] for r in transits if r[0] == body and r[col] != ""],
                )
            )
    retain(
        "transit-check",
        "body cycle time hours stellar sum fit_s fit_h impact_delta sky_min sigma sky_h",
        transits,
        write,
    )

    # Assign secondary-star encounters to the nearest transit across A.
    other = []
    for e in events:
        if e.back == "B" and e.front != "A":
            i = NAMES.index(e.front)
            cycle = 1 + np.argmin(
                [abs(a.time - e.time) for a in planets(events) if a.front == e.front]
            )
            overlap = (1 + R[i] / R[1] - e.impact) * R[1] * KM
            other.append(
                [
                    e.front,
                    cycle,
                    round(e.time, 9),
                    round(e.hours, 6),
                    round(e.impact, 6),
                    round(e.impact / (1 + R[i] / R[1]), 6),
                    round(overlap, 2),
                ]
            )
    retain("across-B", "body cycle time hours stellar sum km", other, write)

    rows_eclipses = rows("eclipses")
    stellar = []
    for label, key, front, first in [
        ("raw", "raw", "B", 1),
        ("primary", "corrected", "B", 1),
        ("secondary", "secondary", "A", 0),
    ]:
        subset = [e for e in events if e.front == front]
        for cycle, e in enumerate(subset, first):
            r = rows_eclipses[cycle]
            assert float(r["cycle"]) == cycle
            if not r[key]:
                continue
            delta = (float(r[key]) - e.time) * 1440
            err = float(r["error2_min" if front == "A" else "error_min"])
            assert abs(delta) < 15
            stellar.append(
                [label, cycle, round(e.time, 9), round(delta, 6), round(delta / err, 6)]
            )
        stats.append(summary(label + "_min", [r[3] for r in stellar if r[0] == label]))

    for sector in ["14", "82"]:
        observations = [r for r in rows("tess") if r["sector"] == sector]
        dates = [float(r["time"]) for r in observations]
        later = Survey(min(dates) - 1, max(dates) + 1)
        primary = [e for e in later.events() if e.front == "B"]
        for r, e in zip(observations, primary, strict=True):
            delta = (float(r["time"]) - e.time) * 1440
            assert abs(delta) < 30
            stellar.append(
                [
                    "TESS" + sector,
                    r["cycle"],
                    round(e.time, 9),
                    round(delta, 6),
                    round(delta / float(r["error_min"]), 6),
                ]
            )
        stats.append(
            summary(
                "TESS" + sector + "_min",
                [r[3] for r in stellar if r[0] == "TESS" + sector],
            )
        )
    retain("stellar-check", "group cycle time sky_min sigma", stellar, write)

    velocities = []
    for r in rows("rv"):
        if not r["corrected"]:
            continue
        t = float(r["time"])
        rv = -survey.apparent(0, t)[5] * KM / DAY
        residual = float(r["corrected"]) - rv
        velocities.append(
            [
                t,
                r["instrument"],
                round(rv, 6),
                round(residual, 6),
                round(residual / float(r["error"]), 6),
            ]
        )
    retain("rv-check", "time instrument model sky_km_s sigma", velocities, write)
    stats.append(summary("RV_km_s", [r[3] for r in velocities]))
    assert max(abs(r[-1]) for r in velocities) < 3
    assert np.median([abs(r[9]) for r in transits if r[9] != ""]) < 15
    print("RV chi square", sum(r[-1] ** 2 for r in velocities))
    retain("summary", "group n bias median_abs max_abs", stats, write)
    for row in stats:
        print(*row)
    assert [s[1] for s in stats if s[0].endswith("_sky_min")] == [24, 6, 4]
    assert [s[1] for s in stats[-6:]] == [146, 146, 160, 4, 4, 14]


def checkpoints(write):
    times = [
        ZERO + EPOCH * DAY,
        BOUNDS[0],
        ZERO + 365 * DAY,
        BOUNDS.mean(),
        ZERO + 1200 * DAY,
        BOUNDS[1],
    ]
    data = []
    for et, states in zip(times, track((np.array(times) - ZERO) / DAY)):
        for name, state in zip(NAMES, states):
            data.append([et, name, *np.round(state * PHYSICAL, 11)])
    retain("epoch-checkpoints", "et body x y z vx vy vz", data, write)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--write", action="store_true")
    args = parser.parse_args()
    survey = Survey()
    events = list(survey.events())
    print(Counter((e.front, e.back) for e in events))
    compare(survey, events, args.write)
    physics(survey, events, args.write)
    checkpoints(args.write)
