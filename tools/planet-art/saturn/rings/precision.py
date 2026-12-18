"""Measure beam lookup error against raw 1 km rays and independent quadrature."""

import json

import numpy as np
from PIL import Image


def stats(err):
    err = np.abs(err)
    return {
        "mean": float(err.mean()),
        "rms": float(np.sqrt((err * err).mean())),
        "p95": float(np.percentile(err, 95)),
        "p99": float(np.percentile(err, 99)),
        "max": float(err.max()),
    }


def texture(W, where):
    return np.asarray(Image.open(where / f"{W}.png")).astype(float) / 255


def lut(a, r, mu, foot, power):
    W = a.shape[1]
    L = np.clip(np.log2(np.maximum(1, foot * W / 75000)), 0, np.log2(W) - 0.0001)
    h = np.floor(L).astype(int)

    def level(k):
        n = W >> k
        xf = (
            np.clip((r - 66500) * n / 75000, 0.5, n - 0.5)
            - 0.5
            + np.where(k, W - 2 * n, 0)
        )
        yf = mu ** (1 / power) * 31 + np.where(k, 34, 0)
        xi = np.floor(xf).astype(int)
        yi = np.floor(yf).astype(int)
        dx = xf - xi
        dy = yf - yi

        def row(y):
            return (
                a[y, xi] * (1 - dx[..., None])
                + a[y, np.minimum(xi + 1, W - 1)] * dx[..., None]
            )

        rgb = row(yi) * (1 - dy[..., None]) + row(yi + 1) * dy[..., None]
        return np.stack(
            [rgb[:, 0] + (rgb[:, 2] - 128 / 255) / 254, rgb[:, 1] / np.e], -1
        )

    return level(h) * (h + 1 - L)[..., None] + level(h + 1) * (L - h)[..., None]


def exact(t, r, mu, foot):
    k = np.clip(foot, 0.0001, 75000)
    lo = np.clip(r - 66500 - k / 2, 0, 75000)
    hi = np.clip(r - 66500 + k / 2, 0, 75000)
    u = t / mu
    T = np.exp(-u)
    values = np.stack([T, u * T], -1)
    cs = np.r_[np.zeros((1, 2)), np.cumsum(values, axis=0)]

    def at(x):
        i = np.floor(x).astype(int).clip(0, len(t) - 1)
        return cs[i] + (x - i)[:, None] * values[i]

    return (at(hi) - at(lo)) / (hi - lo)[:, None]


def gauss():
    # Integrate scattered contributions along the finite path without the closed forms.
    T = np.array([0, 0.00003, 0.01, 0.081, 0.157, 0.68, 1.0, 1.5, 4.0, 8.5])
    M = np.array([0.001, 0.025, 0.08, 0.18, 0.267, 0.3, 0.4, 0.83, 1.0])
    t, m, s = np.meshgrid(T, M, M)
    xx, ww = np.polynomial.legendre.leggauss(64)

    def one(unlit):
        # Rescale by the strongest attenuator to bound the integrated interval.
        slope = 1 / s - 1 / m if unlit else 1 / s + 1 / m
        f = np.minimum(t, 60 / np.maximum(abs(slope), 1e-10))
        forward = slope >= 0
        y = f[..., None] * (xx + 1) * 0.5
        y = np.where(forward[..., None], y, t[..., None] - y)
        inc = np.exp(-y / s[..., None])
        escape = np.exp(-((t[..., None] - y) if unlit else y) / m[..., None])
        truth = (inc * escape * ww).sum(axis=-1) * (0.5 * f / m)
        a = t / m
        if unlit:
            with np.errstate(invalid="ignore", divide="ignore"):
                approx = np.where(
                    s == m, a * np.exp(-a), s * (np.exp(-a) - np.exp(-t / s)) / (m - s)
                )
        else:
            approx = (s / (s + m)) * (1 - np.exp(-a - t / s))
        return stats(approx - truth)

    return {"lit": one(False), "unlit": one(True), "casesEach": t.size}


