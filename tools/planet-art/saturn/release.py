"""Verify a fresh Saturn bake against v06 and the nine shipped assets."""

import argparse
import hashlib
import json
import shutil
from pathlib import Path

from PIL import Image

HERE = Path(__file__).resolve().parent
LIVE = HERE.parents[2] / "public/static/textures/planets/saturn-2025"
LEVELS = {"preview": 256, "medium": 2048, "full": 8192}


def decoded(path):
    with Image.open(path) as image:
        return image.size, hashlib.sha256(image.convert("RGB").tobytes()).hexdigest()


def verify(fields, rings):
    approved = json.loads((HERE / "manifest.json").read_text())["sha256"]
    files = {}
    for level, width in LEVELS.items():
        for name in ("color.jpg", "optics.jpg", "rings.png"):
            key = f"{level}/{name}"
            path = (
                rings / "compact" / f"{width}.png"
                if name == "rings.png"
                else fields / "web" / key
            )
            size, rgb = decoded(path)
            if (size, rgb) != decoded(LIVE / key):
                raise ValueError(f"Decoded RGB mismatch for {key}")
            for candidate in (path, LIVE / key):
                if hashlib.sha256(candidate.read_bytes()).hexdigest() != approved[key]:
                    raise ValueError(f"File differs from v06 at {candidate}")
            print(key, size, path.stat().st_size, rgb)
            files[key] = path
    if files.keys() != approved.keys():
        raise ValueError("Release inventory differs from v06")
    return files


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--fields", type=Path, required=True)
    parser.add_argument("--rings", type=Path, required=True)
    parser.add_argument(
        "--export", type=Path, help="Fresh output directory outside Git"
    )
    args = parser.parse_args()
    verified = verify(args.fields, args.rings)
    if args.export:
        args.export.mkdir(parents=True, exist_ok=False)
        for key, source in verified.items():
            target = args.export / key
            target.parent.mkdir(exist_ok=True)
            shutil.copyfile(source, target)
        shutil.copyfile(HERE / "manifest.json", args.export / "manifest.json")
