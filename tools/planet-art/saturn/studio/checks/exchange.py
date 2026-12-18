"""Single exchange of directional light by direct integration over the visible source.
The source projection includes the receiving angle and the solid angle of each patch.
"""

import argparse
import json
from math import cos, pi, radians, sin, sqrt
from pathlib import Path

import numpy as np
from PIL import Image
from scipy.stats import qmc

a, q = 60268, 54364 / 60268
Y = np.array([0.2126, 0.7152, 0.0722])


def masters(fields, rings):
    with np.load(rings / "master/fields.npz") as radial:
        tau = radial["tau"]
        material = radial["scatter"] @ Y
    # The 8-bit zonal mean is sufficient for disk-integrated light.
    with Image.open(fields / "master/color.png") as image:
        photo = np.asarray(image)[:, ::16, :].astype(float) / 255
    luma = (1.2 * ((photo + 0.055) / 1.055) ** 2.4).mean(axis=1) @ Y
    return tau, material, luma


def points(k, seed):
    return qmc.Sobol(2, scramble=True, seed=seed).random_base2(k).T


def clip(t):
    return np.clip(t, 0, 1)


def phase(c):
    alpha = np.arccos(np.clip(c, -1, 1))
    x = (1 - c) * 0.5
    f = clip((x - 0.29) / 0.66)
    return (
        0.265
        + 0.39 * np.exp(-alpha * 1.28)
        + 0.12 * np.exp(-alpha * 30)
        - 0.217 * f * f * (3 - 2 * f)
        + 0.12 * x**80
    )


def slab(d, m, s, lit, c):
    s, m = np.maximum(s, 1.0e-7), np.maximum(m, 1.0e-7)
    t, t0 = np.exp(-d / m), np.exp(-d / s)
    refl = s / (m + s) * (1 - t * t0)
    dt = m - s
    thru = np.where(
        abs(dt) < 1e-6, d / m * t, s * (t - t0) / np.where(abs(dt) < 1e-6, 1, dt)
    )
    diffuse = 0.002 + 0.088 * (0.4 + 0.6 * np.sqrt(np.minimum(1, s / 0.4))) * np.exp(
        -d
    ) * (1 - t)
    ph = phase(c)
    return np.where(
        lit, ph * refl * (1 + 0.15 * (1 - t0)), ph * thru + diffuse * refl * (1 - t0)
    )


def ring_cloud(tau, material, k=15, seed=362):
    # Uniform in radius and azimuth. Integrate over physical surface area.
    u, v = points(k, seed)
    r = (66500 + 75000 * u) / a
    angle = 2 * pi * v
    x, y = r * np.cos(angle), r * np.sin(angle)
    dA = r * 2 * pi * 75000 / a / len(r)
    index = (75000 * u).astype(int)
    t, M = tau[index], material[index]

    def sample(lat, sun_lat, az):
        # Parametric latitude convenient for one-bar figure. Observer is the cloud sample.
        phi = radians(lat)
        pz, px = q * sin(phi), cos(phi)
        nx, nz = px, pz / q**2
        norm = sqrt(nx * nx + nz * nz)
        nx, nz = nx / norm, nz / norm
        sz, sx, sy = (
            sin(radians(sun_lat)),
            cos(radians(sun_lat)) * cos(radians(az)),
            cos(radians(sun_lat)) * sin(radians(az)),
        )
        dist = np.sqrt((x - px) ** 2 + y * y + pz * pz)
        m = abs(pz) / dist
        inc = clip((nx * (x - px) - nz * pz) / dist)
        c = ((px - x) * sx - y * sy + pz * sz) / dist
        along = x * sx + y * sy
        visible = (along >= 0) | (
            along * along < (r * r - 1) * (sx * sx + sy * sy + (sz / q) ** 2)
        )
        radiance = M * slab(t, m, abs(sz), pz * sz > 0, c) * visible
        domega = dA * m / dist**2
        incident = (radiance * inc * domega).sum() / pi
        response = (
            (radiance * inc**0.83 * domega).sum() / pi * 0.90
        )  # angle-averaged phase factor
        proxy = (
            0.024
            * np.exp(-(((abs(pz) - 0.33) / 0.30) ** 2))
            * abs(sz)
            * (0.34 + 0.66 * clip(nx * sx + nz * sz + 0.65))
            * (1 if pz * sz > 0 else 0.27)
        )
        return [lat, sun_lat, az, pz, nx * sx + nz * sz, incident, response, proxy]

    return sample


