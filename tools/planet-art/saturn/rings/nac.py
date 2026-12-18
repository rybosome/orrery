"""Refinement of the archive pointing for PIA06114."""

import numpy as np
from scipy.ndimage import gaussian_filter1d
from scipy.optimize import least_squares

from camera import geom, obs, unit


def optimize(a, pos, sun, p, d, L):
    x = 42 + np.arange(12) * 80
    yo = np.array([3, 4, 4, 7, 10, 18, 23, 29, 37, 44, 52, 58])
    yi = np.array([170, 171, 174, 178, np.nan, np.nan, 196, 204, 213, 223, 234, 247])

    def fn(z):
        ko = geom(x, yo, pos, sun, *z)[0]
        ki = geom(x, yi, pos, sun, *z)[0]
        return np.nan_to_num(
            np.r_[(ko - 117570) / 90, (ki - 91975) / 90, (z - p) / [35, 35, 2, 3000]]
        )

    res = least_squares(fn, p, loss="soft_l1")
    # Correspondence of high-contrast striations inside B. Exclude all C and Division pixels.
    y0, x0 = np.indices(a.shape)
    r0 = geom(x0, y0, pos, sun, *res.x)[0]
    k = (x0 > 40) & (x0 < 980) & (r0 > 93400) & (r0 < 116700) & (x0 % 13 == 0)
    xx = x0[k]
    yy = y0[k]
    current = res.x
    for blur in (3, 1.4, 0.8):
        measured = gaussian_filter1d(a, blur, axis=0)[k]
        if blur > 1:
            measured = measured - gaussian_filter1d(a, 18, axis=0)[k]
        pred = gaussian_filter1d(L, 145 * blur)
        if blur > 1:
            pred -= gaussian_filter1d(L, 145 * 18)

        def objective(z, pred=pred, measured=measured):
            r = geom(xx, yy, pos, sun, *z)[0]
            trial = np.interp(r, d["km"], pred)
            return np.r_[(trial - measured) / 0.006, 3 * fn(z)]

        res2 = least_squares(
            objective,
            current,
            loss="soft_l1",
            bounds=(np.array(p) - [85, 70, 3, 5000], np.array(p) + [85, 70, 3, 5000]),
        )
        current = res2.x

    return current


def station(pos, sun, z):
    x, y = np.mgrid[-500:501:150, -500:501:150].reshape(2, -1)
    _, _, _, q = geom(x + 511.5, y + 511.5, pos, sun, *z)
    axis = unit(pos)
    east = np.array([0, 1, 0])
    ray = q - pos
    ab = np.stack([ray @ east, -ray @ np.cross(axis, east)], 1) / (-ray @ axis)[:, None]
    mat = np.linalg.lstsq(np.stack([x, y, np.ones_like(x)], 1), ab, rcond=None)[0]
    roll = np.rad2deg(np.arctan2(mat[0, 1] - mat[1, 0], mat[0, 0] + mat[1, 1]))
    f = 2 / (np.linalg.norm(mat[0]) + np.linalg.norm(mat[1]))
    dx, dy = (
        f
        * mat[2]
        @ np.array(
            [
                [np.cos(np.radians(roll)), -np.sin(np.radians(roll))],
                [np.sin(np.radians(roll)), np.cos(np.radians(roll))],
            ]
        )
    )
    # Original GRN crop origin (row, col)=(4,2). Release crop is H=1016, W=1020, both symmetric.
    return {
        "detectorXYRollFocal": z.tolist(),
        "focalPx": float(f),
        "offsetX": float(dx),
        "offsetY": float(dy),
        "roll": float(roll),
    }


def score(a, pos, sun, p, d, L, z):
    y, x = np.indices(a.shape)
    r = geom(x, y, pos, sun, *z)[0]
    k = (x > 40) & (x < 980) & (r > 93300) & (r < 116200)

    def assess(zz):
        rx = geom(x[k], y[k], pos, sun, *zz)[0]
        trial = np.interp(rx, d["km"], gaussian_filter1d(L, 145))
        return {
            "n": int(k.sum()),
            "meanPredicted": float(trial.mean()),
            "meanDetector": float(a[k].mean()),
            "ncc": float(np.corrcoef(trial, a[k])[0, 1]),
        }

    return {"registered": assess(z), "index": assess(p)}


def pointing(inputs, master):
    a, pos, sun, p = obs(inputs, "PIA06114")
    # Keep the camera fit at the phase and mean elevations of the original
    # observation. This predicts only the unobscured B-ring brightness.

    t = master["tau"]
    m = abs(unit(pos)[2])
    s = abs(sun[2])
    L = (
        s
        / (s + m)
        * (1 - np.exp(-t / s - t / m))
        * (1 + 0.15 * (1 - np.exp(-t / s)))
        * master["scatter"][:, 1]
        * 0.263
    )

    z = optimize(a, pos, sun, p, master, L)
    return {**station(pos, sun, z), **score(a, pos, sun, p, master, L, z)}
