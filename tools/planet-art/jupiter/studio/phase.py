"""Fit only the residual after disk integration. No tone mapping.
Mayorga et al 2016 Table 2. Relative to opposition, alpha in half turns.
https://arxiv.org/abs/1610.07679. Keep within the Cassini observing range.
"""

import json
from pathlib import Path

import numpy as np

here = Path(__file__).resolve().parent
coeff = np.array(
    [
        [1, -0.882, -3.923, 8.142, -5.776, 1.439],
        [1, -1.507, -0.363, -0.062, 2.809, -1.876],
        [1, -1.311, -2.382, 5.893, -4.046, 0.846],
    ]
)


def reference(a):
    return coeff @ ((min(a, 140) / 180.0) ** np.arange(6))


def integrate(n=360):
    radius = 2 * (np.arange(n) + 0.5) / n - 1
    x, y = np.meshgrid(radius, radius)
    good = x * x + y * y < 1
    mu = np.sqrt(1 - x[good] ** 2 - y[good] ** 2)[:, None]
    x = x[good, None]

    def col(z):
        return 1 / np.sqrt(0.0016 + 0.9984 * z * z)

    c = np.array([0.77, 0.715, 0.62])
    cov = 0.45
    src = np.minimum([0.70, 0.694, 0.69], c * 4.0)
    base = c + (c - src) * np.expm1(np.array([0.032, 0.043, 0.061]) * 0.86 * 2.36)
    spread = np.minimum(0.08 + 0.11 * (0.82 - c), base * 0.65)
    top = base + (1 - cov) * spread
    deep = base - cov * spread
    for a in range(0, 141, 5):
        phase = np.radians(a)
        s = np.cos(phase) * mu + np.sin(phase) * x
        m = np.maximum(s, 0)
        day = m + 0.007 * np.maximum(0, 1 - abs(s) / 0.028) ** 2
        k = np.array([1, 0.98, 0.94])
        angular = day**k * col(mu) ** (1 - k)
        path = col(mu) + col(m)
        cover = 1 - (1 - cov) ** (1 + 0.086 * (path - 2))
        tr = np.exp(-np.array([0.032, 0.043, 0.061]) * 0.86 * path)
        F = (0.5 - 0.5 * np.cos(phase)) ** 6
        w = np.clip((0.5 - 0.5 * np.cos(phase) - 0.13) / 0.62, 0, 1)
        limb = 1 - 0.3854 * w * w * (3 - 2 * w) * np.exp(-((mu / 0.2248) ** 3))
        cloud = limb * (
            ((1 - cover) * deep + cover * top) * tr + (1 - tr) * src * (1 + 1.25 * F)
        )
        yield a, np.mean(angular * c, 0), np.mean(angular * cloud, 0)


def calibrate(out):
    angles, simple, model = map(np.array, zip(*integrate()))
    targets = np.array([reference(a) for a in angles])
    relative = model / model[0]
    ratio = targets / relative
    anchor = np.where(angles == 40)[0].item()
    gain = ratio * 0.855 / ratio[anchor]
    x = (angles - 40) / 100
    fit = np.polynomial.polynomial.polyfit(x, gain - 0.855, 7)
    fit[0] = 0.855
    error = np.abs(np.polynomial.polynomial.polyval(x, fit).T - gain).max()
    data = {
        "alpha": angles.tolist(),
        "cassini": targets.tolist(),
        "simple": (simple / simple[0]).tolist(),
        "raw": relative.tolist(),
        "needed": gain.tolist(),
        "maxResidual": float(error),
    }
    (out / "phase.json").write_text(json.dumps(data, indent=2) + "\n")
    np.savetxt(out / "fit.txt", fit, fmt="%.9f")
    np.testing.assert_allclose(fit, np.loadtxt(here / "fit.txt"), atol=1.0e-8, rtol=0)
