"""One-at-a-time sensitivity, preserving a common phase reference and Jacobi hierarchy."""

import argparse
from multiprocessing import Pool

import numpy as np
import rebound

from dynamics import DATES, EPOCH, G, INITIAL, KM, NAMES, retain, rows, track

WINDOWS = {
    "common": (418.04185, 1154.79184),
    "survey": DATES,
    "to_tess": (DATES[0], 3710.0),
}
TIMES = np.unique(np.r_[np.arange(-34, 3710, 0.5), np.ravel(list(WINDOWS.values()))])
LIMITS = {(r["body"], r["parameter"]): r for r in rows("limits")}


def mean_at_conjunction(e, w):
    f = np.pi / 2 - w
    anomaly = np.arctan2(np.sqrt(1 - e**2) * np.sin(f), e + np.cos(f))
    return anomaly - e * np.sin(anomaly)


def vary(body, parameter, delta):
    masses = INITIAL[:, 0].copy()
    if parameter == "mass":
        i = NAMES.index(body)
        masses[i] *= 1 + delta / float(LIMITS[body, "mass"]["value"])
    sim = rebound.Simulation()
    sim.G = G
    sim.add(m=masses[0])
    for j, r in enumerate(rows("jacobi"), 1):
        name = r["body"]
        a, e = float(r["a"]), float(r["e"])
        inc, w, node, mean = np.radians(
            [float(r[key]) for key in ("i", "omega", "node", "M")]
        )
        period = 2 * np.pi * np.sqrt(a**3 / (G * INITIAL[: j + 1, 0].sum()))
        if name == body:
            # Keep the published phase exactly at zero perturbation. Anchor
            # shape changes to a fixed inferior conjunction, not periastron.
            tc = float(LIMITS[name, "conj_d"]["value"])
            if parameter in ("ecosw", "esinw"):
                x = e * np.cos(w) + (delta if parameter == "ecosw" else 0)
                y = e * np.sin(w) + (delta if parameter == "esinw" else 0)
                mean -= mean_at_conjunction(e, w)
                e, w = np.hypot(x, y), np.arctan2(y, x)
                mean += mean_at_conjunction(e, w)
            if parameter == "period_d":
                mean += 2 * np.pi * (EPOCH - tc) * (1 / (period + delta) - 1 / period)
                period += delta
            if parameter == "conj_d":
                mean -= 2 * np.pi * delta / period
            if parameter == "inc_deg":
                inc += np.radians(delta)
            if parameter == "node_deg":
                node += np.radians(delta)
        sim.add(
            primary=sim.com(),
            m=masses[j],
            P=period,
            e=e,
            inc=inc,
            omega=w,
            Omega=node,
            M=mean,
        )
    sim.move_to_com()
    return np.array([[p.m, p.x, p.y, p.z, p.vx, p.vy, p.vz] for p in sim.particles])


def relative(initial):
    pos = track(TIMES, initial=initial, epsilon=1e-9)[:, :, :3]
    binary = np.average(pos[:, :2], weights=initial[:2, 0], axis=1)
    return pos - binary[:, None, :]


def measure(case):
    name, param, delta = case
    pos = relative(vary(*case))
    phase = np.degrees(
        np.arctan2(
            np.linalg.norm(np.cross(pos, nominal), axis=-1),
            (pos * nominal).sum(axis=-1),
        )
    )
    km = np.linalg.norm(pos - nominal, axis=-1) * KM
    pct = 100 * km / (KM * np.linalg.norm(nominal, axis=-1))
    return [
        [
            window,
            body,
            name,
            param,
            delta,
            round(angular, 6),
            round(percent, 6),
            round(distance, 2),
        ]
        for window, (start, end) in WINDOWS.items()
        for which in [(TIMES >= start) & (TIMES <= end)]
        for body, angular, percent, distance in zip(
            NAMES,
            phase[which].max(axis=0),
            pct[which].max(axis=0),
            km[which].max(axis=0),
        )
    ]


def initialize(reference):
    global nominal
    nominal = reference


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--jobs", type=int, default=4)
    parser.add_argument("--write", action="store_true")
    args = parser.parse_args()
    np.testing.assert_allclose(vary("A", "mass", 0), INITIAL, atol=1e-12, rtol=0)
    cases = [
        (n, p, sign * abs(float(r[col])))
        for (n, p), r in LIMITS.items()
        if p in ("mass", "period_d", "conj_d", "ecosw", "esinw", "inc_deg", "node_deg")
        and r["lower"]
        for sign, col in [(-1, "lower"), (1, "upper")]
    ]
    with Pool(args.jobs, initializer=initialize, initargs=(relative(INITIAL),)) as pool:
        results = pool.map(measure, cases, chunksize=1)
    # Retain the extremizing perturbation for each metric, target and interval.
    maxima = []
    for group in zip(*results):
        for i, label in enumerate(["angle", "offset", "distance"], 5):
            row = max(group, key=lambda r: r[i])
            maxima.append([label, *row])
    retain(
        "sensitivity",
        "maximum window body varied parameter shift deg pct km",
        maxima,
        args.write,
    )
