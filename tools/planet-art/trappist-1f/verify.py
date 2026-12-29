"""Check that the selected bake, shipped files and attribution record agree."""

import argparse
import hashlib
import json
from pathlib import Path

from PIL import Image

from workspace import CHECKOUT

# The lightest release keeps the full color detail of the 4K candidate.
CHANNELS = {
    "albedo.jpg": (4096, "RGB", "JPEG"),
    "normal.jpg": (2048, "RGB", "JPEG"),
    "roughness.png": (2048, "L", "PNG"),
}
TEXTURES = Path("public/static/textures/planets")


def verify(release):
    web = release / "web"
    lean = web / "lean"
    if {p.name for p in lean.iterdir()} != CHANNELS.keys():
        raise ValueError(f"Unexpected channel set in {lean}")
    manifest = json.loads((CHECKOUT / "assets/attribution.json").read_text())
    hashes = {a["path"]: a["sha256"] for a in manifest["assets"]}
    records = []
    for name, (width, mode, encoding) in CHANNELS.items():
        size = f"{width // 1024}k"
        channel, suffix = name.split(".")
        relative = TEXTURES / f"trappist-1f-{channel}-{size}.{suffix}"
        expected = hashes[relative.as_posix()]
        for path in (web / size / name, lean / name, CHECKOUT / relative):
            data = path.read_bytes()
            if hashlib.sha256(data).hexdigest() != expected:
                raise ValueError(f"SHA-256 mismatch for {path}")
        with Image.open(CHECKOUT / relative) as image:
            if (image.size, image.mode, image.format) != ((width, width // 2), mode, encoding):
                raise ValueError(f"Unexpected dimensions, mode or encoding for {relative}")
            image.load()
        records.append({"path": relative.as_posix(), "bytes": len(data), "sha256": expected})
    return {"files": records, "totalBytes": sum(r["bytes"] for r in records)}


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("release", type=Path, help="Bake directory containing web/lean")
    args = parser.parse_args()
    print(json.dumps(verify(args.release), indent=2))
