"""Build and optionally render the studio. Run in a clean Blender process via rebuild.py."""

import sys
from pathlib import Path

import bpy

sys.dont_write_bytecode = True
sys.path.insert(0, str(Path(__file__).resolve().parent))

from materials import atmosphere, globe, sheet  # noqa: E402
from scene import HERE, bodies, cameras, house, render, rig, save  # noqa: E402

# Persistent Cycles data can carry sampling state from the 128-sample
# thumbnails into later 32-sample cameras. Preserve the actual v06 batch
# order independently of the timeline order used for interactive review.
RENDER_ORDER = [
    "focus",
    "unlit",
    "lit",
    "nac",
    "registered",
    "north",
    "brow",
    "threads",
    "crescent",
    "farewell",
    "pole",
    "clouds",
    "distant",
    "night",
    "ansa",
    "edge",
    "full",
    "thin",
    "sliver",
    "quarter",
    "glance",
    "thumbnail",
    "threads-wide",
    "encke",
    "above",
    "below",
    "side",
    "dec-south",
    "equinox",
    "dec-north",
    "south",
    "seam",
    "alternate",
    "threads-b",
    "threads-c",
    "threads-clear",
    "PIA07559",
    "PIA12590",
]


def build(benchmark, fields, rings, out, names):
    if not bpy.app.background:
        raise RuntimeError("Run in a clean background process")
    if (out / "Saturn.blend").exists():
        raise FileExistsError(out / "Saturn.blend")
    stations = cameras(benchmark)
    if names == ["all"]:
        if len(RENDER_ORDER) != len(stations) or set(RENDER_ORDER) != stations.keys():
            raise ValueError("Update the render order for this register")
        names = RENDER_ORDER
    if set(names) - stations.keys():
        raise ValueError(f"Unknown station. Choose from {list(stations)}")
    sc = house(stations)
    sun = rig(sc, stations)
    ob, ring = bodies(sc, 1024)
    globe(ob, sun, fields / "master")
    sheet(ring, sun, rings / "master/fields.npz")
    atmosphere(ob, sun)
    ob.data.materials[0].diffuse_color = (0.75, 0.62, 0.40, 1)
    ring.data.materials[0].diffuse_color = (0.38, 0.34, 0.29, 0.65)
    controls = HERE.parent / "fields"
    for file in (
        controls / "controls.json",
        controls / "palette.json",
        rings / "report.json",
    ):
        bpy.data.texts.new(file.name).write(file.read_text())
    sc["Field version"] = sc["Ring version"] = "v03"
    save(out, stations)
    render(out, names)


if __name__ == "__main__":
    args = sys.argv[sys.argv.index("--") + 1 :]
    build(*(Path(arg) for arg in args[:4]), args[4:])
