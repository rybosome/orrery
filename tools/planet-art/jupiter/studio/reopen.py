"""Validate the saved project, with no call to the assembly code."""

import json
from pathlib import Path

import bpy as B

sc = B.context.scene
P = Path(B.data.filepath).parent
details = {
    "version": B.app.version_string,
    "scene": sc.name,
    "markers": [],
    "images": [],
    "nodes": 0,
}
for im in B.data.images:
    if im.type != "IMAGE" or im.source != "FILE":
        continue
    details["images"].append(
        {
            "name": im.name,
            "packed": bool(im.packed_file),
            "size": list(im.size),
            "transfer": im.colorspace_settings.name,
        }
    )
assert len(details["images"]) == 6 and all(z["packed"] for z in details["images"])
for m in sc.timeline_markers:
    details["markers"].append([m.frame, m.name, m.camera.name])
assert len(details["markers"]) == 28
details["nodes"] = sum(len(m.node_tree.nodes) for m in B.data.materials if m.node_tree)
assert all(
    im["transfer"] == ("Non-Color" if "optics" in im["name"] else "sRGB")
    for im in details["images"]
)
assert (
    sc.render.engine == "CYCLES"
    and sc.frame_current == 1
    and sc.render.resolution_x == 1500
)
(P / "reopen.json").write_text(json.dumps(details, indent=2))
for k in ["matched", "wake", "phase135", "hook"]:
    m = sc.timeline_markers[k]
    sc.frame_set(m.frame)
    sc.camera = m.camera
    w, h = sc.camera["Output pixels"]
    sc.render.resolution_x = w
    sc.render.resolution_y = h
    sc.render.filepath = str(P / "reopen" / (k + ".png"))
    B.ops.render.render(write_still=True)
