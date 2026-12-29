"""Low-sun mantle study. This file assembles procedural geometry and Cycles shaders."""

import hashlib
import json
import os
import sys
from math import cos, pi, radians, sin
from pathlib import Path

import bpy
import numpy as np
from mathutils import Vector

out, raw, pitch, width, samples, views, device = sys.argv[sys.argv.index("--") + 1 :]
out = Path(out)
sources = Path(__file__).parent
width = int(width)
samples = int(samples)
bpy.ops.wm.read_factory_settings(use_empty=True)
sc = bpy.context.scene
sc.name = "The Comb    /    The last spur"
sc.unit_settings.system = "METRIC"
sc.unit_settings.scale_length = 1000
sc.unit_settings.length_unit = "KILOMETERS"
sc.world = bpy.data.worlds.new("Indirect snow light")
sc.world.color = (0.14, 0.185, 0.25)
for n in sc.world.node_tree.nodes:
    if n.type == "BACKGROUND":
        n.inputs["Color"].default_value = (0.132, 0.17, 0.226, 1.0)
        n.inputs["Strength"].default_value = 1.0
sc.render.engine = "CYCLES"
sc.render.resolution_x = width
sc.render.resolution_y = round(width * 2 / 3)
sc.render.resolution_percentage = 100
sc.render.image_settings.file_format = "PNG"
sc.render.image_settings.color_mode = "RGB"
sc.render.image_settings.color_depth = "16" if width > 1440 else "8"
sc.render.image_settings.compression = 28
sc.render.use_persistent_data = True
sc.view_settings.view_transform = "Standard"
c = sc.cycles
c.samples = samples
c.use_denoising = False
c.use_adaptive_sampling = False
c.max_bounces = 1
c.diffuse_bounces = 1
c.glossy_bounces = 0
c.use_light_tree = True
c.filter_width = 1.42
c.seed = 17023
if device == "METAL":
    p = bpy.context.preferences.addons["cycles"].preferences
    p.compute_device_type = "METAL"
    p.refresh_devices()
    assert any(d.type == "METAL" for d in p.devices)
    for d in p.devices:
        d.use = d.type == "METAL"
    c.device = "GPU"


def collection(name):
    co = bpy.data.collections.new(name)
    sc.collection.children.link(co)
    return co


def attach(col, name, data):
    ob = bpy.data.objects.new(name, data)
    col.objects.link(ob)
    return ob


co = collection("01   /   Terminal nunataks and confluence")
rig = collection("02   /   Flight lines")


