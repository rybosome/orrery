"""Audit packed Cycles assets, angular registration, raw flux, display and wind."""

import argparse
import hashlib
import json
import subprocess
from pathlib import Path

import numpy as np
from PIL import Image
from scipy.ndimage import gaussian_filter
from skimage.feature import match_template

HERE = Path(__file__).resolve().parent
STATIONS = json.loads((HERE / "stations.json").read_text())
Y = np.array([0.2126, 0.7152, 0.0722])
MARKERS = {"fork": (223.0, 13.0), "equator": (228.4, 0.0)}


def digest(path):
    with path.open("rb") as stream:
        return hashlib.file_digest(stream, "sha256").hexdigest()


def data(image, encoding):
    return subprocess.check_output(
        [
            "ffmpeg",
            "-v",
            "error",
            "-xerror",
            "-i",
            image,
            "-pix_fmt",
            encoding,
            "-f",
            "rawvideo",
            "-",
        ]
    )


def rgb(path):
    with Image.open(path) as im:
        return np.array(im.convert("RGB"), dtype=np.float64)


def display(path):
    with Image.open(path) as im:
        w, h = im.size
    # RGB48 preserves the actual 16-bit code values. Pillow truncates the
    # least-significant byte when it opens RGB16 directly.
    packed = data(path, "rgb48le")
    img = np.frombuffer(packed, "<u2").reshape(h, w, 3)
    return img.astype(np.float64) / 257, hashlib.sha256(packed).hexdigest()


def destination(out, name):
    if name.startswith("sol-"):
        return out / "registered" / (name[4:] + ".png")
    return out / "cycles" / (name + ".png")


def read_linear(path, shape):
    h, w, _ = shape
    values = np.frombuffer(data(path, "gbrpf32le"), "<f4").reshape(3, h, w)
    assert np.isfinite(values).all() and values.min() >= 0
    green = values[0].sum(dtype=np.float64)
    return {
        "sha256": digest(path),
        "maxRGB": float(values.max()),
        "sumGreen": float(green),
    }


def difference(frame, compare, mask):
    assert frame.shape == compare.shape
    error = frame[mask] - compare[mask]
    return {
        "pixels": int(mask.sum()),
        "meanAbsolute": float(np.abs(error).mean()),
        "rms": float(np.sqrt(np.mean(error**2))),
        "absP99": float(np.percentile(np.abs(error), 99)),
        "biasRGB": error.mean(axis=0).tolist(),
    }


def masks(row):
    w, h = row["canvas"]
    y, x = np.mgrid[:h, :w]
    dx, dy = row.get("offsetRxy", (0, 0))
    radius = row["diameter"] / 2
    dist = np.hypot(x + 0.5 - w / 2 + dx * radius, y + 0.5 - h / 2 - dy * radius)
    return {"interior": dist < radius * 0.97, "edge": abs(dist - radius) < 2}


def anchors(name, image):
    # Same windows as the 8-bit s09 reference. Quantize the 16-bit proof
    # to the nearest 8-bit level when checking these legacy display anchors.
    if name == "portrait":
        return {"brightPatchRGB": image[300:460, 570:655].mean(axis=(0, 1)).tolist()}
    if name == "glance":
        x = np.arange(55, 91)
        y = np.rint(np.interp(x, [55, 63, 72, 83, 90], [43, 41, 40, 37, 34])).astype(
            int
        )
        center = (image[y, x] + image[y + 1, x]) * 0.5
        flank = (
            image[y - 4, x] + image[y - 3, x] + image[y + 4, x] + image[y + 5, x]
        ) * 0.25
        return {"ribbonContrast": float(((flank - center) @ Y).mean())}
    if name == "fold":
        luma = image @ Y
        detail = gaussian_filter(luma, 1.5) - gaussian_filter(luma, 11)
        trough = luma[276:330, 380:520].mean()
        crest = luma[216:273, 405:514].mean()
        return {
            "crestMinusTrough": float(crest - trough),
            "fineFoldStd": float(detail[80:470, 240:760].std()),
        }
    return {}


def source(name, web, benchmark):
    if name.startswith("sol-") and web:
        return web / (name[4:] + ".png")
    if not name.startswith("sol-") and benchmark:
        if name.startswith("study-"):
            return benchmark / "camera" / (name[6:] + ".png")
        if name == "clock" or name.startswith("flux-"):
            return None
        return benchmark / "stills" / (name + ".png")
    return None


