"""Inspect and render the saved scene without executing its embedded scripts."""

import hashlib
import json
import math
import sys
from pathlib import Path

import bpy

if not bpy.app.background:
    raise RuntimeError("This audit requires its own background process")
root = Path(bpy.data.filepath).resolve().parent
out = Path(sys.argv[sys.argv.index("--") + 1]).resolve()
out.mkdir(parents=True, exist_ok=True)
scene = bpy.context.scene
meta = json.loads(scene["station_metadata"])
assert scene.render.engine == "CYCLES" and scene.frame_current == 1
assert scene.camera.name.endswith("matched") and scene.cycles.samples == meta["samples"]
assert scene.render.resolution_x == scene.render.resolution_y == meta["width"]
assert len(scene.timeline_markers) == sum(o.type == "CAMERA" for o in scene.objects)
assert not bpy.data.libraries
assert meta["packed"] and scene["packed_channels"] == 4 * (1 + len(meta["surveys"]))
control_count = sum(o.type == "CURVE" for o in scene.objects)
assert control_count == scene["control_count"]
assert all(o.hide_render for o in scene.objects if o.type == "CURVE")
mats = [o.material_slots[0].material for o in scene.objects if o.type == "MESH"]
assert len(set(mats)) == len(mats)
assert [o["radius_km"] for o in scene.objects if o.type == "MESH"] == [6664.0]
assert len(scene.timeline_markers) == len(meta["stations"])
assert {"Review   /   Clay and true relief", "Review   /   Unlit albedo"}.issubset(
    {m.name for m in bpy.data.materials}
)
[sun] = [o for o in scene.objects if o.type == "LIGHT"]
assert abs(math.degrees(sun.data.angle) - 1.65266) < 0.001
assert abs(math.degrees(scene.camera.location.angle(sun.location)) - 52) < 0.001
for name, s in meta["stations"].items():
    scene.frame_set(s["frame"])
    assert scene.camera.name.endswith(name)
    cos = math.cos(math.radians(s["sunLat"]))
    star = [
        cos * math.cos(math.radians(s["sunLon"])),
        cos * math.sin(math.radians(s["sunLon"])),
        math.sin(math.radians(s["sunLat"])),
    ]
    assert math.dist(star, sun.location.normalized()) < 2e-6, name
    assert math.dist(scene.camera.location, s["location"]) < 1e-4, name
    expected = 18.0 / (s["aspect"] * math.tan(math.radians(s["fov"] / 2)))
    assert abs(scene.camera.data.lens - expected) < 1e-4
scene.frame_set(1)
assert scene.camera.name.endswith("matched")
# Exercise elevation and tangent gain in the reopened scene. No changes are saved.
globe = next(o for o in scene.objects if o.type == "MESH")
tree = mats[0].node_tree
disp = next(n for n in tree.nodes if n.type == "DISPLACEMENT").inputs["Scale"]
slope = next(n for n in tree.nodes if "Slope scale" in n.inputs).inputs["Slope scale"]
assert abs(globe["height_gain"] - meta["relief"]) < 1e-6
for gain in (3.125, meta["relief"]):
    globe["height_gain"] = gain
    globe.update_tag()
    scene.frame_set(1)
    assert abs(disp.default_value - 10 / 6664 * 4.096 * gain) < 1e-6, disp.default_value
    assert abs(slope.default_value - gain / meta["normal_source"]) < 1e-6, slope.default_value
files = [i for i in bpy.data.images if i.source == "FILE"]
assert len(files) == scene["packed_channels"]
images = {}
for im in files:
    assert im.colorspace_settings.name == ("sRGB" if im.name.endswith("Albedo") else "Non-Color")
    assert im.size[0] > 0 and im.size[1] > 0
    linked = Path(bpy.path.abspath(im.filepath))
    packed = im.packed_file
    if meta["packed"]:
        assert packed and packed.size
    if not packed:
        assert linked.exists()
    digest = hashlib.sha256(packed.data if packed else linked.read_bytes()).hexdigest()
    if packed and linked.exists():
        assert hashlib.sha256(linked.read_bytes()).hexdigest() == digest
    images[im.name] = {
        "width": im.size[0],
        "height": im.size[1],
        "packed_bytes": packed.size if packed else None,
        "sha256": digest,
    }
if control_count:
    sys.dont_write_bytecode = True
    sys.path.insert(0, str(Path(__file__).resolve().parent))
    import guides

    assert (
        bpy.data.texts["04  /  Export ice controls.py"].as_string().strip()
        == Path(guides.__file__).read_text().strip()
    )
    export = out / "roundtrip.json"
    guides.export(export)
    text = bpy.data.texts[guides.LABEL].as_string()
    assert json.loads(export.read_text()) == json.loads(text)
if scene.cycles.device == "GPU":
    preferences = bpy.context.preferences.addons["cycles"].preferences
    preferences.compute_device_type = "METAL"
    preferences.refresh_devices()
    assert any(d.type == "METAL" for d in preferences.devices)
    for d in preferences.devices:
        d.use = d.type == "METAL"
record = {
    "blender": bpy.app.version_string,
    "source": root.name,
    "images": images,
    "curves": control_count,
    "cameras": len(scene.timeline_markers),
    "device": scene.cycles.device,
    "frame": scene.frame_current,
    "width": scene.render.resolution_x,
    "samples": scene.cycles.samples,
    "camera": scene.camera.name,
    "materials": [m.name for m in mats],
    "renderer": scene.render.engine,
    "packed": meta["packed"],
    "relief_control": globe["height_gain"],
    "elevation_scale": disp.default_value,
    "normal_scale": slope.default_value,
}
print("Validated", len(images), "textures,", control_count, "curves", flush=True)
scene.render.filepath = str(out / "reopened.png")
assert "FINISHED" in bpy.ops.render.render(write_still=True)


def digest(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


record.update(saved=digest(root / "matched.png"), reopened=digest(out / "reopened.png"))
(out / "reopen.json").write_text(json.dumps(record, indent=2) + "\n")
