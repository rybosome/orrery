"""Recover A's illumination-free OPAL structure, with the next rotation as a confidence test."""

import json
from pathlib import Path

import numpy as np
from fetch import digest
from phase import measure
from PIL import Image
from scipy.ndimage import (
    gaussian_filter,
    gaussian_filter1d,
    map_coordinates,
    maximum_filter,
    median_filter,
)

from observations import get

here = Path(__file__).resolve().parent
LUMA = np.array([0.2126, 0.7152, 0.0722])
TILES = ("nearest", "wrap")


def blur(a, y, x):
    return gaussian_filter(a, (y, x), mode=TILES)


def smooth(a, b, x):
    t = np.clip((x - a) / (b - a), 0, 1)
    return t * t * (3 - 2 * t)


def write(f, a):
    a.astype("<f4").tofile(f)


def harmonic(a, n, lat):
    i = int((90 - lat) * 5)
    ring = a[i - 5 : i + 5].mean(0)
    s = np.fft.rfft(ring) / ring.sum()
    return {
        "peak": int(abs(s[1:25]).argmax()) + 1,
        "phase": float(np.angle(s[n], deg=True)),
        "fraction": float(2 * abs(s[n])),
    }


def recover(out, observations):
    cache = out / "work"
    masks = out / "masks"
    for p in [cache, masks]:
        p.mkdir(exist_ok=True, parents=True)
    raw = get(observations)
    # The D65 integrated 4-filter weights are frozen with the review. Retain their precision.
    palette = json.loads((here / "palette.json").read_text())
    M = np.array(palette["matrix"])
    a = np.stack([raw["2025a_f" + s] for s in ["395n", "467m", "502n", "631n"]], axis=-1)
    y, x = np.indices((900, 1800))
    lat = (449.5 - np.arange(900)) / 5
    lon = (np.arange(1800) + 0.5) / 5
    rgb = a @ M
    valid = (a > 0).all(axis=2)
    yy = np.arange(900)
    good = ((yy >= 85) & (yy <= 415) | (yy >= 478) & (yy <= 842)) & (valid.mean(1) > 0.995)

    def interpolate(m):
        return np.interp(yy, yy[good], m[good])

    med = np.median(rgb, axis=1)
    bands = np.stack([interpolate(m) for m in med.T], axis=-1)
    Y = bands @ LUMA
    fine = Y - gaussian_filter1d(Y, 27)
    profile = np.c_[bands, fine].astype("<f4")
    write(cache / "2025-bands.f32", profile)
    if digest(cache / "2025-bands.f32") != palette["bandsSha256"]:
        raise ValueError("The recovered zonal profile differs from the B2 study")
    raw_residual = rgb - med[:, None]
    limit = np.array([0.021, 0.021, 0.020])
    use = valid & good[:, None]
    base = np.where(use[..., None], np.clip(raw_residual, -limit, limit), 0)
    fade = (
        smooth(73, 67, lat)
        * smooth(-78.5, -71, lat)
        * np.maximum(smooth(6.9, 9.8, lat), smooth(-5.7, -9, lat))
    )
    # Correct slow offsets caused by limb weighting in each longitude strip.
    # Preserve the exceptionally extended 14 N plateau and the wave on the southern flank.
    large = np.stack([blur(c, 15, 17) for c in base.transpose(2, 0, 1)], axis=-1)
    c = base - 0.88 * large
    c = gaussian_filter(c, (0.86, 1.15, 0), mode=(*TILES, "nearest"))
    cleaned, best, corr = measure(raw)
    ok = good & (corr > 0.15) & (lat < 68) & (lat > -73)
    drift = gaussian_filter1d(median_filter(np.interp(yy, yy[ok], best[ok]), size=7), 3.6)
    drift *= smooth(77, 70, abs(lat))

    # Align B to A to assess repeatability and identify shared landmarks.
    def aligned(b):
        return map_coordinates(b, [y, x + drift[:, None]], order=1, mode="grid-wrap")

    av, bt = [
        np.stack([cleaned[epoch + "_" + key] for key in ["f502n", "f631n", "f763m"]], -1)
        for epoch in ["2025a", "2025b"]
    ]
    b = np.stack([aligned(k) for k in bt.transpose(2, 0, 1)], -1)
    # Reject isolated speckles and features vanishing in the next Hubble rotation.
    score = np.sqrt(np.mean(((av - b) / [0.0052, 0.0075, 0.007]) ** 2, axis=-1))
    support = 0.13 + 0.87 * np.exp(-0.53 * np.square(blur(score, 1, 1.6)))
    mask = use * fade[:, None]
    visible = support * mask
    sharp = av @ np.array([0.29, 0.46, 0.25])
    contrast = 0.67 * c + 0.33 * sharp[..., None]
    refined = contrast * visible[..., None]
    wave = {k: harmonic(v, 10, -63) for k, v in raw.items() if k.startswith("2025")}
    hexagon = {
        k: harmonic(v, 6, 78) for k, v in raw.items() if k.endswith(("502n", "631n", "763m"))
    }
    # Deeper 631 & 763 nm channels. A dominates. Low harmonics carry the irregular outline.
    # The southern wave uses only rotation A. Rotation B checks its phase.
    n = np.arange(901)
    idx = (lat > -69) & (lat < -55)
    wave_profile = 0.56 * raw["2025a_f631n"][idx] + 0.44 * raw["2025a_f763m"][idx]
    spec = np.fft.rfft(wave_profile, axis=1)
    weight = smooth(5, 9, n) * smooth(27, 17, n)
    line = np.zeros_like(x, float)
    line[idx] = np.fft.irfft(spec * weight[None], axis=1)
    frame = np.exp(-0.5 * ((lat + 63.25) / 2.5) ** 2)
    refined = (
        refined * (1 - 0.65 * frame[:, None, None])
        + line[..., None] * np.array([0.69, 0.36, 0.19]) * frame[:, None, None]
    )
    # Signed cloud triggers from repeated continuum landmarks. No automatic storm classification.
    consensus = 0.55 * sharp + 0.45 * (b @ np.array([0.29, 0.46, 0.25]))
    repeat = consensus * visible
    hot = maximum_filter(abs(repeat), size=(8, 15), mode=TILES) == abs(repeat)
    hot &= (
        (abs(repeat) > 0.0085)
        & (abs(lat)[:, None] > 8)
        & (abs(lat)[:, None] < 68)
        & (np.abs(lat + 63.3)[:, None] > 2.3)
    )
    triggers = []
    for j, i in zip(*np.where(hot)):
        triggers.append((lon[i], lat[j], repeat[j, i], corr[j], support[j, i], drift[j]))
    # 889 nm as a zonal proxy. Large mosaic errors here prohibit raw East-West texture.
    methane = raw["2025a_fq889n"]
    m = gaussian_filter1d(interpolate(np.log(np.maximum(0.01, np.median(methane, axis=1)))), 3.2)
    methane_z = np.clip((m - m.mean()) / 0.72, -2.2, 2.0)
    m_short = np.clip((m - gaussian_filter1d(m, 20)) / 0.3, -1.25, 1.25)
    # Distinguish active jets, using energy in small repeated features with longitude smoothing.
    local = blur(repeat**2, 6, 26) ** 0.5
    strength = np.clip((local - 0.0012) / 0.0036, 0, 1)
    act = np.mean(strength, axis=1)
    pull = gaussian_filter1d(np.abs(np.gradient(drift) * np.cos(np.deg2rad(lat))), 2.0)
    write(cache / "2025-residual.f32", refined)
    write(cache / "flow.f32", np.stack([strength, repeat], -1))
    write(cache / "wind.f32", np.c_[drift / 5, pull, methane_z, m_short])
    info = {
        "trustedRows": np.flatnonzero(np.diff(np.r_[False, good, False])).tolist(),
        "wave": wave,
        "northernTest": hexagon,
        "peakCount": len(triggers),
        "meanSupport": float(support[use].mean()),
        "profileSha256": digest(cache / "2025-bands.f32"),
    }
    (out / "recovery.json").write_text(json.dumps(info, indent=2) + "\n")
    np.savetxt(
        out / "triggers.csv",
        np.array(triggers),
        delimiter=",",
        header="lonE,graphicLat,repeatSignal,correlation,localSupport,driftPixels",
        fmt="%.6f",
    )
    np.savetxt(
        out / "wind.csv",
        np.c_[lat, good.astype(int), corr, best, drift, pull, methane_z, m_short, act],
        delimiter=",",
        header="graphicLat,usableRows,peakCorrelation,peakPixels,smoothedShiftPixels,shear,methaneZonal,methaneFine,activity",
        fmt="%.7f",
    )
    # OPAL-native grid and longitude for source QA. No resampling or rotation.
    np.savez_compressed(
        masks / "quality.npz",
        valid=valid,
        usable=use,
        excluded=~use,
        clipped=(np.abs(raw_residual) > limit).any(-1),
        repeatedPeaks=hot,
        support=support.astype("f"),
        latitudeFade=fade.astype("f"),
        confidence=visible.astype("f"),
    )
    for label, img in {
        "valid": valid,
        "accepted": use,
        "confidence": visible,
        "disturbance": strength,
        "residual": 0.5 + 30 * refined @ LUMA,
        "wave": 0.5 + 15 * line,
    }.items():
        Image.fromarray(np.rint(255 * np.clip(img, 0, 1)).astype("u1")).save(masks / f"{label}.png")
    return info
