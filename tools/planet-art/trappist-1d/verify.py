"""Check a d build without modifying the maps. Outputs checks.json beside maps/.

Run with --strict for the full collection of 16K and 4K master surveys and
the pair of compressed exports. Otherwise discover completed bake and
material folders, including small iteration proofs that retained surface.bin.
"""

import argparse
import hashlib
import json
import math
from pathlib import Path

import numpy as np
import tifffile
from PIL import Image

Image.MAX_IMAGE_PIXELS = 1024**3
RADIUS = 5026.0
MASKS = ["roughness", "crust", "ejecta", "lava", "scarp", "talus", "relic", "young", "bronze"]


def check(test, message):
    if not test:
        raise ValueError(message)


def fingerprint(path):
    with path.open("rb") as stream:
        return hashlib.file_digest(stream, "sha256").hexdigest()


def read_image(path, shape, mode):
    with Image.open(path) as im:
        check(im.size == shape and im.mode == mode, f"{path}: got {im.size} {im.mode}")
        im.load()
        return np.asarray(im)


def seam(a):
    """Adjacent texels straddle 180°. Compare them with same-latitude neighbors."""
    k = min(32, a.shape[1] // 4)
    strip = np.hstack([a[:, -k:], a[:, :k]]).astype(np.float32)
    delta = np.abs(np.diff(strip, axis=1))
    edge = float(np.percentile(delta[:, k - 1], 99))
    nearby = float(np.percentile(np.hstack([delta[:, : k - 1], delta[:, k:]]), 99))
    return edge, nearby


def compare_inset(h, globe, meta, report):
    """Project inset pixels independently and measure deviations from the coarser atlas."""
    step = meta["km_step"]
    rows, cols = globe.shape
    count = len(h)
    i, j = np.mgrid[0:count:13, 0:count:13]
    u = (j + 0.5 - count / 2) * step / RADIUS
    v = (count / 2 - i - 0.5) * step / RADIUS
    phi = math.radians(meta["tile_lat"])
    east = math.radians(meta["tile_east"] - 90)
    x = np.cos(phi) - v * np.sin(phi)
    z = np.sin(phi) + v * np.cos(phi)
    lon = east + np.arctan2(u, x)
    lat = np.arctan2(z, np.hypot(x, u))
    gx = (lon / (2 * np.pi) + 0.5) * cols - 0.5
    gy = np.clip((0.5 - lat / np.pi) * rows - 0.5, 0, rows - 1.01)
    x0 = np.floor(gx).astype(int)
    y0 = np.floor(gy).astype(int)
    wx, wy = gx - x0, gy - y0
    top = (1 - wx) * globe[y0, x0 % cols] + wx * globe[y0, (x0 + 1) % cols]
    bot = (1 - wx) * globe[y0 + 1, x0 % cols] + wx * globe[y0 + 1, (x0 + 1) % cols]
    coarse = (1 - wy) * top + wy * bot
    delta = np.abs(h[i, j] - coarse)
    report["atlas_delta_km_median_p95_p99"] = np.percentile(delta, [50, 95, 99]).tolist()
    report["atlas_elevation_correlation"] = float(np.corrcoef(coarse.ravel(), h[i, j].ravel())[0, 1])
    check(report["atlas_elevation_correlation"] > 0.8, "Atlas/inset registration")


def check_slopes(h, normal, meta, atlas, report):
    """Slope signs and tangent conventions from independent height differences."""
    H, W = h.shape
    step = meta["km_step"]
    ys = slice(H // 4, 3 * H // 4, 7) if atlas else slice(2, H - 2, 7)
    i, j = np.mgrid[ys, 2 : W - 2 : 13]
    dx = (h[i, j - 1] - h[i, j + 1]) / (2 * step)
    dy = (h[i + 1, j] - h[i - 1, j]) / (2 * step)
    if atlas:
        # Mid latitudes, where the longitude finite difference stride is one.
        dx /= np.cos(np.pi * ((i + 0.5) / H - 0.5))
    else:
        # The image's gradient is in the projection plane. Differentiate the
        # unit direction in both pixel axes and solve for east/north slopes.
        phi = np.deg2rad(meta["tile_lat"])
        p = np.array([np.cos(phi), 0, np.sin(phi)])
        e = np.array([0, 1, 0])
        n = np.cross(p, e)
        q = (
            p
            + (j + 0.5 - W / 2)[..., None] * step / RADIUS * e
            + (H / 2 - i - 0.5)[..., None] * step / RADIUS * n
        )
        scale = np.linalg.norm(q, axis=2, keepdims=True)
        east = np.cross([0, 0, 1], q)
        east /= np.linalg.norm(east, axis=2, keepdims=True)
        north = np.cross(q / scale, east)
        a, b = (east / scale) @ e, (north / scale) @ e
        c, d = (east / scale) @ n, (north / scale) @ n
        det = a * d - b * c
        dx, dy = (d * dx - b * dy) / det, (a * dy - c * dx) / det
    sample = normal[i, j].astype(np.float64) / 127.5 - 1
    for axis, slope, name in zip((0, 1), (dx, dy), ("east", "north")):
        measured = sample[..., axis] / sample[..., 2]
        gain = float(np.sum(measured * slope) / np.sum(slope**2))
        corr = float(np.corrcoef(measured.ravel(), slope.ravel())[0, 1])
        report["slope_correlation_" + name] = round(corr, 7)
        report["slope_gain_" + name] = round(gain, 5)
        check(corr > 0.996, f"{name} normal orientation, r={corr}")
        check(abs(gain / meta["relief"] - 1) < 0.04, f"{name} normal gain {gain}")


def survey(folder, strict, globe=None):
    meta = json.loads((folder / "bake.json").read_text())
    report = dict(meta)
    w, h = shape = meta["width"], meta["height"]
    atlas = globe is None
    check(meta["radius_km"] == RADIUS, f"{folder} radius")
    check(w == (2 * h if atlas else h), f"{folder} shape")
    if strict:
        check(w == (16384 if atlas else 4096), f"{folder} master resolution")
    if atlas:
        check(math.isclose(meta["km_step"] * w, RADIUS * 2 * np.pi, rel_tol=1e-6), "Wrong global scale")
    tif = folder / "elevation-km.tif"
    if tif.is_file():
        heights = tifffile.memmap(tif, mode="r")
    else:
        check(not strict, f"Missing {tif}")
        heights = np.memmap(folder / "surface.bin", dtype=[("km", "<f4"), ("rest", "V12")], mode="r")[
            "km"
        ].reshape(h, w)
    check(heights.dtype == np.float32 and heights.shape == (h, w), "Float32 height master")
    encoded = read_image(folder / "height.png", shape, "I;16")
    check(encoded.dtype == np.uint16, "Displacement precision")
    worst = 0.0
    for row in range(0, h, 128):
        band = heights[row : row + 128]
        check(np.isfinite(band).all() and abs(band).max() < 20, "Out of range elevation")
        decoded = encoded[row : row + 128].astype("f8") * 40.0 / 65535.0 - 20.0
        worst = max(worst, float(np.max(np.abs(decoded - band))))
    del encoded
    check(worst < 0.00032, f"Height quantization error {worst} km")
    report["quantization_max_m"] = round(worst * 1000, 6)
    if atlas:
        edge, near = seam(heights)
        report.update(
            across_seam_p99_km=edge,
            adjacent_p99_km=near,
            polar_row_ranges_km=np.ptp(heights[[0, -1]], axis=1).tolist(),
        )
        check(edge < near * 1.5, "Longitude seam height discontinuity")
    else:
        compare_inset(heights, globe, meta, report)
    normal = read_image(folder / "normal.png", shape, "RGB")
    check(normal[:, :, 2].min() >= 128, "Inward normal")
    n = normal[::11, ::11].astype("f") / 127.5 - 1
    normal_error = float(np.max(np.abs(np.linalg.norm(n, axis=2) - 1)))
    check(normal_error < 0.008, "Normal length error")
    report["normal_length_error_max_sampled"] = normal_error
    check_slopes(heights, normal, meta, atlas, report)
    del normal
    if atlas:
        albedo = read_image(folder / "albedo.png", shape, "RGB")
        edge, near = seam(albedo)
        report.update(albedo_seam_99=edge, albedo_adjacent_99=near)
        check(edge <= near * 1.5 + 1, "Albedo longitude seam")
        del albedo
    for name in MASKS + ([] if atlas else ["albedo"]):
        with Image.open(folder / (name + ".png")) as im:
            check(
                im.size == shape and im.mode == ("RGB" if name == "albedo" else "L"),
                f"{folder}/{name} shape",
            )
            im.verify()
    report["masks"] = MASKS[1:]
    return report, heights


def runtime(folder, sources):
    meta = json.loads((folder / "material.json").read_text())
    width = meta["width"]
    shape = (width, width // 2)
    check(meta["height"] == width // 2 and meta["radius_km"] == RADIUS, f"{folder} dimensions or radius")
    check(meta["normal"] in ["normal.png", "normal.jpg"], "Expected a normal image")
    check(meta["normal_error_degrees_median_p95_p99"][-1] < 10, "Compressed normal p99 exceeds 10°")
    if "source_sha256" in meta:
        check(meta["source_sha256"] == sources, f"{folder} does not match the current master")
    meta["seam_statistics"] = {}
    for name in ("albedo.jpg", meta["normal"], "roughness.png"):
        p = folder / name
        check(p.stat().st_size == meta["bytes"][name], f"{p} size")
        check(fingerprint(p) == meta["sha256"][name], f"{p} checksum")
        data = read_image(p, shape, "L" if name == "roughness.png" else "RGB")
        edge, near = seam(data)
        meta["seam_statistics"][name] = {"across_p99": edge, "adjacent_p99": near}
        if name == "albedo.jpg":
            meta.update(seam_99=edge, adjacent_99=near)
            check(edge <= near * 1.5 + 1, f"{folder} runtime albedo longitude seam")
        elif name == meta["normal"]:
            meta["inverted_normals"] = int(np.sum(data[:, :, 2] < 128))
            check(meta["inverted_normals"] == 0, f"{p} has inward-facing normals")
        del data
    return meta


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("folder", type=Path)
    p.add_argument("--strict", action="store_true", help="Require the complete master and export suite")
    args = p.parse_args()
    base = args.folder
    top, globe = survey(base / "maps", args.strict)
    report = {"maps": top}
    for f in sorted(base.glob("*/bake.json")):
        if f.parent.name != "maps":
            report[f.parent.name], _ = survey(f.parent, args.strict, globe)
    top["texture_sha256"] = {
        k: fingerprint(base / "maps" / k) for k in ("normal.png", "roughness.png", "albedo.png")
    }
    for f in sorted(base.glob("web/*/material.json")):
        report[f.parent.name] = runtime(f.parent, top["texture_sha256"])
    if args.strict:
        for folder, width in (("tile", 4096), ("crest", 4096), ("notch", 4096), ("outcrop", 4096), ("6k", 6144), ("4k", 4096), ("8k", 8192)):
            check(
                folder in report and report[folder]["width"] == width,
                f"Missing expected {folder} survey or export",
            )
    (base / "checks.json").write_text(json.dumps(report, indent=2, allow_nan=False) + "\n")
    print(f"Checked {', '.join(report)}. Worst global displacement error {top['quantization_max_m']} m.")


if __name__ == "__main__":
    main()
