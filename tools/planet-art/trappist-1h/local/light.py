"""The Missing Rim / Last light. Blender 5.3.1, standalone Cycles geometry."""

import hashlib
import json
import os
import sys
from math import cos, pi, radians, sin
from pathlib import Path

import bpy
import numpy as np
from mathutils import Vector

out, raw, width, samples, subset, device = sys.argv[sys.argv.index("--") + 1 :]
here = Path(__file__).parent
out = Path(out)
bpy.ops.wm.read_factory_settings(use_empty=True)
sc = bpy.context.scene
sc.name = "TRAPPIST-1 h  ·  Last light"
sc.unit_settings.system = "METRIC"
sc.unit_settings.scale_length = 1000
sc.unit_settings.length_unit = "KILOMETERS"
sc.world = bpy.data.worlds.new("Indirect fill")
for n in sc.world.node_tree.nodes:
    if n.type == "BACKGROUND":
        w = sc.world.node_tree
        pos = w.nodes.new("ShaderNodeTexCoord")
        pos.location = (-1200, 120)
        dot = w.nodes.new("ShaderNodeVectorMath")
        dot.operation = "DOT_PRODUCT"
        dot.location = (-950, 120)
        dot.inputs[1].default_value = (0.828, 0.452, 0.288)
        w.links.new(pos.outputs["Generated"], dot.inputs[0])
        path = w.nodes.new("ShaderNodeMath")
        path.operation = "MAXIMUM"
        path.location = (-770, 140)
        path.inputs[1].default_value = 0
        w.links.new(dot.outputs["Value"], path.inputs[0])
        power = w.nodes.new("ShaderNodeMath")
        power.operation = "POWER"
        power.location = (-600, 140)
        power.inputs[1].default_value = 9.0
        w.links.new(path.outputs[0], power.inputs[0])
        gain = w.nodes.new("ShaderNodeMath")
        gain.operation = "MULTIPLY_ADD"
        gain.location = (-400, 140)
        gain.inputs[1].default_value = 2.43
        gain.inputs[2].default_value = 0.052
        w.links.new(power.outputs[0], gain.inputs[0])
        n.inputs["Color"].default_value = (1.0, 0.973, 0.961, 1)
        w.links.new(gain.outputs[0], n.inputs["Strength"])
sc.render.engine = "CYCLES"
sc.render.resolution_x = int(width)
sc.render.resolution_y = round(int(width) * 2 / 3)
sc.render.resolution_percentage = 100
sc.render.image_settings.file_format = "PNG"
sc.render.image_settings.color_mode = "RGB"
sc.render.image_settings.color_depth = "16" if int(width) > 1200 else "8"
sc.render.image_settings.compression = 30
sc.render.use_persistent_data = True
sc.view_settings.view_transform = "Standard"
c = sc.cycles
c.samples = int(samples)
c.use_denoising = True
c.denoiser = "OPENIMAGEDENOISE"
c.use_adaptive_sampling = False
c.max_bounces = 1
c.diffuse_bounces = 1
c.glossy_bounces = 0
c.use_light_tree = True
c.filter_width = 1.28
c.seed = 138119
if device == "METAL":
    p = bpy.context.preferences.addons["cycles"].preferences
    p.compute_device_type = "METAL"
    p.refresh_devices()
    assert any(d.type == "METAL" for d in p.devices)
    for d in p.devices:
        d.use = d.type == "METAL"
    c.device = "GPU"


def attach(name, data):
    ob = bpy.data.objects.new(name, data)
    sc.collection.objects.link(ob)
    return ob


def surface(name, mode="field"):
    mat = bpy.data.materials.new(name)
    mat.diffuse_color = (0.11, 0.095, 0.09, 1)
    mat.use_fake_user = True
    tree = mat.node_tree
    tree.nodes.clear()

    def new(kind, x, y):
        n = tree.nodes.new("ShaderNode" + kind)
        n.location = (x, y)
        return n

    join = tree.links.new
    out = new("OutputMaterial", 680, 0)
    if mode == "clay":
        clay = new("BsdfDiffuse", 350, 0)
        clay.inputs["Color"].default_value = (0.19, 0.19, 0.19, 1)
        clay.inputs["Roughness"].default_value = 0.32
        join(clay.outputs[0], out.inputs[0])
        return mat
    field = new("Attribute", -450, 430)
    field.attribute_name = "Lithology"
    if mode == "albedo":
        surf = new("Emission", 340, 0)
        join(field.outputs["Color"], surf.inputs["Color"])
        join(surf.outputs[0], out.inputs[0])
        return mat
    surf = new("BsdfPrincipled", 380, 0)
    surf.inputs["Roughness"].default_value = 0.88
    surf.inputs["Specular IOR Level"].default_value = 0.11
    surf.inputs["IOR"].default_value = 1.41
    join(surf.outputs[0], out.inputs[0])
    join(field.outputs["Color"], surf.inputs["Base Color"])
    pos = new("NewGeometry", -1360, -80)
    prev = None
    for k, (scale, amp) in enumerate([(0.366, 0.008), (0.098, 0.0028)]):
        noise = new("TexNoise", -890, -370 * k)
        noise.inputs["Scale"].default_value = 1.0 / scale
        noise.inputs["Detail"].default_value = 3.0
        noise.inputs["Roughness"].default_value = 0.61
        join(pos.outputs["Position"], noise.inputs["Vector"])
        bump = new("Bump", -480 + k * 345, 40 - k * 370)
        bump.inputs["Distance"].default_value = amp
        bump.inputs["Strength"].default_value = 0.66
        join(noise.outputs["Fac"], bump.inputs["Height"])
        if prev:
            join(prev, bump.inputs["Normal"])
        prev = bump.outputs["Normal"]
    join(prev, surf.inputs["Normal"])
    return mat


