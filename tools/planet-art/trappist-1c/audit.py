"""Verify a staged gallery and write a SHA-256 manifest of the finished delivery."""

import argparse
import hashlib
import json
import re
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from urllib.parse import unquote

from PIL import Image

cli = argparse.ArgumentParser(description=__doc__)
cli.add_argument("build", type=Path)
cli.add_argument("--manifest", action="store_true")
base = cli.parse_args()
root = base.build.resolve()
Image.MAX_IMAGE_PIXELS = 1024**3


def require(condition, text):
    if not condition:
        raise ValueError(text)


def digest(path):
    with path.open("rb") as stream:
        return hashlib.file_digest(stream, "sha256").hexdigest()


def parse(path):
    return json.loads((root / path).read_text())


def local(url):
    path = (root / unquote(url)).resolve()
    require(path.is_relative_to(root) and path.is_file(), url)
    return path


html = local("review.html").read_text()
data, _ = json.JSONDecoder().raw_decode(html.split("tabs:collections,assets}=", 1)[1])


def check_image(row):
    path = local(row["src"])
    with Image.open(path) as img:
        require(img.size == (row["w"], row["h"]), row["src"])
        img.verify()


with ThreadPoolExecutor(max_workers=4) as pool:
    list(pool.map(check_image, data["images"].values()))
for name, group in data["assets"]:
    for url, _, _ in group:
        local(url)
for name, group in data["tabs"].items():
    for entry in group:
        for field in ("left", "right"):
            if entry.get(field):
                require(entry[field] in data["images"], (name, entry[field]))
for name in ("README.md", "BUILD.md", "VALIDATION.md"):
    if not (root / name).exists():
        continue
    for url in re.findall(r"\]\(([^)]+)\)", (root / name).read_text()):
        if "://" not in url and not (base.manifest and url == "SHA256SUMS"):
            require((root / unquote(url)).exists(), url)
for name, width in (("orrery", 8192), ("orrery-4k", 4096), ("orrery-warm", 4096), ("orrery-warm-8k", 8192)):
    info = parse(name + "/capture.json")
    require(len(info["views"]) == 18 and info["mapWidth"] == width, name)
    require(info["textureSha256"] == parse(f"web/{width // 1024}k/material.json")["sha256"], name)
    for key, val in info["views"].items():
        with Image.open(local(f"{name}/{key}.png")) as img:
            require(img.size == (val["width"], val["height"]), key)
require(
    parse("startup/capture.json")["startup"]["sourceSha256"] == parse("web/4k/material.json")["sha256"],
    "Startup",
)
for key in parse("blender/cameras.json")["stations"]:
    local("blender/" + key + ".png")
if (root / "review/regeneration.json").exists():
    require(not parse("review/regeneration.json")["changed"], "Map rebuild")
require(parse("review/pixels.json")["pixels_differing"] == 0, "Reopened frame")
require(len(parse("review/reopened.json")["maps"]) == 24, "Packed maps")
print("Image files", len(data["images"]), "Views", {k: len(v) for k, v in data["tabs"].items()})
print("Assets", sum(len(g) for _, g in data["assets"]), "Local references and rendered sizes OK")
if base.manifest:
    names = sorted(
        p
        for p in root.rglob("*")
        if p.is_file()
        and p.name not in (".DS_Store", "SHA256SUMS")
        and ".stages" not in p.parts
        and "__pycache__" not in p.parts
    )
    with ThreadPoolExecutor(max_workers=3) as pool:
        lines = [
            f"{checksum}  {p.relative_to(root).as_posix()}\n"
            for checksum, p in zip(pool.map(digest, names), names)
        ]
    (root / "SHA256SUMS").write_text("".join(lines))
    print("Hashed", len(lines), "files")
