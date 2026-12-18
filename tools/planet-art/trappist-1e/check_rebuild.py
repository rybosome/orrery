"""Compare independently regenerated Breakwater asset trees and write JSON to stdout.

Run with two project outputs. SHA-256 of the container and the unmodified
sample stream are checked independently. Compare all typed bytes, including
negative zero in the floating point masters. No relative tolerance or crop.
"""

import argparse
import hashlib
import json
import resource
import sys
from pathlib import Path

import numpy as np
import tifffile
from PIL import Image

# Permit the 16,384 x 8,192 generated masters. Decode one image at a time.
Image.MAX_IMAGE_PIXELS = 16384 * 8192
GROUND = ("maps", "strait", "south", "summits", "pinch")
SKY = ("sky", "sky/strait")
CANDIDATES = ("2k", "4k", "6k", "8k", "mixed")
GROUND_TEXTURES = ("albedo", "height", "ice", "normal", "roughness", "water")
WEATHER_TEXTURES = ("high", "high-normal", "low", "low-normal")
EXTRA = ("ground", "rock", "snow", "shallow", "drift", "stress")
RAW = {
    "fields.bin": np.dtype(("<f4", (2, 3))),
    "surface.bin": np.dtype(
        [("elevation", "<f4"), ("bed", "<f4"), ("albedo", "u1", (3,))]
        + [
            (s, "u1")
            for s in ("roughness", "water", "ice", "rock", "snow", "ground", "shallow", "drift", "stress")
        ]
    ),
}
CONTROL = {"controls.json", "guides.txt", "scene-inputs/controls.json", "src/sites.txt"}


def require(test, text):
    if not test:
        raise ValueError(text)


def manifest():
    required = set(CONTROL)
    for prefix in ("", "scene-inputs/"):
        for name in GROUND + SKY:
            base = prefix + name + "/"
            kind = name in SKY
            required.add(base + ("weather.json" if kind else "bake.json"))
            names = WEATHER_TEXTURES if kind else GROUND_TEXTURES
            required.update(base + n + ".png" for n in names)
            if prefix:
                continue
            if kind:
                required.add(base + "fields.bin")
            else:
                required.update(base + n + ".png" for n in EXTRA)
                required.update(base + n for n in ("surface.bin", "bed-km.tif", "elevation-km.tif"))
    for version in CANDIDATES:
        prefix = "web/" + version + "/"
        required.add(prefix + "material.json")
        required.update(
            prefix + name + ".jpg"
            for name in (
                "albedo",
                "normal",
                "high-normal",
                "low-normal",
                "strait-albedo",
                "strait-normal",
                "strait-high-normal",
            )
        )
        required.update(
            prefix + name + ".png"
            for name in ("roughness", "water", "high", "low", "strait-high", "strait-low", "strait-water")
        )
    return required


def inventory(root):
    out = {name for name in CONTROL if (root / name).is_file()}
    for folder in GROUND + ("sky", "scene-inputs", "web"):
        for file in (root / folder).rglob("*"):
            if file.is_file() and file.suffix.lower() in {
                ".png",
                ".jpg",
                ".jpeg",
                ".tif",
                ".tiff",
                ".json",
                ".bin",
            }:
                out.add(file.relative_to(root).as_posix())
    return out


def sha(file):
    with file.open("rb") as stream:
        return hashlib.file_digest(stream, "sha256").hexdigest()


def typed_hash(file, offset, dtype, shape):
    # Small, bounded reads. Even the 2.5 GiB raw file needs only a few rows.
    h, w = shape
    require(h > 0 and w > 0 and w * dtype.itemsize <= 16 << 20, "unexpected geometry")
    need = w * h * dtype.itemsize
    require(offset + need <= file.stat().st_size, "truncated sample plane")
    with file.open("rb") as stream:
        stream.seek(offset)
        digest = hashlib.sha256()
        for i in range(0, h, 64):
            n = min(64, h - i)
            pixels = np.fromfile(stream, dtype=dtype, count=n * w)
            require(pixels.nbytes == n * w * dtype.itemsize, "short raw read")
            digest.update(memoryview(pixels).cast("B"))
            del pixels
    return {"sha256": digest.hexdigest(), "width": w, "height": h, "type": str(dtype), "bytes": need}


