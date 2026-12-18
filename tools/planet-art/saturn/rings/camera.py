"""Reconstruct camera angles for calibrated Cassini ISS observations, starting from the public index."""

from pathlib import Path

import numpy as np
from scipy.ndimage import gaussian_filter1d
from scipy.optimize import least_squares
from scipy.signal import find_peaks

from ansa import load
from basis import REG


def trig(theta):
    return np.cos(np.deg2rad(theta)), np.sin(np.deg2rad(theta))


def norm(a):
    return np.sqrt((a * a).sum(axis=-1))


def unit(a):
    return a / norm(a)[..., None]


def obs(inputs, pia):
    record = REG["detectors"][pia]
    i = 3 if pia == "PIA12590" else 1
    raw = load(inputs / Path(record["local_calibrated"]).name)
    x, y = map(float, record["PLANET_CENTER"].split(","))
    # The rotation to match each release swaps PDS line and sample axes.
    x, y = (x, 1023 - y) if i == 1 else (1023 - x, y)
    a, b = trig(float(record["SUB_SPACECRAFT_LATITUDE"]))
    lon_x, lon_y = trig(
        float(record["SUB_SPACECRAFT_LONGITUDE"]) - float(record["SUB_SOLAR_LONGITUDE"])
    )
    j, k = trig(float(record["SUB_SOLAR_LATITUDE"]))
    pos = np.array([a, 0, b]) * float(record["CENTRAL_BODY_DISTANCE"])
    sun = np.array([lon_x * j, lon_y * j, k])
    f = 16650 if i == 3 or pia == "PIA07559" else 166700
    return np.rot90(raw, i), pos, sun, (x, y, 0, f)


def geom(x, y, pos, sun, cx, cy, roll, f):
    """Intersect detector rays with the ring plane in the observer meridian frame."""
    C, S = trig(roll)
    pole = np.array([-S, -C, 0])
    d = unit(np.array([cx - 511.5, cy - 511.5, f]))
    n = unit(pole - (d @ pole) * d)
    a, _, b = unit(pos)
    z = n * a - d * b
    xdir = -n * b - d * a
    ydir = np.cross(z, xdir)
    basis = np.stack([xdir, ydir, z])
    assert np.allclose(basis @ basis.T, np.eye(3), atol=1e-12)
    ray = (
        np.stack([x - 511.5, y - 511.5, np.full_like(x, f, dtype=float)], axis=-1)
        @ np.array([xdir, ydir, z]).T
    )
    q = pos - pos[2] * ray / ray[..., 2, None]
    km = norm(q)
    m = abs(ray[..., 2]) / norm(ray)
    c = -(ray @ sun) / norm(ray)
    return km, m, c, q


def register(a, pos, sun, name):
    """Fit camera geometry from the C plateaus or F core. Exclude the shadow."""
    z0 = (
        np.array([3924, 721, -2.98, 16666.0])
        if name == "PIA07559"
        else np.array([-214, 734, 18.94, 16511.0])
    )
    data = []
    if name == "PIA07559":
        yaxis = range(290, 882, 3)
        targets = [90501, 89860, 89237, 88487, 86498, 84852]
    else:
        yaxis = range(480, 717, 2)
        targets = [140224]
    for y in yaxis:
        clear = name == "PIA07559"
        peaks = find_peaks(
            gaussian_filter1d(a[y], 1.4 if clear else 0.7),
            prominence=0.0013 if clear else 0.00045,
        )[0]
        if len(peaks) == 0:
            continue
        radii = geom(peaks, np.full_like(peaks, y), pos, sun, *z0)[0]
        # Seed windows from the measured drift of the peak family relative to the nominal camera.
        for target in targets:
            error = radii - target + (0.61 * (y - 300) if clear else 420)
            j = np.argmin(abs(error))
            if abs(error[j]) < (120 if clear else 1400):
                data.append([peaks[j], y, target])
    x, y, km = np.array(data).T

    def res(z):
        r = geom(x, y, pos, sun, *z)[0]
        sigma = 28 if name == "PIA07559" else 160
        return np.r_[(r - km) / sigma, (z - z0) / [13, 13, 1.5, 150]]

    result = least_squares(
        res,
        z0,
        loss="soft_l1",
        bounds=(z0 - [25, 25, 1.5, 240], z0 + [25, 25, 1.5, 240]),
    )
    return {
        "detectorXYRollFocal": result.x.tolist(),
        "features": targets,
        "n": len(x),
        "p50ErrKm": float(np.median(abs(geom(x, y, pos, sun, *result.x)[0] - km))),
    }