def material(name, color, rough, spec, grain):
    mat = bpy.data.materials.new(name)
    mat.diffuse_color = (*color, 1)
    tree = mat.node_tree
    tree.nodes.clear()

    def node(kind, x, y):
        n = tree.nodes.new("ShaderNode" + kind)
        n.location = (x, y)
        return n

    link = tree.links.new
    principled = node("BsdfPrincipled", 520, 100)
    principled.inputs["Roughness"].default_value = rough
    principled.inputs["Specular IOR Level"].default_value = spec
    principled.inputs["IOR"].default_value = 1.31 if spec < 0.24 else 1.5
    link(principled.outputs[0], node("OutputMaterial", 850, 100).inputs[0])
    albedo = node("Attribute", -550, 450)
    albedo.attribute_name = "Substrate"
    link(albedo.outputs[0], principled.inputs["Base Color"])
    xyz = node("NewGeometry", -970, -200)
    bump = None
    for i, (size, strength) in enumerate(grain):
        noise = node("TexNoise", -650, -400 * i)
        noise.inputs["Scale"].default_value = 1.0 / size
        noise.inputs["Detail"].default_value = 3.0
        noise.inputs["Roughness"].default_value = 0.63
        link(xyz.outputs["Position"], noise.inputs["Vector"])
        n = node("Bump", -240 + i * 330, -100 - i * 260)
        n.inputs["Distance"].default_value = 0.14 * size
        n.inputs["Strength"].default_value = strength
        if bump:
            link(bump, n.inputs["Normal"])
        link(noise.outputs[0], n.inputs["Height"])
        bump = n.outputs[0]
    if spec > 0.16:
        fabric = node("Attribute", -1650, 540)
        fabric.attribute_name = "Fabric"
        sep = node("SeparateXYZ", -1360, 540)
        link(fabric.outputs["Vector"], sep.inputs[0])
        pos = node("SeparateXYZ", -1330, -80)
        link(xyz.outputs["Position"], pos.inputs[0])
        mix = node("MixRGB", -170, 600)
        link(sep.outputs[2], mix.inputs[0])
        for i in range(2):
            vector = node("CombineXYZ", -1070, 690 - i * 320)
            link(pos.outputs[0], vector.inputs[0])
            link(sep.outputs[i], vector.inputs[1])
            link(pos.outputs[2], vector.inputs[2])
            grain = node("TexNoise", -812, 780 - i * 330)
            grain.inputs["Scale"].default_value = 0.62 if i else 0.51
            grain.inputs["Detail"].default_value = 4.34
            grain.inputs["Roughness"].default_value = 0.61
            link(vector.outputs[0], grain.inputs[0])
            link(grain.outputs[0], mix.inputs[1 + i])
        shift = node("MapRange", 44, 550)
        shift.inputs[3].default_value = 0.71
        shift.inputs[4].default_value = 1.29
        link(mix.outputs[0], shift.inputs[0])
        mod = node("MixRGB", 260, 468)
        mod.blend_type = "MULTIPLY"
        mod.inputs[0].default_value = 1.0
        link(albedo.outputs[0], mod.inputs[1])
        link(shift.outputs[0], mod.inputs[2])
        link(mod.outputs[0], principled.inputs["Base Color"])
        vein = node("Bump", 124, -902)
        vein.inputs["Strength"].default_value = 0.31
        vein.inputs["Distance"].default_value = 0.00398
        link(bump, vein.inputs["Normal"])
        link(mix.outputs[0], vein.inputs["Height"])
        bump = vein.outputs[0]
    if spec < 0.16:
        scatter = node("TexVoronoi", -1190, -870)
        scatter.feature = "DISTANCE_TO_EDGE"
        scatter.inputs["Scale"].default_value = 8.1
        warp = node("TexNoise", -1990, -1030)
        warp.inputs["Scale"].default_value = 9.6
        warp.inputs["Detail"].default_value = 3.7
        link(xyz.outputs["Position"], warp.inputs["Vector"])
        scale = node("VectorMath", -1730, -990)
        scale.operation = "SCALE"
        scale.inputs["Scale"].default_value = 0.077
        link(warp.outputs["Color"], scale.inputs[0])
        add = node("VectorMath", -1490, -910)
        add.operation = "ADD"
        link(xyz.outputs["Position"], add.inputs[0])
        link(scale.outputs[0], add.inputs[1])
        link(add.outputs[0], scatter.inputs["Vector"])
        edge = node("MapRange", -910, -990)
        edge.inputs["From Max"].default_value = 0.048
        edge.inputs["To Min"].default_value = 0.56
        edge.inputs["To Max"].default_value = 1.0
        link(scatter.outputs["Distance"], edge.inputs[0])
        dark = node("MixRGB", -560, -890)
        dark.blend_type = "MULTIPLY"
        dark.inputs[0].default_value = 1.0
        link(albedo.outputs[0], dark.inputs[1])
        link(edge.outputs[0], dark.inputs[2])
        link(dark.outputs[0], principled.inputs["Base Color"])
        cracks = node("Bump", -112, -921)
        cracks.inputs["Strength"].default_value = 0.62
        cracks.inputs["Distance"].default_value = 0.012
        link(bump, cracks.inputs["Normal"])
        link(scatter.outputs["Distance"], cracks.inputs["Height"])
        bump = cracks.outputs[0]
    link(bump, principled.inputs["Normal"])
    return mat


snow = material(
    "Glacier    /    wind crust and medial debris",
    (0.68, 0.705, 0.74),
    0.72,
    0.17,
    ((0.18, 0.012), (0.041, 0.031)),
)
slate = material(
    "Bedrock   /   graphite and iron oxides",
    (0.092, 0.081, 0.078),
    0.77,
    0.155,
    ((0.153, 0.72), (0.028, 0.84)),
)
clay = bpy.data.materials.new("Relief   /   neutral diffuse")
clay.node_tree.nodes["Principled BSDF"].inputs["Base Color"].default_value = (0.186, 0.186, 0.186, 1.0)
clay.node_tree.nodes["Principled BSDF"].inputs["Roughness"].default_value = 1.0
clay.use_fake_user = True


