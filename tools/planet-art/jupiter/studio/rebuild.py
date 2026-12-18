"""Assemble the Jupiter studio in Blender, reopen it and compare RGB48 frames."""

import argparse
import hashlib
import json
import os
import shutil
import subprocess
from pathlib import Path

import numpy as np

import crescent
import phase
from routes import stations

HERE = Path(__file__).resolve().parent
CHECK = ("matched", "wake", "phase135", "hook")


def decode(file):
    data = subprocess.check_output(
        [
            "ffmpeg",
            "-v",
            "error",
            "-i",
            str(file),
            "-pix_fmt",
            "rgb48le",
            "-f",
            "rawvideo",
            "-",
        ]
    )
    return hashlib.sha256(data).hexdigest(), np.frombuffer(data, dtype="<u2")


def verify(out, names, reference_dir=None):
    reference = json.loads((HERE / "cycles.json").read_text())
    report = {}
    for name in names:
        digest, pixels = decode(out / "cycles" / (name + ".png"))
        row = {"sha256": digest, "exact": digest == reference[name]}
        if reference_dir:
            comparison, original = decode(reference_dir / (name + ".png"))
            if comparison != reference[name]:
                raise ValueError(f"Unexpected reference digest for {name}")
            changes = np.abs(pixels.astype("i4") - original)
            row.update(
                referenceChanged=int(np.count_nonzero(changes)),
                referenceMax=int(changes.max()),
                samples=len(pixels),
            )
        if name in CHECK:
            replay, other = decode(out / "reopen" / (name + ".png"))
            delta = np.abs(pixels.astype("i4") - other)
            row.update(
                reopenedSha256=replay,
                reopenChanged=int(np.count_nonzero(delta)),
                reopenMax=int(delta.max()),
            )
        report[name] = row
    (out / "verification.json").write_text(json.dumps(report, indent=2) + "\n")
    different = [name for name, row in report.items() if not row["exact"]]
    print("RGB48 frames matching v05", len(report) - len(different), "of", len(report))
    print(
        "Largest 16-bit change after reopening",
        max(report[n]["reopenMax"] for n in CHECK),
    )
    if different:
        print("Check these frames against v05:", ", ".join(different))
    return all(row["exact"] and row.get("reopenMax", 0) == 0 for row in report.values())


def main():
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("--repo", type=Path, default=HERE.parents[3])
    cli.add_argument("--fields", type=Path, required=True, help="Baked field directory")
    cli.add_argument("--out", type=Path, required=True, help="Fresh external directory")
    cli.add_argument("--blender", default=os.getenv("BLENDER", "blender"))
    cli.add_argument("--threads", type=int, default=7)
    cli.add_argument(
        "--all", action="store_true", help="Render all 28 reference stations"
    )
    cli.add_argument(
        "--strict", action="store_true", help="Fail on any RGB48 difference"
    )
    cli.add_argument(
        "--reference",
        type=Path,
        help="Optional original v05 cycles folder for per-sample deltas",
    )
    args = cli.parse_args()
    out = args.out.expanduser().resolve()
    repo = args.repo.expanduser().resolve()
    fields = args.fields.expanduser().resolve()
    if out.is_relative_to(repo) or out.is_relative_to(fields):
        cli.error("Specify a new output directory outside the checkout and the fields")
    if not (fields / "master/color.png").is_file():
        cli.error("Missing field masters")
    for tool in (args.blender, "ffmpeg"):
        if not shutil.which(tool):
            cli.error(f"Missing {tool}")
    out.mkdir(parents=True, exist_ok=False)
    views = stations(repo)
    (out / "routes.json").write_text(json.dumps(views, indent=2) + "\n")
    phase.calibrate(out)
    crescent.calibrate(out)
    names = [k for k in views if not k.startswith("phot")] if args.all else list(CHECK)
    base = [args.blender, "--background", "--factory-startup", "--disable-autoexec"]
    flags = ["--threads", str(args.threads), "--python-exit-code", "1", "-P"]
    subprocess.run(
        [*base, *flags, str(HERE / "studio.py"), "--", str(fields), str(out), *names],
        check=True,
    )
    (out / "reopen").mkdir()
    subprocess.run(
        [*base, str(out / "Jupiter.blend"), *flags, str(HERE / "reopen.py")], check=True
    )
    if not verify(out, names, args.reference) and args.strict:
        raise SystemExit("See verification.json for changed reference or reopen frames")


if __name__ == "__main__":
    main()
