"""Build and audit the editable Venus v1 reference in isolated Blender 5.3."""

import json
import math
import sys
import time
from hashlib import sha256
from pathlib import Path

import bpy as B
import numpy as np
from mathutils import Matrix, Vector

HERE = Path(__file__).resolve().parent
sys.dont_write_bytecode = True
sys.path.insert(0, str(HERE))
import materials as M

STATIONS = json.loads((HERE / "stations.json").read_text())
FLIGHT = json.loads((HERE / "flight.json").read_text())
EPOCH = 535760153.36768335
SUN_NAME = "Sol   •   move to relight"
ROOT_NAME = "Venus   •   art controls"
CLOCK_NAME = "Clock   •   saved epochs"
FPS = 30
FAST, SLOW, TRAVEL = 101, 301, 2201
ARCHIVE = {
    "glance",
    "portrait",
    "fold",
    "thin",
    "sol-tilted",
    "sol-focus-j2000",
    "flux-0",
    "flux-170",
    "flux-175",
}
START = time.monotonic()


def write_json(path, data):
    path.write_text(json.dumps(data, indent=2, ensure_ascii=False) + "\n")


def intro():
    B.ops.wm.read_factory_settings(use_empty=True)
    sc = B.context.scene
    sc.name = "Venus   /   The deeper fold   •   v1"
    sc.render.engine = "CYCLES"
    c = sc.cycles
    c.samples = 16
    c.preview_samples = 8
    c.use_preview_denoising = False
    c.use_adaptive_sampling = c.use_denoising = c.use_animated_seed = False
    c.use_light_tree = False
    c.max_bounces = c.diffuse_bounces = c.glossy_bounces = 0
    c.transparent_max_bounces = c.min_transparent_bounces = 8
    c.pixel_filter_type = "BOX"
    sc.render.use_persistent_data = True
    sc.render.resolution_x = sc.render.resolution_y = 800
    sc.render.resolution_percentage = 100
    sc.render.image_settings.file_format = "PNG"
    sc.render.image_settings.color_depth = "16"
    sc.render.image_settings.color_mode = "RGB"
    sc.render.dither_intensity = 0
    sc.render.fps = FPS
    sc.render.filepath = "//renders/venus-"
    sc.view_settings.view_transform = "Standard"
    sc.view_settings.look = "None"
    sc.view_settings.exposure = 0
    sc.world = B.data.worlds.new("Space   /   zero radiance")
    sc.world.color = (0, 0, 0)
    sc.world.node_tree.nodes["Background"].inputs["Color"].default_value = (0, 0, 0, 1)
    sc.unit_settings.system = "METRIC"
    sc.unit_settings.scale_length = M.R * 1000
    sc.unit_settings.length_unit = "KILOMETERS"
    sc["Epoch ET s"] = EPOCH
    sc["Frame convention"] = "IAU_VENUS   /   X prime • Y 90° E • Z north"
    sc.frame_start, sc.frame_end = 1, TRAVEL + len(FLIGHT) - 1
    return sc


def collection(sc, name):
    result = B.data.collections.new(name)
    sc.collection.children.link(result)
    return result


def object_in(col, name, data=None):
    ob = B.data.objects.new(name, data)
    col.objects.link(ob)
    return ob


def sphere(col, name, km, segments=128, guard=0.0):
    B.ops.mesh.primitive_uv_sphere_add(
        segments=segments,
        ring_count=segments // 2,
        radius=(km + guard) / M.R,
        calc_uvs=False,
    )
    ob = B.context.object
    ob.name = name
    ob.data.name = name
    ob["Radius km"] = km
    ob["Support margin km"] = guard
    for existing in tuple(ob.users_collection):
        existing.objects.unlink(ob)
    col.objects.link(ob)
    ob.data.polygons.foreach_set("use_smooth", np.ones(len(ob.data.polygons), bool))
    ob.select_set(False)
    return ob


