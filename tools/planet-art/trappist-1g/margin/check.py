"""Reopen a sealed scene, test its geometry and illuminate it again from frame 1."""

import json
import sys
from math import cos, radians, sin
from pathlib import Path

import bpy
from mathutils import Vector

out = Path(sys.argv[sys.argv.index("--") + 1])
src = Path(__file__).parent
sc = bpy.context.scene
settings = json.loads((out / "settings.json").read_text())
assert sc.render.engine == "CYCLES"
assert sc.cycles.samples == settings["samples"]
assert sc.render.resolution_x == settings["width"]
assert not [im for im in bpy.data.images if im.source == "FILE" and not im.packed_file]
assert not any(bpy.data.libraries)
for name in ("build.sh", "sculpt.py", "contact.cpp"):
    assert bpy.data.texts[name].as_string().strip() == (src / name).read_text().strip()
for name, stats in settings["objects"].items():
    obj = sc.objects[name]
    assert len(obj.data.vertices) == stats["vertex_count"]
    assert len(obj.data.polygons) == stats["quad_count"]
    assert len(obj.data.color_attributes["Substrate"].data) == len(obj.data.vertices)
ice, bed = [sc.objects[name] for name in settings["objects"]]
assert len(ice.data.attributes["Fabric"].data) == len(ice.data.vertices)
assert len(sc.objects["Scree   /   Basal debris"].data.vertices) == 10 * settings["pieces"]
sun = next(o for o in sc.objects if o.type == "LIGHT")
assert abs(sun.data.angle - radians(1.362017)) < 1e-6
for name, pose in settings["views"].items():
    sc.frame_set(pose["frame"])
    assert (sc.camera.location - Vector(pose["camera"])).length < 1e-4
    assert (sun.rotation_euler.to_matrix() @ Vector((0, 0, 1)) - Vector(pose["sun"])).length < 1e-5
sc.frame_set(1)
assert abs(sc.camera.data.lens - 196.0 * 36.0 / 32.0) < 0.0001
if settings["device"] == "METAL":
    p = bpy.context.preferences.addons["cycles"].preferences
    p.compute_device_type = "METAL"
    p.refresh_devices()
    assert any(d.type == "METAL" for d in p.devices)
    for d in p.devices:
        d.use = d.type == "METAL"
    sc.cycles.device = "GPU"


def unproject(u, v):
    pitch = radians(28.0)
    r = (512.0 - v) * 32 / 1536 / sin(pitch)
    k = 1.0 / (1.0 - r * cos(pitch) / 196)
    return Vector(((u - 768.0) * 32 / 1536 * k, r * k, 5.0))


# Sample 160 columns by 80 rows on the footprint, excluding inset border.
# Cast from the ice to the centre of the sun. Compare after reversing the light.
shadowed = lit = emerged = reverse = changed = 0
longest = 0.0
v0, v1 = Vector(settings["views"]["matched"]["sun"]), Vector(settings["views"]["reverse"]["sun"])
for row in range(80):
    for col in range(160):
        start = unproject(89 + col * 8.5, 44 + row * 11)
        a, p, _, _ = ice.ray_cast(start, (0, 0, -1))
        b, q, _, _ = bed.ray_cast(start, (0, 0, -1))
        assert a
        if b and q.z > p.z:
            emerged += 1
            continue
        hit, where, _, _ = bed.ray_cast(p, v0)
        turned = bed.ray_cast(p, v1)[0]
        changed += int(hit != turned)
        if hit:
            shadowed += 1
            longest = max(longest, (where - p).length)
        else:
            lit += 1
        if turned:
            reverse += 1
assert emerged > 1500 and lit > 1500 and changed > 250 and longest > 5
diagnostics = {
    "version": bpy.app.version_string,
    "embedded_sources": 3,
    "external_images": 0,
    "checked_views": len(settings["views"]),
    "vertical_rays": 160 * 80,
    "emerged": emerged,
    "ice_unblocked": lit,
    "ice_shadowed_by_bed": shadowed,
    "ice_shadowed_after_reversal": reverse,
    "changed_shadow_state": changed,
    "longest_ray_to_first_obstruction_km": longest,
    "maximum_vertex_z_km": bed["max_z_km"],
    "last_spur_grazing_width_km": 32.0,
}
(out / "geometry.json").write_text(json.dumps(diagnostics, indent=2) + "\n")
print(diagnostics, flush=True)
sc.render.filepath = str(out / "reopened.png")
bpy.ops.render.render(write_still=True)
