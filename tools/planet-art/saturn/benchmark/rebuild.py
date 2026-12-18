"""Trace the B2 study from OPAL, the original β Cru scan and the Cassini ISS mosaic."""

import argparse
import hashlib
import json
import subprocess
import sys
from pathlib import Path

import numpy as np
from astropy.io import fits
from PIL import Image
from scipy.ndimage import gaussian_filter, gaussian_filter1d

HERE = Path(__file__).resolve().parent
FIELDS = HERE.parent / "fields"
DOCS = HERE.parents[3] / "docs/planet-art/saturn/benchmark"
COLUMNS = (
    "width",
    "height",
    "samples",
    "focalPx",
    "offsetX",
    "offsetY",
    "lonE",
    "latCentric",
    "distanceEquatorial",
    "sunLon",
    "sunLat",
    "rollFromNorthTowardEast",
)


def digest(path):
    with path.open("rb") as stream:
        return hashlib.file_digest(stream, "sha256").hexdigest()


def checked(path, sha):
    if digest(path) != sha:
        raise ValueError(f"Unexpected hash for {path}")
    return path


def weather(cache, observations):
    """Use the pre-production OPAL smoothing and conservative masks."""
    records = json.loads((FIELDS / "opal.json").read_text())
    palette = json.loads((FIELDS / "palette.json").read_text())
    products = {item["id"]: (name, item) for name, item in records["fits"].items()}
    planes = []
    for band in ["f395n", "f467m", "f502n", "f631n"]:
        name, item = products["2025a_" + band]
        path = checked(observations / name, item["sha256"])
        with fits.open(path, checksum=True) as hd:
            planes.append(hd[0].data.astype(float) * item["scale"])
    a = np.stack(planes, -1)
    rgb = a @ np.array(palette["matrix"])
    valid = (a > 0).all(axis=2)
    yy = np.arange(900)
    med = np.median(rgb, axis=1)
    good = ((yy >= 85) & (yy <= 415) | (yy >= 478) & (yy <= 842)) & (valid.mean(axis=1) > 0.995)
    profile = np.stack([np.interp(yy, yy[good], m[good]) for m in med.T], axis=-1)
    luma = profile @ np.array([0.2126, 0.7152, 0.0722])
    fine = luma - gaussian_filter1d(luma, 27)
    np.c_[profile, fine].astype("<f4").tofile(cache / "2025-bands.f32")

    residual = rgb - med[:, None, :]
    limit = np.array([0.021, 0.021, 0.020])
    mask = valid & good[:, None]
    fade = gaussian_filter1d(good.astype(float), 6)
    detail = np.where(mask[:, :, None], np.clip(residual, -limit, limit), 0) * fade[:, None, None]
    detail = gaussian_filter(detail, (1.1, 1.4, 0), mode=("nearest", "wrap", "nearest"))
    detail.astype("<f4").tofile(cache / "2025-residual.f32")


