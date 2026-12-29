"""Check the saved pressure ridge and its three camera stations in a clean process."""

import json
import math
import os
import sys
from pathlib import Path

import bpy
import numpy as np
from mathutils import Vector

root = Path(sys.argv[sys.argv.index("--") + 1])
assert root.joinpath("Pressure-ridge.blend").samefile(bpy.data.filepath)
sc = bpy.context.scene
settings = json.loads((root / "settings.json").read_text())
assert len(bpy.data.libraries) == 0
assert not [m for m in bpy.data.images if m.source == "FILE" and not m.packed_file and m.filepath]
assert sc.frame_current == 1
assert [sc.render.resolution_x, sc.render.resolution_y] == settings["size"]
assert sum(len(m.polygons) for m in bpy.data.meshes) == settings["faces"]
assert sum(len(m.vertices) for m in bpy.data.meshes) == settings["vertices"]
assert sc.render.engine == "CYCLES" and sc.cycles.samples == settings["samples"]
sun = next(o for o in sc.objects if o.type == "LIGHT" and o.data.type == "SUN")


def view_width(y):
    pos = sc.camera.location
    frame = sc.camera.data.view_frame(scene=sc)
    x = max(p.x for p in frame)
    z = frame[0].z
    dy = max(p.y for p in frame)
    vec = sc.camera.matrix_world.to_quaternion() @ Vector((x, y * dy, z))
    return -2 * x * pos.z / vec.z


lights = {}
for name, pose in settings["views"].items():
    sc.frame_set(pose["frame"])
    bpy.context.view_layer.update()
    assert (sc.camera.location - Vector(pose["origin"])).length < 0.001
    light = sun.matrix_world.to_quaternion() @ Vector((0, 0, 1))
    assert (light - Vector(pose["sun"])).length < 0.00001
    lights[name] = list(light)
    if name == "matched":
        widths = [view_width(i) for i in (-1, 0, 1)]
assert 181.98 < widths[1] < 182.02
assert np.allclose(lights["matched"][:2], -np.array(lights["reverse"][:2]), atol=1e-5)
sc.frame_set(1)
bpy.context.view_layer.update()
assert len([o for o in sc.objects if o.type == "CAMERA"]) == 2
count = sum(o.get("Plate and chip count", 0) for o in sc.objects)
assert count > 5000
bounds = []
for obj in sc.objects:
    if obj.type != "MESH":
        continue
    assert "Frost" in obj.data.color_attributes
    bounds.append(max(x[2] for x in obj.bound_box))
assert max(bounds) < 6.1
# Probe the entire visible cut from the intact pack over the pressure ridge and into young ice.
graph = bpy.context.evaluated_depsgraph_get()


def cast(x, y):
    hit, point, _normal, _index, _obj, _mat = sc.ray_cast(
        graph, Vector((x, y, 20)), Vector((0, 0, -1)), distance=30
    )
    assert hit
    return point.z


def foot(x):
    return (
        4.0
        + x * 0.188
        + 0.74 * math.sin(0.088 * x)
        + 0.27 * math.sin(0.233 * x + 0.85)
        + 0.164 * math.sin(0.51 * x + 5)
        + 0.121 * math.sin(1.27 * x + 1.54)
        + 0.061 * math.sin(2.13 * x)
        + 0.024 * math.sin(4.9 * x)
    )


points = np.linspace(-81, 125, 1031)
cut = np.array([[cast(float(x), foot(x) + offset) for x in points] for offset in [-1.0, 0, 1.0]])
assert cut.shape == (3, len(points))
assert np.quantile(cut[1], 0.95) < -1.1
assert np.min(cut[0]) > -0.3 and np.min(cut[2]) > -0.3
clearance = np.minimum(cut[0], cut[2]) - cut[1]
assert clearance.min() > 1.0


def image(path):
    im = bpy.data.images.load(str(path), check_existing=False)
    assert list(im.size) == settings["size"]
    pix = np.empty(im.size[0] * im.size[1] * 4, dtype=np.float32)
    im.pixels.foreach_get(pix)
    bpy.data.images.remove(im)
    return pix.reshape(-1, 4)[:, :3]


def imgstats(im):
    return {
        "linear_rgb_mean": im.mean(axis=0, dtype=np.float64).tolist(),
        "clip_fraction": float((im >= 0.9999).mean()),
    }


images = {key: imgstats(image(root / (key + ".png"))) for key in settings["views"]}
report = {
    "blender": bpy.app.version_string,
    "objects": len(sc.objects),
    "meshes": len(bpy.data.meshes),
    "settings": settings,
    "width_m_near_center_far": widths,
    "light_directions": lights,
    "highest_vertex_m": max(bounds),
    "plate_and_chip_count": count,
    "span_probed_m": [float(points[0]), float(points[-1])],
    "split_center_probes": len(points),
    "clear_below_datum_by_1m": int((cut[1] < -1.0).sum()),
    "clear_below_nearer_lip_by_1m": int((clearance > 1.0).sum()),
    "minimum_clearance_to_lip_m": float(clearance.min()),
    "split_lip_ranges_m": [[float(a.min()), float(a.max())] for a in [cut[0], cut[2]]],
    "images": images,
}
print("Reopen geometry checks", report, flush=True)
(root / "validation.json").write_text(json.dumps(report, indent=2) + "\n")
if os.environ.get("RERENDER", "1") == "1":
    sc.render.filepath = str(root / "reopened.png")
    bpy.ops.render.render(write_still=True)
if (root / "reopened.png").exists():
    check = np.abs(image(root / "reopened.png") - image(root / "matched.png"))
    report["reopen_absolute_linear_difference"] = {
        "maximum": float(check.max()),
        "mean": float(check.mean()),
        "changed_channels": int(np.count_nonzero(check)),
    }
    (root / "validation.json").write_text(json.dumps(report, indent=2) + "\n")
    print("Reopen image check", report["reopen_absolute_linear_difference"], flush=True)
    assert np.mean(check) < 0.0005
if os.environ.get("FRESH"):
    trial = Path(os.environ["FRESH"])
    assert json.loads((trial / "settings.json").read_text()) == settings
    check = np.abs(image(trial / "matched.png") - image(root / "matched.png"))
    report["rebuild_absolute_linear_difference"] = {
        "maximum": float(check.max()),
        "mean": float(check.mean()),
        "changed_channels": int(np.count_nonzero(check)),
    }
    (root / "validation.json").write_text(json.dumps(report, indent=2) + "\n")
    print("Fresh build image check", report["rebuild_absolute_linear_difference"], flush=True)
    assert np.mean(check) < 0.0005