def checks(out, benchmark=None, web=None):
    build = json.loads((out / "build.json").read_text())
    reopened = json.loads((out / "reopen.json").read_text())
    assert build == reopened
    assert set(build["stations"]) == set(STATIONS)
    report = {
        "blender": build["blender"],
        "engine": build["engine"],
        "packed": build["packed"],
        "nativeNodes": build["nativeNodes"],
        "drivers": build["drivers"],
        "cameraCount": len(STATIONS),
        "flightFrames": build["flightFrames"],
        "blendSHA256": digest(out / "Venus.blend"),
        "cameraAuditMatchesAfterReopen": True,
        "units": "Display differences in levels from 0 to 255. Inside 97% of projected radius, then ±2 pixels from the limb.",
        "views": {},
        "linear": {},
        "anchors": {},
        "targets": {},
        "reproducedRGB48": [],
    }
    for name, row in STATIONS.items():
        path = destination(out, name)
        if not path.is_file():
            continue
        image, checksum = display(path)
        assert tuple(row["canvas"]) == image.shape[1::-1]
        entry = {"decodedRGB48": checksum}
        report["views"][name] = entry
        if (out / "reopened" / (name + ".png")).exists():
            _, replay = display(out / "reopened" / (name + ".png"))
            assert checksum == replay, f"Packed replay changed {name}"
            report["reproducedRGB48"].append(name)
        linear = out / "linear" / (name + ".exr")
        if linear.exists():
            report["linear"][name] = read_linear(linear, image.shape)
        report["anchors"].update(anchors(name, np.rint(image)))
        compare = source(name, web, benchmark)
        if compare is None:
            continue
        original = rgb(compare)
        entry["referenceSHA256"] = digest(compare)
        report["targets"].update(anchors(name, original))
        for key, mask in masks(row).items():
            if mask.any():
                entry[key] = difference(image, original, mask)
        # Sol's sky, glare and additional lighting are visible in some frames.
        # Gate the two primary 40° poses, then report all other masks.
        if name in ("sol-tilted", "sol-focus-j2000"):
            assert entry["interior"]["rms"] < 2.0
    a, ref = report["anchors"], report["targets"]
    if a:
        assert len(report["reproducedRGB48"]) >= 6
        assert abs(a["crestMinusTrough"] - 25.31) < 2.0
        assert np.max(np.abs(np.array(a["brightPatchRGB"]) - [237, 234, 225])) < 3
        assert report["linear"]["portrait"]["maxRGB"] > 1
        if ref:
            assert abs(a["ribbonContrast"] - ref["ribbonContrast"]) < 3
    if "flux-175" in report["linear"]:
        flux = report["linear"]
        report["distantRelativeGreen"] = {
            str(p): flux[f"flux-{p}"]["sumGreen"] / flux["flux-0"]["sumGreen"]
            for p in (0, 170, 175)
        }
    return report


def project(lon, lat):
    row = STATIONS["clock"]
    a, b = np.deg2rad([lon, lat])
    point = np.array([np.cos(a) * np.cos(b), np.sin(a) * np.cos(b), np.sin(b)])
    d = row["rangeKm"] / 6121.8
    focal = 0.5 * row["diameter"] * np.sqrt(d * d - 1)
    uv = np.array([point @ row["right"], -point @ row["up"]])
    return np.array(row["canvas"]) * 0.5 - 0.5 + focal * uv / (d - point @ row["eye"])


def predict(lon, lat, hours):
    # Invert the bounded upper-level backtrace at the tracked point.
    b = lat
    for _ in range(12):
        r = np.deg2rad(b)
        b = lat + 9 * np.sin(hours / 9) * (0.28 * np.sin(3 * r) - 0.04) * np.cos(r)
    z = np.sin(np.deg2rad(b))
    shear = min(0.53, 0.48 * z * z + 0.11 * max(0, -z))
    a = lon - 3.325 * (hours + 11 * np.sin(hours / 11) * shear)
    return project(a, b) - project(lon, lat)


def locate(first, last, start, expected):
    def detail(im):
        return gaussian_filter(im, 1) - gaussian_filter(im, 5.4)

    x, y = np.rint(start).astype(int)
    dx, dy = np.rint(expected).astype(int)
    template = detail(first)[y - 19 : y + 20, x - 19 : x + 20]
    search = detail(last)[y + dy - 43 : y + dy + 44, x + dx - 43 : x + dx + 44]
    response = match_template(search, template)
    r, c = np.unravel_index(response.argmax(), response.shape)

    def refine(values, i):
        assert 0 < i < len(values) - 1
        left, mid, right = values[i - 1 : i + 2]
        return i - 24 + 0.5 * (left - right) / (left + right - 2 * mid)

    shift = np.array([dx + refine(response[r, :], c), dy + refine(response[:, c], r)])
    return {
        "shiftPx": shift.tolist(),
        "correlation": float(response[r, c]),
        "distanceFromUpperPredictionPx": float(np.linalg.norm(shift - expected)),
    }


