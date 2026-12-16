"""Unretouched review boards from the approved images, Cycles and WebGL."""

import argparse
from pathlib import Path

from sheets import panel

parser = argparse.ArgumentParser(description=__doc__)
parser.add_argument("folder", type=Path)
project = parser.parse_args().folder.resolve()
out = project / "review"
out.mkdir(exist_ok=True)
cycles = project / "blender"
stock = project / "orrery"
draft = project / "orrery-4k"
a3 = project / "approved"
panel(
    out / "matched.png",
    [
        (a3 / "A3-flooded-basin.png", "A3    /    Approved concept"),
        (cycles / "matched.png", "TRAPPIST-1 b    /    Blender Cycles"),
    ],
    side=1220,
)
panel(
    out / "breach.png",
    [
        (a3 / "A3-breach-study.png", "A3    /    Regional study"),
        (cycles / "breach.png", "Blender    /    Southwest breach"),
    ],
    side=1250,
    aspect=1.5,
)
panel(
    out / "lighting.png",
    [
        (cycles / (name + ".png"), title)
        for name, title in [
            ("full", "Full light"),
            ("quarter", "Quarter phase"),
            ("reverse", "Light from the west"),
            ("far", "Opposite hemisphere"),
        ]
    ],
    cols=4,
    side=825,
)
panel(
    out / "close.png",
    [(cycles / "approach.png", "Along the rim"), (cycles / "breach.png", "Through the breach")],
    side=1200,
    aspect=1.5,
)
panel(
    out / "terrain.png",
    [
        (cycles / (name + ".png"), title)
        for name, title in [
            ("crest", "Northeastern rim"),
            ("fracture", "Buried crater"),
            ("highlands", "Ancient uplands"),
        ]
    ],
    cols=3,
    side=905,
)
panel(
    out / "runtime.png",
    [
        (stock / "matched.png", "Orrery    /    8K, matched"),
        (stock / "far.png", "Orrery    /    Opposite hemisphere"),
        (stock / "detail.png", "Orrery    /    Basin interior"),
    ],
    cols=3,
    side=850,
)
panel(
    out / "materials.png",
    [
        (cycles / "clay.png", "Displaced clay"),
        (cycles / "albedo.png", "Unlit rock color"),
        (cycles / "matched.png", "Cycles beauty"),
    ],
    cols=3,
    side=880,
)
panel(
    out / "resolution.png",
    [
        (f / (k + ".png"), label + "    /    " + k.title())
        for k in ("matched", "detail", "breach")
        for f, label in ((draft, "Orrery 4K"), (stock, "Orrery 8K"))
    ],
    cols=2,
    side=780,
)
