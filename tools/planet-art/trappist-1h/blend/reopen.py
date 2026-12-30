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
[landscape] = [s for s in bpy.data.scenes if s != scene]
assert landscape.camera.name.endswith("window")
assert landscape.frame_current == meta["stations"]["window"]["frame"]
assert set(scene.objects) == set(landscape.objects)
assert landscape.render.resolution_x == meta["wide_width"]
assert landscape.render.resolution_y == round(meta["wide_width"] / 1.5)
assert meta["packed"] and scene["packed_channels"] == 4 * (1 + len(meta["surveys"]))
control_count = sum(o.type == "CURVE" for o in scene.objects)
assert control_count == scene["control_count"]
assert all(o.hide_render for o in scene.objects if o.type == "CURVE")
mats = [o.material_slots[0].material for o in scene.objects if o.type == "MESH"]
assert len(set(mats)) == len(mats)
assert [o["radius_km"] for o in scene.objects if o.type == "MESH"] == [4817.0]
assert len(scene.timeline_markers) == len(meta["stations"])
assert set(("Review   /   Clay and true relief", "Review   /   Unlit albedo")).issubset(
    {m.name for m in bpy.data.materials}
)
[sun] = [o for o in scene.objects if o.type == "LIGHT"]
assert abs(math.degrees(sun.data.angle) - 1.026524) < 0.001
assert abs(math.degrees(scene.camera.location.angle(sun.location)) - 52) < 0.001


# Project 25 known M1d rays into Blender's actual shifted camera matrix,
# independent of numeric relief or interpolation. Resolution in source pixels.
def check_window(camera):
    from mathutils import Vector

    matrix = (
        camera.calc_matrix_camera(
            bpy.context.evaluated_depsgraph_get(), x=114, y=76, scale_x=1.0, scale_y=1.0
        )
        @ camera.matrix_world.inverted()
    )
    q = 4.3
    k = math.sqrt(q * q - 1)
    angle = math.radians(-52.32373589)
    c, s = math.cos(angle), math.sin(angle)
    entries = []
    for u in (0, 25, 57, 89, 114):
        for v in (0, 17, 38, 59, 76):
            a, b = (u + 211 - 627.394) / 570.389, (628.197 - v - 587) / 570.389
            t = (q - math.sqrt(1 - a * a - b * b)) / (1 + (a * a + b * b) / (k * k))
            x, y, z = q - t, a * t / k, b * t / k
            vec = matrix @ Vector((10 * (x * c - y * s), 10 * (x * s + y * c), 10 * z, 1))
            px, py = 57 * (1 + vec.x / vec.w), 38 * (1 - vec.y / vec.w)
            error = math.hypot(px - u, py - v)
            assert error < 0.002, (u, v, px, py)
            entries.append(dict(target=[u, v], actual=[px, py], error=error))
    return dict(count=len(entries), maxErrorPx=max(p["error"] for p in entries), checks=entries)


for name, s in meta["stations"].items():
    scene.frame_set(s["frame"])
    assert scene.camera.name.endswith(name)
    if name == "window":
        window = check_window(scene.camera)
    cos = math.cos(math.radians(s["sunLat"]))
    star = [
        cos * math.cos(math.radians(s["sunLon"])),
        cos * math.sin(math.radians(s["sunLon"])),
        math.sin(math.radians(s["sunLat"])),
    ]
    assert math.dist(star, sun.location.normalized()) < 2e-6, name
    assert math.dist(scene.camera.location, s["location"]) < 1e-4, name
    expected = 18.0 / (s["aspect"] * math.tan(math.radians(s["fov"] / 2)))
    assert abs(scene.camera.data.lens - expected) < 2e-4
    assert abs(scene.camera.data.shift_x - s.get("shiftX", 0)) < 1e-6
    assert abs(scene.camera.data.shift_y - s.get("shiftY", 0)) < 1e-6
scene.frame_set(1)
assert scene.camera.name.endswith("matched")
# Exercise elevation and tangent gain in the reopened scene. No changes are saved.
globe = next(o for o in scene.objects if o.type == "MESH")
tree = mats[0].node_tree
disp = next(n for n in tree.nodes if n.type == "DISPLACEMENT").inputs["Scale"]
slope = next(n for n in tree.nodes if "Slope scale" in n.inputs).inputs["Slope scale"]
assert abs(globe["height_gain"] - meta["relief"]) < 1e-6
assert abs(slope.node.inputs["Global contrast"].default_value - meta["facet"]) < 1e-6
assert abs(slope.node.inputs["Inset contrast"].default_value - meta["inset_facet"]) < 1e-6
for gain in (3.125, meta["relief"]):
    globe["height_gain"] = gain
    globe.update_tag()
    scene.frame_set(1)
    assert abs(disp.default_value - 10 / 4817 * 16.384 * gain) < 1e-6, disp.default_value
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
    images[im.name] = dict(
        width=im.size[0],
        height=im.size[1],
        packed_bytes=packed.size if packed else None,
        sha256=digest,
    )