def rings(cache, inputs):
    """Keep the prototype's 10 km occultation sampling separate from production."""
    sources = json.loads((HERE.parent / "rings/sources.json").read_text())
    scan = "UVIS_HSP_2008_359_BETCRU_I_TAU10KM.TAB"
    path = checked(inputs / scan, sources[scan]["sha256"])
    r, t, ceiling, flag = np.loadtxt(path, delimiter=",", usecols=(0, 4, 5, 11), unpack=True)
    main = (r >= 74491) & (r < 136770)
    if np.any(flag[main]) or main.sum() != 6227 or (t[main] >= ceiling[main]).sum() != 10:
        raise ValueError("Unexpected β Cru profile")
    tau = np.clip(t, 0, np.maximum(0, ceiling))
    np.savetxt(cache / "occultation.txt", np.c_[r, tau][(r >= 74485) & (r < 136776)], fmt="%.8f")

    # The green channel modulates brightness inside A and B. Exclude gap edges.
    pia = "PIA11142.tif"
    with Image.open(checked(inputs / pia, sources[pia]["sha256"])) as im:
        strip = np.median(np.asarray(im.crop((0, 716, im.width, 723))), axis=0)
    anchors = [
        [74491, 1110],
        [77870, 1688],
        [87480, 3301],
        [91975, 4040],
        [117570, 8101],
        [119965, 8464],
        [122050, 8795],
        [133423, 10559],
        [133745, 10607],
        [136770, 11065],
    ]
    v = gaussian_filter1d(strip[:, 1], 2)
    tone = np.ones(len(v))
    for p, q in [(4040, 8101), (8795, 10559), (10607, 11065)]:
        lim = min(52, (q - p) // 5)
        temp = v[p + lim : q - lim]
        weight = np.minimum(1, np.minimum(np.arange(len(temp)), np.arange(len(temp))[::-1]) / 80)
        region = v[4350:7900] if p < 8101 else v[9000:10500]
        tone[p + lim : q - lim] += weight * np.clip(temp / np.median(region) - 1, -0.22, 0.22)
    x = np.interp(np.arange(74491, 136771), *np.array(anchors).T)
    np.interp(x, np.arange(len(v)), tone).astype("<f4").tofile(cache / "relative.f32")


def stations(all_views):
    b2 = json.loads((DOCS / "B2.json").read_text())
    register = json.loads((DOCS / "stations.json").read_text())
    views = register["views"]
    if {name: v for name, v in views.items() if v["originalB2"]} != b2["views"]:
        raise ValueError("Different cameras in the register and B2")
    if len(b2["views"]) != 14 or len(views) != 31:
        raise ValueError("Missing B2 stations")
    if (
        any(register[k] != b2[k] for k in ["exposure", "sunRadiusRad"])
        or register["color"] != b2["preset"]
    ):
        raise ValueError("The exposure, solar radius or color controls differ from B2")
    preset = b2["preset"]
    settings = [1, b2["exposure"], b2["sunRadiusRad"], *preset["hemispheres"], *preset["bands"]]
    return (views if all_views else b2["views"]), settings


def frame(path, cam):
    with Image.open(path) as image:
        if image.size != (cam["width"], cam["height"]) or image.mode != "RGB":
            raise ValueError(f"Unexpected dimensions or channels in {path.name}")
        decoded = hashlib.sha256(image.tobytes()).hexdigest()
    sha = digest(path)
    return {
        "sha256": sha,
        "rgbSha256": decoded,
        "exactBytes": sha == cam["sha256"],
        "exactPixels": decoded == cam["rgbSha256"],
    }


def trace(out, views, settings):
    tracer = out / "cache/light"
    subprocess.run(
        ["clang++", "-std=c++17", "-O3", "-pthread", HERE / "light.cpp", "-o", tracer], check=True
    )
    commands = []
    for key, cam in views.items():
        folder = "frames" if cam["originalB2"] else "proof"
        if not key.replace("-", "").isalnum() or cam["file"] != f"{folder}/B2-{key}.png":
            raise ValueError(f"Unexpected station {key}")
        args = [f"cache/{key}", *(cam[col] for col in COLUMNS), *settings]
        commands.append(" ".join(map(str, args)))
    subprocess.run([tracer], input="\n".join(commands) + "\n", text=True, cwd=out, check=True)
    report = {}
    for key, cam in views.items():
        dest = out / cam["file"]
        dest.parent.mkdir(exist_ok=True)
        subprocess.run(["ffmpeg", "-v", "error", "-i", out / f"cache/{key}.ppm", dest], check=True)
        report[key] = frame(dest, cam)
        if cam["originalB2"]:
            reference = frame(DOCS / cam["file"], cam)
            if not reference["exactBytes"] or not reference["exactPixels"]:
                raise ValueError(f"Tracked image differs from B2 for {key}")
    return report


def rebuild(out, observations, inputs, all_views):
    if sys.byteorder != "little":
        raise RuntimeError("The tracer reads little-endian float arrays.")
    if out.exists() and any(out.iterdir()):
        raise FileExistsError(f"Choose an empty output directory, found files in {out}")
    views, settings = stations(all_views)
    cache = out / "cache"
    cache.mkdir(parents=True)
    weather(cache, observations)
    rings(cache, inputs)
    for line in (HERE / "samples.sha256").read_text().splitlines():
        sha, name = line.split(maxsplit=1)
        checked(cache / name, sha)
    report = trace(out, views, settings)
    (out / "verification.json").write_text(json.dumps(report, indent=2) + "\n")
    failed = [name for name, v in report.items() if not v["exactBytes"] or not v["exactPixels"]]
    print(
        f"{len(report) - len(failed)} of {len(report)} stations match in file and decoded RGB hashes"
    )
    if failed:
        raise SystemExit("Different frames\n" + "\n".join(failed))


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("output", type=Path)
    parser.add_argument(
        "--observations", required=True, type=Path, help="OPAL archive from fields/fetch.py"
    )
    parser.add_argument(
        "--inputs", required=True, type=Path, help="Cassini archive from rings/fetch.py"
    )
    parser.add_argument("--all", action="store_true", help="Also trace the 17 diagnostic stations")
    args = parser.parse_args()
    rebuild(args.output.resolve(), args.observations, args.inputs, args.all)
