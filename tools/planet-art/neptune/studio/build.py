"""Build the independent Neptune Cycles rig. Run only under background Blender."""

import json
import sys
from math import cos, pi, radians, sin, sqrt
from pathlib import Path

import bpy
import numpy as np
from mathutils import Matrix, Vector

assert bpy.app.background
SRC = Path(__file__).resolve().parent
ROOT = SRC.parents[3]
sys.path.insert(0, str(SRC))
sys.dont_write_bytecode = True
from material import material

args = sys.argv[sys.argv.index("--") + 1 :] if "--" in sys.argv else []
if not args:
    raise ValueError("Supply a scratch directory after --")
work = Path(args[0]).resolve()
output = work / "studio"
maps = work / "neptune-1989/full"
if not maps.is_dir():
    maps = ROOT / "public/static/textures/planets/neptune-1989/full"

output.mkdir(exist_ok=True, parents=True)
benchmark = json.loads(
    (ROOT / "docs/planet-art/neptune/benchmark/V89b.json").read_text()
)
linear = json.loads((SRC.parent / "albedo.json").read_text())["neptune"]
views = benchmark["views"]
order = list(dict.fromkeys(benchmark["order"] + list(views)))
order.remove("uranus")
inputs = [
    (maps / (tag + ".png"), title, space)
    for tag, title, space in [
        ("color", "Pigment • lower deck", "sRGB"),
        ("optics", "Cloud height and optical fields", "Non-Color"),
    ]
]
RE, RP, UNIT = 24764.0, 24341.0, 10.0
f = RP / RE
bpy.ops.wm.read_factory_settings(use_empty=True)
s = bpy.context.scene
s.name = "Neptune   /   V89b   •   14 August 1989"
s.render.engine = "CYCLES"
s.cycles.samples = 16
s.cycles.preview_samples = 8
s.cycles.use_denoising = s.cycles.use_preview_denoising = False
s.cycles.use_adaptive_sampling = s.cycles.use_animated_seed = False
s.cycles.use_light_tree = False
s.cycles.max_bounces = s.cycles.diffuse_bounces = s.cycles.glossy_bounces = 0
s.cycles.pixel_filter_type = "GAUSSIAN"
s.cycles.filter_width = 1.5
s.render.resolution_percentage = 100
s.render.image_settings.file_format = "PNG"
s.render.image_settings.color_depth = "16"
s.render.image_settings.color_mode = "RGB"
s.render.use_persistent_data = True
s.render.dither_intensity = 0
s.render.filepath = "//Neptune-review.png"
s.render.fps = 1
s.view_settings.view_transform = "Standard"
s.view_settings.look = "None"
s.view_settings.exposure = 0.0
s.world = bpy.data.worlds.new("Space")
s.world.color = (0.0, 0.0, 0.0)
s.world.node_tree.nodes.get("Background").inputs["Color"].default_value = (
    0.0,
    0.0,
    0.0,
    1.0,
)
s.unit_settings.system = "METRIC"
s.unit_settings.scale_length = RE * 1000 / UNIT
s.frame_start, s.frame_end = 1, len(order)
s["Weather"] = "Fixed to IAU_NEPTUNE • Great Dark Spot at 90° E, 22° S"
s["Figure km"] = [RE, RE, RP]
s["Approved reference"] = "14 August 1989 • V89b"
s["Usage"] = (
    "F12 for the portrait • Step the timeline by one frame per view • See START HERE"
)
s["Frame units"] = "One frame selects one camera and one Sun position"
s["Meters per unit"] = RE * 1000 / UNIT


def collection(name):
    c = bpy.data.collections.new(name)
    s.collection.children.link(c)
    return c


def attach(collection, name, data=None):
    obj = bpy.data.objects.new(name, data)
    collection.objects.link(obj)
    return obj


art = collection("01   /   Planet")
rig = collection("02   /   Sun")
camset = collection("03   /   V89b review cameras")


# Regular longitude and planetographic latitude samples, with a single
# vertex at each pole. Split the seam only in per-loop UV coordinates.
def globe():
    n = 512
    m = n // 2
    lon = np.linspace(-pi, pi, n, endpoint=False)
    lat = np.linspace(-pi / 2, pi / 2, m + 1)[1:-1]
    u, v = np.meshgrid(lon, lat)
    normal = np.stack(
        [np.cos(v) * np.cos(u), np.cos(v) * np.sin(u), np.sin(v)], axis=-1
    )
    normal = np.vstack([normal.reshape(-1, 3), [0.0, 0.0, -1.0], [0.0, 0.0, 1.0]])
    ell = np.array([1.0, 1.0, f])
    coords = normal * ell**2 / np.linalg.norm(normal * ell, axis=1)[:, None] * UNIT
    mesh = bpy.data.meshes.new("One bar   /   24,764 × 24,341 km")
    vertices = np.arange((m - 1) * n).reshape(m - 1, n)
    a = vertices[:-1].reshape(-1)
    b = np.roll(vertices, -1, axis=1)[:-1].reshape(-1)
    quads = np.stack([a, b, b + n, a + n], axis=-1)
    south = len(normal) - 2
    north = south + 1
    tri_bottom = [(south, (i + 1) % n, i) for i in range(n)]
    tri_top = [(north, (m - 2) * n + i, (m - 2) * n + (i + 1) % n) for i in range(n)]
    mesh.from_pydata(coords.tolist(), [], quads.tolist() + tri_bottom + tri_top)
    mesh.update()
    mesh.polygons.foreach_set("use_smooth", np.ones(len(mesh.polygons), dtype=bool))
    mesh.normals_split_custom_set_from_vertices(normal.tolist())
    uv = mesh.uv_layers.new(name="East • planetographic")
    withseam = np.stack(
        np.meshgrid(np.arange(n + 1) / n, np.arange(m + 1) / m), axis=-1
    )
    grid = np.stack(
        [
            withseam[1:-2, :-1],
            withseam[1:-2, 1:],
            withseam[2:-1, 1:],
            withseam[2:-1, :-1],
        ],
        axis=-2,
    )
    edge = np.arange(n) / n
    bottom = np.stack([edge + 0.5 / n, edge + 1 / n, edge], axis=-1)
    top = np.stack([edge + 0.5 / n, edge, edge + 1 / n], axis=-1)
    bottom = np.stack(
        [bottom, np.broadcast_to([0, 1 / m, 1 / m], bottom.shape)], axis=-1
    )
    top = np.stack(
        [top, np.broadcast_to([1, 1 - 1 / m, 1 - 1 / m], top.shape)], axis=-1
    )
    tex = np.vstack([a.reshape(-1, 2) for a in [grid, bottom, top]])
    tex[:, 1] = np.clip(tex[:, 1], 0.5 / 2048, 1 - 0.5 / 2048)
    uv.data.foreach_set("uv", tex.astype("float32").reshape(-1))
    mesh.update()
    return attach(art, "Neptune   /   IAU_NEPTUNE", mesh)


