"""Compare Sol crops to the preview and assemble a portable offline light table."""

import argparse
import json
import shutil
from pathlib import Path

import numpy as np
from PIL import Image

HERE = Path(__file__).resolve().parent
BENCHMARK = HERE.parents[2] / "docs/planet-art/saturn/benchmark"


def read(path):
    return json.loads(path.read_text())


def pixels(path):
    with Image.open(path) as image:
        return np.asarray(image.convert("RGB"), dtype=np.int16)


def disk(view):
    """Select rays well inside the oblate limb, excluding the animated background."""
    up = np.array(view["cameraUp"])
    position = np.array(view["cameraKm"]) / 60268
    back = position / np.linalg.norm(position)
    right = np.cross(up, back)
    metric = np.array([1.0, 1.0, (60268 / 54364) ** 2])
    w, h = view["width"], view["height"]
    y, x = np.ogrid[:h, :w]
    dx = (x + 0.5 - w / 2 + view["offsetX"]) / view["focalPx"]
    dy = -(y + 0.5 - h / 2 + view["offsetY"]) / view["focalPx"]
    a, b = 0.0, 0.0
    for i in range(3):
        ray = dx * right[i] + dy * up[i] - back[i]
        a += metric[i] * ray * ray
        b += metric[i] * ray * position[i]
    return (position @ (position * metric) - b * b / a) < 0.975**2


def gap(view, image):
    """Measure the half-contrast edges on the near minor axis."""
    focal = view["focalPx"]
    distance = view["distanceEquatorial"]
    lat = np.radians(view["latCentric"])
    y0 = view["height"] / 2 - view["offsetY"]
    radii = np.array([133423, 133745])
    expected = y0 + focal * radii * np.sin(lat) / (
        60268 * distance - radii * np.cos(lat)
    )
    x = view["width"] // 2
    green = np.median(image[:, x - 5 : x + 5, 1], axis=1)
    center = int(expected.mean())

    def edge(step):
        shoulder = np.median([green[center + step * i] for i in range(7, 11)])
        mid = (shoulder + green[center]) / 2
        for offset in range(1, 12):
            i = center + step * offset
            if green[i] >= mid > green[i - step]:
                return i + 0.5 - step * (green[i] - mid) / (green[i] - green[i - step])
        raise ValueError("Unresolved Encke gap")

    actual = np.array([edge(1), edge(-1)])
    ratio = (actual - y0) / focal
    km = 60268 * ratio * distance / (np.sin(lat) + ratio * np.cos(lat))
    return {
        "edgeErrorPx": (actual - expected).tolist(),
        "widthKm": float(km[1] - km[0]),
    }


def build(viewer, studio, out):
    settings = read(BENCHMARK / "stations.json")["views"]
    links = read(HERE / "stations.json")["stations"]
    poses = read(HERE / "studio/cycles.json")["stations"]
    captures = {}
    for mode, expected in (("sol", links), ("preview", poses), ("calibrated", poses)):
        log = read(viewer / f"{mode}.json")
        if log["errors"] or log["frames"].keys() != expected.keys():
            raise ValueError(f"Incomplete {mode} run")
        captures[mode] = log["frames"]
    out.mkdir(parents=True, exist_ok=False)
    summary, rows = {}, {}
    for name in poses:
        paths = {
            "Preview": viewer / "preview",
            "Cycles": studio / "cycles",
            "Calibrated": viewer / "calibrated",
        }
        images = {key: path / f"{name}.png" for key, path in paths.items()}
        record = captures["sol"].get(name)
        if record and record["crop"]:
            source = viewer / "sol" / f"{name}.png"
            images = {"Sol": source, **images}
            mask = disk(settings[name])
            if mask.any():
                err = np.abs(pixels(source) - pixels(images["Preview"]))[mask]
                summary[name] = {
                    "p95": float(np.percentile(err, 95)),
                    "largest": int(err.max()),
                }
        if name in settings and settings[name]["originalB2"]:
            images["B2"] = BENCHMARK / settings[name]["file"]
        if name == "encke":
            for mode in ["Sol", "Preview"]:
                summary[mode + "Gap"] = gap(settings[name], pixels(images[mode]))
        row = {"images": {}, "route": links.get(name, {}).get("link")}
        for key, source in images.items():
            dest = out / f"{name}-{key}.png"
            shutil.copyfile(source, dest)
            row["images"][key] = dest.name
        rows[name] = row
    (out / "comparison.json").write_text(json.dumps(summary, indent=2) + "\n")
    data = json.dumps(rows).replace("<", "\\u003c")
    html = (HERE / "review.html").read_text().replace("/* STATIONS */ null", data)
    (out / "index.html").write_text(html)
    print(len(rows), "stations. Sol gap", summary["SolGap"])


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("viewer", type=Path)
    parser.add_argument("studio", type=Path)
    parser.add_argument("out", type=Path)
    args = parser.parse_args()
    build(args.viewer, args.studio, args.out)
