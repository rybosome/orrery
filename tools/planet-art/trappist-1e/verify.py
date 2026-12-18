"""Compare a clean mixed export with the maps actually shipped in this checkout."""

import argparse
import hashlib
import json
from pathlib import Path

PUBLISHED = Path(__file__).resolve().parents[3] / "public/static/textures/planets"
PREFIX = "trappist-1e-"
GLOBAL = (
    "albedo.jpg",
    "normal.jpg",
    "water.png",
    "roughness.png",
    "low.png",
    "low-normal.jpg",
    "high.png",
    "high-normal.jpg",
)
REDUCED = ("roughness.png", "low-normal.jpg")
CHANNELS = set(GLOBAL) | {"strait-" + name for name in GLOBAL if name not in REDUCED}


def digest(file):
    with file.open("rb") as stream:
        return hashlib.file_digest(stream, "sha256").hexdigest()


def check_release(output, public=PUBLISHED):
    """Read both trees independently. Never write to the public assets."""
    root = output / "web/mixed"
    meta = json.loads((root / "material.json").read_bytes())
    published = {p.name.removeprefix(PREFIX) for p in public.glob(PREFIX + "*")}
    listed = {record["file"] for record in meta["maps"]}
    if listed != CHANNELS or published != CHANNELS or len(meta["maps"]) != len(CHANNELS):
        raise ValueError("Expected exactly eight global and six regional maps")
    result = {}
    total = 0
    for record in meta["maps"]:
        name = record["file"]
        if name.startswith("strait-"):
            size = (2048, 2048)
        elif name in REDUCED:
            size = (2048, 1024)
        else:
            size = (4096, 2048)
        channel = "sRGB" if name.endswith("albedo.jpg") else "linear"
        if (record["width"], record["height"]) != size or record["color"] != channel:
            raise ValueError(f"Invalid resolution or color space for {name}")
        fresh = root / name
        live = public / (PREFIX + name)
        value = digest(fresh)
        if digest(live) != value or record["sha256"] != value or record["bytes"] != fresh.stat().st_size:
            raise ValueError(f"Release mismatch for {name}")
        result[name] = value
        total += record["bytes"]
    if total != meta["transfer"]:
        raise ValueError("Mixed transfer total does not match the maps")
    return {"sha256": result, "matches": len(result), "bytes": total}


if __name__ == "__main__":
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("output", type=Path)
    print(json.dumps(check_release(ap.parse_args().output), indent=2))