mat = surface("Basalt and silver  ·  mantle")
clay = surface("Relief  ·  diffuse clay", "clay")
albedo = surface("Substrate  ·  unlit", "albedo")


def object_mesh(name, xyz, indices, starts, color, smooth=False):
    mesh = bpy.data.meshes.new(name)
    mesh.vertices.add(len(xyz))
    mesh.vertices.foreach_set("co", np.ascontiguousarray(xyz, dtype="f").ravel())
    mesh.loops.add(indices.size)
    mesh.loops.foreach_set("vertex_index", np.ascontiguousarray(indices, dtype="i4").ravel())
    mesh.polygons.add(starts.size)
    mesh.polygons.foreach_set("loop_start", np.ascontiguousarray(starts, dtype="i4").ravel())
    mesh.polygons.foreach_set("use_smooth", np.full(starts.size, smooth, dtype=np.bool_))
    mesh.update(calc_edges=True)
    mesh.materials.append(mat)
    rgba = np.ones((len(xyz), 4), dtype="f")
    rgba[:, :3] = color
    field = mesh.color_attributes.new("Lithology", "FLOAT_COLOR", "POINT")
    field.data.foreach_set("color", rgba.ravel())
    ob = attach(name, mesh)
    return ob


with open(raw, "rb") as f:
    nx, ny = map(int, np.fromfile(f, dtype="<i4", count=2))
    data = np.fromfile(f, dtype="<f4").reshape(nx * ny, 7)
cells = np.arange(nx * ny, dtype="i4").reshape(ny, nx)[:-1, :-1].reshape(-1)
quads = cells[:, None] + np.array([0, 1, nx + 1, nx], dtype="i4")
terrain = object_mesh(
    "01  /  Broken scarp",
    data[:, :3],
    quads,
    np.arange(len(cells), dtype="i4") * 4,
    data[:, 3:6],
    True,
)
attr = terrain.data.attributes.new("Frost", "FLOAT", "POINT")
attr.data.foreach_set("value", data[:, 6].copy())
terrain["nx"] = nx
terrain["ny"] = ny
terrain["center"] = "84.73 W   /   0.73 S"
terrain["east_degrees_from_X"] = 62.0
terrain["spacing_km"] = [106 / (nx - 1), 150 / (ny - 1)]


def debris(data):
    rng = np.random.default_rng(78216)
    which = rng.integers(len(data), size=43571)
    sites = data[which, :3]
    count = len(sites)
    scale = (
        0.02
        + 0.043 * rng.random((count, 1)) ** 2.1
        + 0.103 * rng.random((count, 1)) ** 26
        + 0.345 * rng.random((count, 1)) ** 570
    )
    phi = (
        np.arange(5)[None] * 2 * pi / 5
        + rng.uniform(0, 2 * pi, (count, 1))
        + rng.uniform(-0.31, 0.31, (count, 5))
    )
    size = scale * rng.uniform(0.69, 1.26, (count, 5))
    coords = np.empty((count, 10, 3), dtype="f")
    coords[:, :5, 0] = np.cos(phi) * size
    coords[:, :5, 1] = np.sin(phi) * size * rng.uniform(0.49, 1.15, (count, 1))
    coords[:, :5, 2] = -size * 0.77
    coords[:, 5:, :2] = coords[:, :5, :2] * rng.uniform(0.29, 0.92, (count, 5, 1))
    coords[:, 5:, 2] = size * rng.uniform(0.13, 0.65, (count, 1)) + coords[:, 5:, 0] * rng.uniform(
        -0.36, 0.36, (count, 1)
    )
    coords += sites[:, None, :]
    faces = [[4, 3, 2, 1, 0], [5, 6, 7, 8, 9]] + [
        [i, (i + 1) % 5, 5 + (i + 1) % 5, 5 + i] for i in range(5)
    ]
    index = (np.array(sum(faces, []))[None] + 10 * np.arange(count)[:, None]).astype("i4")
    starts = (np.array([0, 5, 10, 14, 18, 22, 26])[None] + 30 * np.arange(count)[:, None]).astype(
        "i4"
    )
    colors = np.repeat(data[which, 3:6] * rng.uniform(0.56, 1.06, (count, 1)), 10, axis=0)
    return object_mesh("02  /  Spall", coords.reshape(-1, 3), index, starts, colors)


