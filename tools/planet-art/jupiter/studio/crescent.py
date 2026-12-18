"""A weather-averaged 569 nm angular slice through the illuminated equator.
Project a disk at measured range and sampling, convolve in detector space.
Relative shape only. Detector row follows assumed phase plane. See report.
"""

import json
from pathlib import Path

import numpy as np
from scipy.ndimage import gaussian_filter1d
from scipy.optimize import least_squares

P = Path(__file__).resolve().parent
rows = np.loadtxt(P / "crescent.csv", delimiter=",", skiprows=1)
metadata = json.loads((P / "crescent.json").read_text())
samples = ["N1358287783_1", "N1358288037_1"]


def integrate(i, amp, scale, power, sigma=1.25, k=0.98):
    g = metadata[samples[i]]
    center, _xc = g["planet_center_line_sample_as_indexed"]
    D = g["target_distance_km"] / 71492
    # Approximate along the projected solar azimuth. Register half-height
    # limb only. A few pixels departure from the index center is expected.
    R = (71492 / g["subspacecraft_scale_km_px"]) / np.sqrt(1 - 1 / D**2)
    d = rows[:, i + 1]
    edge = np.interp(0.5 * d.max(), d[820:782:-1], np.arange(820, 782, -1))
    a = np.radians(g["subspacecraft_phase_deg"])
    Y = np.arange(1024 * 8) / 8 - 7 / 16
    x = (Y - (edge - R)) / R
    u = x / np.sqrt(D * D - 1)
    valid = abs(x) < 1
    t = (D - np.sqrt(np.maximum(0, 1 - x * x))) / (1 + u * u)
    nx = u * t
    nz = D - t
    mu = ((nz - nx * u) / np.sqrt(1 + u**2)).clip(0, 1)
    s = nz * np.cos(a) + nx * np.sin(a)
    m = np.maximum(s, 0)

    def cm(z):
        return 1 / np.sqrt(0.0016 + 0.9984 * z * z)

    path = cm(mu) + cm(m)
    day = m + 0.007 * np.maximum(0, 1 - abs(s) / 0.028) ** 2
    cover = 1 - (1 - 0.45) ** (1 + 0.086 * (path - 2))
    tr = np.exp(-0.043 * 0.86 * path)
    refl = 0.715
    base = refl + (refl - 0.694) * np.expm1(0.043 * 0.86 * 2.36)
    rr = base + (cover - 0.45) * (0.08 + 0.11 * (0.82 - refl))
    source = 0.694 * (1 + 1.25 * (0.5 - 0.5 * np.cos(a)) ** 6)
    raw = (tr * rr + (1 - tr) * source) * day**k * cm(mu) ** (1 - k)
    response = 1 - amp * np.exp(-((mu / scale) ** power))
    image = gaussian_filter1d(raw * response * valid, 8 * sigma).reshape(-1, 8).mean(1)
    return image / image.max(), d / d.max(), edge, center, R


def resid(params, i=0, sigma=1.25):
    y, d, *_ = integrate(i, *params, sigma)
    return (y - d)[480:801]


def calibrate(out):
    fit = least_squares(
        resid, [0.47, 0.23, 1.64], bounds=([0, 0.08, 1], [0.9, 0.65, 3])
    ).x
    diagnostics = {"fit": fit.tolist(), "profiles": {}}
    for i, sample in enumerate(samples):
        z, d, edge, *_ = integrate(i, *fit)
        y, *_ = integrate(i, 0, 0.2, 2)
        np.savetxt(
            out / (sample + ".csv"),
            np.stack((np.arange(len(z)), d, y, z), 1),
            header="row,ISS_norm,prior,fitted",
            delimiter=",",
            fmt="%.6f",
        )
        diagnostics["profiles"][sample] = {
            "halfHeight": float(edge),
            "peakRow": int(z.argmax()),
            "observedPeakRow": int(d.argmax()),
            "rms": {
                str(sigma): [
                    float(np.sqrt(np.mean(resid(p, i, sigma) ** 2)))
                    for p in ([0, 0.2, 2], fit)
                ]
                for sigma in (0.65, 1.25, 2.2)
            },
        }
    (out / "crescent-fit.json").write_text(json.dumps(diagnostics, indent=2) + "\n")
    np.testing.assert_allclose(fit, [0.3854, 0.2248, 3.0], atol=0.0001, rtol=0)
