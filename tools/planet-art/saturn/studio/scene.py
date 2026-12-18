"""Native Saturn camera and light rig, IAU_SATURN equatorial frame, Blender 5.3.1."""

import json
import math
import time
from math import pi
from pathlib import Path

import bpy as B
import numpy as np
from mathutils import Matrix, Vector

HERE = Path(__file__).resolve().parent
RE, RP, UNIT = 60268.0, 54364.0, 10.0
LAMP = 64.0
METRES = RE * 1000 / UNIT


def cameras(benchmark):
    stations = json.loads(benchmark.read_text())["views"]
    extra = json.loads((HERE / "additional.json").read_text())
    assert (
        len(stations) == 31 and len(extra) == 7 and not stations.keys() & extra.keys()
    )
    # Start with the approved fourteen comparison stations in timeline order.
    order = [
        "north",
        "threads",
        "nac",
        "distant",
        "focus",
        "lit",
        "unlit",
        "ansa",
        "clouds",
        "pole",
        "brow",
        "glance",
        "night",
        "thumbnail",
    ]
    return {key: stations[key] for key in order} | stations | extra


def house(stations):
    B.ops.wm.read_factory_settings(use_empty=True)
    sc = B.context.scene
    sc.name = "Saturn  •  Honey and pearl  •  v06"
    sc.render.engine = "CYCLES"
    c = sc.cycles
    c.samples = 32
    c.preview_samples = 16
    c.use_preview_denoising = False
    c.use_adaptive_sampling = c.use_denoising = c.use_animated_seed = False
    c.use_light_tree = False
    c.light_sampling_threshold = 0.0
    c.max_bounces = c.diffuse_bounces = c.glossy_bounces = 0
    c.transparent_max_bounces = c.min_transparent_bounces = 8
    c.pixel_filter_type = "BOX"
    sc.render.use_persistent_data = True
    sc.render.resolution_percentage = 100
    sc.render.image_settings.file_format = "PNG"
    sc.render.image_settings.color_depth = "16"
    sc.render.image_settings.color_mode = "RGB"
    sc.render.dither_intensity = 0
    sc.view_settings.view_transform = "Standard"
    sc.view_settings.look = "None"
    sc.view_settings.exposure = math.log2(1.185)
    sc.world = B.data.worlds.new("Deep space")
    sc.world.color = (0, 0, 0)
    sc.world.node_tree.nodes.get("Background").inputs["Color"].default_value = (
        0,
        0,
        0,
        1,
    )
    sc.unit_settings.system = "METRIC"
    sc.unit_settings.scale_length = METRES
    sc.render.fps = 1
    sc["Weather epoch"] = "OPAL 2025-08-29 A • fixed to IAU_SATURN"
    sc["Figure km"] = [RE, RE, RP]
    sc.frame_start, sc.frame_end = 1, len(stations)
    sc.render.filepath = "//proof.png"
    return sc


def object_in(col, name, data):
    ob = B.data.objects.new(name, data)
    col.objects.link(ob)
    return ob


def rig(sc, stations):
    rig = B.data.collections.new("II    Review cameras   /   B2")
    sc.collection.children.link(rig)
    light = B.data.lights.new("Sol   /   finite disc", "SUN")
    light.energy = pi * LAMP
    light.angle = 0.001
    sun = object_in(rig, "Sun   /   move to relight", light)
    dest = object_in(rig, "IAU_SATURN   /   reference origin", None)
    target = sun.constraints.new(type="TRACK_TO")
    target.target = dest
    target.track_axis = "TRACK_NEGATIVE_Z"
    target.up_axis = "UP_Y"
    for i, (name, row) in enumerate(stations.items(), 1):
        w, h = row["width"], row["height"]
        cam = B.data.cameras.new(f"{i:02d}  {name}  •  {w} × {h}")
        ob = object_in(rig, cam.name, cam)
        ob.location = Vector(row["cameraKm"]) * (UNIT / RE)
        back = ob.location.normalized()
        up = Vector(row["cameraUp"])
        right = up.cross(back).normalized()
        ob.rotation_mode = "QUATERNION"
        ob.rotation_quaternion = Matrix((right, up, back)).transposed().to_quaternion()
        cam.sensor_fit = "HORIZONTAL"
        cam.sensor_width = 36.0
        cam.lens = 36.0 * row["focalPx"] / w
        cam.shift_x = row["offsetX"] / w
        cam.shift_y = -row["offsetY"] / w
        cam.clip_start = max(0.1, ob.location.length - 3 * UNIT)
        cam.clip_end = 3000
        cam.display_size = 0.25
        ob["Output pixels"] = (w, h)
        ob["Phase degrees at center"] = row["phaseDeg"]
        ob["Sun vector"] = row["sunUnit"]
        card = sc.timeline_markers.new(name, frame=i)
        card.camera = ob
        sun.location = Vector(row["sunUnit"]) * 50
        sun.keyframe_insert("location", frame=i)
    sc.camera = sc.timeline_markers["north"].camera
    sc.render.resolution_x, sc.render.resolution_y = sc.camera["Output pixels"]
    sc.frame_set(1)
    for area in B.context.screen.areas:
        if area.type == "VIEW_3D":
            sp = area.spaces.active
            sp.overlay.show_overlays = False
            sp.clip_end = 3000
            sp.region_3d.view_perspective = "CAMERA"
    return sun


