"""One kilometre UVIS synthesis and a camera-independent ISS fit, all lengths in km."""

import json
from pathlib import Path

import numpy as np
from PIL import Image
from scipy.ndimage import gaussian_filter1d

from basis import REG, REGIONS, X, scan
from fetch import SOURCES, digest

CONTROLS = json.loads(Path(__file__).with_name("material.json").read_text())


def window(t, a, b):
    h = np.clip((t - a) / (b - a), 0, 1)
    return h * h * (3 - 2 * h)


def recover(inputs):
    coarse, checks = scan(inputs)
    base = inputs / "UVIS_HSP_2008_359_BETCRU_I_TAU01KM"
    hashes = {ext: SOURCES[base.name + ext]["sha256"] for ext in (".TAB", ".LBL")}
    r, t, lim, flag = np.loadtxt(
        base.with_suffix(".TAB"), delimiter=",", usecols=(0, 4, 5, 11), unpack=True
    )
    assert np.all(np.diff(r) == 1) and len(r) == 96578
    # Each native sample is centered on a whole km. Rebin exactly over 1 km master cells.
    j = np.floor(X).astype(int) - int(r[0])
    valid = (flag == 0) & (t != -1) & (lim > 0)
    raw = t.copy()
    native = np.clip(t, 0, np.maximum(0, lim))
    drop = ~valid & (r >= 74491) & (r < 136770)
    assert drop.sum() == 4 and np.all(flag[drop] == 64)
    native[drop] = np.interp(r[drop], X, coarse)
    # Keep the small negative noise until denoising the low-opacity stretches.
    smooth = gaussian_filter1d(np.where(valid, np.minimum(t, lim), native), 1.12)
    strength = window(gaussian_filter1d(native, 3), 0.025, 0.20)
    filtered = np.maximum(0, smooth + (native - smooth) * strength)
    # Remove isolated positive noise in the optically empty gaps. Preserve coherent ringlets.
    filtered *= window(gaussian_filter1d(smooth, 2), 0.0025, 0.009)
    d0 = 0.5 * (filtered[j] + filtered[j + 1])
    depth = np.where((REGIONS > 0) & (REGIONS < 5), d0, 0.0)
    # Eccentric F has different radii in the two occultations. Recenter the primary scan on
    # the nominal semimajor axis for this rotationally symmetric annulus. No artificial broadening.
    near = (r >= 139450) & (r <= 140500)
    peak = r[near][np.argmax(t[near])]
    df = X[REGIONS == 5] - 140224
    core = np.interp(df + peak, r, smooth)
    noise = np.interp(
        df,
        [-290, 290],
        [
            np.median(core[(df > -450) & (df < -240)]),
            np.median(core[(df > 240) & (df < 450)]),
        ],
    )
    F = np.maximum(0, core - noise - 0.0017) * window(460 - abs(df), 0, 190)
    depth[REGIONS == 5] = F
    inner = (X >= 66900) & (X < 74491)
    outer = (X >= 136770) & (X < 139380)
    # These depths lie under the stellar scan noise. Static reconstruction from the RMS
    # ranges and the D68 optically thin photometry. Smooth edges prevent a hard dark line.
    D = (
        0.000017
        + 0.000065 * window(X, 70600, 73500)
        + 0.00033 * window(X, 72800, 74300)
    )
    for center, sigma, amp in [
        (67580.0, 15.0, 0.00075),
        (71710.0, 37.0, 0.00022),
        (73200.0, 47.0, 0.00040),
    ]:
        D += amp * np.exp(-0.5 * ((X - center) / sigma) ** 2)
    depth[inner] = (D * window(X, 66900, 67300))[inner]
    depth[outer] = (0.00010 * window(139380 - X, 0, 340))[outer]
    # Nearly empty Encke/Keeler edges from finite sample response. The coherent Encke
    # ringlet at 133,493–496 remains distinct. Keep the nominal edge radii.
    for a, b in [(133423, 133745), (136487, 136522)]:
        mask = (X >= a) & (X < b) & (np.minimum(abs(X - a), abs(X - b)) < 3.0)
        depth[mask] = 0.0
    checks["coarseF"] = checks.pop("F")
    checks["F"] = {
        "peakKm": float(peak),
        "translatedBy": float(140224 - peak),
        "EWkm": float(F.sum()),
    }
    check = checks["fine"] = {
        "sha256": hashes,
        "rows": len(r),
        "startKm": float(r[0]),
        "endKm": float(r[-1]),
        "missingKm": r[drop].tolist(),
        "atCeiling": int(((r >= 74491) & (r < 136770) & (t >= lim) & valid).sum()),
        "regions": {},
    }
    for region, (a, b) in dict(
        **REG["nominalRangesKm"], In=[132900, 133400], Out=[133770, 134250]
    ).items():
        p = depth[(X >= a) & (X < b)]
        check["regions"][region] = {
            e: float(-np.mean(np.expm1(-p / np.sin(np.deg2rad(e)))))
            for e in (90, 18, 5, 1)
        }
    return (
        depth,
        checks,
        {
            "original10km": coarse,
            "native1km": d0,
            "flags": flag[j].astype(np.uint8),
            "ceiling": (raw[j] >= lim[j]),
            "bound": lim[j],
            "rawAtLeft": raw[j],
        },
    )