def rig(sc):
    art = collection(sc, "I     •     Direction & controls")
    controls = object_in(art, ROOT_NAME)
    controls.empty_display_type = "SPHERE"
    controls.empty_display_size = 1.08
    for key, value, lo, hi, description in [
        ("Drift h", 0.0, -108.0, 108.0, "Hours to add to the saved cloud clock"),
        ("Cloud relief", 1.0, 0.0, 2.0, "Contrast of both levels about the cream base"),
        (
            "Layer km",
            9.0,
            0.1,
            20.0,
            "Virtual separation in the parallax and cast paths",
        ),
        ("Shadow weight", 0.24, 0.0, 1.0, "Cast shadow contrast"),
        ("Haze scale", 1.0, 0.0, 2.0, "Optical depth of high haze"),
        (
            "Review curve",
            1.0,
            0.0,
            1.0,
            "One for display. Zero for scene-linear EXR output",
        ),
    ]:
        controls[key] = value
        controls.id_properties_ui(key).update(
            min=lo, max=hi, default=value, description=description
        )
    clock = object_in(art, CLOCK_NAME)
    clock.empty_display_size = 0.12
    lamp = B.data.lights.new("Finite sun   /   relative energy", "SUN")
    sun = object_in(art, SUN_NAME, lamp)
    follow = sun.constraints.new(type="TRACK_TO")
    follow.target = controls
    follow.track_axis = "TRACK_NEGATIVE_Z"
    follow.up_axis = "UP_Y"
    col = collection(sc, "II     •     Body-fixed cloud globe")
    # Tiny conservative mesh padding covers chordal tessellation error.
    # The native material enforces the exact optical edge at 6,121.8 km.
    objs = {
        "deck": sphere(col, "Cloud tops   /   70 km", M.R, 384, 0.6),
        "air": sphere(col, "Haze   /   4.3 km scale height", M.R + 35, 256, 1),
    }
    objs["air"].display_type = "WIRE"
    for title, km, rgb in [
        ("Lower reference   /   61 km", M.R - 9, (0.43, 0.29, 0.2)),
        ("Solid figure   /   always occulted", 6051.8, (0.20, 0.13, 0.08)),
    ]:
        ob = sphere(col, title, km)
        ma = B.data.materials.new(title)
        ma.diffuse_color = (*rgb, 1)
        ob.data.materials.append(ma)
    return objs, controls, clock, sun


def key_property(obj, name, value, frame):
    obj[name] = float(value)
    obj.keyframe_insert(data_path=f'["{name}"]', frame=frame)


def station_state(row, frame, clock, sun, elapsed=0):
    distance = row.get("sunDistanceKm", M.MEAN_KM)
    sun.location = Vector(row["sun"]) * 6
    sun.data.angle = 2 * math.asin(M.SOLAR_KM / distance)
    sun.data.energy = (M.MEAN_KM / distance) ** 2
    sun.keyframe_insert("location", frame=frame)
    sun.data.keyframe_insert("angle", frame=frame)
    sun.data.keyframe_insert("energy", frame=frame)
    h = (row.get("etSec", EPOCH) - EPOCH) / 3600
    for name, value in [
        ("Upper turn", math.fmod(3.325 * h / 360, 1)),
        ("Lower turn", math.fmod(3.325 * h * 0.833 / 360, 1)),
        ("Zone rad", math.fmod(h / 11, math.tau)),
        ("Wave rad", math.fmod(h / 9, math.tau)),
        ("Elapsed h", elapsed),
    ]:
        key_property(clock, name, value, frame)


def station_camera(ob, row, frame=None):
    d = row["rangeKm"] / M.R
    w, h = row["canvas"]
    radius_px = 0.5 * row["diameter"]
    focal = radius_px * math.sqrt(d * d - 1)
    x, y = row.get("offsetRxy", (0.0, 0.0))
    ob.location = Vector(row["eye"]) * d
    ob.rotation_mode = "QUATERNION"
    rot = Matrix([row[k] for k in ("right", "up", "eye")]).transposed().to_quaternion()
    if frame and frame > TRAVEL and ob.rotation_quaternion.dot(rot) < 0:
        rot.negate()
    ob.rotation_quaternion = rot
    cam = ob.data
    cam.sensor_fit = "HORIZONTAL"
    cam.sensor_width = 18 if d > 100 else 36
    cam.lens = cam.sensor_width * focal / w
    cam.shift_x, cam.shift_y = radius_px * x / w, radius_px * y / w
    cam.clip_start = max(0.01, d - 5) if not frame else 0.01
    cam.clip_end = 600
    cam.display_size = 0.10
    ob["Output pixels"] = [w, h]
    if frame:
        for prop in ("location", "rotation_quaternion"):
            ob.keyframe_insert(prop, frame=frame)
        for prop in ("lens", "shift_x", "shift_y"):
            cam.keyframe_insert(prop, frame=frame)
    else:
        ob["Centre phase deg"] = float(row["phase"])
        ob["Distance km"] = float(row["rangeKm"])


