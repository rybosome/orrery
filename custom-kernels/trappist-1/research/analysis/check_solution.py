"""Reproduce the research tables and audit the epoch state (Python 3.8+, offline)."""

import argparse
import csv
import io
import math
import statistics
from collections import defaultdict
from pathlib import Path

RESEARCH = Path(__file__).resolve().parents[1]
RAW = RESEARCH / "raw" / "agol-2021"
RESULTS = RESEARCH / "results"
PLANETS = "bcdefgh"
EPOCH = 7257.93115525  # BJD_TDB - 2450000, days
G = 39.4845 / 365.242**2  # ttv.jl, normalized mass, AU and day units


def read_table(name, separator=None):
    return [line.split(separator) for line in (RAW / name).read_text().splitlines()]


def make_csv(header, rows):
    buffer = io.StringIO()
    writer = csv.writer(buffer, lineterminator="\n")
    writer.writerow(header.split())
    writer.writerows(rows)
    return buffer.getvalue().encode("ascii")


def verify_epoch(elements, states):
    """Compare independent planar Kepler formulas to the stored Jacobi differences."""
    masses = [float(row[0]) for row in elements]
    for component in states:
        assert abs(math.fsum(m * float(value) for m, value in zip(masses, component))) < 1e-16
    assert all(float(v) == 0 for axis in (1, 4) for v in states[axis])
    for i, row in enumerate(elements[1:], 1):
        _, period, transit, k, h, inc, node = map(float, row)
        assert (inc, node) == (math.pi / 2, math.pi)
        omega = math.atan2(h, k)
        ecc = math.hypot(k, h)
        beta = math.sqrt(1 - ecc**2)
        # Eccentric anomaly at unperturbed transit, then mean anomaly at the epoch.
        f_transit = 1.5 * math.pi - omega
        e_transit = math.atan2(beta * math.sin(f_transit), ecc + math.cos(f_transit))
        mean_motion = 2 * math.pi / period
        mean = e_transit - ecc * math.sin(e_transit) + mean_motion * (EPOCH - transit)
        anomaly = mean
        for _ in range(6):  # Newton's method; dataset has e < 0.01
            anomaly -= (anomaly - ecc * math.sin(anomaly) - mean) / (1 - ecc * math.cos(anomaly))
        assert abs(anomaly - ecc * math.sin(anomaly) - mean) < 2e-14
        semi = (G * sum(masses[: i + 1]) / mean_motion**2) ** (1 / 3)
        c, s = math.cos(anomaly), math.sin(anomaly)
        speed = semi * mean_motion / (1 - ecc * c)
        pairs = [(semi * (c - ecc), semi * beta * s), (-speed * s, speed * beta * c)]
        for axes, (u, w) in zip([(0, 2), (3, 5)], pairs):
            # For node=pi, i=pi/2, rotate pericenter axes into source X,Z.
            expected = (-u * math.cos(omega) + w * math.sin(omega),
                        u * math.sin(omega) + w * math.cos(omega))
            for axis, reference in zip(axes, expected):
                values = list(map(float, states[axis]))
                interior = sum(m * v for m, v in zip(masses[:i], values)) / sum(masses[:i])
                # Upstream A matrix uses interior barycenter MINUS exterior planet.
                assert abs(interior - values[i] - reference) < 2e-12, (PLANETS[i - 1], axis)


def candidate_states(elements, states):
    assert len(elements) == 8 and all(len(row) == 7 for row in elements)
    assert len(states) == 6 and all(len(row) == 8 for row in states)
    verify_epoch(elements, states)
    rows = []
    for i, (name, row, state) in enumerate(zip(["star", *PLANETS], elements, zip(*states)), 1):
        fields = row if i > 1 else [row[0], *[""] * 6]
        rows.append([name, i, i, *fields, *state])
    return make_csv("body elements_row xv_column mass_over_star period_d transit_d "
                    "e_cos_omega e_sin_omega i_rad node_rad x y z vx vy vz", rows)