rock = debris(data)


def camera(name, aim, scale, alt):
    data = bpy.data.cameras.new(name)
    data.type = "ORTHO"
    data.ortho_scale = scale
    data.clip_start = 0.01
    data.clip_end = 900
    view = attach(name, data)
    a = radians(alt)
    view.location = Vector(aim) + Vector((0, -cos(a), sin(a))) * 200
    view.rotation_euler = (radians(90 - alt), 0, 0)
    return view


cam = camera("Survey  /  85 km", (0, 0, 0), 85, 29.0)
over = camera("Plan  /  85 km", (0, -9, 0), 85, 90.0)
close = camera("Contact  /  33 km", (-7, -14, 0.49), 33, 28.0)
source = bpy.data.lights.new("Starlight", "SUN")
source.angle = radians(1.026524)
source.energy = pi * 6.12
source.color = (1.0, 0.857, 0.748)
sun = attach("03  /  One angular diameter", source)
sun.location = (40, 16, 11)
shots = [
    ("matched", cam, 5.60, 62),
    ("reverse", cam, 5.60, 242),
    ("high", cam, 15, 62),
    ("albedo", cam, 5.60, 62),
    ("clay", cam, 5.60, 62),
    ("overhead", over, 15, 62),
    ("close", close, 5.60, 62),
]
views = {}
for number, (name, shot, alt, bearing) in enumerate(shots, 1):
    mark = sc.timeline_markers.new(name, frame=number)
    mark.camera = shot
    a, b = radians(alt), radians(bearing)
    star = Vector((cos(a) * cos(b), cos(a) * sin(b), sin(a)))
    sun.rotation_euler = (-star).to_track_quat("-Z", "Y").to_euler()
    sun.keyframe_insert(data_path="rotation_euler", frame=number)
    views[name] = dict(
        frame=number, light=list(star), camera=list(shot.location), scale=shot.data.ortho_scale
    )
sc.camera = cam
sc.frame_end = len(shots)
sc.frame_set(1)
for area in bpy.context.screen.areas:
    if area.type == "VIEW_3D":
        area.spaces.active.region_3d.view_perspective = "CAMERA"
        area.spaces.active.shading.color_type = "VERTEX"
        area.spaces.active.clip_end = 900.0
        area.spaces.active.overlay.show_overlays = False
info = dict(
    mesh=hashlib.sha256(Path(raw).read_bytes()).hexdigest(),
    version=bpy.app.version_string,
    width=int(width),
    samples=c.samples,
    grid=[nx, ny],
    device=device,
    shots=views,
    z_km=[float(a) for a in [data[:, 2].min(), data[:, 2].max()]],
)
(out / "settings.json").write_text(json.dumps(info, indent=2) + "\n")
if os.getenv("PACK", "0") == "1":
    for filename in ["cut.cpp", "light.py", "build.sh", "audit.py"]:
        bpy.data.texts.new(filename).write((here / filename).read_text())
    bpy.data.texts.new(
        "00  /  Last light"
    ).write("""TRAPPIST-1 h   /   Last light    •    A relief study of the western hollows
1. Grazing light    2. Opposite direction    3. Higher light    4. Unlit    5. Clay    6. Plan    7. Closer
For frame 4 choose the Substrate material in View Layer override. For 5 choose Relief. Clear on the rest.
One Blender unit = one kilometre. The crest, frost footprint and slopes are interpretive.
Lithology contains linear albedo. Frost holds fractional cover at the vertices of Broken scarp.
The generators and checks are embedded as text, for exporting and running externally.
""")
    sc.render.filepath = "//last-light.png"
    bpy.ops.wm.save_as_mainfile(filepath=str(out / "Last-light.blend"), compress=True)
for key in subset.split(","):
    if not key:
        continue
    sc.frame_set(views[key]["frame"])
    main = key == "matched"
    sc.render.resolution_x = int(width) if main else min(int(width), 1248)
    sc.render.resolution_y = round(sc.render.resolution_x * 2 / 3)
    c.samples = int(samples) if main else min(int(samples), 18)
    c.use_denoising = key != "albedo"
    if key == "albedo":
        c.samples = 6
    sc.view_layers[0].material_override = {"albedo": albedo, "clay": clay}.get(key)
    sc.render.filepath = str(out / (key + ".png"))
    bpy.ops.render.render(write_still=True)