def build(stream, name, mat, smooth=True):
    n, k = map(int, np.fromfile(stream, dtype="<u4", count=2))
    rows = np.fromfile(stream, dtype="<f4", count=n * 9).reshape(n, 9)
    indices = np.fromfile(stream, dtype="<i4", count=k * 4)
    mesh = bpy.data.meshes.new(name)
    mesh.vertices.add(n)
    mesh.vertices.foreach_set("co", np.ascontiguousarray(rows[:, :3]).ravel())
    mesh.loops.add(4 * k)
    mesh.loops.foreach_set("vertex_index", indices)
    mesh.polygons.add(k)
    mesh.polygons.foreach_set("loop_start", np.arange(0, 4 * k, 4, dtype=np.int32))
    mesh.polygons.foreach_set("use_smooth", np.full(k, smooth, dtype=np.bool_))
    mesh.update(calc_edges=True)
    mesh.materials.append(mat)
    rgba = np.ones((n, 4), dtype="f")
    rgba[:, :3] = rows[:, 3:6]
    attr = mesh.color_attributes.new("Substrate", "FLOAT_COLOR", "POINT")
    attr.data.foreach_set("color", rgba.ravel())
    if mat == snow:
        vector = mesh.attributes.new("Fabric", "FLOAT_VECTOR", "POINT")
        vector.data.foreach_set("vector", np.ascontiguousarray(rows[:, 6:9]).ravel())
    ob = attach(co, name, mesh)
    ob["vertex_count"] = n
    ob["quad_count"] = k
    ob["max_z_km"] = float(rows[:, 2].max())
    if mat == slate:
        talus(rows)
    return ob


def talus(rows):
    # Rigid angular fragments, selected reproducibly on low bedrock below the strongest breaks.
    rng = np.random.default_rng(9317)
    sites = rows[(rows[:, 2] > 0.009) & (rows[:, 2] < 0.31) & (rows[:, 4] < 0.29)]
    sites = sites[rng.random(len(sites)) < np.exp(-sites[:, 2] * 10.0) * 0.17 * float(pitch) ** 2]
    n = len(sites)
    phi = rng.uniform(0, 6.283, (n, 1))
    a = phi + np.arange(5)[None] * np.pi * 0.4 + rng.uniform(-0.31, 0.31, (n, 5))
    r = rng.uniform(0.72, 1.19, (n, 5)) * (0.0044 + 0.0181 * rng.random((n, 1)) ** 3.7)
    dx, dy = np.cos(a) * r, np.sin(a) * r
    verts = np.empty((n, 10, 3), dtype="f")
    verts[:, :5, 0] = dx
    verts[:, :5, 1] = dy
    verts[:, :5, 2] = -1.1 * r
    verts[:, 5:, 0] = dx * rng.uniform(0.44, 1.0, (n, 5))
    verts[:, 5:, 1] = dy * rng.uniform(0.48, 1.0, (n, 5))
    verts[:, 5:, 2] = r * rng.uniform(0.41, 1.13, (n, 5)) + 0.26 * dx
    verts += sites[:, :3, None].transpose(0, 2, 1)
    faces = [[4, 3, 2, 1, 0], [5, 6, 7, 8, 9]] + [[i, (i + 1) % 5, (i + 1) % 5 + 5, i + 5] for i in range(5)]
    idx = (np.asarray([v for face in faces for v in face])[None] + np.arange(n)[:, None] * 10).astype("i4")
    starts = (np.asarray([0, 5, 10, 14, 18, 22, 26])[None] + np.arange(n)[:, None] * 30).astype("i4")
    mesh = bpy.data.meshes.new("Spall")
    mesh.vertices.add(n * 10)
    mesh.vertices.foreach_set("co", verts.ravel())
    mesh.loops.add(n * 30)
    mesh.loops.foreach_set("vertex_index", idx.ravel())
    mesh.polygons.add(n * 7)
    mesh.polygons.foreach_set("loop_start", starts.ravel())
    mesh.update(calc_edges=True)
    mesh.materials.append(slate)
    colors = np.ones((n, 10, 4), dtype="f")
    colors[:, :, :3] = rng.uniform(0.047, 0.156, (n, 1, 1)) * np.array([1.2, 1.0, 0.82])
    attrib = mesh.color_attributes.new("Substrate", "FLOAT_COLOR", "POINT")
    attrib.data.foreach_set("color", colors.ravel())
    fragments = attach(co, "Scree   /   Basal debris", mesh)
    fragments["pieces"] = n
    print(n, "fragments", flush=True)


