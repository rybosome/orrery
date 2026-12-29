"""Audit and render a saved, packed scene in a new Blender process."""

import hashlib
import json
import sys
from pathlib import Path

import bpy
import numpy as np

assert bpy.app.background
src = Path(__file__).resolve().parent
studio = src.parent
root = studio.parents[2]
base = Path(bpy.data.filepath).parent
args = sys.argv[sys.argv.index("--") + 1 :] if "--" in sys.argv else []
out = Path(args[0]).resolve() if args else base
out.mkdir(parents=True, exist_ok=True)
for sub in ["renders", "checks", "linear"]:
    (out / sub).mkdir(exist_ok=True)
s = bpy.context.scene
assert s.render.engine == "CYCLES"
assert not s.cycles.use_denoising
assert s.view_settings.view_transform == "Standard"
assert s.view_settings.exposure == 0


def digest(data):
    return hashlib.sha256(data).hexdigest()


record = json.loads((studio / "manifest.json").read_text())
bench = json.loads((root / "docs/planet-art/neptune/benchmark/V89b.json").read_text())[
    "views"
]
stations = json.loads((base / "stations.json").read_text())
images = {}
for i in bpy.data.images:
    if i.type == "RENDER_RESULT":
        continue
    if i.name == "Viewer Node":
        continue
    name = Path(i.filepath).name
    ref = record["maps"]["full/" + name]
    assert i.packed_file
    check = digest(i.packed_file.data)
    assert check == ref["sha256"], (name, check, ref["sha256"])
    assert i.colorspace_settings.name == (
        "sRGB" if name == "color.png" else "Non-Color"
    )
    images[name] = {"sha256": check, "space": i.colorspace_settings.name}
assert len(images) == 2
mesh = next(o for o in s.objects if o.type == "MESH")
mat = mesh.active_material
graph = {g.name: len(g.nodes) for g in [mat.node_tree, *bpy.data.node_groups]}
m = mesh.data


def array(seq, key, shape, dtype="float32"):
    a = np.empty((len(seq), shape), dtype=dtype)
    seq.foreach_get(key, a.reshape(-1))
    return a.astype("float64") if dtype == "float32" else a


v = array(m.vertices, "co", 3)
f = 24341 / 24764
p = v / [10, 10, 10 * f]
err = np.abs(np.linalg.norm(p, axis=1) - 1).max() * 24764000
assert err < 5.0
idx = array(m.loops, "vertex_index", 1, "int32")[:, 0]
uv = array(m.uv_layers.active.data, "uv", 2)
normal = v / [1.0, 1.0, f * f]
u = np.arctan2(normal[:, 1], normal[:, 0]) / (2 * np.pi) + 0.5
w = np.arctan2(normal[:, 2], np.hypot(normal[:, 0], normal[:, 1])) / np.pi + 0.5
keep = np.abs(w[idx] - 0.5) < 0.4999
ue = abs((u[idx] - uv[:, 0] + 0.5) % 1 - 0.5)[keep].max() * 360
ve = abs(w[idx] - uv[:, 1])[keep].max() * 180
assert ue < 0.0001 and ve < 0.0001
assert abs(uv[:, 1].min() - 0.5 / 2048) < 1e-6
assert abs(uv[:, 1].max() - (1 - 0.5 / 2048)) < 1e-6
assert set(bench) - set(stations) == {"uranus"}
assert len(stations) == len(s.timeline_markers) == 47


def unit(x):
    return x / np.linalg.norm(x)


handle = next(o for o in s.objects if o.type == "EMPTY")
audit = {}
for key, station in stations.items():
    s.frame_set(station["frame"])
    bpy.context.view_layer.update()
    c = s.camera
    assert c.name == station["label"], (c.name, station)
    v = bench[key]
    k = v["camera"]
    matrix = np.array(c.matrix_world)
    R = matrix[:3, :3]
    p = matrix[:3, 3]
    q = unit(np.array(handle.matrix_world.translation))
    light = R.T @ q
    phase = np.degrees(np.arccos(np.clip(light[2], -1.0, 1.0)))
    assert light[0] > 0 and abs(light[1]) < 0.0001 and abs(phase - v["phase"]) < 0.0001
    eye = unit(p)
    assert np.max(np.abs(R[:, 2] - eye)) < 1e-5
    lat = np.degrees(np.arcsin(eye[2]))
    lon = np.degrees(np.arctan2(eye[1], eye[0])) % 360
    pole = R.T @ np.array([0.0, 0.0, 1.0])
    roll = np.degrees(np.arctan2(-pole[0], pole[1]))
    dist = np.linalg.norm(p) / 10
    diam = (
        2
        * c.data.lens
        * k["W"]
        / c.data.sensor_width
        / np.sqrt(dist**2 - 1 + (1 - f**2) * eye[2] ** 2)
    )
    assert abs((lon - v["eye_east_deg"] + 180) % 360 - 180) < 0.0001
    assert abs(lat - k["lat"]) < 0.0001 and abs(roll - k["roll"]) < 0.0001
    assert abs(dist - k["D"]) < 0.0001 and abs(diam - k["diam"]) < 0.001
    assert (
        abs(c.data.shift_x * k["W"] - k["dx"]) < 0.001
        and abs(c.data.shift_y * k["W"] - k["dy"]) < 0.001
    )
    audit[key] = {
        "eye_east": lon,
        "lat": lat,
        "roll": roll,
        "phase": phase,
        "diameter": diam,
        "D": dist,
        "lightScreen": light.tolist(),
    }
report = {
    "Blender": bpy.app.version_string,
    "render_samples": s.cycles.samples,
    "filter": s.cycles.pixel_filter_type,
    "filter_width": s.cycles.filter_width,
    "inputs": images,
    "nodes": graph,
    "vertices": len(m.vertices),
    "faces": len(m.polygons),
    "max_position_error_m": err,
    "max_east_degrees": ue,
    "max_latitude_degrees": ve,
    "stations": audit,
}
(out / "checks/audit.json").write_text(
    json.dumps(report, indent=2, default=float) + "\n"
)
print("AUDIT", len(stations), images, err, ue, ve, flush=True)
order = args[1:] or list(stations)
for key in order:
    station = stations[key]
    s.frame_set(station["frame"])
    s.render.resolution_x = station["width"]
    s.render.resolution_y = station["height"]
    bpy.context.view_layer.update()
    assert s.camera.name == station["label"]
    s.render.image_settings.file_format = "PNG"
    s.render.image_settings.color_mode = "RGB"
    s.render.image_settings.color_depth = "16"
    s.render.filepath = str(out / "renders" / (key + ".png"))
    bpy.ops.render.render(write_still=True)
    result = bpy.data.images["Render Result"]
    s.render.image_settings.file_format = "OPEN_EXR"
    s.render.image_settings.color_depth = "32"
    s.render.image_settings.color_mode = "RGB"
    s.render.image_settings.exr_codec = "ZIP"
    result.save_render(str(out / "linear" / (key + ".exr")), scene=s)
    print("DONE", key, flush=True)