def events_by_planet(table, first_id):
    groups = defaultdict(list)
    for line_no, row in enumerate(table, 1):
        groups[PLANETS[int(float(row[0])) - first_id]].append(
            (int(float(row[1])), float(row[2]), line_no))
    return groups


def compare_timings():
    observed = events_by_planet(read_table("T1_timings_20191203.txt", ","), 1)
    model = events_by_planet(read_table("T1_maxlike_tt.txt"), 2)
    assert sum(map(len, observed.values())) == 447
    assert sum(map(len, model.values())) == 2764
    obs_times = [t for events in observed.values() for _, t, _ in events]
    start, end = min(obs_times), max(obs_times)
    rows = []
    for planet in PLANETS:
        # The observational epoch zeros differ by planet. Match dates, then check
        # the resulting index offset on EVERY measurement, including the outliers.
        offsets, residuals = set(), []
        for epoch, observed_time, _ in observed[planet]:
            index, model_time, _ = min(model[planet], key=lambda event: abs(event[1] - observed_time))
            offsets.add(index - epoch)
            residuals.append(abs(model_time - observed_time) * 86400)
        assert len(offsets) == 1, (planet, offsets)
        events = [(j, t) for j, t, _ in model[planet] if start <= t <= end]
        js, ts = zip(*events)
        jbar, tbar = statistics.mean(js), statistics.mean(ts)
        period = sum((j - jbar) * (t - tbar) for j, t in events) / sum((j - jbar)**2 for j in js)
        errors = [(t - tbar - period * (j - jbar)) * 1440 for j, t in events]
        rms = math.sqrt(statistics.mean(d * d for d in errors))
        rows.append([planet, len(residuals), offsets.pop(), f"{statistics.median(residuals):.2f}",
                     js[0], js[-1], len(js), f"{period:.10f}", f"{rms:.3f}",
                     f"{max(map(abs, errors)):.3f}"])
    return make_csv("planet observations model_index_minus_obs_epoch median_abs_obs_residual_s "
                    "first_model_index last_model_index model_events linear_period_d "
                    "linear_rms_min linear_max_abs_min", rows)


def compare_forecast(elements):
    forecasts = read_table("times_forecast.txt", ",")
    by_planet = events_by_planet(forecasts, 1)
    rows = []
    with (RESULTS / "jwst-observations.csv").open(newline="") as source:
        for obs in csv.DictReader(source):
            planet = obs["planet"]
            i = PLANETS.index(planet) + 1
            time = float(obs["bjd_tdb_minus_2450000"])
            epoch, mean, line = min(by_planet[planet], key=lambda event: abs(event[1] - time))
            record = [planet, obs["measurement_in_paragraph"]]
            if abs(time - mean) < float(elements[i][1]) / 2:
                rows.append([*record, line, epoch, *forecasts[line - 1][2:],
                             f"{(time - mean) * 1440:.4f}"])
            else:
                rows.append([*record, *[""] * 5])  # event beyond published forecast
    assert len(rows) == 23
    return make_csv("planet measurement_in_paragraph forecast_row forecast_index mean_d "
                    "sigma_forecast_d observed_minus_forecast_min", rows)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--check", action="store_true", help="compare outputs without writing")
    args = parser.parse_args()
    elements = read_table("elements_noprior_students.txt", ",")
    states = read_table("T1_maxlike_xv.txt")
    outputs = {
        "candidate-states.csv": candidate_states(elements, states),
        "timing-comparison.csv": compare_timings(),
        "jwst-forecast-check.csv": compare_forecast(elements),
    }
    for name, contents in outputs.items():
        path = RESULTS / name
        if args.check:
            if path.read_bytes() != contents:
                raise SystemExit(f"{name} differs from recomputed values")
        else:
            path.write_bytes(contents)
    print("Epoch geometry verified. " + ", ".join(outputs))


if __name__ == "__main__":
    main()