def flight_frame(sample):
    phase, km, dia, x, y = sample
    row = STATIONS["portrait"]
    eye, right = map(Vector, (row["eye"], row["right"]))
    angle = math.radians(phase - 40)
    c, s = math.cos(angle), math.sin(angle)
    return row | {
        "phase": phase,
        "eye": eye * c - right * s,
        "right": right * c + eye * s,
        "rangeKm": km,
        "diameter": dia,
        "canvas": [1024, 768],
        "offsetRxy": [x, y],
    }


def cameras(sc, clock, sun):
    cols = [
        collection(sc, label)
        for label in (
            "III     •     Approved studies",
            "IV     •     Sol cameras",
            "V     •     Flights",
        )
    ]
    for i, (name, row) in enumerate(STATIONS.items(), 1):
        w, h = row["canvas"]
        label = f"{i:02d}   {name}   /   {w} × {h}"
        cam = object_in(
            cols[int(name.startswith("sol-"))], label, B.data.cameras.new(label)
        )
        station_camera(cam, row)
        station_state(row, i, clock, sun)
        sc.timeline_markers.new(name, frame=i).camera = cam
    for i, seconds, hours, label in [
        (FAST, 6, 6, "3,600×   •   six hours"),
        (SLOW, 60, 1, "60×   •   one hour"),
    ]:
        sc.timeline_markers.new(label, frame=i).camera = sc.timeline_markers[
            "clock"
        ].camera
        station_state(STATIONS["clock"], i, clock, sun)
        station_state(STATIONS["clock"], i + FPS * seconds, clock, sun, hours)
    flight = object_in(
        cols[2], "Passage   /   1024 × 768", B.data.cameras.new("Passage")
    )
    station_state(STATIONS["portrait"], TRAVEL, clock, sun)
    sc.timeline_markers.new("Passage   •   18 s", frame=TRAVEL).camera = flight
    for j, sample in enumerate(FLIGHT):
        station_camera(flight, flight_frame(sample), TRAVEL + j)
    for action in B.data.actions:
        for layer in action.layers:
            for strip in layer.strips:
                for bag in strip.channelbags:
                    for curve in bag.fcurves:
                        for key in curve.keyframe_points:
                            key.interpolation = "LINEAR"
    sc.frame_set(1)
    sc.camera = sc.timeline_markers["portrait"].camera


def make(out, fields):
    sc = intro()
    objs, controls, clock, sun = rig(sc)
    cameras(sc, clock, sun)
    images = {}
    for stem in ("weather", "optics"):
        path = fields / (stem + ".png")
        image = B.data.images.load(str(path))
        assert list(image.size) == [4096, 2048]
        image.colorspace_settings.name = "Non-Color"
        image.pack()
        image["SHA256"] = sha256(path.read_bytes()).hexdigest()
        image.filepath_raw = "//maps/" + path.name
        images[stem] = image
    M.build(objs, sun, controls, clock, images)
    controls.select_set(True)
    B.context.view_layer.objects.active = controls
    for area in B.context.screen.areas:
        if area.type == "VIEW_3D":
            sp = area.spaces.active
            sp.overlay.show_overlays = False
            sp.region_3d.view_perspective = "CAMERA"
            sp.region_3d.view_camera_zoom = 12
        if area.type == "PROPERTIES":
            area.spaces.active.context = "OBJECT"
    files = (
        "START.md",
        "stations.json",
        "flight.json",
        "scene.py",
        "materials.py",
        "graph.py",
    )
    for name in files:
        label = "00   •   Start here" if name == "START.md" else name
        B.data.texts.new(label).write((HERE / name).read_text())
    B.context.preferences.filepaths.save_version = 0
    B.context.view_layer.update()
    B.ops.wm.save_as_mainfile(filepath=str(out / "Venus.blend"), compress=True)
    return sc


