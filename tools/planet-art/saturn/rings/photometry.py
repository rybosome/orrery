"""Independent linear photometry of a Saturn slab in registered Cassini detector frames.

Read native, calibrated I/F values. The detector rendering is a numerical scale,
without any contrast enhancement beyond division by the explicit ordinate label.
"""

import json
from pathlib import Path

import numpy as np
from numpy.polynomial.legendre import leggauss
from PIL import Image
from scipy.ndimage import gaussian_filter1d
from scipy.special import expn

import nac
from basis import REG
from camera import geom, norm, obs, register, unit
from fetch import digest


def smooth(x):
    x = np.clip(x, 0, 1)
    return x * x * (3 - 2 * x)


def phase(c):
    a = np.arccos(c)
    x = (1 - c) / 2
    return (
        0.265
        + 0.39 * np.exp(-1.28 * a)
        + 0.12 * np.exp(-30 * a)
        - 0.217 * smooth((x - 0.29) / 0.66)
        + 0.12 * x**80
    )


def emergent(t, m, s, c, dust):
    # A first-order integral along the physical depth coordinate for each face.
    # Integrate each optical column before the instrument footprint. At WAC
    # openings, exp(-60) is negligible compared with the detector noise floor.
    def scattering(reverse):
        slope = 1 / s - 1 / m if reverse else 1 / s + 1 / m
        depth = np.minimum(t, 60 / np.maximum(1e-9, abs(slope)))
        result = np.zeros_like(t)
        x, w = leggauss(13)
        for p, k in zip(x, w):
            z = (1 + p) * 0.5 * depth
            z = np.where(slope < 0, t - z, z)
            path = z / s + ((t - z) if reverse else z) / m
            result += k * np.exp(-path)
        return result * 0.5 * depth / m

    P = phase(c)
    x = 0.5 * (1 - c)
    P = np.where(dust, 0.19 + 0.1 * (1 - x) ** 4 + 0.4 * x**4 + 4 * x**18, P)
    T = np.exp(-t / m)
    T0 = np.exp(-t / s)
    r = scattering(False)
    single = P * scattering(True)
    multiple = (
        r
        * (1 - T0)
        * (
            0.002
            + 0.088 * (0.4 + 0.6 * np.sqrt(min(1, s / 0.4))) * np.exp(-t) * (1 - T)
        )
    )
    return single, multiple, T


def indirect(q, v, m, sun, T, t):
    p = unit(q) @ sun
    b = np.sum(v * unit(q), axis=-1)
    r = norm(q) / 60268
    g = (
        0.0916
        * (np.maximum(0, (p + 0.157) / 1.157)) ** 1.07
        / r**2.98
        * (1 - 0.711 * b)
    )
    g *= (
        (1 + 0.807 * sun[2] * np.sign(v[..., 2]) * (r - 1))
        * (1 - 0.374 * abs(sun[2]))
        / (1 + m)
    )
    return g * (1 - T) * (1 + 1.29 * np.exp(-1.91 * t))


def rays(q, direction):
    # Solve the forward oblate intersection in Cartesian km.
    stretch = np.array([1, 1, 60268 / 54364])
    oc = q * stretch
    d = unit(direction * stretch)
    b = (d * oc).sum(axis=-1)
    return (b < 0) & ((oc * oc).sum(axis=-1) - b * b < 60268**2)


def solar(q, sun):
    # Each solar point is tested independently. In full light and deep shadow
    # the bounds exclude the penumbra, which avoids evaluating redundant rays.
    z = unit(np.cross([0, 0, 1], sun))
    y = np.cross(sun, z)
    occ = rays(q, sun)
    a = q * np.array([1, 1, 60268 / 54364])
    ls = unit(sun * np.array([1, 1, 60268 / 54364]))
    miss = norm(np.cross(a, ls)) - 60268
    band = (abs(miss) < 135) & ((a @ ls) < 0)
    vis = 1.0 - occ.astype(float)
    pts = q[band]
    if len(pts):
        v = np.zeros(len(pts))
        for i in range(47):
            angle = (i + 0.5) * np.pi * (3 - np.sqrt(5))
            shift = np.sqrt((i + 0.5) / 47) * 0.0005
            v += ~rays(pts, sun + shift * (np.cos(angle) * z + np.sin(angle) * y))
        vis[band] = v / 47
    return vis


