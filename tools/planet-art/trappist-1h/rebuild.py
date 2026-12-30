"""Rebuild The Missing Rim. A single disposable float grid at a time."""

import argparse
import hashlib
import json
import os
import subprocess
import tempfile
from pathlib import Path

import numpy as np
from PIL import Image

from bake import bake, charts
from controls import export
from runtime import write
from workspace import external, reserve

SOURCE = Path(__file__).resolve().parent


def digest(p):
    with p.open("rb") as f:
        return hashlib.file_digest(f, "sha256").hexdigest()


def compile_terrain(work):
    exe = work / "terrain"
    subprocess.run(
        [
            os.environ.get("CXX", "clang++"),
            "-std=c++17",
            "-O3",
            "-ffp-contract=off",
            "-pthread",
            str(SOURCE / "terrain.cpp"),
            "-o",
            str(exe),
        ],
        check=True,
    )
    return exe


def directions(exe, root, work):
    field = work / "directions"
    subprocess.run(
        [
            str(exe),
            str(root / "controls.txt"),
            str(field),
            "8192",
            "1",
            "0",
            "0",
            "0",
            "4",
            "check",
        ],
        check=True,
    )
    poles = np.fromfile(field, "<f4").reshape(-1, 3, 2, 8)
    errs = abs(poles[:, :, 1] - poles[:, :, 0]).max(axis=(0, 2))
    return dict(count=len(poles), max_difference=errs.tolist(), order=["seam", "north", "south"])


def build(out, threads, custom=None):
    out = reserve(out)
    export(out, custom)
    records = {}
    with tempfile.TemporaryDirectory(prefix="survey-") as scratch:
        work = Path(scratch)
        exe = compile_terrain(work)
        (out / "directions.json").write_text(
            json.dumps(directions(exe, out, work), indent=2) + "\n"
        )
        for chart, w, ss in [
            ("maps", 8192, 4),
            ("region", 4096, 4),
            ("upper", 1280, 1),
            ("south", 1280, 1),
        ]:
            args = [
                str(exe),
                str(out / "controls.txt"),
                str(work / "field"),
                str(w),
                str(threads),
                *map(str, charts[chart]),
                str(ss),
            ]
            print("Baking", chart, w, ss, flush=True)
            subprocess.run(args + ["bake"], check=True)
            records[chart] = dict(raw_sha256=digest(work / "field"), samples=ss)
            bake(out, chart, w, work / "field")
            (work / "field").unlink()
            if chart == "maps":
                write(out, "lean", 4096)
                write(out, "rich", 8192)
        (out / "fields.json").write_text(json.dumps(records, indent=2) + "\n")


def compare_releases(ref, sample):
    def index(root):
        return sorted(
            p.relative_to(root) for p in root.rglob("*") if p.is_file() and p.name != ".DS_Store"
        )

    files = index(ref)
    actual = index(sample)
    if files != actual:
        raise ValueError(str(set(files) ^ set(actual)))
    pairs = []
    for p in files:
        a, b = ref / p, sample / p
        checksum = digest(b)
        row = {"file": str(p), "sha256": checksum, "same": digest(a) == checksum}
        if p.suffix in (".png", ".jpg"):
            with Image.open(a) as x, Image.open(b) as y:
                row.update(
                    mode=x.mode,
                    size=x.size,
                    pixelsEqual=x.mode == y.mode
                    and x.size == y.size
                    and np.array_equal(np.asarray(x), np.asarray(y)),
                )
        pairs.append(row)
    return dict(
        allEqual=all(r["same"] and r.get("pixelsEqual", True) for r in pairs),
        count=len(pairs),
        images=sum("mode" in r for r in pairs),
        files=pairs,
    )


if __name__ == "__main__":
    p = argparse.ArgumentParser()
    p.add_argument("output", type=Path)
    p.add_argument("--threads", type=int, default=8)
    p.add_argument("--controls", type=Path)
    p.add_argument("--against", type=Path)
    p.add_argument("--report", type=Path)
    a = p.parse_args()
    if not 1 <= a.threads <= 64:
        raise ValueError(a.threads)
    if bool(a.against) != bool(a.report):
        p.error("Use --against and --report together")
    if a.report:
        report = external(a.report)
        if report.exists() or report.is_relative_to(a.output.resolve()):
            p.error("Choose a fresh report path outside the bake")
    build(a.output, a.threads, a.controls)
    if a.against:
        result = compare_releases(a.against, a.output)
        report.write_text(json.dumps(result, indent=2) + "\n")
        print(result["count"], result["images"], result["allEqual"])
        if not result["allEqual"]:
            raise SystemExit(1)
