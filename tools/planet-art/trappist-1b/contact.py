import argparse
from pathlib import Path

from sheets import panel

p = argparse.ArgumentParser()
p.add_argument("root", type=Path)
p.add_argument("--orrery", default="orrery")
a = p.parse_args()
for folder, shots in [
    (
        "blender",
        "matched full quarter grazing far north south clay albedo distant detail reverse east west crest highlands rays vents fracture",
    ),
    (
        a.orrery,
        "matched default full quarter grazing far north south seam seam-detail distant detail breach east west unlit-normal",
    ),
]:
    files = [
        (a.root / folder / (f + ".png"), f.replace("-", " ").title())
        for f in shots.split()
        if (a.root / folder / (f + ".png")).is_file()
    ]
    if files:
        panel(a.root / (folder + "-contact.png"), files, 4, side=510)
