"""Check the packed fields, Cycles PNG and EXR pixels, penumbra and indirect light."""

import argparse
import hashlib
import json
import subprocess
from pathlib import Path

import numpy as np
from PIL import Image

APPROVED = json.loads((Path(__file__).resolve().parents[1] / "cycles.json").read_text())


def digest(path):
    with path.open("rb") as stream:
        return hashlib.file_digest(stream, "sha256").hexdigest()


def raw(path):
    with path.open("rb") as f:
        header = f.read(26)
    if header[24:26] != b"\x10\x02":
        raise ValueError(f"Expected 16-bit RGB PNG at {path}")
    width, height = np.frombuffer(header[16:24], ">u4")
    data = subprocess.check_output(
        [
            "ffmpeg",
            "-loglevel",
            "error",
            "-i",
            str(path),
            "-pix_fmt",
            "rgb48le",
            "-f",
            "rawvideo",
            "-",
        ]
    )
    return np.frombuffer(data, "<u2").reshape(height, width, 3)


def linear(v):
    a = v.astype(np.float64) / 65535
    return np.where(a < 0.04045, a / 12.92, ((a + 0.055) / 1.055) ** 2.4)


def crossings(img):
    def row(x):
        return np.interp(
            [0.1, 0.5, 0.9], np.maximum.accumulate(1 - x), np.arange(len(x))
        )

    return np.array([row(x) for x in img[8:-8]])


def shadows(path):
    out = {}
    for k in ("north", "unlit"):
        x, y = [
            linear(raw(path / f"{k}-{z}.png")[:, :, 1]) * 2 for z in ("math", "rays")
        ]
        a, b = crossings(x), crossings(y)
        use = (a[:, 0] > 1) & (a[:, 2] < x.shape[1] - 1)
        da, db = (m[use, 2] - m[use, 0] for m in (a, b))
        out[k] = {
            "scanlines": int(use.sum()),
            "medianCenterBiasPx": float(np.median(a[use, 1] - b[use, 1])),
            "p95AbsCenterPx": float(np.quantile(abs(a[use, 1] - b[use, 1]), 0.95)),
            "width10to90px": {
                "analytic": float(np.median(da)),
                "traced": float(np.median(db)),
            },
            "rmsSolarFraction": float(np.mean((x - y) ** 2) ** 0.5),
        }
    (path / "fit.json").write_text(json.dumps(out, indent=2) + "\n")
    for key, row in out.items():
        width = row["width10to90px"]
        if not (
            row["scanlines"] > 100
            and abs(row["medianCenterBiasPx"]) < 0.2
            and abs(width["analytic"] - width["traced"]) < 0.25
            and row["rmsSolarFraction"] < 0.01
        ):
            raise ValueError(f"Check solar shadow on {key} in {path / 'fit.json'}")
    print("Verified both faces of the shadow at 1.78 equatorial radii")


def exr(path, shape):
    # FFmpeg decodes RGB float EXR in planar G, B, R order.
    return (
        np.frombuffer(
            subprocess.check_output(
                [
                    "ffmpeg",
                    "-v",
                    "error",
                    "-i",
                    str(path),
                    "-pix_fmt",
                    "gbrpf32le",
                    "-f",
                    "rawvideo",
                    "-",
                ]
            ),
            "<f4",
        )
        .reshape(3, *shape[:2])
        .transpose(1, 2, 0)[:, :, [2, 0, 1]]
        .copy()
    )


def contrast(sim, reference):
    error = abs(sim - reference)
    support = np.max(np.maximum(sim, reference), axis=-1) > 0.001
    norm = reference.sum(axis=(0, 1))
    values = error[support]
    return {
        "rgbEnergyRatio": (sim.sum(axis=(0, 1)) / norm).round(5).tolist(),
        "mean": float(values.mean()),
        "p95": float(np.quantile(values, 0.95)),
        "p99": float(np.quantile(values, 0.99)),
        "rms": float(np.mean(np.square(values)) ** 0.5),
        "litPixels": int(support.sum()),
    }


