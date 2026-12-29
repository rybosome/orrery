"""Decode preview films, measure their continuity and follow three cloud features."""

import argparse
import hashlib
import json
import subprocess as sp
from pathlib import Path

import numpy as np
from PIL import Image
from scipy.interpolate import RectBivariateSpline
from scipy.ndimage import gaussian_filter
from scipy.optimize import minimize
from scipy.signal import correlate

# s09 equator and fork, plus a tracer in the observed northern family.
POINTS = {"equator": (228.4, 0.0), "fork": (223.0, 13.0), "ribbon": (228.0, 48.0)}
CLIPS = {
    "flight": (540, 30),
    "rates": (145, 24),
    "flow": (145, 24),
    "pole": (270, 30),
    "minute": (1441, 24),
}
PANELS = {
    "rates": [("60x", 60, False), ("3600x", 3600, False)],
    "minute": [("60x", 60, False)],
    "flow": [("rigid", 3600, True), ("shear", 3600, False)],
}


def read(path):
    return json.loads(path.read_text())


def project(lon, lat, station):
    a, b = np.radians([lon, lat])
    xyz = np.array([np.cos(a) * np.cos(b), np.sin(a) * np.cos(b), np.sin(b)])
    d = station["rangeKm"] / 6121.8
    f = 0.5 * station["diameter"] * np.sqrt(d * d - 1)
    return (np.asarray(station["canvas"]) - 1) * 0.5 + f * np.array(
        [xyz @ station["right"], -xyz @ station["up"]]
    ) / (d - xyz @ station["eye"])


def advect(lon, lat, h, rigid, study=False):
    """Invert the upper-deck backtrace. The v1 reference uses unbounded short-test shear."""
    if rigid:
        return lon - 3.325 * h, lat
    b = lat
    zonal = h if study else 11 * np.sin(h / 11)
    vertical = h if study else 9 * np.sin(h / 9)
    for _ in range(12):
        v = np.radians(b)
        b = lat + vertical * (0.28 * np.sin(3 * v) - 0.04) * np.cos(v)
    z = np.sin(np.radians(b))
    shear = min(0.53, 0.48 * z * z + 0.11 * max(0.0, -z))
    return lon - 3.325 * (h + shear * zonal), b


def window(image, center, radius):
    """Gaussian detail in a compact neighborhood, padded by four sigmas."""
    x, y = np.rint(center).astype(int)
    r = radius + 22
    patch = image[y - r : y + r + 1, x - r : x + r + 1].astype(float)
    return (gaussian_filter(patch, 1.0) - gaussian_filter(patch, 5.4))[22:-22, 22:-22]


def track(first, last, xy, prediction, elongated=False):
    """Normalized cross-correlation over ±24 pixels with a local subpixel fit."""
    offset = (
        np.rint(prediction).astype(int)
        if np.linalg.norm(prediction) > 24
        else np.zeros(2, int)
    )
    template = window(first, xy, 19)
    area = window(last, xy + offset, 43)
    template -= template.mean()
    ones = np.ones_like(template)
    norm = (
        correlate(area**2, ones, "valid", method="fft")
        - correlate(area, ones, "valid", method="fft") ** 2 / template.size
    )
    response = correlate(area, template, "valid", method="fft") / np.sqrt(
        np.maximum(norm * (template**2).sum(), 1e-15)
    )
    row, col = np.unravel_index(np.argmax(response), response.shape)

    def peak(z, i):
        if not 0 < i < len(z) - 1:
            raise ValueError("Peak outside search region")
        return i - 24 + 0.5 * (z[i - 1] - z[i + 1]) / (z[i - 1] + z[i + 1] - 2 * z[i])

    shift = offset + [peak(response[row], col), peak(response[:, col], row)]
    score = response[row, col]
    if elongated:
        # On the oblique ribbon an axis-wise fit can lock onto a ridge of
        # nearly equal integer peaks. Follow both directions in one spline.
        axis = np.arange(-24, 25)
        surface = RectBivariateSpline(axis, axis, response)

        def residual(d):
            return -float(surface.ev(d[1], d[0]))

        optimum = minimize(
            residual,
            shift - offset,
            method="L-BFGS-B",
            bounds=[(-23.99, 23.99)] * 2,
            options={"gtol": 1.0e-9},
        )
        shift = offset + optimum.x
        score = -optimum.fun
    return {
        "shift": shift.tolist(),
        "ncc": float(score),
        "error": float(np.linalg.norm(shift - prediction)),
    }