def cloud_ring(tau, luma, k=15, seed=570):
    # Uniform angular directions on the auxiliary sphere. Include the ellipsoid Jacobian.
    u, v = points(k, seed)
    z = (2 * u - 1) * q
    angle = 2 * pi * v
    r = np.sqrt(1 - (z / q) ** 2)
    x, y = r * np.cos(angle), r * np.sin(angle)
    norm = np.sqrt(r * r + (z / q**2) ** 2)
    nx, ny, nz = x / norm, y / norm, z / q**2 / norm
    dA = (4 * pi / len(z)) * q * norm
    latitude = 0.5 - np.arcsin(np.clip(nz, -1, 1)) / pi
    deck = luma[np.minimum(len(luma) - 1, (len(luma) * latitude).astype(int))]

    def sample(radius, sun_lat, az, view_el, view_az, depth):
        sz, sx, sy = (
            sin(radians(sun_lat)),
            cos(radians(sun_lat)) * cos(radians(az)),
            cos(radians(sun_lat)) * sin(radians(az)),
        )
        vz, vx, vy = (
            sin(radians(view_el)),
            cos(radians(view_el)) * cos(radians(view_az)),
            cos(radians(view_el)) * sin(radians(view_az)),
        )
        dist = np.sqrt((x - radius) ** 2 + y * y + z * z)
        emergent = clip((nx * (radius - x) - ny * y - nz * z) / dist)
        s = abs(z) / dist
        sun = clip(nx * sx + ny * sy + nz * sz)
        # The solar beam may itself be extinguished by the rings.
        h = -z / sz if sz else np.zeros_like(z)
        j = np.floor(a * np.hypot(x + h * sx, y + h * sy) - 66500).astype(int)
        shadow = np.where(
            (h > 0) & (j >= 0) & (j < len(tau)),
            np.exp(-tau[np.clip(j, 0, len(tau) - 1)] / max(abs(sz), 1e-6)),
            1,
        )
        sun_phase = clip(((radius - x) * sx - y * sy - z * sz) / dist)
        radiance = (
            deck
            * sun**0.83
            * (0.10 + 0.90 * emergent) ** 0.158
            * (0.84 + 0.16 * sun_phase)
            * shadow
        )
        # Test sensitivity to the final forward-scattering law with the
        # v03 zonal mean. No fitting of the withheld samples.
        ca = np.clip(((radius - x) * sx - y * sy - z * sz) / dist, -1, 1)
        phase_deg = np.degrees(np.arccos(ca))

        hi = np.clip((phase_deg - 120) / 30, 0, 1.6)
        A = 1.34 + 0.03 * clip((phase_deg - 90) / 30) + 0.86 * hi
        B = 1.46 - 0.10 * clip((phase_deg - 60) / 60) - 0.02 * hi
        m = np.maximum(0.015, emergent)
        crescent = A * (m * sun / (m + sun)) ** B / (m * 0.64)
        mix = 0.94 * smooth((phase_deg - 50) / 70)
        forward = smooth((phase_deg - 105) / 45)
        aerosol = deck * (1 - 0.86 * forward) + 0.64 * 0.86 * forward
        outer = 1 - 0.12 * np.exp(-(emergent**2) / 0.0095)
        radiance = (
            (radiance * (1 - mix) + deck * crescent * shadow * mix)
            * outer
            * (1 + 0.74 * forward * (aerosol / deck - 1))
        )
        domega = dA * emergent / dist**2
        incident = (radiance * s * domega).sum() / pi
        c = ((x - radius) * vx + y * vy + z * vz) / dist
        response = (
            radiance * slab(depth, abs(vz), s, vz * z > 0, c) * domega
        ).sum() / pi
        coverage = 1 - np.exp(-depth / abs(vz))
        proxy = 0.018 * coverage * (0.5 + 0.5 * sx) ** 1.7 / radius**2
        return [radius, sun_lat, az, view_el, view_az, depth, incident, response, proxy]

    return sample


def smooth(x):
    value = clip(x)
    return value * value * (3 - 2 * value)


