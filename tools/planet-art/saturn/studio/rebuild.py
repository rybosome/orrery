"""Create the v06 studio and compare its packed inputs, lights and images to approval."""

import argparse
import os
import shutil
import subprocess
from pathlib import Path

from checks.verify import APPROVED, verify_inputs, verify_renders

HERE = Path(__file__).resolve().parent
REPO = HERE.parents[3]
BENCHMARK = REPO / "docs/planet-art/saturn/benchmark/stations.json"


def main():
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument(
        "--fields", required=True, type=Path, help="Baked weather directory"
    )
    cli.add_argument("--rings", required=True, type=Path, help="Baked radial directory")
    cli.add_argument("--out", required=True, type=Path, help="Fresh external directory")
    cli.add_argument("--blender", default=os.getenv("BLENDER", "blender"))
    cli.add_argument("--threads", type=int, default=8)
    cli.add_argument(
        "--strict", action="store_true", help="Require exact decoded v06 hashes"
    )
    cli.add_argument(
        "--web", type=Path, help="Compare to calibrated WebGL PNG directory"
    )
    mode = cli.add_mutually_exclusive_group()
    mode.add_argument(
        "--all", action="store_true", help="Render all 38 stations and extra exposures"
    )
    mode.add_argument(
        "--scene-only", action="store_true", help="Assemble, reopen and check inputs"
    )
    args = cli.parse_args()
    out = args.out.expanduser().resolve()
    fields = args.fields.expanduser().resolve()
    rings = args.rings.expanduser().resolve()
    if out.exists() or any(out.is_relative_to(d) for d in (REPO, fields, rings)):
        cli.error(
            "Choose a new directory outside the repository and master directories"
        )
    if args.scene_only and args.web:
        cli.error("--web requires rendered stations")
    for file in (
        BENCHMARK,
        fields / "master/color.png",
        fields / "master/optics.png",
        rings / "master/fields.npz",
        rings / "report.json",
    ):
        if not file.is_file():
            cli.error(f"Missing {file}")
    if not shutil.which(args.blender) or (
        not args.scene_only and not shutil.which("ffmpeg")
    ):
        cli.error("Set BLENDER to the Blender executable and put FFmpeg on PATH")

    out.mkdir(parents=True)
    base = [
        args.blender,
        "--background",
        "--factory-startup",
        "--disable-autoexec",
        "--threads",
        str(args.threads),
        "--python-exit-code",
        "1",
    ]
    names = [] if args.scene_only else ["north", "unlit", "glance"]
    reopen = [] if args.scene_only else ["north", "glance"]
    if args.all:
        names = ["all"]
        reopen = ["north", "unlit", "crescent", "nac", "edge", "glance"]

    subprocess.run(
        [*base, "-P", HERE / "build.py", "--", BENCHMARK, fields, rings, out, *names],
        check=True,
    )

    def check(script, *stations):
        subprocess.run(
            [
                *base,
                out / "Saturn.blend",
                "-P",
                HERE / "checks" / script,
                "--",
                *stations,
            ],
            check=True,
        )

    check("unpack.py", *reopen)
    verify_inputs(out, fields, rings, args.strict)
    if args.scene_only:
        return
    check("penumbra.py")
    if args.all:
        check("exposure.py")
    stations = list(APPROVED["stations"]) if args.all else names
    verify_renders(out, stations, reopen, args.strict, args.web)


if __name__ == "__main__":
    main()