body = globe()
body["Equator km"] = RE
body["Pole km"] = RP
body["Axes"] = "North +Z • positive east from +X through +Y"
handle = attach(rig, "Solar direction   /   translate this handle")
handle.empty_display_type = "SPHERE"
handle.empty_display_size = 1.4
handle.lock_rotation = (True, True, True)
handle.lock_scale = (True, True, True)
handle["Direction"] = (
    "Position relative to origin. Distance has no effect. Translate only."
)
lamp = attach(rig, "Sun   /   parallel reference", bpy.data.lights.new("Sun", "SUN"))
lamp.data.energy = 1.0
lamp.data.angle = 0.00031
lamp.parent = handle
c = lamp.constraints.new("TRACK_TO")
c.target = body
c.track_axis = "TRACK_NEGATIVE_Z"
c.up_axis = "UP_Y"
body.data.materials.append(material(handle, inputs, linear))
stations = {}
for frame, key in enumerate(order, 1):
    view = views[key]
    k = view["camera"]
    lon = radians(view["eye_east_deg"])
    lat = radians(k["lat"])
    r = radians(k["roll"])
    phase = radians(view["phase"])
    p = Vector((cos(lat) * cos(lon), cos(lat) * sin(lon), sin(lat)))
    east = Vector((-sin(lon), cos(lon), 0.0))
    north = p.cross(east)
    x = east * cos(r) - north * sin(r)
    y = east * sin(r) + north * cos(r)
    sun = x * sin(phase) + p * cos(phase)
    handle.location = sun * 42.0
    handle.keyframe_insert(data_path="location", frame=frame)
    w, h = k["W"], k["H"]
    label = f"{frame:02d}   {key}   /   {w} × {h}"
    cd = bpy.data.cameras.new(label)
    cd.type = "PERSP"
    cd.lens_unit = "MILLIMETERS"
    cd.sensor_fit = "HORIZONTAL"
    cd.sensor_width = 36.0
    focal = 0.5 * k["diam"] * sqrt(k["D"] ** 2 - 1 + (1 - f * f) * sin(lat) ** 2)
    cd.lens = 36.0 * focal / w
    cd.shift_x = k["dx"] / w
    cd.shift_y = k["dy"] / w
    cd.clip_start = max(0.01, k["D"] - 1.4) * UNIT
    cd.clip_end = UNIT * (k["D"] + 2.0)
    cd.display_size = 0.85
    cam = attach(camset, label, cd)
    cam.matrix_world = Matrix((x, y, p)).transposed().to_4x4()
    cam.location = p * k["D"] * UNIT
    cam["Image width"] = w
    cam["Image height"] = h
    cam["East longitude"] = view["eye_east_deg"]
    cam["Centric latitude"] = k["lat"]
    cam["Phase"] = view["phase"]
    cam["Role"] = view["role"]
    marker = s.timeline_markers.new(label, frame=frame)
    marker.camera = cam
    if frame == 1:
        s.camera = cam
        s.render.resolution_x = w
        s.render.resolution_y = h
    stations[key] = {
        "frame": frame,
        "width": w,
        "height": h,
        "label": label,
        "sun": list(sun),
    }
s.frame_set(1)
body.select_set(True)
bpy.context.view_layer.objects.active = body
for screen in bpy.data.screens:
    for a in screen.areas:
        if a.type == "VIEW_3D":
            sp = a.spaces.active
            sp.region_3d.view_perspective = "CAMERA"
            sp.region_3d.view_camera_zoom = 8.0
            sp.camera = s.camera
            sp.overlay.show_overlays = False
            sp.shading.type = "MATERIAL"
            sp.shading.use_scene_world = True
            sp.shading.use_scene_lights = True
            sp.show_region_ui = False
notes = bpy.data.texts.new("START HERE   /   Neptune")
notes.write(
    (SRC / "START.md").read_text()
    + "\n\n"
    + "\n".join(q["label"] for q in stations.values())
    + "\n"
)
s["Station keys"] = json.dumps(order)
(output / "stations.json").write_text(json.dumps(stations, indent=2) + "\n")
bpy.context.preferences.filepaths.save_version = 0
bpy.ops.wm.save_as_mainfile(filepath=str(output / "Neptune.blend"), compress=True)
print("PACKED", output, len(stations), s.unit_settings.scale_length)
