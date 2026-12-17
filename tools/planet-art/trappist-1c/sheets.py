"""Plate layout and frame selection for The Crossing. Never writes source imagery."""

import json
import re
from pathlib import Path

from PIL import Image, ImageDraw, ImageFont, ImageOps

# The global survey can exceed Pillow's generic JPEG/Web image safeguard.
Image.MAX_IMAGE_PIXELS = 1024**3

ORDER = """matched full quarter grazing reverse far east west north south seam seam-detail
           detail junction notch crest approach limb oblique raking distant albedo clay
           unlit-normal default focus""".split()
TITLES = {
    "matched": "The Crossing",
    "full": "Full light",
    "quarter": "Quarter phase",
    "grazing": "Grazing light",
    "reverse": "Light from the left",
    "far": "Far side",
    "east": "Prime meridian",
    "west": "180° meridian",
    "north": "North pole",
    "south": "South pole",
    "seam": "Map seam",
    "seam-detail": "Seam detail",
    "detail": "Ancient basin",
    "junction": "Interrupted rim",
    "notch": "Scarp detail",
    "crest": "Western ridge",
    "approach": "Low approach",
    "limb": "At the limb",
    "oblique": "Oblique pass",
    "raking": "Raking light",
    "distant": "At a distance",
    "albedo": "Flat albedo",
    "clay": "Clay",
    "unlit-normal": "Normals off",
    "default": "Preview default",
    "focus": "Focus framing",
}

# Coordinates in the approved 1,254 px image, measured at the illuminated limb.
REF = (603, 627, 1190)
DISK = 0.91
# Center and width of each crop in units of one disk diameter, north up.
REGIONS = [
    ("Crater and scarp", 0.063, 0.046, 0.405),
    ("Western ridge", -0.229, -0.174, 0.263),
    ("Northern plain", 0.009, -0.226, 0.264),
]


def face(size, strong=False):
    for path in ("/System/Library/Fonts/HelveticaNeue.ttc", "DejaVuSans.ttf"):
        try:
            return ImageFont.truetype(path, size, index=1 if strong and path.endswith(".ttc") else 0)
        except OSError:
            continue
    return ImageFont.load_default(size=size)


def read_json(path):
    return json.loads(path.read_text()) if path.is_file() else {}


def frames(folder):
    """Read only review shots, preserving unknown stations in alphabetical order."""
    files = {f.stem: f for f in sorted(folder.glob("*.png")) if f.is_file()}
    return {k: files[k] for k in dict.fromkeys(ORDER + list(files)) if k in files}


def name(key):
    return TITLES.get(key, key.replace("-", " ").replace("_", " ").capitalize())


def first(*paths):
    return next((p for p in paths if p is not None and p.is_file()), None)


def art_root(root):
    # A standalone build contains approved/ inside the output. In the authoring
    # tree the immutable originals and work/ live one or two levels above it.
    return next(
        (p for p in (root, root.parent, root.parent.parent) if (p / "approved/mixed.png").is_file()), root
    )


def references(root):
    home = art_root(root)
    return home / "approved/mixed.png", home / "approved/crossing-study.png"


def revisions(root, work=None):
    """Find only related authoring checkpoints, ordered by numeric pass."""
    if work is None:
        work = root.parent if re.match(r"v\d+", root.name) else root.parent / "work"
    if not work.is_dir():
        return []
    paths = []
    for child in work.iterdir():
        m = re.fullmatch(r"v(\d+)(?:[-_.]([\w.-]+))?", child.name)
        if m and (child / "blender/matched.png").is_file():
            paths.append(((int(m[1]), m[2] or ""), child))
    out = []
    for _, p in sorted(paths):
        if p.resolve() == root.resolve():
            break
        out.append(p)
    return out


def matched_box(path, region=None, target=DISK):
    """Get a normalized source crop. Only the concept needs refitting."""
    if path.name == "mixed.png":
        cx, cy, diameter = (p / 1254 for p in REF)
    else:
        cx, cy, diameter = 0.5, 0.5, DISK
    x, y, width = region if region else (0, 0, 1 / target)
    center = (cx + diameter * x, cy + diameter * y)
    half = width * diameter / 2
    return (center[0] - half, center[1] - half, center[0] + half, center[1] + half)