# Use the approximations fitted to the v01 development grids. The v03
# samples below were held out throughout fitting.
def ringshine(table):
    _lat, sl, az, z, *_rest = table
    s = abs(np.sin(np.deg2rad(sl)))
    x = np.cos(np.deg2rad(az))
    u = abs(z)
    lit = z * sl > 0
    a, c, f, h, k, w0, w1, w2, w3, q = [
        0.0897,
        0.0186,
        0.00829,
        0.754,
        2.3,
        0.0793,
        1.31,
        0.562,
        0.358,
        -0.616,
    ]
    peak = np.where(lit, a * s, c * s)
    belt = (
        (1 - np.exp(-u / (f + h * s)))
        * clip(1 - (u / 0.815) ** 3) ** 2
        * np.exp(-u * k)
    )
    midnight = w0 + w1 * s * s
    arc = midnight + (1 - midnight) * smooth((1 + x) / np.maximum(0.12, w2 - w3 * s))
    return peak * belt * arc * (1 + x * q)


def planetshine(table):
    radius, sl, az, vel, vaz, d, *_rest = table
    s = np.sin(np.deg2rad(sl))
    sun = np.cos(np.deg2rad(az)) * np.cos(np.deg2rad(sl))
    observer = np.cos(np.deg2rad(vaz)) * np.cos(np.deg2rad(vel))
    mu = abs(np.sin(np.deg2rad(vel)))
    a, b, h, j, m, t, f, n, o, k = [
        0.0916,
        2.98,
        0.157,
        1.07,
        0.807,
        -0.711,
        -0.374,
        1.29,
        1.91,
        1.0,
    ]
    coverage = 1 - np.exp(-d / mu)
    geom = a * clip((sun + h) / (1 + h)) ** j / radius**b
    orient = (1 + t * observer) * (1 + m * s * np.sign(vel) * (radius - 1))
    slab = (1 + n * np.exp(-d * o)) / (1 + k * mu)
    return geom * orient * coverage * slab * (1 + f * s)


def evidence(t, v):
    e = abs(v - t)
    return {
        "rms": float(np.mean(e * e) ** 0.5),
        "median": float(np.median(e)),
        "worst": float(np.max(e)),
    }


def validate(fields, rings, base):
    tau, material, luma = masters(fields, rings)
    base.mkdir(parents=True, exist_ok=False)
    g = np.random.default_rng(6088)
    data = {}
    for title, source, sample, fn in [
        (
            "ringshine",
            ring_cloud(tau, material),
            lambda: (g.uniform(-59, 59), g.uniform(0.1, 26.75), g.uniform(0, 180)),
            ringshine,
        ),
        (
            "saturnshine",
            cloud_ring(tau, luma),
            lambda: (
                g.uniform(1.24, 2.26),
                g.uniform(0.1, 26.75),
                g.uniform(0, 180),
                g.choice([-1, 1]) * g.uniform(0.25, 60),
                g.uniform(0, 360),
                np.exp(g.uniform(np.log(0.03), np.log(4.5))),
            ),
            planetshine,
        ),
    ]:
        table = np.array([source(*sample()) for _ in range(384)]).T
        ref, study = table[-2:]
        estimate = fn(table)
        data[title] = {
            "count": len(ref),
            "study": evidence(ref, study),
            "fit": evidence(ref, estimate),
            "min": float(estimate.min()),
            "max": float(estimate.max()),
        }
        np.savetxt(
            base / (title + "-validation.csv"),
            np.vstack((table, estimate)).T,
            delimiter=",",
            fmt="%.9g",
            header=(
                "paramLat,sunLat,azimuth,z,incidence"
                if title == "ringshine"
                else "radius,sunLat,azimuth,viewEl,viewAz,depth"
            )
            + ",irradiance,response,study,fit",
        )
    (base / "validation.json").write_text(json.dumps(data, indent=2) + "\n")
    for title, limit in (("ringshine", 0.0003), ("saturnshine", 0.0018)):
        row = data[title]
        print(title, row["fit"])
        if not (row["min"] >= 0 and row["max"] < 1 and row["fit"]["rms"] < limit):
            raise ValueError(f"Inspect response range and RMS for {title}")


if __name__ == "__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("--fields", type=Path, required=True)
    cli.add_argument("--rings", type=Path, required=True)
    cli.add_argument(
        "--out",
        type=Path,
        required=True,
        help="Fresh directory for sampled response tables",
    )
    args = cli.parse_args()
    validate(args.fields, args.rings, args.out)
