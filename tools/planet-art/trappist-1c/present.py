"""Assemble the portable review from unchanged frames and approved artwork.

Use RESUME=1 STAGES=review with rebuild.sh to refresh the boards.
The dedicated build may already contain approved/ and review/checkpoints/.
A standalone build can omit history or supply it with --work and --passes.
"""

import argparse
import re
from pathlib import Path
from shutil import copy2

import atlas
import contact
import gallery
from sheets import (
    companion,
    disk_panel,
    name,
    panel,
    previews,
    references,
    revisions,
    startup_source,
    web_name,
)


def approval(root, approved=None):
    if approved is None:
        approved = references(root)[0].parent
    for filename in ("mixed.png", "crossing-study.png"):
        target = root / "approved" / filename
        source = approved / filename
        if target.exists() or not source.is_file():
            continue
        target.parent.mkdir(exist_ok=True)
        copy2(source, target)


def select_passes(root, work, passes):
    if passes == "none":
        return []
    if passes:
        work = work or root.parent / "work"
        paths = []
        for key in passes.split(","):
            if not re.fullmatch(r"v\d+[\w.-]*", key):
                raise ValueError(f"Invalid pass name {key}")
            folder = work / key
            if not (folder / "blender/matched.png").is_file():
                raise FileNotFoundError(f"Missing matched render in {folder}")
            paths.append(folder)
        return paths
    if work is None and not re.match(r"v\d+", root.name) and root.name != "production":
        return []
    paths = revisions(root, work)
    if len(paths) <= 5:
        return paths
    return [paths[round(i * (len(paths) - 1) / 4)] for i in range(5)]


def checkpoints(root, stages):
    dest = root / "review/checkpoints"
    if stages:
        dest.mkdir(parents=True, exist_ok=True)
        for folder in stages:
            for source in ("blender", "orrery"):
                for key in ("matched", "junction", "notch"):
                    f = folder / source / (key + ".png")
                    if f.is_file():
                        copy2(f, dest / f"{folder.name}-{source}-{key}.png")
        # Write an explicit selection so earlier ad hoc tests in the same
        # folder cannot enter the final sequence.
        (dest / "selection.txt").write_text("".join(p.name + "\n" for p in stages))
    if not (dest / "selection.txt").is_file():
        return
    ids = (dest / "selection.txt").read_text().splitlines()
    for key, source, file in [
        ("matched", "blender", "iterations"),
        ("junction", "blender", "margin"),
        ("matched", "orrery", "web-iterations"),
    ]:
        items = [(dest / f"{label}-{source}-{key}.png", label) for label in ids]
        items = [(p, t) for p, t in items if p.is_file()]
        f = root / source / (key + ".png")
        if not items or not f.is_file():
            continue
        items.append((f, root.name.capitalize()))
        panel(
            root / "review" / (file + ".png"),
            items,
            cols=3 if len(items) in (3, 5, 6) else 2,
            side=760,
            aspect=1 if key == "matched" else 1.5,
        )


def distance(root, primary):
    concept, _ = references(root)
    if not concept.is_file():
        return
    from sheets import matched_box

    targets = [(concept, "Approved", matched_box(concept, target=0.75))]
    for d, title in [
        ("blender", "Cycles"),
        (primary, web_name(root / primary)),
        ("orrery-warm", "Warm light"),
        ("b-orrery", "b   /   Three.js"),
    ]:
        far = root / d / "distant.png"
        normal = root / d / "matched.png"
        if far.is_file():
            # The cameras frame the distant disk at 18 percent. Crop only the
            # surrounding space, retaining a 150 px disk in each 200 px cell.
            targets.append((far, title, (0.38, 0.38, 0.62, 0.62)))
        elif normal.is_file():
            targets.append((normal, title, matched_box(normal, target=0.75)))
    if len(targets) <= 1:
        return
    items = [(p, s) for p, s, _ in targets]
    boxes = [b for _, _, b in targets]
    for gray, file in [(False, "distance"), (True, "grayscale")]:
        panel(root / "review" / (file + ".png"), items, cols=len(items), side=200, boxes=boxes, gray=gray)