def stats(a):
    return {
        "mean": float(np.mean(a)),
        "median": float(np.median(a)),
        "p10": float(np.percentile(a, 10)),
        "p90": float(np.percentile(a, 90)),
    }


def camera(inputs, name, master, out, spp):
    counts, pos, sun, _ = obs(inputs, name)
    fit = register(counts, pos, sun, name)
    z = fit["detectorXYRollFocal"]
    record = REG["detectors"][name]
    fit.update(
        file=record["local_calibrated"],
        sha256=digest(inputs / Path(record["local_calibrated"]).name),
        xyzKm=pos.tolist(),
        unitSun=sun.tolist(),
        utc=record["IMAGE_MID_TIME"],
        passband=record["FILTER_NAME"],
    )
    y, x = np.indices(counts.shape)
    r, m, c, q = geom(x, y, pos, sun, *z)
    view = unit(pos - q)
    shade = solar(q, sun)
    visible = ~rays(q, view)
    angle = np.rad2deg(np.arccos(c))
    clear = name == "PIA07559"
    fit["localPhaseRange"] = np.percentile(angle, [0, 100]).tolist()
    fit["planetPhase"] = float(np.rad2deg(np.arccos(unit(pos) @ sun)))
    layer = np.zeros((3, 1024, 1024))
    # Stratified aperture in detector coordinates. The projection varies little over
    # one pixel. The radial depth field is re-evaluated for every subpixel.
    for j in range(spp):
        a = ((0.5 + j) * 0.61803398875) % 1 - 0.5
        b = (j + 0.5) / spp - 0.5
        k = geom(x + a, y + b, pos, sun, *z)[0]
        ii = np.clip(np.floor(k - 66500).astype(int), 0, len(master["km"]) - 1)
        t = master["tau"][ii]
        coeff = master["scatter"][ii, 1]
        single, multi, T = emergent(t, m, abs(sun[2]), c, master["region"][ii] > 4)
        back = indirect(q, view, m, sun, T, t)
        layer += (
            np.array([single * shade, multi * shade, back])
            * (coeff * visible / spp)[None, :, :]
        )
    total = layer.sum(axis=0)
    fit["spp"] = spp
    fit["scaleIF"] = cap = 0.018 if clear else 0.006
    # Detector scale only. Geometry fit and numeric measurements bypass these PNGs.
    for key, val in [
        ("prediction", total),
        ("detector", counts),
        ("single", layer[0]),
        ("multiple", layer[1]),
    ]:
        Image.fromarray(np.rint(255 * np.clip(val / cap, 0, 1)).astype("uint8")).save(
            out / (name + "-" + key + ".png")
        )
    fit["bands"] = {}
    crop = (
        (x >= 30) & (x <= 990) & (y >= 100) & (y <= 880)
        if clear
        else (x >= 245) & (x <= 750) & (y >= 315) & (y <= 800)
    )
    sunlit = (shade == 1) & visible & crop
    for reg, lo, hi in [
        ("inner C", 75000, 81000),
        ("outer C", 81000, 91975),
        ("B1", 92600, 99000),
        ("B2", 99000, 104000),
        ("B3", 104000, 110000),
        ("B4", 110000, 115000),
        ("division", 118000, 121500),
        ("inner A", 122500, 125500),
        ("middle A", 125500, 133300),
        ("outer A", 133900, 136500),
        ("F", 139700, 140700),
    ]:
        ix = sunlit & (r > lo) & (r < hi)
        if ix.sum() < 128:
            continue
        fit["bands"][reg] = {
            "km": [lo, hi],
            "n": int(ix.sum()),
            "actual": stats(counts[ix]),
            "predicted": stats(total[ix]),
            "components": layer[:, ix].mean(axis=1).tolist(),
        }
    if clear:
        measured = [
            int(np.flatnonzero(counts[:, j] > 0.002)[-1]) for j in range(400, 901, 100)
        ]
        predicted = [
            int(np.flatnonzero(shade[:, j] < 0.5)[0]) for j in range(400, 901, 100)
        ]
        fit["shadowCut"] = {
            "x": list(range(400, 901, 100)),
            "lastMeasuredAbove002": measured,
            "firstShadowMidpoint": predicted,
        }
        assert max(abs(np.array(measured) - predicted)) < 6
        assert (
            fit["bands"]["B1"]["predicted"]["mean"]
            > fit["bands"]["outer C"]["predicted"]["mean"]
            > fit["bands"]["B3"]["predicted"]["mean"]
        )
    else:
        fit["darkSky"] = stats(counts[crop & (r > 146000)])
        fit["shadow"] = stats(
            counts[crop & (shade == 0) & visible & (r > 75000) & (r < 136770)]
        )
        fit["nightside"] = stats(counts[690:756, 75:176])
    return fit