def validate(source, out, power):
    with np.load(source / "master/fields.npz") as master:
        t = master["tau"]
    mu = np.sin(np.deg2rad([0.3, 1, 5, 10, 17, 23.73, 27, 63, 90]))
    radii = np.arange(74491, 136770, 2.5) + 0.5
    shots = {
        "thumbnail": 1600,
        "ordinary": 300,
        "ansa": 76,
        "regional": 24,
        "macro": 9.16,
    }
    direct = {}
    for name, span in shots.items():
        direct[name] = np.stack([exact(t, radii, m, span) for m in mu])
    full = texture(8192, source / "compact")
    report = {
        "power": power,
        "elevations": np.round(np.rad2deg(np.arcsin(mu)), 5).tolist(),
        "footprintsKm": shots,
        "quadrature": gauss(),
        "sampling": {},
    }
    for W in (128, 256, 512, 1024, 2048, 4096, 8192):
        a = texture(W, source / "compact")
        y = report["sampling"][W] = {}
        for name, span in shots.items():
            approx = np.stack([lut(a, radii, m, span, power) for m in mu])
            ref = np.stack([lut(full, radii, m, span, power) for m in mu])
            err = approx - direct[name]
            result = y[name] = {
                "T": stats(err[:, :, 0]),
                "dT": stats(err[:, :, 1]),
                "vs8192": stats(approx[:, :, 0] - ref[:, :, 0]),
            }
            print(W, name, *[round(result[k]["rms"], 6) for k in ("T", "dT", "vs8192")])
        x = np.arange(132800, 134280, 1.0)
        z = lut(a, x, np.sin(np.deg2rad(18)), 75000 / W, power)
        idx = x[z[:, 0] > 0.5]
        y["encke18"] = [float(idx.min()), float(idx.max() + 1)] if idx.size else None
    # Isolate angular interpolation alone at true texel centers.
    x = 66500 + 75000 * (np.arange(8192) + 0.5) / 8192
    main = (x > 74520) & (x < 136740)
    angular = report["angular"] = {}
    for deg in (
        0.001,
        0.003,
        0.01,
        0.03,
        0.1,
        0.25,
        0.5,
        1,
        2,
        5,
        8,
        14.95,
        18,
        23.73,
        26.7,
        38,
        61,
        84,
        90,
    ):
        m = np.sin(np.deg2rad(deg))
        diff = lut(full, x, m, 75000 / 8192, power) - exact(t, x, m, 75000 / 8192)
        angular[deg] = {
            "main": stats(diff[main, 0]),
            "dT": stats(diff[main, 1]),
            "dust": stats(diff[~main, 0]),
        }
        print(
            "angular",
            deg,
            *[round(angular[deg][k]["rms"], 6) for k in ("main", "dT", "dust")],
        )
    # Show why averaging blocked fraction then inferring one opacity is unsafe.
    x = 66500 + 75000 * (np.arange(256) + 0.5) / 256
    normal = exact(t, x, 1.0, 75000 / 256)[:, 0]
    report["wrongOrder"] = {}
    for deg in (1, 5, 18):
        m = np.sin(np.deg2rad(deg))
        actual = exact(t, x, m, 75000 / 256)[:, 0]
        report["wrongOrder"][deg] = {
            "inferred": stats(normal ** (1 / m) - actual),
            "prefiltered": stats(lut(full, x, m, 75000 / 256, power)[:, 0] - actual),
        }
    assert report["quadrature"]["lit"]["max"] < 1e-10
    assert report["quadrature"]["unlit"]["max"] < 1e-10
    assert (
        np.max(np.abs(np.array(report["sampling"][8192]["encke18"]) - [133423, 133745]))
        < 5
    )
    assert report["sampling"][256]["ordinary"]["vs8192"]["max"] < 1e-9
    assert angular[18]["main"]["rms"] < 0.002
    (out / "precision.json").write_text(json.dumps(report, indent=2) + "\n")
