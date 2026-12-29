"""Exercise editable native controls in memory. The .blend and base renders stay intact."""

import json
from pathlib import Path

import bpy

assert bpy.app.background
folder = Path(bpy.data.filepath).parent
shots = json.loads((folder / "stations.json").read_text())
out = folder / "checks/controls"
out.mkdir(parents=True, exist_ok=True)
s = bpy.context.scene
mat = next(o for o in s.objects if o.type == "MESH").active_material
layers = next(n for n in mat.node_tree.nodes if n.name.startswith("03"))
handle = next(o for o in s.objects if o.type == "EMPTY")


def render(station, key, adjustments, reverse=False):
    ref = shots[station]
    s.frame_set(ref["frame"])
    s.render.resolution_x = ref["width"]
    s.render.resolution_y = ref["height"]
    bpy.context.view_layer.update()
    for name in [
        "Deck contrast",
        "Cloud brightness",
        "Haze opacity",
        "Height response",
    ]:
        layers.inputs[name].default_value = adjustments.get(name, 1.0)
    if reverse:
        handle.animation_data_clear()
        x = s.camera.matrix_world.col[0].xyz.normalized()
        handle.location -= x * (2.0 * handle.location.dot(x))
        bpy.context.view_layer.update()
        assert handle.location.dot(x) < 0
    s.render.filepath = str(out / (station + "-" + key + ".png"))
    bpy.ops.render.render(write_still=True)
    print("CONTROL", station, key, flush=True)


for name in ["focus", "east-edge"]:
    render(name, "deep", {"Cloud brightness": 0.0})
    render(name, "cirrus", {"Deck contrast": 0.0})
    render(name, "clear", {"Haze opacity": 0.0})
    render(name, "low", {"Height response": 0.0})
    render(name, "plain", {"Cloud brightness": 0.0, "Deck contrast": 0.0})
render("focus", "sun-left", {}, True)
