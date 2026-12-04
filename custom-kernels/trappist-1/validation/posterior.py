"""Estimate the spread of orbital phase and star-relative position on a six-hour grid."""

import argparse
import hashlib
from concurrent.futures import ProcessPoolExecutor

import numpy as np
from dynamics import (
    EPOCH,
    FIT,
    HERE,
    KM,
    MODEL,
    NAMES,
    WINDOWS,
    csv_text,
    from_jacobi,
    nominal,
    retain,
)


def coordinates(sim, dates):
    buffer = np.zeros((8, 3), dtype=np.float64)
    track = np.empty((len(dates), 7, 2))
    for k, date in enumerate(dates):
        sim.integrate(date - EPOCH)
        sim.serialize_particle_data(xyz=buffer)
        track[k] = (buffer[1:] - buffer[0])[:, (0, 2)]
    return track


def measure(args):
    draw, dates, reference = args
    candidate = coordinates(from_jacobi(draw), dates)
    dot = (candidate * reference).sum(axis=2)
    cross = (
        candidate[:, :, 0] * reference[:, :, 1]
        - candidate[:, :, 1] * reference[:, :, 0]
    )
    phase_deg = np.abs(np.degrees(np.arctan2(cross, dot)))
    displacement = np.linalg.norm(candidate - reference, axis=2)
    return phase_deg, displacement


def run(jobs, check):
    path = HERE / "posterior-draws.tsv"
    if (
        hashlib.sha256(path.read_bytes()).hexdigest()
        != MODEL["validation"]["draws_sha256"]
    ):
        raise ValueError("Posterior sample changed")
    table = np.loadtxt(path)
    assert table.shape == (112, 36)
    assert np.array_equal((table[:, 0].astype(int) - 1) // 2000, np.arange(112))
    start, end = WINDOWS["survey"]
    playback = [
        MODEL["playback"]["start_minus_offset_days"],
        MODEL["playback"]["end_minus_offset_days"],
    ]
    windows = {**WINDOWS, "playback": playback}
    dates = np.unique(
        np.r_[
            np.arange(np.ceil(4 * start), np.floor(4 * end) + 1) / 4,
            [value for bounds in windows.values() for value in bounds],
        ]
    )
    reference = coordinates(nominal(), dates)
    args = ((draw, dates, reference) for draw in table[:, 1:])
    with ProcessPoolExecutor(max_workers=jobs) as pool:
        samples = list(pool.map(measure, args))
    # At each time and planet, take the empirical 95th percentile across draws.
    angular, distance = np.percentile(samples, 95, axis=0, method="linear")
    fraction = distance / np.linalg.norm(reference, axis=2)
    rows = []
    for window, (lo, hi) in windows.items():
        inside = (dates >= lo) & (dates <= hi)
        for i, name in enumerate(NAMES[1:]):
            phase = angular[inside, i].max()
            offset = fraction[inside, i].max()
            strict = (
                phase <= FIT["strict_phase_deg"]
                and offset <= FIT["strict_position_fraction"]
            )
            passed = (
                phase <= FIT["system_view_phase_deg"]
                and offset <= FIT["system_view_position_fraction"]
            )
            rows.append(
                [
                    window,
                    name,
                    int(inside.sum()),
                    f"{phase:.5f}",
                    f"{offset * 100:.5f}",
                    f"{distance[inside, i].max() * KM:.1f}",
                    str(bool(strict)).lower(),
                    str(bool(passed)).lower(),
                ]
            )
    if any(r[0] == "playback" and r[-1] != "true" for r in rows):
        raise ValueError("Playback exceeds adopted thresholds")
    summary = csv_text(
        "window planet epochs max_p95_phase_deg max_p95_position_pct "
        "max_p95_position_km strict_pass system_view_pass",
        rows,
    )
    retain("posterior-summary.csv", summary, check)
    print(summary)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--jobs", type=int, default=2)
    parser.add_argument("--check", action="store_true")
    args = parser.parse_args()
    run(args.jobs, args.check)
