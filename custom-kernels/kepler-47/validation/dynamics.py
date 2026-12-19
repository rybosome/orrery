"""Shared physical model. All integration times here are BJD minus 2455000."""

import csv
import math
import hashlib
import json
from pathlib import Path

import numpy as np
import rebound
import reboundx
import spiceypy as spice

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent
MODEL = json.loads((ROOT / "model/model.json").read_text())
TABLE = ROOT / "model" / MODEL["state_file"]
if hashlib.sha256(TABLE.read_bytes()).hexdigest() != MODEL["state_sha256"]:
    raise ValueError("Adopted epoch table changed")
NAMES = MODEL["body_order"]
CLOCK = MODEL["time"]
DAY = CLOCK["seconds_per_day"]
EPOCH = CLOCK["epoch_jd"] - CLOCK["offset_jd"]
ZERO = (CLOCK["offset_jd"] - CLOCK["j2000_jd"]) * DAY
UNITS = MODEL["units"]
KM = UNITS["au_km"]
C = UNITS["c_km_s"] * DAY / KM
G = UNITS["k"] ** 2
RADII = MODEL["radii"]
R = np.array(
    [RADII[n] * RADII["solar_km" if n.isupper() else "earth_km"] / KM for n in NAMES]
)
PHYSICAL = np.repeat([KM, KM / DAY], 3)
PLAY = MODEL["playback"]
with spice.KernelPool(str(ROOT / "model" / PLAY["lsk"])):
    BOUNDS = np.array([spice.str2et(PLAY[k]) for k in ("start_utc", "end_utc")])
DATES = (BOUNDS - ZERO) / DAY


def rows(name):
    with (TABLE.parent / f"{name}.csv").open() as f:
        return list(csv.DictReader(f))


assert [r["body"] for r in rows("states")] == NAMES
INITIAL = np.loadtxt(TABLE, delimiter=",", skiprows=1, usecols=range(1, 8))


def simulation(initial=INITIAL, epsilon=1e-12, gr="binary"):
    sim = rebound.Simulation()
    sim.G = G
    sim.t = EPOCH
    sim.integrator = "ias15"
    sim.ri_ias15.epsilon = epsilon
    for m, x, y, z, vx, vy, vz in initial:
        sim.add(m=m, x=x, y=y, z=z, vx=vx, vy=vy, vz=vz)
    if gr in ("binary", "four"):
        sim.force_is_velocity_dependent = 1
        pairs = [(i, j) for i in range(2 if gr == "binary" else 4) for j in range(i)]

        def post_newtonian(pointer):
            # Mardling & Lin (2002) equation 5, relative acceleration.
            particles = pointer.contents.particles
            for i, j in pairs:
                p, q = particles[i], particles[j]
                x, y, z = p.x - q.x, p.y - q.y, p.z - q.z
                u, v, w = p.vx - q.vx, p.vy - q.vy, p.vz - q.vz
                r = math.sqrt(x * x + y * y + z * z)
                dr = (x * u + y * v + z * w) / r
                m = p.m + q.m
                eta = p.m * q.m / (m * m)
                radial = (
                    (4 + 2 * eta) * G * m / r
                    + 1.5 * eta * dr * dr
                    - (1 + 3 * eta) * (u * u + v * v + w * w)
                ) / r
                along = (4 - 2 * eta) * dr
                scale = G / (r * r * C * C)
                ax, ay, az = (
                    scale * (radial * x + along * u),
                    scale * (radial * y + along * v),
                    scale * (radial * z + along * w),
                )
                p.ax += q.m * ax
                p.ay += q.m * ay
                p.az += q.m * az
                q.ax -= p.m * ax
                q.ay -= p.m * ay
                q.az -= p.m * az

        sim.additional_forces = post_newtonian
    elif gr == "full":
        extras = reboundx.Extras(sim)
        force = extras.load_force("gr_full")
        force.params["c"] = C
        extras.add_force(force)
    elif gr != "none":
        raise ValueError(gr)
    return sim


def track(times, **options):
    """Integrate away from the epoch in each direction. No round trip through the epoch."""
    times = np.asarray(times)
    result = np.empty((len(times), 5, 6))
    buf = np.empty((2, 5, 3))
    order = np.argsort(times)
    split = np.searchsorted(times[order], EPOCH)
    for indices in (order[:split][::-1], order[split:]):
        sim = simulation(**options)
        for i in indices:
            sim.integrate(times[i])
            sim.serialize_particle_data(xyz=buf[0], vxvyvz=buf[1])
            result[i, :, :3], result[i, :, 3:] = buf
    return result


def retain(name, header, records, write):
    """Check retained numbers with absolute tolerances for cross-platform rounding."""
    path = HERE / f"{name}.csv"
    if write:
        with path.open("w") as f:
            writer = csv.writer(f, lineterminator="\n")
            writer.writerow(header.split())
            writer.writerows(records)
        return
    with path.open() as f:
        reader = csv.reader(f)
        columns = next(reader)
        assert columns == header.split()
        for line, (saved, actual) in enumerate(zip(reader, records, strict=True), 2):
            for key, a, b in zip(columns, saved, actual, strict=True):
                if a == str(b):
                    continue
                tolerance = dict(
                    time=1e-8,
                    et=0,
                    cycle=0,
                    n=0,
                    x=0.02,
                    y=0.02,
                    z=0.02,
                    vx=1e-6,
                    vy=1e-6,
                    vz=1e-6,
                    km=0.05,
                    m_s=0.0001,
                    seconds=0.002,
                    fit_s=0.002,
                ).get(key, 0.0001)
                if not math.isclose(float(a), float(b), abs_tol=tolerance, rel_tol=0):
                    raise ValueError(f"{path}:{line} {key}: {a} vs {b}")