def diffuse():
    # An independent comparison model. Solve the piecewise-constant collocation
    # of isotropic volume scattering. E2 differences integrate the E1 kernel
    # exactly inside each cell, including the logarithmic singularity.
    def solve(tau, s, m, w, N):
        x = np.linspace(0, tau, N + 1)
        u = (x[1:] + x[:-1]) / 2
        d = x[None, :] - u[:, None]
        K = np.diff(np.sign(d) * (1 - expn(2, abs(d))), axis=1) / 2
        direct = 0.25 * w * np.exp(-u / s)
        all_orders = np.linalg.solve(np.eye(N) - w * K, direct)
        weights = -np.diff(np.exp(-x / m))
        return np.array(
            [
                weights @ direct,
                weights @ (all_orders - direct),
                weights[::-1] @ direct,
                weights[::-1] @ (all_orders - direct),
            ]
        )

    result = {}
    for region, t, w in [
        ("C", 0.10, 0.33),
        ("inner B", 1.3, 0.65),
        ("dense B", 5.5, 0.70),
        ("A", 0.68, 0.60),
    ]:
        a = solve(t, 0.365, 0.285, w, 192)
        b = solve(t, 0.365, 0.285, w, 384)
        result[region] = {
            "tau": t,
            "omega": w,
            "litSingle": b[0],
            "litMultiple": b[1],
            "unlitSingle": b[2],
            "unlitMultiple": b[3],
            "maxDelta": float(abs(a - b).max()),
        }
    return result


def ansa(master, source):
    report = {}
    fit = json.loads((source / "report.json").read_text())
    d, _, G, _ = np.loadtxt(source / "ansa.csv", delimiter=",", unpack=True, skiprows=1)
    x = d + np.interp(d, *np.array(fit["driftKm"]).T)
    m, s = np.sin(np.deg2rad([14.95, 23.73]))
    t = master["tau"]
    r = master["km"]
    k = master["scatter"][:, 1]
    c = np.cos(np.deg2rad(72.32))
    y = (
        phase(c)
        * s
        / (m + s)
        * (1 - np.exp(-t / s - t / m))
        * (1 - 0.15 * np.expm1(-t / s))
        * k
    )
    filtered = gaussian_filter1d(y, 53)
    for reg, lo, hi in [
        ("inner C", 75000, 81000),
        ("outer C", 81000, 91500),
        ("B1", 92300, 99000),
        ("B2", 99200, 104000),
        ("B3", 104000, 110000),
        ("B4", 110000, 116000),
        ("division", 117850, 121500),
        ("inner A", 122500, 125500),
        ("middle A", 125500, 133300),
        ("outer A", 133900, 136500),
    ]:
        z = (x > lo) & (x < hi)
        v = np.interp(x[z], r, filtered)
        g = G[z] - 0.0018
        report[reg] = {
            "detector": float(np.mean(g)),
            "model": float(np.mean(v)),
            "n": int(z.sum()),
            "km": [lo, hi],
            "corr": float(np.corrcoef(g, v)[0, 1]),
            "originalApproxCorr": float(
                np.corrcoef(g, np.interp(d[z], r, filtered))[0, 1]
            ),
        }
    return report


def compare(inputs, source):
    out = source / "photometry"
    out.mkdir()
    with np.load(source / "master/fields.npz") as archive:
        master = dict(archive)
    report = {"ansa": ansa(master, source), "diffuse": diffuse()}
    for name in ("PIA07559", "PIA12590"):
        report[name] = camera(inputs, name, master, out, 13)
        print(name, report[name]["localPhaseRange"])
    (out / "photometry.json").write_text(json.dumps(report, indent=2) + "\n")
    pointing = nac.pointing(inputs, master)
    (out / "nac.json").write_text(json.dumps(pointing, indent=2) + "\n")
