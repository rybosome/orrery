"""Measure saved d WebGL previews and texture costs, without invoking a renderer.

python src/measure.py BUILD [--mbps 25] [--mips EXTRA_MIPS_JSON]
Uses the actual texture checksums, startup records, camera and scene profile.
Outputs a console table and BUILD/review/measure.json unless --output is given.
"""

import argparse
import hashlib
import itertools
import json
import math
from pathlib import Path
from time import perf_counter

import numpy as np
from PIL import Image

Image.MAX_IMAGE_PIXELS = 16384 * 8192
MIB = 2**20
MAIN = ("matched", "focus", "distant", "detail", "wedge", "rim", "bronze")
PROFILE = ("warm", "profile", "tint", "normalScale", "roughness", "radiusKm",
           "segments", "chromium", "experiment")


def read(path):
    return json.loads(path.read_text())


def sha(path):
    with path.open("rb") as f:
        return hashlib.file_digest(f, "sha256").hexdigest()


def texture_bytes(width, height):
    """One RGBA8 texture, including partial rectangular mip chains."""
    size = 0
    while True:
        size += 4 * width * height
        if width == height == 1:
            return size
        width, height = max(1, width//2), max(1, height//2)


def costs(records, mbps):
    n = sum(r["bytes"] for r in records)
    pixels = sum(r["width"]*r["height"] for r in records)
    mips = sum(texture_bytes(r["width"], r["height"]) for r in records)
    return dict(bytes=n, ideal_seconds=round(n*8/(mbps*1e6), 5),
                base_rgba8_mib=round(pixels*4/MIB, 5), with_mips_mib=round(mips/MIB, 5))


def throughput(paths):
    """Serial read plus Pillow decode from local storage after the checksum pass."""
    pixels = 0
    start = perf_counter()
    for path in paths:
        with Image.open(path) as img:
            img.load()
            pixels += img.width * img.height
    seconds = perf_counter() - start
    return dict(pillow_seconds=round(seconds, 6), local_mpix_s=round(pixels / seconds / 1e6, 3),
                local_mb_s=round(sum(p.stat().st_size for p in paths) / seconds / 1e6, 3))


def textures(root, mbps):
    exports = {}
    for p in sorted(root.glob("web/*/material.json")):
        m = read(p)
        paths = [p.parent / name for name in m["sha256"]]
        if len(paths) != 3:
            raise ValueError(f"Expected three runtime textures in {p.parent}")
        rows = []
        for path in paths:
            if sha(path) != m["sha256"][path.name] or path.stat().st_size != m["bytes"][path.name]:
                raise ValueError(f"Changed runtime map {path}")
            with Image.open(path) as img:
                if img.size != (m["width"], m["height"]):
                    raise ValueError(f"Unexpected map dimensions in {path}")
                rows.append(dict(width=img.width, height=img.height, bytes=path.stat().st_size))
        exports[p.parent.name] = dict(width=m["width"], height=m["height"], sha256=m["sha256"],
                                      channels=m["bytes"], previews=[], startup_tests=[],
                                      **costs(rows, mbps), **throughput(paths))
    if not exports:
        raise ValueError(f"No material.json found in {root}/web")
    return exports


def associate(exports, digests):
    return next((name for name, data in exports.items() if data["sha256"] == digests), None)


def startup(entry, records, reused, mbps):
    """Count only distinct files when a small input is also its own starter texture."""
    total = costs(records, mbps)
    if "startup" in entry and entry["startup"]["bytes"] != total["bytes"]:
        raise ValueError("Preview and actual starter map sizes disagree")
    entry.setdefault("startup", {}).update(total)
    entry["combined_bytes"] = total["bytes"] + entry["bytes"] - reused
    entry["combined_ideal_seconds"] = round(entry["combined_bytes"] * 8 / (mbps*1e6), 5)


def mip_report(p, exports, mbps):
    data = read(p)
    files = data["files"]
    name = associate(exports, {k: v["sha256"] for k, v in files.items()})
    if name is None:
        return False
    entry = exports[name]
    failures = {k: v["failure"] for k, v in files.items() if v.get("failure")}
    entry["startup_tests"].append(dict(test=p.parent.name, ok=data["ok"], failures=failures,
                                       decoder_limit_mib=data.get("defaultLimitMiB")))
    if data["ok"]:
        records = [r.get("mip", r) for r in files.values()]
        startup(entry, records, sum(r["bytes"] for r in files.values() if not r["usesMip"]), mbps)
        entry["startup"]["sha256"] = {
            k + ".png" if r["usesMip"] else k: r.get("mip", r)["sha256"] for k, r in files.items()
        }
        mip_files = [p.parent/"mips"/(r["name"]+".png") for r in files.values() if r.get("mip")]
        if len(mip_files) == 3 and all(f.is_file() for f in mip_files):
            if [sha(f) for f in mip_files] != [r["sha256"] for r in records]:
                raise ValueError(f"Changed startup PNGs referenced by {p}")
            entry["startup"].update(throughput(mip_files))
    return True


def captures(root, exports, mbps, skipped):
    frames = []
    for p in sorted(root.glob("*/capture*.json")):
        c = read(p)
        if c.get("surface") != "d":
            continue
        first = c.get("startup")
        name = associate(exports, first["sourceSha256"] if first else c["textureSha256"])
        if name is None:
            skipped.append(f"{p.parent.name} has no matching export hashes")
            continue
        entry = exports[name]
        if first:
            records, reused = [], 0
            for file, size in first["bytes"].items():
                original = file in entry["sha256"]
                if original:
                    reused += size
                records.append(dict(width=entry["width"] if original else 192,
                                    height=entry["height"] if original else 96, bytes=size))
            startup(entry, records, reused, mbps)
            if entry["startup"].setdefault("sha256", c["textureSha256"]) != c["textureSha256"]:
                raise ValueError(f"Startup and preview hashes disagree at {p}")
        elif (c["mapWidth"], c["mapHeight"]) != (entry["width"], entry["height"]):
            raise ValueError(f"Preview texture dimensions differ from {name} in {p}")
        entry["previews"].append(dict(folder=p.parent.name, startup=bool(first), warm=c["warm"],
                                       measured_width=c["mapWidth"], views=list(c["views"])))
        frames.append((p.parent, name, c))
    return frames


def statistics(hist):
    """Root mean square and nearest-rank p95 absolute difference over RGB samples."""
    n = int(hist.sum())
    return dict(pixels=n//3, rms=round(math.sqrt(float(hist @ (np.arange(256)**2)) / n), 5),
                p95=int(np.searchsorted(hist.cumsum(), math.ceil(.95*n))), max=int(np.nonzero(hist)[0][-1]))


def contrast(path_a, path_b, view):
    w, h = view["width"], view["height"]
    # preview.mjs crops a square camera canvas without changing the projection.
    diameter = (w+2*view["margin"]) / (math.tan(math.radians(view["fov"]/2))*math.sqrt(view["distance"]**2-1))
    cx, cy = w/2, w/2 - (w-h)//2
    x2 = (np.arange(w) + .5 - cx)**2
    disk = np.zeros(256, dtype="i8")
    frame = np.zeros_like(disk)
    with Image.open(path_a) as a, Image.open(path_b) as b:
        if a.size != b.size or a.size != (w, h) or a.mode != "RGB" or b.mode != "RGB":
            raise ValueError(f"Inconsistent preview dimensions or RGB mode for {path_a} and {path_b}")
        for i in range(0, h, 128):
            j = min(i+128, h)
            box = 0, i, w, j
            delta = np.abs(np.asarray(a.crop(box), dtype="i2") - np.asarray(b.crop(box), dtype="i2"))
            inside = (np.arange(i, j)[:, None] + .5 - cy)**2 + x2 <= (diameter/2)**2
            frame += np.bincount(delta.ravel(), minlength=256)
            disk += np.bincount(delta[inside].ravel(), minlength=256)
    return dict(disk=statistics(disk), frame=statistics(frame), frame_size=[w, h])


def pairs(frames, skipped):
    for (a, left, u), (b, right, v) in itertools.combinations(frames, 2):
        # Hash-matched startup against its own loaded material. Distinct full
        # resolutions against each other under identical illumination only.
        first, second = "startup" in u, "startup" in v
        if first and second:
            continue
        if (first or second) and left != right:
            continue
        if not (first or second) and left == right:
            continue
        if any(u.get(k) != v.get(k) for k in PROFILE):
            continue
        if any(u["sources"][k] != v["sources"][k] for k in u["sources"].keys() & v["sources"].keys()):
            skipped.append(f"{a.name} and {b.name} differ in renderer sources")
            continue
        common = {}
        for key, x in u["views"].items():
            if key not in v["views"]:
                continue
            y = v["views"][key]
            if x.keys() != y.keys() or any(not np.allclose(x[k], y[k], rtol=0, atol=1e-6) for k in x):
                skipped.append(f"{a.name} and {b.name} have different {key} cameras")
                continue
            common[key] = contrast(a/(key+".png"), b/(key+".png"), x)
        if common:
            yield dict(a=a.name, b=b.name, warm=u["warm"], startup=first or second,
                       export_a=left, export_b=right, views=common)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("build", type=Path)
    parser.add_argument("--output", type=Path)
    parser.add_argument("--mbps", type=float, default=25, help="Illustrative network rate, decimal Mbit/s")
    parser.add_argument("--mips", action="append", type=Path, default=[])
    args = parser.parse_args()
    if not math.isfinite(args.mbps) or args.mbps <= 0:
        parser.error("Use a positive finite link speed")
    root = args.build
    out = args.output or root/"review/measure.json"
    skipped = []
    exports = textures(root, args.mbps)
    for p in sorted(set(root.glob("*/mips.json")) | set(args.mips)):
        if not mip_report(p, exports, args.mbps):
            skipped.append(f"{p.parent.name}/mips.json has no matching export")
    frames = captures(root, exports, args.mbps, skipped)
    comparisons = list(pairs(frames, skipped))
    report = dict(
        units="8-bit display RGB. RMS and nearest-rank p95 of absolute channel differences. Disk excludes space using the projected sphere. Frame includes space.",
        method="Equal camera, dimensions, profile, tint and renderer. Only paired native frames. Loaded checksums verified against each compressed file. Differences do not imply accuracy.",
        throughput="Serial local Pillow load/decode after hashing. Cache and machine dependent. No measured network or browser timings.",
        ideal_link_mbps=args.mbps, link="Payload-only lower bound at stated Mbit/s. No overhead or latency.",
        memory="Estimated RGBA8 storage for three textures, one base level or every level through 1x1. Excludes browser, staging and driver overhead.",
        exports=exports, comparisons=comparisons, skipped=skipped,
    )
    out.parent.mkdir(exist_ok=True, parents=True)
    out.write_text(json.dumps(report, indent=2, allow_nan=False) + "\n")
    print(f"Textures       MB     ideal s @ {args.mbps:g} Mbit/s    base MiB    incl mips MiB    local decode MPix/s")
    for name, entry in exports.items():
        for state, row in (("full", entry), ("start", entry.get("startup"))):
            if not row:
                continue
            local = f"{row['local_mpix_s']:.1f}" if "local_mpix_s" in row else "n/a"
            print(f"{name} {state:5} {row['bytes']/1e6:8.3f}  {row['ideal_seconds']:10.4f}"
                  f"  {row['base_rgba8_mib']:17.3f} {row['with_mips_mib']:16.3f} {local:>18}")
        for test in entry["startup_tests"]:
            print("  ", test["test"], "startup", "passed" if test["ok"] else test["failures"])
    print("Local serial Pillow decode. Transfer times assume ideal throughput. Storage assumes RGBA8.")
    for group in comparisons:
        views = group["views"]
        print(f"{group['a']} vs {group['b']} · disk RMS / p95 RGB codes")
        print("  " + "   ".join(f"{k} {views[k]['disk']['rms']:.2f}/{views[k]['disk']['p95']}"
                              for k in MAIN if k in views))
    if skipped:
        print("Skipped", *skipped, sep="\n  ")
    print(out)


if __name__ == "__main__":
    main()