def boards(root, primary):
    out = root / "review"
    cy, web = root / "blender", root / primary
    warm, small = root / "orrery-warm", root / "orrery-4k"
    concept, study = references(root)

    def shot(folder, key):
        return folder / (key + ".png")

    def plate(file, items, cols=2, size=850, aspect=1):
        if sum(bool(p and p.is_file()) for p, _ in items) > 1:
            panel(out / f"{file}.png", items, cols=cols, side=size, aspect=aspect)

    def group(file, folder, keys, cols, size=815, aspect=1):
        plate(file, [(shot(folder, key), name(key)) for key in keys.split()], cols, size, aspect)

    if concept.is_file() and shot(cy, "matched").is_file():
        disk_panel(
            out / "matched.png",
            [(concept, "Approved   /   The Crossing"), (shot(cy, "matched"), "Blender   /   Cycles")],
            side=1300,
        )
    if study.is_file() and shot(cy, "junction").is_file():
        panel(
            out / "junction.png",
            [(study, "Illustrative study"), (shot(cy, "junction"), "Blender   /   Interrupted rim")],
            side=1250,
            aspect=1.5,
            note="The regional illustration and the model have independent scales and terrain.",
        )
    plate(
        "scene-pair",
        [
            (shot(root / "b-scene-4k", "matched"), "b   /   The Drowned Ring     ·     4K"),
            (shot(warm, "matched"), "c   /   The Crossing     ·     4K"),
        ],
        size=1110,
    )
    relief = [
        (shot(root / d, k), f"{name(k)}   /   {label}")
        for k in ("matched", "detail", "junction", "approach")
        for d, label in [("scale-1", "1×"), ("scale-3.5", "3.5×")]
    ]
    if all(p.is_file() for p, _ in relief):
        plate("scale", relief, size=845)
    first = root / "review/checkpoints/v07-blender-notch.png"
    if first.exists():
        plate(
            "nested",
            [(first, "317 m per sample"), (shot(cy, "notch"), "73 m per sample")],
            size=1080,
            aspect=1.5,
        )
    group("lighting", cy, "full quarter grazing reverse", 2, 990)
    group("hemispheres", cy, "matched east far west", 2, 970)
    group("close", cy, "junction approach notch limb", 2, 1030, 1.5)
    group("terrain", cy, "detail crest oblique raking", 2, 920)
    group("materials", cy, "clay albedo matched", 3)
    group("runtime", web, "matched far detail", 3)
    group("warm", warm, "matched focus far", 3)
    group("warm-lighting", warm, "full quarter grazing reverse", 2)
    loaded = startup_source(root)
    if loaded:
        items = [
            (shot(d, k), web_name(d) + "   /   " + name(k))
            for k in ("matched", "distant", "focus")
            for d in (root / "startup", loaded)
        ]
        plate("startup", items, size=755)
    paired_light = companion(web, previews(root, True)) or warm
    neutral = companion(paired_light, previews(root)) or web
    for folder, other, label, key in [
        (cy, web, "Cycles", "renderers"),
        (small, web, web_name(small), "resolution"),
        (neutral, paired_light, web_name(neutral), "environment"),
    ]:
        if folder == other:
            continue
        items = []
        for view in ("matched", "detail", "junction", "crest", "notch"):
            left, right = shot(folder, view), shot(other, view)
            if left.is_file() and right.is_file():
                items.extend(
                    [
                        (left, f"{label}   /   {name(view)}"),
                        (right, f"{web_name(other)}   /   {name(view)}"),
                    ]
                )
        plate(key, items, size=780)
    for d1, d2, file in [
        ("b-orrery", primary, "siblings"),
        ("b-blender", "blender", "siblings-cycles"),
        ("b-orrery-warm", "orrery-warm", "siblings-warm"),
    ]:
        left, right = root / d1, root / d2
        if d2 != "blender":
            choices = [p for p in previews(root, "warm" in d2) if shot(p, "matched").exists()]
            right = companion(left, choices) or right
        if not (shot(left, "matched").exists() and shot(right, "matched").exists()):
            continue
        l1, l2 = ("Cycles", "Cycles") if d2 == "blender" else (web_name(left), web_name(right))
        plate(
            file,
            [
                (shot(left, "matched"), "b    /    The Drowned Ring    ·    " + l1),
                (shot(right, "matched"), "c    /    The Crossing    ·    " + l2),
            ],
            size=1080,
        )
    items = []
    for d, label in [(cy, "Cycles"), (web, web_name(web)), (warm, web_name(warm))]:
        if all(shot(d, key).is_file() for key in ("north", "south")):
            items.extend([(shot(d, k), label + "   /   " + name(k)) for k in ("north", "south")])
    plate("poles", items, size=820)
    plate(
        "seam",
        [
            (shot(cy, "seam"), "Cycles   /   Seam"),
            (shot(web, "seam-detail"), web_name(web) + "   /   Seam"),
            (shot(warm, "seam-detail"), web_name(warm) + "   /   Seam"),
        ],
        cols=3,
    )
    distance(root, primary)


def masks(root):
    src = root / "maps"
    items = [
        (src / (key + ".png"), key.capitalize())
        for key in ("crust", "mantle", "thrust", "talus", "relic", "young", "ejecta", "minerals")
    ]
    if not all(p.is_file() for p, _ in items):
        return
    panel(
        root / "review/masks.png",
        items,
        cols=2,
        side=1030,
        aspect=2,
        note="Continuous weights sampled on the sphere. Brighter pixels indicate greater contributions.",
    )


def build(root, primary="orrery", approved=None, work=None, passes=None):
    (root / "review").mkdir(exist_ok=True)
    if not (root / primary / "matched.png").exists():
        for alternative in ("orrery-8k", "orrery-4k", "orrery-warm"):
            if (root / alternative / "matched.png").exists():
                primary = alternative
                break
    approval(root, approved)
    stages = select_passes(root, work, passes)
    contact.build(root, primary, stages[-1] if stages else None)
    checkpoints(root, stages)
    boards(root, primary)
    atlas.build(root)
    masks(root)
    gallery.build(root)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("root", type=Path)
    parser.add_argument("--orrery", default="orrery", help="Main Three.js folder within the build")
    parser.add_argument("--approved", type=Path, help="Location of mixed.png and crossing-study.png")
    parser.add_argument("--work", type=Path, help="Work folder containing the history of this build")
    parser.add_argument("--passes", help="Comma-separated vNN checkpoint folders, or none")
    args = parser.parse_args()
    build(args.root.resolve(), args.orrery, args.approved, args.work, args.passes)