def panel(out, items, cols=2, side=760, aspect=1, boxes=None, *, gray=False, note=""):
    """Grid of registered crops or untrimmed frames, uniformly scaled and letterboxed.

    Each item takes a path and caption. Missing items are ignored for partial
    builds. All color comparisons use the supplied RGB without tone mapping.
    """
    cells = [
        (path, caption, boxes[i] if boxes else None)
        for i, (path, caption) in enumerate(items)
        if path and path.is_file()
    ]
    if not cells:
        return
    cols = min(cols, len(cells))
    rows = (len(cells) + cols - 1) // cols
    height = round(side / aspect)
    size = max(14, round(side * 0.037))
    margin = max(8, round(side * 0.03))
    caption_h = round(size * 2.5)
    w = cols * (side + margin) + margin
    stride = height + caption_h
    foot = round(size * 1.9) if note else 0
    h = stride * rows + margin + foot
    canvas = Image.new("RGB", (w, h), "black")
    draw = ImageDraw.Draw(canvas)
    for i, (p, label, box) in enumerate(cells):
        x = margin + (i % cols) * (side + margin)
        y = margin + (i // cols) * stride
        with Image.open(p) as im:
            # Box may be wider than the concept's margins. Crop supplies
            # black padding outside its actual field of view.
            if box:
                im = im.crop(tuple(round(v * im.size[j % 2]) for j, v in enumerate(box)))
            rgb = ImageOps.grayscale(im) if gray else im.convert("RGB")
            scaled = ImageOps.contain(rgb, (side, height), Image.Resampling.LANCZOS)
        canvas.paste(scaled, (x + (side - scaled.width) // 2, y + (height - scaled.height) // 2))
        font = face(size)
        if font.getlength(label) > side - 8:
            font = face(max(10, int((side - 8) * size / font.getlength(label))))
        draw.text(
            (x + side / 2, y + height + caption_h * 0.45), label, font=font, anchor="mm", fill="#e3d8c6"
        )
    if note:
        draw.line((margin, h - foot, w - margin, h - foot), fill="#4e463f", width=1)
        font = face(round(size * 0.75))
        if font.getlength(note) > w - 2 * margin:
            font = face(int((w - 2 * margin) * font.size / font.getlength(note)))
        draw.text((margin, h - foot / 2), note, font=font, fill="#c2bbb2", anchor="lm")
    out.parent.mkdir(parents=True, exist_ok=True)
    canvas.save(out, compress_level=3)


def disk_panel(out, items, **options):
    items = [(p, s) for p, s in items if p and p.is_file()]
    panel(out, items, boxes=[matched_box(p) for p, _ in items], **options)


def region_panel(out, items, side=480, regions=REGIONS):
    items = [(p, s) for p, s in items if p and p.is_file()]
    expanded, boxes = [], []
    for region, *rect in regions:
        for p, label in items:
            expanded.append((p, label + "   /   " + region))
            boxes.append(matched_box(p, rect))
    panel(out, expanded, len(items), side, boxes=boxes)


def compare(root, web="orrery", side=630):
    approved, _ = references(root)
    candidates = [
        (approved, "Approved   /   Mixed"),
        (root / "blender/matched.png", "Blender   /   Cycles"),
        (root / web / "matched.png", "Orrery   /   Three.js"),
    ]
    if any(p.is_file() for p, _ in candidates[1:]):
        disk_panel(root / "study.png", candidates, cols=3, side=side)
        region_panel(root / "regions.png", candidates, side=min(520, side))


def capture_info(folder):
    first, records = {}, {}
    for file in sorted(folder.glob("capture*.json"), key=lambda p: (p.name != "capture.json", p.name)):
        meta = read_json(file)
        records.update(meta.get("views", {}))
        if not first:
            first = meta
    return {**first, "views": records}


def web_width(folder):
    info = capture_info(folder)
    w = info.get("mapWidth") or info.get("mapSize")
    if isinstance(w, list):
        w = w[0]
    if isinstance(w, int):
        return f"{w // 1024}K" if w % 1024 == 0 else f"{w} px"
    code = re.search(r"(\d+)k", folder.name)
    return code[1] + "K" if code else ""


def web_name(folder):
    """Include the material size only when recorded or explicitly named."""
    light = "Startup" if folder.name == "startup" else "Warm" if "warm" in folder.name else "Orrery"
    return (light + " " + web_width(folder)).strip()


def previews(root, warm=False):
    """Available captures for c, primary variant first."""
    return [
        d
        for d in sorted(root.glob("orrery*"))
        if d.is_dir()
        and (d.name == "orrery" or d.name.startswith("orrery-"))
        and ("warm" in d.name) == warm
        and frames(d)
    ]


def companion(folder, choices):
    size = web_width(folder)
    return next((p for p in choices if size and web_width(p) == size), choices[0] if choices else None)


def startup_source(root):
    info = capture_info(root / "startup")
    hashes = info.get("startup", {}).get("sourceSha256", {})
    choices = previews(root, bool(info.get("warm")))
    if not hashes:
        return None
    return next((p for p in choices if capture_info(p).get("textureSha256") == hashes), None)


if __name__ == "__main__":
    import argparse

    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("root", type=Path)
    parser.add_argument("--orrery", default="orrery")
    opts = parser.parse_args()
    compare(opts.root.resolve(), opts.orrery)