def phase(c):
    # B2 through portrait phase. Matched to PIA06114 and PIA07559 at higher angles.
    x = 0.5 * (1 - c)
    return (
        0.265
        + 0.39 * np.exp(-1.28 * np.arccos(c))
        + 0.12 * np.exp(-30 * np.arccos(c))
        - 0.217 * window(x, 0.29, 0.95)
        + 0.12 * x**80
    )


def appearance(depth, inputs, source):
    d, R, G, B = np.loadtxt(source, delimiter=",", unpack=True, skiprows=1)
    # The original narrow ansa approximation had two outer anchors only. Remove the
    # smooth residual drift measured against UVIS plateaus and extrema, keeping UVIS fixed.
    drift = np.array(CONTROLS["driftKm"])
    r = d + np.interp(d, *drift.T)
    # Only 2004-10-06 ISS GRN drives absolute scale. Approximately two thirds of dark
    # sky baseline removed, leaving a margin for uncertain scattered light in gaps.
    green = np.interp(X, r, G) - 0.0018
    s, m = np.sin(np.deg2rad([23.73, 14.95]))
    c = np.cos(np.deg2rad(72.32))
    inc = (
        phase(c)
        * (s / (s + m))
        * (-np.expm1(-depth * (1 / m + 1 / s)))
        * (1 - 0.15 * np.expm1(-depth / s))
    )

    # Smooth ratios of integrals in registered space. Avoid estimating pigment in gaps.
    def blur(v, sig):
        return gaussian_filter1d(v, sig)

    prior = np.choose(REGIONS, CONTROLS["prior"])
    B1 = (X >= 91975) & (X < 99000)
    prior[B1] = CONTROLS["innerB"]
    ratio = (blur(green, 56) + prior * 0.015) / (blur(inc, 72) + 0.015)
    weight = (
        window(blur(inc, 55), 0.018, 0.060)
        * window(X, 74491, 74600)
        * window(136770 - X, 0, 170)
    )
    local = prior + (np.clip(ratio, prior * 0.61, prior * 1.43) - prior) * weight
    # PIA11142 supplies a bounded high-frequency cue in the optically thick regions.
    # It is a processed mosaic and cannot determine absolute albedo or transmission.
    pia = inputs / "PIA11142.tif"
    anchors = np.array(CONTROLS["xAnchors"])
    with Image.open(pia) as im:
        strip = np.median(np.asarray(im.crop((0, 716, im.width, 723))), axis=0)
    vis = np.interp(np.interp(X, *anchors.T), np.arange(len(strip)), strip[:, 1])
    detail = np.clip(
        (blur(vis, 6) - blur(vis, 59)) / np.maximum(85, blur(vis, 59)), -0.15, 0.15
    )
    b = window(X, 92100, 92500) * window(117300 - X, 0, 290)
    a = (
        window(X, 122410, 122900)
        * window(136500 - X, 0, 270)
        * window(abs(X - 133584), 450, 650)
    )
    gain = np.choose(REGIONS, CONTROLS["detailGain"])
    local *= 1.0 + gain * detail * (b + a)
    # B2 supplies the base tint. ISS band ratios only shift it within each region.
    tint = np.array(CONTROLS["tint"])[REGIONS]
    use = (
        window(blur(green, 120), 0.012, 0.040)
        * window(X, 74491, 75200)
        * window(136770 - X, 0, 430)
    )
    for i, vec in [(0, R / G), (2, B / G)]:
        y = np.interp(X, r, vec)
        low = blur(y, 140)
        for reg in [1, 2, 3, 4]:
            k = REGIONS == reg
            variation = (low[k] / np.median(low[k]) - 1).clip(-0.13, 0.13)
            tint[k, i] *= 1 + use[k] * CONTROLS["chromaticWeight"] * variation
    scatter = local[:, None] * tint
    # Continuous soft cap keeps the lowest-contrast part of a bright stria.
    scatter = np.where(
        scatter < 0.935,
        scatter,
        0.935 + 0.064 * (1 - np.exp(-np.maximum(0, scatter - 0.935) / 0.064)),
    )
    meta = {
        "ansa": digest(source),
        "driftKm": drift.tolist(),
        "PIA11142": digest(pia),
        "xAnchors": anchors.tolist(),
    }
    return (
        scatter,
        meta,
        {
            "measuredGreen": green,
            "local": local,
            "detail": detail * (b + a),
            "tint": tint,
            "calibrationWeight": weight,
        },
    )