def audit(sc, out, task):
    images = {}
    for im in B.data.images:
        if im.name not in ("weather.png", "optics.png"):
            continue
        assert im.packed_file is not None and im.colorspace_settings.name == "Non-Color"
        digest = sha256(im.packed_file.data).hexdigest()
        assert digest == im["SHA256"]
        images[im.name] = digest
    assert len(images) == 2
    nodes = sum(len(tree.nodes) for tree in B.data.node_groups)
    drivers = [
        f
        for t in B.data.node_groups
        if t.animation_data
        for f in t.animation_data.drivers
    ]
    assert nodes > 200 and len(drivers) >= 12 and all(d.is_valid for d in drivers)
    checks = {}
    sun = B.data.objects[SUN_NAME]
    for name, row in STATIONS.items():
        card = sc.timeline_markers[name]
        sc.frame_set(card.frame)
        cam = card.camera
        assert sc.camera == cam, name
        d = cam.location.length
        radius = 0.5 * row["diameter"]
        w = row["canvas"][0]
        expected = radius * math.sqrt(d * d - 1)
        fitted = cam.data.lens * w / cam.data.sensor_width
        err = abs(fitted - expected)
        assert err < 0.04, (name, err, fitted, expected)
        assert (sun.location.normalized() - Vector(row["sun"])).length < 2e-6, name
        rot = cam.rotation_quaternion.to_matrix().transposed()
        for i, axis in enumerate(("right", "up", "eye")):
            assert (rot[i] - Vector(row[axis])).length < 2e-6
        assert abs(d * M.R - row["rangeKm"]) < max(0.04, row["rangeKm"] * 2e-7)
        checks[name] = {
            "frame": card.frame,
            "focalPx": fitted,
            "focalErrorPx": err,
            "sunAngularDiameter": sun.data.angle,
            "irradiance": sun.data.energy,
        }
    for i, expected in [
        (FAST, 0),
        (FAST + 3 * FPS, 3),
        (SLOW + 30 * FPS, 0.5),
        (SLOW + 60 * FPS, 1.0),
        (TRAVEL + 539, 0),
    ]:
        sc.frame_set(i)
        assert abs(B.data.objects[CLOCK_NAME]["Elapsed h"] - expected) < 1e-5, i
    sc.frame_set(1)
    write_json(
        out / (task + ".json"),
        {
            "blender": B.app.version_string,
            "engine": sc.render.engine,
            "packed": images,
            "stations": checks,
            "nativeNodes": nodes,
            "drivers": len(drivers),
            "flightFrames": len(FLIGHT),
            "fps": sc.render.fps,
        },
    )


def save(sc, path):
    path.parent.mkdir(parents=True, exist_ok=True)
    sc.render.filepath = str(path)
    B.ops.render.render(write_still=True)
    if not path.is_file():
        raise RuntimeError("Missing render " + str(path))
    print(
        path.name,
        sc.cycles.samples,
        "spp",
        round(time.monotonic() - START, 2),
        "s",
        flush=True,
    )


def stills(sc, out, task, names):
    for name in names:
        marker = sc.timeline_markers[name]
        sc.frame_set(marker.frame)
        sc.camera = marker.camera
        sc.render.resolution_x, sc.render.resolution_y = sc.camera["Output pixels"]
        sc.cycles.samples = {
            "glance": 64,
            "focus": 32,
            "fold": 6,
            "large": 6,
            "sol-hairline": 40,
            "sol-backlit": 40,
            "flux-0": 16,
            "flux-170": 20,
            "flux-175": 20,
        }.get(name, 12)
        folder = "registered" if name.startswith("sol-") else "cycles"
        path = out / folder / (name.removeprefix("sol-") + ".png")
        if task == "reopen":
            path = out / "reopened" / (name + ".png")
        save(sc, path)
        if name in ARCHIVE and task == "build":
            owner = B.data.objects[ROOT_NAME]
            owner["Review curve"] = 0.0
            owner.update_tag()
            fmt = sc.render.image_settings
            fmt.file_format = "OPEN_EXR"
            fmt.color_mode = "RGB"
            fmt.color_depth = "32"
            fmt.exr_codec = "ZIP"
            save(sc, out / "linear" / (name + ".exr"))
            fmt.file_format = "PNG"
            fmt.color_mode = "RGB"
            fmt.color_depth = "16"
            owner["Review curve"] = 1.0
            owner.update_tag()


def movie(sc, out):
    sc.cycles.samples = 4
    sc.render.image_settings.color_depth = "8"
    sc.render.resolution_x = sc.render.resolution_y = 480
    for i in range(6 * FPS + 1):
        sc.frame_set(FAST + i)
        save(sc, out / "motion" / f"{i:04d}.png")


def main():
    folder, task, *args = sys.argv[sys.argv.index("--") + 1 :]
    out = Path(folder)
    if task == "build":
        fields, *args = args
        sc = make(out, Path(fields))
    else:
        sc = B.context.scene
    audit(sc, out, task)
    if task == "film":
        movie(sc, out)
    else:
        stills(sc, out, task, list(STATIONS) if args == ["all"] else args)


if __name__ == "__main__":
    main()