def read_record(file):
    info = {"bytes": file.stat().st_size}
    ext = file.suffix.lower()
    if ext == ".bin":
        header = "bake.json" if file.name == "surface.bin" else "weather.json"
        d = json.loads((file.parent / header).read_bytes())
        plane = typed_hash(file, 0, RAW[file.name], (d["height"], d["width"]))
        require(plane["bytes"] == info["bytes"], "unexpected raw byte count")
        # A headerless raw field is itself the exact decoded sample stream.
        info.update(kind="raw", samples=plane, sha256=plane["sha256"])
        return info
    info["sha256"] = sha(file)
    if ext in {".tif", ".tiff"}:
        with tifffile.TiffFile(file) as tf:
            page = tf.pages[0]
            require(
                len(tf.pages) == 1
                and page.is_contiguous
                and page.is_memmappable
                and page.dtype == np.dtype("float32")
                and len(page.shape) == 2,
                "expected one uncompressed float32 plane",
            )
            dtype = page.dtype.newbyteorder(tf.byteorder)
            plane = typed_hash(file, page.dataoffsets[0], dtype, page.shape)
        info.update(kind="tiff", samples=plane)
    elif ext in {".png", ".jpg", ".jpeg"}:
        with Image.open(file) as im:
            w, h = im.size
            require(im.mode in ("RGB", "L", "I;16"), "unsupported image mode " + im.mode)
            if file.name == "height.png":
                require(im.mode == "I;16", "height bit depth lost")
            decoded = hashlib.sha256()
            total = 0
            for i in range(0, h, 64):
                with im.crop((0, i, w, min(i + 64, h))) as rows:
                    data = rows.tobytes()
                    decoded.update(data)
                    total += len(data)
            info.update(
                kind=im.format.lower(),
                samples={
                    "sha256": decoded.hexdigest(),
                    "width": w,
                    "height": h,
                    "type": im.mode,
                    "bytes": total,
                },
            )
    elif ext == ".json":
        json.loads(file.read_bytes())
        info.update(kind="metadata")
    else:
        file.read_text()
        info.update(kind="controls")
    return info


def check_web(root, results, which):
    issues = []
    for key in sorted(x for x in results if x.startswith("web/") and x.endswith("/material.json")):
        try:
            manifest = json.loads((root / key).read_text())
            parent = key.rsplit("/", 1)[0] + "/"
            wanted = {parent + entry["file"] for entry in manifest["maps"]}
            seen = {path for path in results if path.startswith(parent) and path != key}
            require(
                seen == wanted and len(wanted) == len(manifest["maps"]) and len(wanted) > 0,
                "material file set",
            )
            require(sum(e["bytes"] for e in manifest["maps"]) == manifest["transfer"], "transfer total")
            require(
                sum(e["gpu_rgba_mips"] for e in manifest["maps"]) == manifest["gpu_rgba_mips"],
                "mip memory total",
            )
            for entry in manifest["maps"]:
                rel = parent + entry["file"]
                value = results[rel][which]
                for attr in ("bytes", "sha256"):
                    require(entry[attr] == value[attr], rel + " " + attr)
                for attr in ("width", "height"):
                    require(entry[attr] == value["samples"][attr], rel + " " + attr)
        except Exception as exc:
            issues.append(f"{which} {key} {exc}")
    return issues


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("original", type=Path)
    parser.add_argument("replica", type=Path)
    a = parser.parse_args()
    roots = (a.original, a.replica)
    require(all(p.is_dir() for p in roots) and not roots[0].samefile(roots[1]), "need two distinct trees")
    left, right = map(inventory, roots)
    required = manifest()
    report = dict(
        original=str(a.original),
        replica=str(a.replica),
        missing_original=sorted((required | right) - left),
        missing_replica=sorted((required | left) - right),
    )
    records, issues, counts = {}, [], {}
    file_matches = sample_matches = total = npixels = 0
    for path in sorted(left & right):
        try:
            src, dst = (root / path for root in roots)
            require(not src.samefile(dst), "original and replica refer to same file")
            first = read_record(src)
            second = read_record(dst)
            records[path] = dict(original=first, replica=second)
            kind = first["kind"]
            counts[kind] = counts.get(kind, 0) + 1
            total += first["bytes"]
            if first["sha256"] != second["sha256"] or first["bytes"] != second["bytes"]:
                issues.append(path + " differs on disk")
            else:
                file_matches += 1
            if "samples" in first:
                if first["samples"] != second.get("samples"):
                    issues.append(path + " differs after decoding")
                else:
                    sample_matches += 1
                    npixels += first["samples"]["width"] * first["samples"]["height"]
        except Exception as exc:
            issues.append(path + " " + repr(exc))
    for root, which in zip(roots, ("original", "replica")):
        issues.extend(check_web(root, records, which))
    ok = not (report["missing_original"] or report["missing_replica"] or issues)
    peak = resource.getrusage(resource.RUSAGE_SELF).ru_maxrss
    report.update(
        ok=ok,
        counts=counts,
        pairs=len(records),
        sha256_matches=file_matches,
        decoded_including_raw=sample_matches,
        decoded_pixels_including_raw=npixels,
        original_bytes=total,
        issues=issues,
        peak_rss_bytes=peak if sys.platform == "darwin" else peak * 1024,
        records=records,
    )
    print(json.dumps(report, indent=2, allow_nan=False))
    return 0 if ok else 1


if __name__ == "__main__":
    sys.exit(main())
