"""Audit the packed studio and rerender a chosen subset in isolation. No builder import."""

import hashlib
import json
import sys
from pathlib import Path

import bpy as B
import numpy as np
from mathutils import Vector

assert B.app.background
sc = B.context.scene
path = Path(B.data.filepath).parent
assert not B.data.libraries and sc.render.engine == "CYCLES" and sc.frame_current == 1
assert sc.camera == sc.timeline_markers["north"].camera
details = {
    "version": B.app.version_string,
    "scene": sc.name,
    "textures": {},
    "shaderGroups": {},
    "stations": {},
}
register = json.loads(B.data.texts["Stations.json"].as_string())
assert any(o.name.startswith("Haze") for o in sc.objects)
assert len(register) == len(sc.timeline_markers) == 38
for im in B.data.images:
    if im.source != "FILE":
        continue
    assert im.packed_file and im.packed_file.size > 0
    assert im.colorspace_settings.name == (
        "sRGB" if "August" in im.name else "Non-Color"
    )
    row = {
        "size": list(im.size),
        "bits": im.depth,
        "space": im.colorspace_settings.name,
        "bytes": im.packed_file.size,
        "packedSha256": hashlib.sha256(im.packed_file.data).hexdigest(),
    }
    if "UVIS" in im.name:
        pixels = np.empty(len(im.pixels), np.float32)
        im.pixels.foreach_get(pixels)
        assert im.alpha_mode == "CHANNEL_PACKED"
        row["rgba32le"] = hashlib.sha256(pixels).hexdigest()
        row["max"] = pixels.reshape(-1, 4).max(0).tolist()
    details["textures"][im.name] = row
assert len(details["textures"]) == 3
for g in B.data.node_groups:
    assert g.animation_data and all(
        c.driver.is_valid and c.driver.type == "AVERAGE"
        for c in g.animation_data.drivers
    )
    details["shaderGroups"][g.name] = {
        "nodes": len(g.nodes),
        "drivers": len(g.animation_data.drivers),
        "inputs": {
            item.name: item.default_value
            for item in g.interface.items_tree
            if item.in_out == "INPUT"
        },
    }
assert len(details["shaderGroups"]) == 3
light = next(o for o in sc.objects if o.type == "LIGHT")
body = next(o for o in sc.objects if o.name.startswith("Saturn"))
a, c = 60268, 54364
points = np.empty((len(body.data.vertices), 3), np.float32)
body.data.vertices.foreach_get("co", points.ravel())
error = np.abs(
    np.linalg.norm(points.astype(float) * np.array((1, 1, a / c)), axis=1) / 10 - 1
)
details["figure"] = {
    "vertices": len(points),
    "worstVertexErrorKm": float(error.max() * a),
    "metersPerUnit": sc.unit_settings.scale_length,
}
assert error.max() * a < 0.01
for marker in sorted(sc.timeline_markers, key=lambda m: m.frame):
    sc.frame_set(marker.frame)
    name = marker.name
    obj = marker.camera
    assert sc.camera == obj
    d = register[name]
    direction = light.matrix_world.to_quaternion() @ Vector((0, 0, 1))
    up = obj.matrix_world.to_quaternion() @ Vector((0, 1, 0))
    back = obj.matrix_world.to_quaternion() @ Vector((0, 0, 1))
    test = Vector(d["cameraKm"])
    offset = (obj.location * (a / 10) - test).length
    wid, hei = obj["Output pixels"]
    assert (wid, hei) == (d["width"], d["height"])
    errors = [
        abs(wid * obj.data.lens / 36 - d["focalPx"]),
        abs(wid * obj.data.shift_x - d["offsetX"]),
        abs(wid * obj.data.shift_y + d["offsetY"]),
    ]
    light_err = (direction - Vector(d["sunUnit"])).length
    up_err = (up - Vector(d["cameraUp"])).length
    back_err = (back - test.normalized()).length
    assert (
        max(up_err, back_err, light_err) < 1e-6 and max(errors) < 0.02 and offset <= 1
    ), (name, up_err, back_err, light_err, errors, offset)
    details["stations"][name] = {
        "frame": marker.frame,
        "deltaKm": offset,
        "upVectorError": up_err,
        "viewVectorError": back_err,
        "sunVectorError": light_err,
        "lensAndShiftErrorPx": errors,
    }
(path / "audit.json").write_text(json.dumps(details, indent=2) + "\n")
print(
    "Verified",
    len(register),
    "cameras and",
    sum(v["nodes"] for v in details["shaderGroups"].values()),
    "nodes",
    flush=True,
)
names = sys.argv[sys.argv.index("--") + 1 :]
sample_count = sc.cycles.samples
for name in names:
    marker = sc.timeline_markers[name]
    sc.frame_set(marker.frame)
    sc.render.resolution_x, sc.render.resolution_y = marker.camera["Output pixels"]
    sc.cycles.samples = 128 if name in ("glance", "thumbnail") else sample_count
    for folder, kind, bits, suffix in [
        ("reopen", "PNG", "16", ".png"),
        ("linear-check", "OPEN_EXR", "32", ".exr"),
    ]:
        target = path / folder
        target.mkdir(exist_ok=True)
        fmt = sc.render.image_settings
        fmt.file_format = kind
        fmt.color_depth = bits
        fmt.color_mode = "RGB"
        dest = str(target / (name + suffix))
        if kind == "PNG":
            sc.render.filepath = dest
            B.ops.render.render(write_still=True)
        else:
            fmt.exr_codec = "ZIP"
            B.data.images["Render Result"].save_render(dest, scene=sc)
