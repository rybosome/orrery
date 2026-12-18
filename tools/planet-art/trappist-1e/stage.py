"""Stage a source snapshot and optional exported controls for a fresh bake."""

import shutil
import sys
from pathlib import Path

from controls import read_controls, save

SOURCE = Path(__file__).resolve().parent


def stage(destination: Path, custom: Path | None = None):
    root = destination.resolve()
    if not destination.is_absolute():
        raise ValueError("Pass a new absolute output directory")
    if root.is_relative_to(SOURCE):
        raise ValueError("Keep generated assets outside the source tree")
    for ancestor in SOURCE.parents:
        if (ancestor / ".git").exists() and root.is_relative_to(ancestor):
            raise ValueError(f"Choose an output directory outside {ancestor}")
    guides = read_controls(custom) if custom else None
    root.mkdir(parents=True)
    (root / "review").mkdir()
    for directory in (SOURCE, SOURCE / "blend", SOURCE / "weather"):
        target = root / "src" / directory.relative_to(SOURCE)
        target.mkdir()
        for p in directory.iterdir():
            if p.is_file() and not p.name.startswith("."):
                shutil.copyfile(p, target / p.name)
    if guides:
        save(root, guides)


if __name__ == "__main__":
    stage(Path(sys.argv[1]), Path(sys.argv[2]) if len(sys.argv) > 2 else None)
