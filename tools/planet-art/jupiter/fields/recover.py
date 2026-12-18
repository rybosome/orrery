"""B3 source recovery. Data-only, no light or observer-dependent effects."""

import json

import numpy as np
from astropy.io import fits
from PIL import Image
from scipy.ndimage import gaussian_filter, map_coordinates

from fetch import OPAL, check

manifest = OPAL["fits"]
W = np.array(OPAL["matrix"], "f")
Y = np.array([0.2126, 0.7152, 0.0722], "f")
core_delta = np.array([-0.046, -0.395, -0.234], "f")


def data(obs, b):
    name = "2019a-" + b + ".fits"
    f = obs / name
    check(f, manifest[name])
    return fits.getdata(f) * manifest[name]["scale"]


def smooth(lo, hi, v):
    z = np.clip((v - lo) / (hi - lo), 0, 1)
    return z * z * (3 - 2 * z)


# Local study in OPAL row/column coordinates at 10 samples per degree.
# Response goes to zero inside the support, before any tile boundary.
bound = (slice(890, 1310), slice(175, 980))


def controls(a):
    y, x = np.mgrid[bound].astype("f")
    s = a[bound]
    blur = lambda z, w: gaussian_filter(z, w, mode="nearest")
    chroma = s[:, :, 3] - s[:, :, 1]
    # Keep the actual vortical outline. No adjustment outside this feature.
    chromaf = blur(chroma, 1.25)
    r = np.hypot((x - 732.2) / 85, (y - 1124.5) / 65)
    center = (1 - smooth(0.76, 1.26, r)) * smooth(0.225, 0.415, chromaf)
    core = center * (0.16 + 0.84 * (1 - smooth(0.205, 1.02, r)))
    # A small modulation follows internal structure in the two red bands.
    red = 0.65 * s[:, :, 3] + 0.35 * s[:, :, 4]
    core *= 1 - 0.092 * np.tanh((blur(red, 1) - blur(red, 7)) / 0.037)
    # Sharpen the measured light/dark folds. No blue or violet contributes to
    # the detail signal, particularly the F467M join at 611.5.
    tracer = 0.58 * s[:, :, 2] + 0.42 * red
    small = blur(tracer, 0.75)
    mid = blur(tracer, 4.5)
    large = blur(tracer, 15)
    # Feather along the actual jet, then protect its bright crests.
    track = np.interp(x, [240, 390, 490, 540, 585, 635, 675], [1056, 1067, 1064, 1062, 1071, 1054, 1040])
    lateral = smooth(255, 420, x) * (1 - smooth(628, 678, x))
    band = 1 - smooth(29, 79, abs(y - track))
    white = 1 - smooth(0.78, 0.86, tracer)
    influence = lateral * band * white * (1 - smooth(0.5, 0.85, 1.52 - r))
    ac = 3.75 * (small - mid) + 0.86 * (mid - large)
    gain = influence * (0.175 * np.tanh(ac / 0.141))
    # Taper before the F467M step.
    # The principal hook (columns 495..570) is well to the west of the step.
    gain *= 1 - smooth(573, 608, x)
    return np.stack([core, gain], axis=-1).astype("f")


# All inputs remain in OPAL storage order until the final resampling.
# The masks are arranged separately for each color sampling, so genuine
# structures seen through unaffected bands survive the satellite correction.
NAMES = (*OPAL["matrixFilters"], "547m", "q889n")


def region(ix, iy, w, h):
    y, x = np.mgrid[iy - h : iy + h, ix - w : ix + w]
    return (y, x % 3600), x - ix, y - iy


