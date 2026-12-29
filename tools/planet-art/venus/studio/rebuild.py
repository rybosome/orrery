"""Build the Venus reference, reopen its packed assets and compare independent renders."""

import argparse
import os
import subprocess
import sys
import tempfile
from pathlib import Path

HERE = Path(__file__).resolve().parent
REPO = HERE.parents[3]
FIELDS = REPO / "public/static/textures/planets/venus"


def run(args, out, *inputs, script="scene.py", reopen=False):
    with tempfile.TemporaryDirectory(dir=out, prefix=".isolated-") as home:
        dirs = {
            "TMPDIR": "temp",
            "BLENDER_USER_CONFIG": "config",
            "BLENDER_USER_DATAFILES": "data",
            "BLENDER_USER_SCRIPTS": "scripts",
            "XDG_CACHE_HOME": "cache",
        }
        for var, name in dirs.items():
            d = Path(home) / name
            d.mkdir()
            dirs[var] = str(d) + os.sep
        env = dict(
            os.environ,
            HOME=home,
            BLENDER_USER_RESOURCES=home,
            PYTHONDONTWRITEBYTECODE="1",
            **dirs,
        )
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
        if reopen:
            base.append(out / "Venus.blend")
        subprocess.run(
            [*base, "-P", HERE / script, "--", out, *inputs],
            env=env,
            cwd=out,
            check=True,
        )


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("out", type=Path, help="New external studio directory")
    parser.add_argument("--blender", default=os.getenv("BLENDER", "blender"))
    parser.add_argument("--threads", type=int, default=6)
    parser.add_argument("--benchmark", type=Path)
    parser.add_argument("--web", type=Path)
    parser.add_argument("--flux", type=Path)
    parser.add_argument(
        "--strict",
        action="store_true",
        help="Compare decoded RGB48 hashes with reference.json",
    )
    parser.add_argument("--fields", type=Path, default=FIELDS)
    parser.add_argument("--all", action="store_true")
    parser.add_argument("--film", action="store_true")
    parser.add_argument("--scene-only", action="store_true")
    args = parser.parse_args()
    if args.flux and (not args.all or args.scene_only):
        parser.error("--flux requires --all and rendered views")
    if args.scene_only and (args.film or args.all):
        parser.error("Select --scene-only or the render options")
    out = args.out.expanduser().resolve()
    fields = args.fields.expanduser().resolve()
    if out.exists() or out.is_relative_to(REPO) or out.is_relative_to(fields):
        parser.error(
            "Select a fresh destination outside the repository and field masters"
        )
    if not all((fields / f"{stem}.png").is_file() for stem in ("weather", "optics")):
        parser.error("Expected weather.png and optics.png under --fields")
    out.mkdir(parents=True)
    roots = (
        []
        if args.scene_only
        else ["portrait", "glance", "fold", "thin", "sol-tilted", "sol-focus-j2000"]
    )
    run(args, out, "build", fields, *(["all"] if args.all and roots else roots))
    run(args, out, "reopen", *roots, reopen=True)
    if args.film:
        run(args, out, "film", reopen=True)
        run(args, out, script="inspect_scene.py", reopen=True)
    checks = [sys.executable, "-B", HERE / "verify.py", out]
    if args.benchmark:
        checks.extend(["--benchmark", args.benchmark])
    if args.web:
        checks.extend(["--web", args.web])
    if args.flux:
        checks.extend(["--flux", args.flux])
    if args.strict:
        checks.append("--strict")
    subprocess.run(checks, check=True)


if __name__ == "__main__":
    main()