if control_count:
    sys.dont_write_bytecode = True
    sys.path.insert(0, str(Path(__file__).resolve().parent))
    import guides

    assert (
        bpy.data.texts["04  /  Export basin controls.py"].as_string().strip()
        == Path(guides.__file__).read_text().strip()
    )
    export = out / "roundtrip.json"
    guides.export(export)
    text = bpy.data.texts[guides.LABEL].as_string()
    assert json.loads(export.read_text()) == json.loads(text)
    assert (
        bpy.data.texts["01  /  Assemble.py"].as_string().strip()
        == (Path(__file__).parent / "assemble.py").read_text().strip()
    )
    assert json.loads(bpy.data.texts["05  /  Camera stations.json"].as_string()) == json.loads(
        (Path(__file__).parent / "views.json").read_text()
    )
    # Unhide guides in memory and confirm every control, including a single
    # impact-center knot, evaluates to a visible overlay on the right shell.
    layer = next(
        l
        for l in bpy.context.view_layer.layer_collection.children
        if l.name.startswith("Basin geography")
    )
    assert layer.hide_viewport and layer.collection.hide_render
    layer.hide_viewport = False
    bpy.context.view_layer.update()
    depsgraph = bpy.context.evaluated_depsgraph_get()
    guided = []
    for obj in [o for o in scene.objects if o.type == "CURVE"]:
        evaluated = obj.evaluated_get(depsgraph)
        mesh = evaluated.to_mesh()
        assert len(mesh.vertices) > 0, obj.name
        assert all(abs(v.co.length - guides.SHELL) < 0.007 for v in mesh.vertices), obj.name
        guided.append(
            dict(
                name=obj.name,
                knots=len(obj.data.splines[0].points),
                overlay_vertices=len(mesh.vertices),
            )
        )
        evaluated.to_mesh_clear()
    layer.hide_viewport = True
    bpy.context.view_layer.update()
    (out / "guides.json").write_text(json.dumps(guided, indent=2) + "\n")
if scene.cycles.device == "GPU":
    preferences = bpy.context.preferences.addons["cycles"].preferences
    preferences.compute_device_type = "METAL"
    preferences.refresh_devices()
    assert any(d.type == "METAL" for d in preferences.devices)
    for d in preferences.devices:
        d.use = d.type == "METAL"
record = dict(
    blender=bpy.app.version_string,
    source=root.name,
    images=images,
    linked_scene=landscape.name,
    window=window,
    curves=control_count,
    cameras=len(scene.timeline_markers),
    device=scene.cycles.device,
    frame=scene.frame_current,
    width=scene.render.resolution_x,
    samples=scene.cycles.samples,
    camera=scene.camera.name,
    materials=[m.name for m in mats],
    renderer=scene.render.engine,
    packed=meta["packed"],
    relief_control=globe["height_gain"],
    elevation_scale=disp.default_value,
    normal_scale=slope.default_value,
    shading_contrast=[meta["facet"], meta["inset_facet"]],
)
print("Validated", len(images), "textures,", control_count, "curves", flush=True)
scene.render.filepath = str(out / "reopened.png")
assert "FINISHED" in bpy.ops.render.render(write_still=True)


def digest(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


record.update(saved=digest(root / "matched.png"), reopened=digest(out / "reopened.png"))
if (root / "window.png").is_file():
    # Explicitly switch context before rendering. Passing scene= alone
    # applies the active globe's current frame to the target scene.
    bpy.context.window.scene = landscape
    landscape.frame_set(meta["stations"]["window"]["frame"])
    assert landscape.camera.name.endswith("window")
    landscape.render.filepath = str(out / "window.png")
    assert "FINISHED" in bpy.ops.render.render(write_still=True)
    record.update(
        original_window=digest(root / "window.png"), reopened_window=digest(out / "window.png")
    )
(out / "reopen.json").write_text(json.dumps(record, indent=2) + "\n")