def verify_inputs(out, fields, rings, strict):
    textures = json.loads((out / "audit.json").read_text())["textures"]
    weather = {name: digest(fields / "master" / name) for name in APPROVED["weather"]}
    packed = {row["packedSha256"] for row in textures.values() if row["bits"] == 96}
    if len(packed) != 2 or set(weather.values()) != packed:
        raise ValueError("Packed globe does not preserve the source PNGs")
    with np.load(rings / "master/fields.npz") as radial:
        if not np.array_equal(radial["km"], np.arange(66500.5, 141500)):
            raise ValueError("Unexpected radial grid")
        rgba = np.column_stack([radial["scatter"], radial["tau"]]).astype("<f4")
        pixels = hashlib.sha256(rgba).hexdigest()
    packed_ring = next(
        row["rgba32le"] for row in textures.values() if "rgba32le" in row
    )
    if packed_ring != pixels:
        raise ValueError(
            "Packed radial data differs from scatter and optical depth masters"
        )
    exact = weather == APPROVED["weather"] and pixels == APPROVED["rgba32le"]
    report = {
        "weather": weather,
        "rgba32le": pixels,
        "packedMatch": True,
        "approved": exact,
    }
    (out / "inputs.json").write_text(json.dumps(report, indent=2) + "\n")
    print(
        "Packed files match both weather PNGs and 75,000 RGBA samples. Match v06", exact
    )
    if strict and not exact:
        raise ValueError("Packed inputs differ from v06")


def exposures(out):
    results = {}
    for name, stops in json.loads((out / "exposure.json").read_text()).items():
        seen, dark = (
            raw(out / folder / (name + ".png")) for folder in ("exposed", "disabled")
        )
        if max(seen.max(), dark.max()) == 65535:
            raise ValueError(f"Exposure clips at {name}")
        gain = linear(seen[:, :, 1]).sum() / linear(dark[:, :, 1]).sum() - 1
        if not 0 < gain < 0.15:
            raise ValueError(f"Unexpected indirect light at {name}")
        results[name] = {"enabledStops": stops, "relativeGreenIncrease": float(gain)}
    (out / "exchange.json").write_text(json.dumps(results, indent=2) + "\n")


def verify_renders(out, names, reopen, strict=False, web=None):
    shadows(out / "shadow")
    if len(names) == len(APPROVED["stations"]):
        exposures(out)
    report = {}
    for name in names:
        png = raw(out / "cycles" / (name + ".png"))
        x = exr(out / "linear" / (name + ".exr"), png.shape)
        if not np.isfinite(x).all() or np.min(x) < -1e-6:
            raise ValueError(f"Invalid radiance in {name}")
        vis = abs(linear(png) - np.clip(x * 1.185, 0, 1))
        if vis.max() > 0.0001:
            raise ValueError(f"Unexpected display conversion for {name}")
        row = {
            "rgb48le": hashlib.sha256(png).hexdigest(),
            "rgb32le": hashlib.sha256(x).hexdigest(),
        }
        row["approved"] = row == APPROVED["stations"][name]
        row["clippedDisplayPixels"] = int(np.any(x * 1.185 > 1, axis=-1).sum())
        row["displayMaxError"] = float(vis.max())
        if name in reopen:
            rgb = raw(out / "reopen" / (name + ".png"))
            ex = exr(out / "linear-check" / (name + ".exr"), png.shape)
            row["reopened"] = np.array_equal(png, rgb) and np.array_equal(x, ex)
        if web is not None:
            with Image.open(web / (name + ".png")) as image:
                y = linear(np.asarray(image.convert("RGB"), dtype=float) * 257)
            if y.shape != x.shape:
                raise ValueError(f"Different WebGL crop at {name}")
            row["web"] = contrast(y, x.astype(float))
        report[name] = row
    (out / "verification.json").write_text(json.dumps(report, indent=2) + "\n")
    changed = [name for name, row in report.items() if not row["approved"]]
    print(
        f"Decoded PNG and EXR matches to v06 {len(report) - len(changed)}/{len(report)}"
    )
    if changed:
        print("Check these stations", ", ".join(changed))
    if (strict and changed) or any(not report[name]["reopened"] for name in reopen):
        raise ValueError("See verification.json for changed pixels")
    print(f"Exact reopens {len(reopen)}/{len(reopen)}")


if __name__ == "__main__":
    cli = argparse.ArgumentParser(description="Check an existing full render batch")
    cli.add_argument("out", type=Path)
    cli.add_argument("--web", type=Path, help="Directory of 38 calibrated WebGL PNGs")
    cli.add_argument("--strict", action="store_true")
    args = cli.parse_args()
    verify_renders(
        args.out,
        list(APPROVED["stations"]),
        ["north", "unlit", "crescent", "nac", "edge", "glance"],
        args.strict,
        args.web,
    )
