"""Compare a second build byte for byte and decode every image on both sides.

python src/reproduce.py BUILD REPLICA
Compare 87 files, including 74 image pairs. Use --partial only for smaller
iteration proofs. File identity checks reject aliases, symlinks and hard links
to a shared input. The report by default goes in BUILD/review/regeneration.json.
"""

import argparse
import hashlib
import json
import resource
import sys
from pathlib import Path
from tempfile import TemporaryFile

import numpy as np
import tifffile
from PIL import Image

Image.MAX_IMAGE_PIXELS = 16384 * 8192
MASTERS = ("maps", "tile", "crest", "notch", "outcrop")
EXPORTS = ("web/4k", "web/6k", "web/8k")
CHANNELS = "albedo bronze crust ejecta height lava normal relic roughness scarp talus young".split()
ROWS = 128


def sha(path):
    with path.open("rb") as stream:
        return hashlib.file_digest(stream, "sha256").hexdigest()


def inventory(root, partial):
    paths = []
    for group in (*MASTERS, *EXPORTS):
        d = root / group
        if partial and not d.exists():
            continue
        if group in MASTERS:
            required = {s + ".png" for s in CHANNELS} | {"elevation-km.tif", "surface.bin", "bake.json"}
        else:
            meta = json.loads((d / "material.json").read_text())
            required = {"albedo.jpg", "roughness.png", meta["normal"], "material.json"}
        files = {p.name for p in d.iterdir() if p.is_file() and not p.name.startswith(".")}
        if files != required:
            raise ValueError(f"{d} missing {required-files}, unexpected {files-required}")
        paths.extend(Path(group) / s for s in sorted(files))
    if not paths or (not partial and len(paths) != 87):
        raise ValueError("Expected a complete set of 87 assets")
    return paths


def strips(path):
    """North-first rows in the native sample precision. Keep only one raster open."""
    if path.suffix in (".tif", ".tiff"):
        # The authored elevation TIFF is single-page, contiguous row strips.
        with tifffile.TiffFile(path) as tif:
            page = tif.pages[0]
            if len(tif.pages) != 1 or page.is_tiled or page.dtype != np.float32 or page.ndim != 2:
                raise ValueError(f"Expected a single float32 elevation plane at {path}")
            y = 0
            for data, pos, shape in page.segments(maxworkers=1, buffersize=8*1024**2):
                if data is None or pos[2] != y or shape[2] != page.imagewidth:
                    raise ValueError(f"Missing or out-of-order TIFF strip at {path}")
                slab = data.reshape(-1, page.imagewidth)
                yield slab.astype("<f4", copy=False)
                y += len(slab)
            if y != page.imagelength:
                raise ValueError(f"Incomplete TIFF at {path}")
    else:
        # Pillow decodes one file at a time. At 16K the largest RGB buffer is
        # 512 MiB. Avoid materializing a second full raster or NumPy copy.
        with Image.open(path) as img:
            mode = "I;16" if path.stem == "height" else ("RGB" if path.stem in ("albedo", "normal") else "L")
            if img.mode != mode or img.width * img.height > Image.MAX_IMAGE_PIXELS:
                raise ValueError(f"Unexpected image mode or size at {path}")
            for y in range(0, img.height, ROWS):
                with img.crop((0, y, img.width, min(y + ROWS, img.height))) as band:
                    yield np.asarray(band)


def decoded(path):
    digest = hashlib.sha256()
    rows = 0
    for a in strips(path):
        digest.update(np.ascontiguousarray(a))
        rows += a.shape[0]
    return dict(sha256=digest.hexdigest(), shape=[rows, *a.shape[1:]], dtype=a.dtype.str)


def pixel_delta(first, second, scratch):
    """Only nonidentical decoded pairs need a scratch copy and a numeric diff."""
    count, maximum = 0, 0.
    with TemporaryFile(dir=scratch) as tmp:
        for a in strips(first):
            tmp.write(np.ascontiguousarray(a))
        tmp.seek(0)
        for b in strips(second):
            a = np.frombuffer(tmp.read(b.nbytes), dtype=b.dtype).reshape(b.shape)
            changed = (a != b)
            count += int(np.count_nonzero(changed.any(axis=2) if b.ndim == 3 else changed))
            maximum = max(maximum, float(np.max(abs(a.astype(np.float64)-b))))
    return count, maximum


def compare(first, second, rel, scratch):
    p, q = first / rel, second / rel
    if p.samefile(q):
        raise RuntimeError(f"These are the same file: {rel}")
    record = dict(file=rel.as_posix(), bytes=p.stat().st_size, replica_bytes=q.stat().st_size,
                  sha256=sha(p), replica=sha(q))
    if rel.suffix in {".png", ".jpg", ".jpeg", ".tif", ".tiff"}:
        a, b = decoded(p), decoded(q)
        result = dict(original=a, replica=b, equal=(a == b), pixels_differing=0, max_abs_delta=0.)
        if a["shape"] != b["shape"] or a["dtype"] != b["dtype"]:
            result.update(pixels_differing=None, max_abs_delta=None, reason="Incompatible shape or type")
        elif a != b:
            count, largest = pixel_delta(p, q, scratch)
            result.update(pixels_differing=count, max_abs_delta=largest)
        record["decoded"] = result
    return record


def main():
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("build", type=Path)
    cli.add_argument("replica", type=Path)
    cli.add_argument("--output", type=Path)
    cli.add_argument("--partial", action="store_true", help="Allow omitted whole groups for small proofs")
    args = cli.parse_args()
    if args.build.samefile(args.replica):
        cli.error("Choose two separate build roots")
    files = inventory(args.build, args.partial)
    if files != inventory(args.replica, args.partial):
        cli.error("Check the two build inventories")
    out = args.output or args.build / "review/regeneration.json"
    out.parent.mkdir(parents=True, exist_ok=True)
    if out.resolve() in {(root / rel).resolve() for root in (args.build, args.replica) for rel in files}:
        cli.error("Report path would overwrite an input")
    hashes = []
    for n, rel in enumerate(files, 1):
        record = compare(args.build, args.replica, rel, out.parent)
        hashes.append(record)
        if n == len(files) or files[n].parent != rel.parent:
            print(f"{n}/{len(files)}  {rel.parent}", flush=True)
    images = [r for r in hashes if "decoded" in r]
    failed = [r["file"] for r in hashes if r["sha256"] != r["replica"]]
    changed = [r["file"] for r in images if not r["decoded"]["equal"]]
    peak = resource.getrusage(resource.RUSAGE_SELF).ru_maxrss / (2**20 if sys.platform == "darwin" else 1024)
    report = dict(files=len(files), bytes=sum(f["bytes"] for f in hashes), changed=failed,
                  images=len(images), decoded_changed=changed, partial=args.partial,
                  peak_rss_mib=round(peak, 2), workers=1, checks=hashes)
    out.write_text(json.dumps(report, indent=2, allow_nan=False) + "\n")
    print(f"{len(files)} files, {len(failed)} changed. {len(images)} decoded image pairs, "
          f"{len(changed)} changed. Peak resident memory {peak:.1f} MiB. {out}")
    if failed or changed:
        raise SystemExit(", ".join(sorted(set(failed + changed))))


if __name__ == "__main__":
    main()