def markers(station, frames, name, saved=None, study=False):
    duration = 60 if name == "minute" else 6
    w = station["canvas"][0]
    panels = {}
    for i, (label, rate, rigid) in enumerate(PANELS[name]):
        shots = {
            index: image[:w, w * i : w * (i + 1)] for index, image in frames.items()
        }
        panel = {}
        for k, point in POINTS.items():
            xy = project(*point, station)
            trail = []
            for index, frame in shots.items():
                if index == 0:
                    continue
                h = index / 24 * rate / 3600
                end = advect(*point, h, rigid, study)
                predicted = project(*end, station) - xy
                hit = track(shots[0], frame, xy, predicted, k == "ribbon")
                trail.append(
                    {"frame": index, "hours": h, "expected": predicted.tolist(), **hit}
                )
            assert trail[-1]["frame"] == duration * 24
            rec = {
                "xy": xy.tolist(),
                "endpoint": trail[-1],
                "minimumNCC": min(t["ncc"] for t in trail),
                "maxErrorPx": max(t["error"] for t in trail),
                "samples": trail,
            }
            if saved:
                native = track(
                    saved["start"][:w, w * i : w * (i + 1)],
                    saved["end"][:w, w * i : w * (i + 1)],
                    xy,
                    predicted,
                    k == "ribbon",
                )
                rec["native"] = native
                rec["encodingDeltaPx"] = float(
                    np.linalg.norm(np.subtract(native["shift"], trail[-1]["shift"]))
                )
            panel[k] = rec
        panels[label] = panel
    return panels


def decode(path, name, registration=None):
    n, fps = CLIPS[name]
    info = json.loads(
        sp.check_output(
            [
                "ffprobe",
                "-v",
                "error",
                "-of",
                "json",
                "-show_entries",
                "stream=codec_name,avg_frame_rate,width,height,nb_frames:frame=pts_time",
                str(path),
            ]
        )
    )
    assert len(info["streams"]) == 1
    meta = info["streams"][0]
    assert meta["codec_name"] == "h264" and meta["avg_frame_rate"] == f"{fps}/1"
    assert int(meta["nb_frames"]) == n
    times = np.array([float(f["pts_time"]) for f in info["frames"]])
    assert np.allclose(times, np.arange(n) / fps, atol=0.000001, rtol=0)
    w, h = meta["width"], meta["height"]
    side = {"minute": 480, "rates": 576, "flow": 576}.get(name, h)
    deltas = []
    previous = None
    shots = {}
    with sp.Popen(
        [
            "ffmpeg",
            "-v",
            "error",
            "-xerror",
            "-i",
            str(path),
            "-f",
            "rawvideo",
            "-pix_fmt",
            "gray",
            "-",
        ],
        stdout=sp.PIPE,
    ) as decoder:
        for frame in range(n):
            image = np.frombuffer(decoder.stdout.read(w * h), dtype="u1").reshape(h, w)[
                :side, :
            ]
            if previous is not None:
                deltas.append(float(np.abs(image.astype(np.int16) - previous).mean()))
            if name in PANELS and frame % (24 if name == "minute" else 6) == 0:
                shots[frame] = image
            previous = image
        assert decoder.stdout.read() == b"" and decoder.wait() == 0
    report = {
        "frames": n,
        "fps": fps,
        "size": [w, h],
        "timestampsCorrect": True,
        "sha256": hashlib.sha256(path.read_bytes()).hexdigest(),
        "transitionMinMedianMax": np.percentile(deltas, [0, 50, 100]).tolist(),
        "maxTransitionAt": int(np.argmax(deltas)) + 1,
        "decodedRepeats": int(np.count_nonzero(np.asarray(deltas) == 0)),
    }
    if registration:
        reg = registration[name]
        assert n == len(reg["hashes"]) == reg["frames"] and fps == reg["fps"]
        report["nativeDistinctFrames"] = len(set(reg["hashes"]))
    return report, shots