with open(raw, "rb") as f:
    ice = build(f, "Flow  /  Turning ice and sediment", snow)
    stone = build(f, "Divide  /  Jointed shoulder and snow chutes", slate, False)
    assert f.read() == b""


def camera(name, aim, span, distance, tilt, bearing=0):
    aim = Vector(aim)
    a, b = radians(tilt), radians(bearing)
    forward = Vector((sin(b) * cos(a), cos(b) * cos(a), -sin(a)))
    data = bpy.data.cameras.new(name)
    data.lens = distance * 36 / span
    data.clip_start = 0.014
    data.clip_end = 800.0
    ob = attach(rig, name, data)
    ob.location = aim - distance * forward
    ob.rotation_euler = forward.to_track_quat("-Z", "Y").to_euler()
    return ob


cam = camera("L1   /   The turning ice", (0, 0, 0), 32.0, 196.0, 28.0)
near = camera("L1   /   Ice margin", (-3.85, -7.24, 0.37), 10.5, 35.0, 21.0, -15.0)
over = camera("L1   /   Trace the ridge", (0, 0, 0), 32.0, 90.0, 90.0)
sun_data = bpy.data.lights.new("Grazing light", type="SUN")
sun_data.angle = radians(1.362017)
sun_data.energy = 4.25 * pi
sun_data.color = (1.0, 0.916, 0.851)
sun = attach(rig, "One stellar diameter", sun_data)
sun.location = (29, 11, 10)
poses = {}
for i, (key, shot, alt, az) in enumerate(
    (
        ("matched", cam, 6.84, 5.15),
        ("reverse", cam, 6.84, 185.15),
        ("close", near, 6.84, 5.15),
        ("relief", cam, 6.84, 5.15),
        ("overhead", over, 11.0, 22.0),
    ),
    1,
):
    mark = sc.timeline_markers.new(key, frame=i)
    mark.camera = shot
    a, b = radians(alt), radians(az)
    star = Vector((cos(a) * cos(b), cos(a) * sin(b), sin(a)))
    sun.rotation_euler = (-star).to_track_quat("-Z", "Y").to_euler()
    sun.keyframe_insert(data_path="rotation_euler", frame=i)
    poses[key] = {"frame": i, "camera": list(shot.location), "sun": list(star)}
sc.camera = cam
sc.frame_end = len(poses)
sc.frame_set(1)
for area in bpy.context.screen.areas:
    if area.type == "VIEW_3D":
        area.spaces.active.region_3d.view_perspective = "CAMERA"
        area.spaces.active.shading.color_type = "VERTEX"
        area.spaces.active.clip_end = 800.0
report = {
    "width": width,
    "samples": samples,
    "pitch": float(pitch),
    "device": device,
    "version": bpy.app.version_string,
    "objects": {ob.name: dict(ob.items()) for ob in (ice, stone)},
    "views": poses,
    "pieces": int(next(o for o in co.objects if "pieces" in o)["pieces"]),
    "mesh_sha256": hashlib.sha256(Path(raw).read_bytes()).hexdigest(),
}
(out / "settings.json").write_text(json.dumps(report, indent=2) + "\n")
print(report, flush=True)
if os.environ.get("PACK", "1") != "0":
    for filename in ("contact.cpp", "sculpt.py", "build.sh"):
        bpy.data.texts.new(filename).write((sources / filename).read_text())
    bpy.data.texts.new(
        "00   /   The last spur"
    ).write("""THE COMB  /  TRAPPIST-1 g  /  L1  •  Independent local study
1   Grazing view. The low key light is on the right.
2   Same camera. The light moves through 180 degrees.
3   Closer approach to the unroofed nose.
4   Relief. For this frame, choose the 'Relief' material in the View Layer material override.
5   Overhead. Trace the two streams around the spur.
Clear any override when returning to the other frames. Camera switches and light directions
are keyed. One Blender unit measures one kilometre. The edits to contact.cpp, sculpt.py and
build.sh are embedded as text. Export those files to edit and regenerate a new version.
The map is illustrative and has no fixed geographic coordinates on the whole planet.
""")
    sc.render.filepath = "//margin-render.png"
    bpy.ops.wm.save_as_mainfile(filepath=str(out / "Last-spur.blend"), compress=True)
for name in views.split(","):
    sc.frame_set(poses[name]["frame"])
    sc.view_layers[0].material_override = clay if name == "relief" else None
    sc.render.filepath = str(out / (name + ".png"))
    bpy.ops.render.render(write_still=True)
