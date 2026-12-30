"""Inspect the reopened scarp, check the camera and Sun, ray-test deposits and rerender."""

import hashlib
import json
import sys
from math import cos, radians, sin
from pathlib import Path

import bpy
import numpy as np
from mathutils import Vector

out = Path(sys.argv[sys.argv.index("--") + 1])
source = Path(__file__).parent
sc = bpy.context.scene
info = json.loads((out / "settings.json").read_text())
report = {"sources": {}, "views": {}}
for name in ["cut.cpp", "light.py", "build.sh", "audit.py"]:
    body = bpy.data.texts[name].as_string().rstrip()
    assert body == (source / name).read_text().rstrip()
    report["sources"][name] = hashlib.sha256((source / name).read_bytes()).hexdigest()
assert not bpy.data.libraries and not any(
    pic.source == "FILE" and not pic.packed_file for pic in bpy.data.images
)
sun = bpy.data.objects["03  /  One angular diameter"]
ob = bpy.data.objects["01  /  Broken scarp"]
for name, shot in info["shots"].items():
    sc.frame_set(shot["frame"])
    light = sun.matrix_world.to_quaternion() @ Vector((0, 0, 1))
    assert (light - Vector(shot["light"])).length < 2e-5
    assert (sc.camera.location - Vector(shot["camera"])).length < 2e-5
    assert abs(sc.camera.data.ortho_scale - shot["scale"]) < 1e-6
    report["views"][name] = list(light)
sc.frame_set(1)
data = ob.data
count = len(data.vertices)
nx, ny = info["grid"]
assert nx * ny == count
co = np.empty((count, 3), dtype="f")
col = np.empty((count, 4), dtype="f")
mask = np.empty(count, dtype="f")
data.vertices.foreach_get("co", co.ravel())
data.color_attributes["Lithology"].data.foreach_get("color", col.ravel())
data.attributes["Frost"].data.foreach_get("value", mask)
key = hashlib.sha256(np.array([nx, ny], "<i4").tobytes())
key.update(np.column_stack((co, col[:, :3], mask)).astype("<f4").tobytes())
report["reopened_grid_sha256"] = key.hexdigest()
assert key.hexdigest() == info["mesh"]


def heading(az, alt):
    a, b = radians(az), radians(alt)
    return Vector((cos(b) * cos(a), cos(b) * sin(a), sin(b)))


cam = Vector((0.0, -cos(radians(29)), sin(radians(29))))
directions = [
    ("observer", cam),
    ("opening", heading(62, 5.60)),
    ("reverse", heading(242, 5.60)),
    ("higher", heading(62, 15)),
    ("upper_left", heading(61.44, 6.70)),
    ("upper", heading(62, 6.70)),
    ("upper_right", heading(62.56, 6.70)),
]
sets = {
    "all": mask > 0.20,
    "main": (mask > 0.20) & (co[:, 0] > -23),
    "near_arm": (mask > 0.20) & (co[:, 0] > -9) & (co[:, 1] < -17.5),
    "other_arm": (mask > 0.20) & (co[:, 0] > -9) & (co[:, 1] > -14.0),
}
idx = np.flatnonzero(sets["all"])
idx = idx[:: max(1, (len(idx) + 27999) // 28000)]
samples = co[idx].copy()
samples[:, 2] += 0.0002
rays = {}
for name, unit in directions:
    rays[name] = np.array(
        [ob.ray_cast(Vector(point), unit, distance=220.0)[0] for point in samples]
    )
    print("blocked", name, len(samples), int(rays[name].sum()), flush=True)
report["ray_tests"] = {}
for group, take in sets.items():
    use = take[idx]
    report["ray_tests"][group] = {
        "samples": int(use.sum()),
        "blocked": {k: int(hit[use].sum()) for k, hit in rays.items()},
    }
    report["ray_tests"][group]["changed_opening_to_high"] = int(
        np.sum(use & (rays["opening"] != rays["higher"]))
    )
report["planimetric_km2"] = float(np.sum(mask, dtype="d") * (106.0 / (nx - 1)) * (150.0 / (ny - 1)))
report["z_km"] = {
    tag: np.percentile(co[select, 2], [0, 50, 100]).tolist() for tag, select in sets.items()
}
report["pitch_km"] = list(ob["spacing_km"])
report["vertices"] = count
report["spall_pieces"] = len(bpy.data.objects["02  /  Spall"].data.vertices) // 10
(out / "geometry.json").write_text(json.dumps(report, indent=2) + "\n")
assert all(hit.all() for k, hit in rays.items() if k.startswith("upper") or k == "opening")
assert (
    0
    < report["ray_tests"]["near_arm"]["blocked"]["observer"]
    < report["ray_tests"]["near_arm"]["samples"]
)
sc.render.filepath = str(out / "reopened.png")
bpy.ops.render.render(write_still=True)