def verify(films, benchmark, minute=None, pole=None):
    overrides = {"minute": minute, "pole": pole}
    versions = read(films / "frames.json")
    # The checkout includes measured shifts. Given the original v1 directory,
    # also remeasure both archived movies and check their independent controls.
    endpoints = read(Path(__file__).parent / "benchmark/motion/endpoints.json")
    archival = not (benchmark / "motion/endpoints.json").is_file()
    if archival:
        controls = read(benchmark / "motion/verification.json")
    results = {"pointsEastNorth": POINTS, "films": {}, "benchmark": {}}
    results["benchmarkSource"] = "decoded movies" if archival else "saved shifts"
    for name in CLIPS:
        source = overrides.get(name) or films
        records = read(source / "frames.json")
        report, frames = decode(source / (name + ".mp4"), name, records)
        if source != films and name in versions:
            earlier, _ = decode(films / (name + ".mp4"), name, versions)
            report["previous"] = earlier
            report["sameSourceHashes"] = (
                records[name]["hashes"] == versions[name]["hashes"]
            )
        report["directory"] = source.name
        if name in PANELS:
            assert (
                report["decodedRepeats"] == 0
                and report["nativeDistinctFrames"] == report["frames"]
            )
        image_sets = {
            "flight": read(benchmark / "passage/passage.json")["stills"],
            "pole": {"0": "start", "135": "middle", "269": "end"},
            "minute": {"0": "start", "720": "middle", "1440": "end"},
            "rates": {"0": "start", "72": "middle", "144": "end"},
            "flow": {"0": "start", "144": "end"},
        }
        for index, label in image_sets[name].items():
            saved = source / f"{name}-{label}.png"
            assert (
                hashlib.sha256(saved.read_bytes()).hexdigest()
                == records[name]["hashes"][int(index)]
            )
        report["checkedStills"] = len(image_sets[name])
        print(name, report, flush=True)
        results["films"][name] = report
        if name not in PANELS:
            continue
        reference = "rates" if name == "flow" else name
        station = read(benchmark / "motion" / (reference + ".json"))["frames"][0][0]
        native = {}
        for key in ("start", "end"):
            image = source / f"{name}-{key}.png"
            native[key] = np.asarray(Image.open(image))[:, :, 1]
        if name != "minute":
            assert np.array_equal(
                native["start"][:576, :576], native["start"][:576, 576:]
            )
        report["panels"] = markers(station, frames, name, native)
        if archival and name != "flow":
            movie, study = decode(benchmark / "motion" / (name + ".mp4"), name)
            assert movie["sha256"] == endpoints["sourceSHA256"][name]
            old = markers(station, study, name, study=True)
            results["benchmark"][name] = old
        for i, (label, panel) in enumerate(report["panels"].items()):
            for k, row in panel.items():
                end = row["endpoint"]
                if name != "flow":
                    ref = endpoints["shiftsPx"][name][label][k]
                    if archival:
                        measured = old[label][k]["endpoint"]["shift"]
                        np.testing.assert_allclose(measured, ref, atol=1.0e-5, rtol=0)
                    if archival and k != "ribbon":
                        check = controls["files"][name]["panels"][i]["markers"][k][
                            "decoded"
                        ]["shiftPx"]
                        np.testing.assert_allclose(measured, check, atol=1.0e-5, rtol=0)
                    row["v1DeltaPx"] = float(
                        np.linalg.norm(np.subtract(end["shift"], ref))
                    )
                print(
                    label,
                    k,
                    np.round(end["shift"], 3),
                    np.round(end["expected"], 3),
                    "NCC",
                    round(end["ncc"], 3),
                    "max error",
                    round(row["maxErrorPx"], 3),
                    flush=True,
                )
    for key in POINTS:
        shear = results["films"]["flow"]["panels"]["shear"][key]["endpoint"]["shift"]
        rigid = results["films"]["flow"]["panels"]["rigid"][key]["endpoint"]["shift"]
        accelerated = results["films"]["rates"]["panels"]["3600x"][key]["endpoint"][
            "shift"
        ]
        assert np.linalg.norm(np.subtract(shear, accelerated)) < 0.1
        results.setdefault("shearMinusRigidPx", {})[key] = np.subtract(
            shear, rigid
        ).tolist()
    assert results["shearMinusRigidPx"]["ribbon"][0] < -10
    for name in PANELS:
        for panel in results["films"][name]["panels"].values():
            for key in ("equator", "fork"):
                point = panel[key]
                assert point["minimumNCC"] > 0.70 and point["maxErrorPx"] < 1.0
                assert (
                    point["endpoint"]["shift"][0] < 0 and point["encodingDeltaPx"] < 0.2
                )
    for point in results["films"]["minute"]["panels"]["60x"].values():
        trajectory = np.array(
            [[0.0, 0.0]] + [sample["shift"] for sample in point["samples"]]
        )
        step = np.diff(trajectory, axis=0)
        assert np.all(step[:, 0] < 0) and np.linalg.norm(step, axis=1).max() < 0.5
        assert point["v1DeltaPx"] < 0.10 and point["minimumNCC"] > 0.95
    return results


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("films", type=Path)
    parser.add_argument("benchmark", type=Path)
    parser.add_argument("output", type=Path)
    parser.add_argument("--minute", type=Path)
    parser.add_argument("--pole", type=Path)
    args = parser.parse_args()
    result = verify(args.films, args.benchmark, args.minute, args.pole)
    args.output.mkdir(parents=True, exist_ok=False)
    with (args.output / "tracking.json").open("x") as stream:
        json.dump(result, stream, indent=2)
        stream.write("\n")

    for group in ["films", "benchmark"]:
        for report in result[group].values():
            for panel in report.get(
                "panels", report if group == "benchmark" else {}
            ).values():
                for tracer in panel.values():
                    tracer.pop("samples")
    with (args.output / "summary.json").open("x") as stream:
        json.dump(result, stream, indent=2)
        stream.write("\n")
