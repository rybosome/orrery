"""Shared model inputs for the offline TRAPPIST-1 checks. Time t is days since the epoch."""

import csv
import hashlib
import io
import json
import math
from pathlib import Path

import numpy as np
import rebound

HERE = Path(__file__).resolve().parent
MODEL_DIR = HERE.parent / "model"
MODEL = json.loads((MODEL_DIR / "model.json").read_text())
STATE_FILE = MODEL_DIR / MODEL["state_file"]
if hashlib.sha256(STATE_FILE.read_bytes()).hexdigest() != MODEL["state_sha256"]:
    raise ValueError("The adopted state table changed")
with STATE_FILE.open() as f:
    BODIES = list(csv.DictReader(f))
NAMES = MODEL["body_order"]
if [body["body"] for body in BODIES] != NAMES:
    raise ValueError("Body order disagrees with the adopted model")

CLOCK = MODEL["time"]
EPOCH = CLOCK["epoch_minus_offset_days"]
DAY = CLOCK["seconds_per_day"]
UNITS = MODEL["units"]
KM = UNITS["au_km"] * UNITS["stellar_mass_solar"] ** (1 / 3)
COMPONENTS = ("x", "y", "z", "vx", "vy", "vz")
FIT = MODEL["validation"]
WINDOWS = {"common": FIT["common_window"], "survey": FIT["survey_window"]}


def simulation(epsilon):
    sim = rebound.Simulation()
    sim.G = UNITS["g_numerator"] / UNITS["g_year_days"] ** 2
    sim.integrator = "ias15"
    sim.ri_ias15.epsilon = epsilon
    return sim


def nominal(epsilon=1e-9):
    sim = simulation(epsilon)
    for row in BODIES:
        sim.add(
            m=float(row["mass_over_star"]), **{k: float(row[k]) for k in COMPONENTS}
        )
    return sim


def from_jacobi(draw):
    """One correlated 35-parameter row, in the Agol planet and parameter order."""
    sim = simulation(1e-9)
    sim.add(m=1)
    for mass, period, transit, k, h in np.asarray(draw).reshape(7, 5):
        ecc, omega = math.hypot(k, h), math.atan2(h, k)
        f = 1.5 * math.pi - omega
        anomaly = math.atan2(math.sqrt(1 - ecc**2) * math.sin(f), ecc + math.cos(f))
        mean = anomaly - ecc * math.sin(anomaly) + math.tau * (EPOCH - transit) / period
        # The source Kepler vector is interior COM minus planet. REBOUND
        # uses planet minus primary, so rotate pericenter by pi in the plane.
        sim.add(
            primary=sim.com(),
            m=mass,
            P=period,
            e=ecc,
            M=mean,
            inc=math.pi / 2,
            Omega=math.pi,
            omega=omega + math.pi,
        )
    sim.move_to_com()
    return sim


def state(sim):
    return np.array([[p.x, p.y, p.z, p.vx, p.vy, p.vz] for p in sim.particles])


def csv_text(header, rows):
    out = io.StringIO()
    writer = csv.writer(out, lineterminator="\n")
    writer.writerow(header.split())
    writer.writerows(rows)
    return out.getvalue()


def retain(name, content, check):
    path = HERE / name
    if not check:
        path.write_text(content)
        return
    # IDs, input dates, decisions and counts must compare exactly. The few
    # sensitive floating outputs allow for rounding and platform math libraries.
    tolerance = {
        "refinement_max_s": 0.001,
        "refinement_max_km": 0.01,
        "refinement_max_km_s": 1e-6,
        "source_max_abs_s": 0.002,
        "obs_median_signed_s": 0.011,
        "obs_median_abs_s": 0.011,
        "obs_max_abs_s": 0.011,
        "model_d": 1e-8,
        "obs_minus_model_min": 0.00011,
        "spin_max_abs_lon_deg": 0.0011,
        "max_p95_phase_deg": 0.0001,
        "max_p95_position_pct": 0.0001,
        "max_p95_position_km": 0.11,
        **dict.fromkeys(("x_km", "y_km", "z_km"), 0.01),
        **dict.fromkeys(("vx_km_s", "vy_km_s", "vz_km_s"), 1e-6),
    }
    saved = csv.DictReader(path.read_text().splitlines())
    computed = csv.DictReader(content.splitlines())
    if saved.fieldnames != computed.fieldnames:
        raise ValueError(f"{name} columns changed")
    for number, (before, after) in enumerate(zip(saved, computed, strict=True), 2):
        for column, value in after.items():
            if value == before[column]:
                continue
            if column in tolerance and math.isclose(
                float(value),
                float(before[column]),
                rel_tol=0,
                abs_tol=tolerance[column],
            ):
                continue
            raise ValueError(f"{name}:{number} {column}: {before[column]} vs {value}")