def correct(a):
    mask = np.zeros((*a.shape[:2], 6), "f")
    stats = {}

    def patch(label, idx, cx, cy, rx, ry, guides, shear=0):
        # Robust linear model trained on a surrounding collar. Fit at the
        # same latitude using intact simultaneous-rotation filters only.
        p, x, y = region(cx, cy, int(2.5 * rx + ry * abs(shear)), int(2 * ry))
        d = np.hypot((x - shear * y) / rx, y / ry)
        ramp = 1 - smooth(0.78, 1.15, d)
        for band in idx:
            local = a[p]
            donor = local[:, :, guides]
            observed = local[:, :, band]
            features = np.concatenate([np.ones_like(observed[:, :, None]), donor, y[:, :, None] / ry], axis=2)
            support = (d > 1.16) & (d < 2)
            U = features[support]
            v = observed[support]
            weights = np.ones_like(v)
            for _ in range(3):
                coeff = np.linalg.solve((U.T * weights) @ U + np.eye(U.shape[1]) * 0.05, (U.T * weights) @ v)
                residual = abs(U @ coeff - v)
                weights = 1 / (1 + (residual / (2 * np.median(residual) + 0.001)) ** 2)
            predicted = features @ coeff
            # No satellite-shaped signal may survive in this support.
            fixed = observed * (1 - ramp) + ramp * predicted
            a[p[0], p[1], band] = fixed
            channel = 0 if label == "satellite" else 1
            mask[p[0], p[1], channel] = np.maximum(mask[p[0], p[1], channel], ramp)
            stats[label + "_" + NAMES[band]] = {
                "samples": int((ramp > 0.001).sum()),
                "residualMedian": float(np.median(residual)),
                "center": [cx, cy],
                "radii": [rx, ry],
                "predictor": [NAMES[t] for t in guides],
                "coefficients": coeff.tolist(),
            }

    patch("satellite", [0, 2, 3], 10, 377, 78, 66, [1, 5, 4], -0.61)
    patch("satellite", [6], -37, 399, 36, 42, [1, 5, 4])
    patch("shadow", [2, 3], 3000, 417, 40, 64, [0, 1], 0.03)
    patch("shadow", [4, 5, 6], 2924, 414, 84, 70, [0, 1], 0.48)
    patch("cosmic", [0], 1535, 643, 12, 14, [1, 2, 3])
    # Immediately east of the F467M join, residual motion relative to F502N
    # changes with latitude. Search only within the overlap, using F547M to
    # check that the lag belongs to shared structure. This is a local fit to
    # navigated mosaics. No global System III shift is applied.
    plate = a[:, 590:680].copy()
    anchor = plate - gaussian_filter(plate, (4, 4, 0), mode="nearest")
    rows = np.arange(245, 1560, 16)
    height = 21

    def window(u, y, dx=0, dy=0):
        return anchor[y - height + dy : y + height + dy, 28 + dx : 51 + dx, u]

    def lag(row, u):
        target = window(2, row)
        refs = np.lib.stride_tricks.sliding_window_view(
            anchor[row - height - 4 : row + height + 4, 23:56, u], target.shape
        )
        centered = refs - refs.mean(axis=(2, 3), keepdims=True)
        score = np.einsum("ij,abij->ab", target - target.mean(), centered)
        score /= np.sqrt(np.maximum(1e-14, (centered**2).sum((2, 3)) * ((target - target.mean()) ** 2).sum()))
        j, i = np.unravel_index(np.argmax(score), score.shape)
        return [float(i - 5), float(j - 4), float(score[4, 5]), float(score[j, i])]

    fits = {u: np.array([lag(y, u) for y in rows]) for u in [1, 4, 5]}
    record = {
        "axes": ["eastPixels", "rowPixels", "unshifted", "peak"],
        "rows": rows.tolist(),
        "maskBounds": [612, 654],
        "bands": {NAMES[k]: q.tolist() for k, q in fits.items()},
    }
    for u in [1, 4]:
        fit = fits[u]
        reference = fits[5]
        gain = fit[:, 3] - fit[:, 2]
        confidence = smooth(0.025, 0.12, gain) * smooth(0.48, 0.76, fit[:, 3])
        confidence *= smooth(0.02, 0.09, reference[:, 3] - reference[:, 2])
        confidence *= 1 - smooth(0.9, 2.96, np.linalg.norm(fit[:, :2] - reference[:, :2], axis=1))
        delta = gaussian_filter(fit[:, :2] * confidence[:, None], (0.65, 0))
        y, x = np.mgrid[225:1580, 612:655]
        maskx = smooth(612, 620, x) * (1 - smooth(638, 654, x))
        env = maskx * smooth(225, 310, y) * (1 - smooth(1490, 1580, y))
        dx, dy = [np.interp(y, rows, k) * env for k in delta.T]
        corrected = map_coordinates(plate[:, :, u], [y + dy, x - 590 + dx], order=3, mode="nearest")
        a[y, x, u] = corrected
        mask[y, x, 4] = np.maximum(mask[y, x, 4], np.hypot(dx, dy) / 6.5)
    stats["residualMotion"] = record
    for target, join, guides in [(1, 611.5, [0, 2, 3]), (6, 570.5, [0, 2, 3, 5])]:
        # Fit an independent overlapping prediction every 30 latitude samples,
        # preserving sharp structures that cross the seam in the other bands.
        sl = slice(int(join) - 83, int(join) + 85)
        tmp = a[:, sl, :].astype("d")
        x = np.arange(tmp.shape[1]) + sl.start
        mask1 = (abs(x - join) > 22) & (abs(x - join) < 79)
        features = np.concatenate([np.ones_like(tmp[:, :, :1]), tmp[:, :, guides]], axis=2)
        predicted = np.zeros_like(tmp[:, :, 0])
        weights = np.zeros(1800, "d")
        for row in range(65, 1770, 30):
            ys = slice(max(row - 55, 0), min(row + 56, 1800))
            U = features[ys, mask1].reshape(-1, features.shape[2])
            v = tmp[ys, mask1, target].ravel()
            coeff = np.linalg.solve(U.T @ U + np.eye(len(U[0])) * 0.05, U.T @ v)
            weight = np.cos(np.pi / 2 * (np.arange(ys.start, ys.stop) - row) / 56) ** 2
            predicted[ys] += weight[:, None] * (features[ys] @ coeff)
            weights[ys] += weight
        predicted /= np.maximum(0.0001, weights[:, None])
        alpha = 1 - smooth(7, 36, abs(x - join))
        fixed = tmp[:, :, target] * (1 - alpha) + alpha * predicted

        def step(plane, column=int(join) - sl.start):
            d = abs(np.diff(plane[220:1580], axis=1))
            return round(float(np.median(d[:, column]) / np.median(d)), 3)

        stats["join_" + NAMES[target]] = {
            "column": join,
            "factorBefore": step(tmp[:, :, target]),
            "factorAfter": step(fixed),
        }
        mask[:, sl, 2] = np.maximum(mask[:, sl, 2], alpha)
        a[:, sl, target] = fixed
    return mask, stats