def bodies(sc, resolution=512):
    col = B.data.collections.new(
        "I    Visible system   /   one bar and equatorial plane"
    )
    sc.collection.children.link(col)
    # Parametric oblate figure. Analytic planetographic sampling in the shader.
    mesh = B.data.meshes.new("One bar   /   60,268 × 54,364 km")
    ob = object_in(col, "Saturn   /   OPAL 29 August 2025 A", mesh)
    n, m = resolution, resolution // 2
    angle = np.arange(n) * 2 * pi / n
    elev = np.arange(1, m)[:, None] * pi / m
    r = np.sin(elev) * UNIT
    points = np.empty((n * (m - 1) + 2, 3), np.float32)
    rows = points[:-2].reshape(m - 1, n, 3)
    rows[:, :, 0] = r * np.cos(angle)
    rows[:, :, 1] = r * np.sin(angle)
    rows[:, :, 2] = -(RP * UNIT / RE) * np.cos(elev)
    points[-2:] = [[0, 0, -RP * UNIT / RE], [0, 0, RP * UNIT / RE]]
    mesh.vertices.add(len(points))
    mesh.vertices.foreach_set("co", points.ravel())
    i = np.arange(n * (m - 2), dtype=np.int32)
    j = np.roll(i.reshape(-1, n), -1, axis=1).ravel()
    t = np.arange(n, dtype=np.int32)
    next_t = (t + 1) % n
    pole = np.full(n, n * (m - 1), dtype=np.int32)
    corners = np.concatenate(
        (
            np.column_stack((i, j, j + n, i + n)).ravel(),
            np.column_stack((pole, next_t, t)).ravel(),
            np.column_stack((pole + 1, t + len(i), next_t + len(i))).ravel(),
        )
    )
    starts = np.concatenate((4 * i, 4 * len(i) + np.arange(2 * n, dtype=np.int32) * 3))
    mesh.loops.add(len(corners))
    mesh.loops.foreach_set("vertex_index", corners)
    mesh.polygons.add(len(starts))
    mesh.polygons.foreach_set("loop_start", starts)
    mesh.polygons.foreach_set("use_smooth", np.ones(len(mesh.polygons), bool))
    mesh.update(calc_edges=True)
    assert not mesh.validate()
    # Extend geometry a few km beyond both zero edges. Clear areas are transparent.
    n = 4096
    pts = [
        (
            km * UNIT / RE * math.cos(2 * pi * k / n),
            km * UNIT / RE * math.sin(2 * pi * k / n),
            0,
        )
        for km in (66495.0, 141505.0)
        for k in range(n)
    ]
    quads = [(k, k + n, (k + 1) % n + n, (k + 1) % n) for k in range(n)]
    sheet = B.data.meshes.new("Equatorial sheet  •  true radius from ray hit")
    sheet.from_pydata(pts, [], quads)
    sheet.update()
    ring = object_in(col, "Rings   /   D to F", sheet)
    ob.select_set(True)
    B.context.view_layer.objects.active = ob
    return ob, ring


def save(out, stations):
    B.data.texts.new("00   •   Start here").write((HERE / "START.md").read_text())
    B.data.texts.new("Stations.json").write(json.dumps(stations, indent=2))
    for p in (HERE / f for f in ("build.py", "materials.py", "scene.py")):
        B.data.texts.new(p.name).write(p.read_text())
    B.context.preferences.filepaths.save_version = 0
    B.ops.wm.save_as_mainfile(filepath=str(out / "Saturn.blend"), compress=True)


def render(out, selected):
    sc = B.context.scene
    (out / "cycles").mkdir()
    (out / "linear").mkdir()
    start = time.monotonic()
    for name in selected:
        card = sc.timeline_markers[name]
        sc.frame_set(card.frame)
        sc.camera = card.camera
        sc.render.resolution_x, sc.render.resolution_y = sc.camera["Output pixels"]
        sc.cycles.samples = 128 if name in ("glance", "thumbnail") else 32
        sc.render.filepath = str(out / "cycles" / (name + ".png"))
        B.ops.render.render(write_still=True)
        # Archive radiance before Standard and the B2 review gain. Keep limb highlights.
        fmt = sc.render.image_settings
        fmt.file_format = "OPEN_EXR"
        fmt.color_depth = "32"
        fmt.exr_codec = "ZIP"
        B.data.images["Render Result"].save_render(
            str(out / "linear" / (name + ".exr")), scene=sc
        )
        fmt.file_format = "PNG"
        fmt.color_depth = "16"
        fmt.color_mode = "RGB"
        print(
            name, sc.cycles.samples, round(time.monotonic() - start, 2), "s", flush=True
        )
