"""Check a release against the frozen survey, shipped textures, credits and optional Vite build."""

import argparse
import json
from pathlib import Path

from PIL import Image

from rebuild import SOURCE, digest
from workspace import CHECKOUT

REFERENCE = json.loads((SOURCE / "reference.json").read_text())
TEXTURES = Path("static/textures/planets")
CHANNELS = {"albedo": (4096, "RGB"), "normal": (2048, "RGB"), "roughness": (2048, "L")}


def check(path, expected):
    if digest(path) != expected:
        raise ValueError(f"SHA-256 mismatch for {path}")


def check_image(path, shape, mode, encoding):
    with Image.open(path) as image:
        if (image.size, image.mode, image.format) != (shape, mode, encoding):
            raise ValueError(f"Unexpected size, channels or encoding for {path}")
        image.load()


def verify(release=None, dist=None):
    result = {}
    if release is not None:
        manifest = REFERENCE["release"]
        files = {
            p.relative_to(release).as_posix()
            for p in release.rglob("*")
            if p.is_file() and p.name != ".DS_Store"
        }
        if files != manifest.keys():
            raise ValueError(f"Unexpected or missing files: {files ^ manifest.keys()}")
        for filename, expected in manifest.items():
            check(release / filename, expected)
        result["releaseFiles"] = len(files)
        result["rawFields"] = json.loads((release / "fields.json").read_text())
    assets = json.loads((CHECKOUT / "assets/attribution.json").read_text())["assets"]
    credits = {e["path"]: e for e in assets}
    shipped = []
    startup = []
    for field, (width, mode) in CHANNELS.items():
        expected = REFERENCE["release"][f"web/lean/{field}.jpg"]
        name = f"trappist-1h-{field}-{width // 1024}k.jpg"
        relative = Path("public") / TEXTURES / name
        path = CHECKOUT / relative
        check(path, expected)
        credit = credits[relative.as_posix()]
        if (
            credit["sha256"] != expected
            or credit["generatedBy"] != (SOURCE / "rebuild.py").relative_to(CHECKOUT).as_posix()
        ):
            raise ValueError(f"Attribution mismatch for {name}")
        check_image(path, (width, width // 2), mode, "JPEG")
        shipped.append(dict(path=relative.as_posix(), bytes=path.stat().st_size, sha256=expected))
        if dist is not None:
            check(dist / TEXTURES / name, expected)
            mip = dist / "static/mips" / (name + ".png")
            fingerprint = REFERENCE["startup"][field]
            check(mip, fingerprint)
            check_image(mip, (512, 256), "RGBA", "PNG")
            startup.append(dict(name=mip.name, bytes=mip.stat().st_size, sha256=fingerprint))
    result.update(files=shipped, totalBytes=sum(r["bytes"] for r in shipped))
    if startup:
        result.update(startup=startup, startupBytes=sum(r["bytes"] for r in startup))
    return result


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "release", type=Path, help="Freshly rebuilt folder with all four survey charts"
    )
    parser.add_argument(
        "--dist", type=Path, help="Check built textures and startup PNGs after pnpm build"
    )
    args = parser.parse_args()
    print(json.dumps(verify(args.release, args.dist), indent=2))
