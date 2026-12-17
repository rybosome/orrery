"""Quick comparisons after each Cycles and Three.js pass of The Crossing."""

import argparse
from pathlib import Path

from sheets import (
    art_root,
    compare,
    disk_panel,
    first,
    frames,
    name,
    panel,
    previews,
    references,
    revisions,
)


def build(root, web="orrery", previous=None, side=420):
    candidates = [root / "blender", root / web, *previews(root), *previews(root, True), root / "startup"]
    for folder in dict.fromkeys(candidates):
        files = [(p, name(k)) for k, p in frames(folder).items()]
        if files:
            panel(root / (folder.name + "-contact.png"), files, 4, side=side)
    compare(root, web, side=round(side * 1.55))
    reference, region = references(root)
    stages = revisions(root)
    if previous is None and stages:
        previous = stages[-1]
    prior = previous / "blender/matched.png" if previous else None
    current = root / "blender/matched.png"
    now = root.name
    if current.is_file():
        disk_panel(
            root / "progress.png",
            [
                (reference, "Approved    /    Mixed"),
                (prior, "Previous    /    " + previous.name if previous else ""),
                (current, "Cycles    /    " + now),
                (root / web / "matched.png", "Three.js    /    " + now),
            ],
            cols=2,
            side=round(side * 1.65),
        )
    junction = root / "blender/junction.png"
    if junction.is_file():
        photos = "00-research/analogues/PIA10177.jpg"
        mercury = first(*(p / photos for p in (art_root(root), root.parent, root.parent.parent)))
        parts = [
            (region, "Regional study"),
            (
                previous / "blender/junction.png" if previous else None,
                "Cycles    /    " + previous.name if previous else "",
            ),
            (junction, "Cycles    /    " + now),
            (root / web / "junction.png", "Three.js    /    " + now),
            (mercury, "Mercury    /    MESSENGER    ·    PIA10177"),
        ]
        count = sum(1 for p, _ in parts if p and p.is_file())
        note = "Independent framing and illumination."
        if mercury:
            note += (
                "    Mercury photograph    /    NASA, Johns Hopkins University Applied Physics"
                " Laboratory, Carnegie Institution of Washington"
            )
        panel(
            root / "reference.png",
            parts,
            3 if count > 4 else 2,
            side=round(side * 1.46),
            aspect=1.25,
            note=note,
        )


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("root", type=Path)
    parser.add_argument("--orrery", default="orrery", help="Primary preview folder within the pass")
    parser.add_argument("--previous", type=Path, help="Previous best pass, defaults to the preceding vNN")
    parser.add_argument("--side", type=int, default=420, help="Width of one thumbnail")
    args = parser.parse_args()
    if not args.root.is_dir():
        parser.error("Choose an existing pass directory")
    build(args.root.resolve(), args.orrery, args.previous, args.side)