def base(out, obs, detail=0):
    a = np.stack([data(obs, b) for b in NAMES], axis=2)
    mask, stats = correct(a)
    rgb = a[:, :, :5] @ W
    luma = rgb @ Y
    blur = lambda z, w: gaussian_filter(z, w, mode=("nearest", "wrap"))
    fine = blur(luma, 0.98)
    large = blur(luma, 21)
    gain = np.clip(
        (np.maximum(luma, 0.06) / 0.77) ** 0.54
        + ((fine - large) * 1.04 + (luma - fine) * 0.39) / np.maximum(luma, 0.15),
        0.58,
        1.16,
    )
    c = (
        (luma[:, :, None] + 1.32 * (rgb - luma[:, :, None]))
        * gain[:, :, None]
        * np.array([1, 0.973, 1.015], "f")
    )
    local = controls(a)
    c[bound] *= (1 + local[:, :, :1] * core_delta) * (1 + local[:, :, 1:])
    # Traces of a green/magenta double edge survive the local registration
    # east of the blue cut. Preserve luminance and R-B while softly damping
    # this color difference in a single small part of the descending jet.
    yy, xx = np.mgrid[1020:1160, 580:701]
    part = c[1020:1160, 580:701]
    residual = part[:, :, 1] - 0.5 * (part[:, :, 0] + part[:, :, 2])
    gate = 1 - smooth(0.28, 1, np.hypot((xx - 640) / 31, (yy - 1089) / 31))
    change = 0.84 * gate * (gaussian_filter(residual, 8) - residual)
    part += change[:, :, None] * np.array([-0.7152, 0.2848, -0.7152])
    stats["chromaTrim"] = {"center": [640, 1089], "radius": 31, "falloff": [0.28, 1], "strength": 0.84}
    mask[1020:1160, 580:701, 5] = 0.84 * gate
    m = blur(a[:, :, 6], 3)
    # Methane and blue albedos are proxies, with lower weight where phase
    # correction and geometry exaggerate the column at high latitude.
    convection = 0.5 + 0.49 * np.tanh((fine - large) * 11.0)
    haze = 0.22 + 0.60 * smooth(0.035, 0.16, m) + 0.08 * smooth(0.47, 0.88, a[:, :, 1])
    cloud = 0.07 + 0.70 * smooth(0.042, 0.115, m) + 0.19 * smooth(0.60, 0.9, fine)
    # Structure-tensor orientation is an unsigned tangent, not wind speed.
    value = blur(luma, 2)
    gy, gx = np.gradient(value)
    sx = blur(gx * gx, 6.5)
    sy = blur(gy * gy, 6.5)
    denom = sx + sy + 0.000045
    # World angular coordinates (east, north) with north upward. Tangent
    # doubled angle encodes an undirected line without pi discontinuities.
    dx = (sy - sx) / denom
    dy = (2 * blur(gx * gy, 6.5)) / denom
    contrast = smooth(0.001, 0.021, np.sqrt(sx + sy))
    bright = np.clip((large - 0.67) * 4, 0, 1)
    optical = np.stack([cloud, haze, convection, dx, dy, contrast, bright], axis=2)
    # Gently recover intermediate-scale folds. Work in each color band
    # separately, with a soft shoulder to avoid halos on the bright ridges.
    if detail:
        for channel in range(3):
            layer = c[:, :, channel]
            ridge = blur(layer, 0.53) - blur(layer, 2.6)
            layer += detail * 0.069 * np.tanh(ridge / 0.069) * (1 - 0.65 * smooth(0.92, 1.12, layer))
    # Darken the unreliable high-latitude part slightly, retaining observations
    # where available. Blend to independent synthetic polar circulations.
    for hem, pole, sign in [
        (slice(None), [0.546, 0.559, 0.561], 1),
        (slice(None, None, -1), [0.489, 0.502, 0.511], -1),
    ]:
        t = smooth(122, 224, np.arange(228, dtype="f"))[:, None, None]
        part = c[hem][:228]
        part[:] = part * t + (1 - t) * np.array(pole, "f")
        part = optical[hem][:228]
        part[:] = part * t + (1 - t) * np.array([0.65, 0.8, 0.5, 0, 0, 0.48, 0.4], "f")
        mask[hem][:228, :, 3] = 1 - t[:, :, 0]
    grid = np.concatenate([c, optical], axis=2).astype("<f4")
    assert np.isfinite(grid).all()
    stats["field"] = {
        "order": [
            "R",
            "G",
            "B",
            "upper",
            "haze",
            "convection",
            "directionCos2",
            "directionSin2",
            "structure",
            "meanLight",
        ],
        "shape": list(grid.shape),
        "mins": grid.min(axis=(0, 1)).tolist(),
        "maxes": grid.max(axis=(0, 1)).tolist(),
        "scale": 1.2,
    }
    out.mkdir(parents=True, exist_ok=True)
    grid.tofile(out / "base.f32")
    for i, label in enumerate(["satellite", "shadow-and-outlier", "seams", "polar", "motion", "chroma"]):
        Image.fromarray(np.rint(mask[:, :, i] * 255).astype("u1")).save(out / (label + ".png"))
    (out / "coverage.json").write_text(json.dumps(stats, indent=2) + "\n")
    print(json.dumps({k: v for k, v in stats.items() if k.startswith("join")}, indent=2))