def film(out):
    path = out / "wind.mp4"
    frames = out / "motion"
    assert len(list(frames.glob("*.png"))) == 181
    if not path.is_file():
        subprocess.run(
            [
                "ffmpeg",
                "-v",
                "error",
                "-n",
                "-framerate",
                "30",
                "-start_number",
                "0",
                "-i",
                frames / "%04d.png",
                "-an",
                "-vf",
                "scale=out_color_matrix=bt709,format=yuv420p",
                "-colorspace",
                "bt709",
                "-color_trc",
                "iec61966-2-1",
                "-color_primaries",
                "bt709",
                "-c:v",
                "libx264",
                "-crf",
                "7",
                "-threads",
                "4",
                "-g",
                "30",
                "-movflags",
                "+faststart",
                path,
            ],
            check=True,
        )
    streams = json.loads(
        subprocess.check_output(
            [
                "ffprobe",
                "-v",
                "error",
                "-of",
                "json",
                "-show_entries",
                "stream=codec_name,width,height,pix_fmt,avg_frame_rate,nb_frames,duration",
                path,
            ]
        )
    )["streams"]
    assert len(streams) == 1 and streams[0]["codec_name"] == "h264"
    assert streams[0]["avg_frame_rate"] == "30/1" and streams[0]["nb_frames"] == "181"
    movie = np.frombuffer(data(path, "gray"), np.uint8).reshape(181, 480, 480)
    increments = np.abs(np.diff(movie[:, ::2, ::2].astype(np.int16), axis=0)).mean(
        axis=(1, 2)
    )
    assert increments.min() > 0
    result = {
        "sha256": digest(path),
        "stream": streams[0],
        "coordinates": "Pixel shifts from upper left. Positive right and down.",
        "framesDecoded": len(movie),
        "medianDelta": float(np.median(increments)),
        "markers": {},
    }
    for label, marker in MARKERS.items():
        for hours in (1, 6):
            start, expected = project(*marker), predict(*marker, hours)
            idx = hours * 30
            raw = locate(
                rgb(frames / "0000.png") @ Y,
                rgb(frames / f"{idx:04d}.png") @ Y,
                start,
                expected,
            )
            decoded = locate(
                movie[0].astype(float), movie[idx].astype(float), start, expected
            )
            result["markers"][f"{label}-{hours}h"] = {
                "startEastNorthDeg": list(marker),
                "predictedShiftPx": expected.tolist(),
                "raw": raw,
                "decoded": decoded,
            }
            assert decoded["correlation"] > 0.65 and decoded["shiftPx"][0] < 0
            assert decoded["distanceFromUpperPredictionPx"] < (1 if hours == 1 else 4)
    result["replays"] = {}
    for tag, index in [
        ("slow-hour", 30),
        ("six-hours", 180),
        ("fast-hour", 30),
        ("epoch", 0),
        ("manual-hour", 30),
        ("restored", 0),
    ]:
        expected_frame = rgb(frames / f"{index:04d}.png")
        replay = rgb(out / "review" / (tag + ".png"))
        assert np.array_equal(replay, expected_frame), tag
        result["replays"][tag] = index
    return result


def flight_checks(out, benchmark):
    report = json.loads((out / "trajectory.json").read_text())
    stills = report["renders"] = {}
    for path in sorted((out / "flight").glob("*.png")):
        image, checksum = display(path)
        assert image.shape == (768, 1024, 3)
        entry = {"decodedRGB48": checksum}
        if benchmark:
            target = rgb(benchmark / "passage" / path.name)
            entry["frame"] = difference(
                image, target, np.ones(target.shape[:2], dtype=bool)
            )
        stills[path.stem] = entry
    assert report["frames"] == 540 and len(stills) == 9
    return report


def flux_checks(report, path):
    controls = json.loads(path.read_text())["samples"]
    comparison = {}
    for phase in (170, 175):
        target = next(
            row["ratio"]
            for row in controls
            if row["phase"] == phase and row["distance"] == 395
        )
        measured = report["distantRelativeGreen"][str(phase)]
        comparison[str(phase)] = {"web": target, "relativeError": measured / target - 1}
        assert abs(measured / target - 1) < 0.03
    return comparison


def main():
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("out", type=Path)
    cli.add_argument("--benchmark", type=Path)
    cli.add_argument("--web", type=Path)
    cli.add_argument("--flux", type=Path)
    cli.add_argument(
        "--strict",
        action="store_true",
        help="Compare decoded RGB48 hashes with reference.json",
    )
    args = cli.parse_args()
    report = checks(args.out, args.benchmark, args.web)
    if (args.out / "motion").exists():
        report["wind"] = film(args.out)
        report["flight"] = flight_checks(args.out, args.benchmark)
    if args.flux:
        report["fluxComparison"] = flux_checks(report, args.flux)
    if args.strict:
        reference = json.loads((HERE / "reference.json").read_text())
        assert reference["packed"] == report["packed"], "Input hashes changed"
        for name, row in report["views"].items():
            assert row["decodedRGB48"] == reference["decodedRGB48"][name], name
        if "flight" in report:
            for name, row in report["flight"]["renders"].items():
                assert row["decodedRGB48"] == reference["flightRGB48"][name], name
        report["matchesReferenceHashes"] = True
    (args.out / "verification.json").write_text(json.dumps(report, indent=2) + "\n")
    print(
        report["cameraCount"],
        "cameras checked,",
        len(report["views"]),
        "renders,",
        len(report["reproducedRGB48"]),
        "matching reopens",
        flush=True,
    )
    print("Display anchors", report["anchors"])


if __name__ == "__main__":
    main()
