"""Fit an ice surface on a sphere to descending centreline profiles and broad interfluves."""

import numpy as np


def unit(a):
    return a / np.linalg.norm(a, axis=-1, keepdims=True)


def xyz(p):
    l, b = np.radians(p).T
    return np.stack([np.cos(l) * np.cos(b), np.sin(l) * np.cos(b), np.sin(b)], -1)


def centre(points, spacing=10):
    v = xyz(points)
    out = []
    for i, (b, c) in enumerate(zip(v, v[1:])):
        a = v[max(i - 1, 0)]
        d = v[min(i + 2, len(v) - 1)]
        t = np.arange(0.0, 1.0, 1 / max(3, int(np.ceil(np.linalg.norm(c - b) * 7204 / spacing))))[:, None]
        out.extend(
            unit(
                b
                + (c - a) * (0.5 * t * (1 - t) ** 2)
                + (c - b) * (t * t * (3 - 2 * t))
                + (d - b) * (0.5 * t * t * (t - 1))
            )
        )
    out.append(v[-1])
    arr = np.array(out)
    return arr, np.r_[0, np.cumsum(np.linalg.norm(np.diff(arr, axis=0), axis=1) * 7204)]


def fit(data, drops, path):
    # Multiquadric spline with distance measured through the body. Shared junctions
    # are sampled once. A uniform low-frequency mesh supplies a broad accumulation field.
    guides = []
    z = []
    for c in data["paths"]:
        if c["kind"] != "stream":
            continue
        a, b = drops[c["id"]]
        p, t = centre(c["points"], 65)
        for v, value in zip(p, a + (b - a) * t / t[-1]):
            if not guides or np.min(np.linalg.norm(guides - v, axis=1)) > 31 / 7204:
                guides.append(v)
                z.append(value)
    for x, y, h in [
        (-50, 30, 3610),
        (-18, 9, 3190),
        (-68, 40, 3200),
        (-62, 17, 3380),
        (-45, 12, 3510),
        (-5, -6, 3300),
        (-108, -16, 810),
        (-31, -36, 1350),
        (-66, -42, 460),
        (-48, -51, 580),
        (-90, -41, 880),
        (131, 22, 3140),
        (67, 30, 2570),
        (168, 5, 2930),
        (182, -39, 1650),
    ]:
        v = xyz(np.array([[x, y]]))[0]
        if np.min(np.linalg.norm(guides - v, axis=1)) > 850 / 7204:
            guides.append(v)
            z.append(h)
    for i in range(150):
        zz = 2 * (i + 0.5) / 150 - 1
        r = np.sqrt(1 - zz**2)
        v = np.array([r * np.cos(i * 2.39996), r * np.sin(i * 2.39996), zz])
        if np.min(np.linalg.norm(guides - v, axis=1)) > 2150 / 7204:
            guides.append(v)
            z.append(1850 + 625 * zz + 340 * np.cos(i * 4.79992) * r + 360 * np.sin(i * 2.39996) * r)
    c = np.array(guides)

    def basis(u):
        return np.sqrt(np.maximum(0, 2 - 2 * (u @ c.T)) + (36 / 7204) ** 2)

    K = basis(c)
    u = np.ones((len(c), 1))
    coef = np.linalg.solve(np.block([[K, u], [u.T, np.zeros((1, 1))]]), np.r_[z, 0.0])
    with path.open("wb") as fp:
        for y in range(0, 1081, 12):
            a, b = np.meshgrid(np.arange(2160) / 6 - 180, np.arange(y, min(y + 12, 1081)) / 6 - 90)
            v = xyz(np.stack([a.ravel(), b.ravel()], -1))
            h = basis(v) @ coef[:-1] + coef[-1]
            np.clip(h, 200, 4150).astype("<f4").tofile(fp)
