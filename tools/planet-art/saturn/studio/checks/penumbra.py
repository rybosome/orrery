"""Replace the material in memory and challenge the native analytic limb against Cycles light rays."""

import json
from math import pi, sqrt
from pathlib import Path

import bpy as B
from mathutils import Vector

assert B.app.background
ROOT = Path(B.data.filepath).parent
OUT = ROOT / "shadow"
OUT.mkdir(exist_ok=True)
sc = B.context.scene
for obj in sc.objects:
    if obj.name.startswith("Haze"):
        obj.hide_render = True
sc.view_settings.exposure = -1
sc.cycles.samples = 256
sc.render.resolution_x, sc.render.resolution_y = 232, 188
ring = next(o for o in sc.objects if o.name.startswith("Rings"))
globe = next(o for o in sc.objects if o.name.startswith("Saturn"))


def plain(item, label):
    ma = B.data.materials.new(label)
    ma.cycles.emission_sampling = "NONE"
    tree = ma.node_tree
    tree.nodes.clear()
    output = tree.nodes.new("ShaderNodeOutputMaterial")
    item.data.materials[0] = ma
    return tree, output


black, sink = plain(globe, "Occulter")
e = black.nodes.new("ShaderNodeEmission")
e.inputs["Color"].default_value = (0.0, 0.0, 0.0, 1.0)
black.links.new(e.outputs[0], sink.inputs[0])
analytic = ring.data.materials[0]
g = next(n for n in analytic.node_tree.nodes if n.type == "GROUP").node_tree
visibility = g.nodes["Solar visibility"].outputs[0]
e = g.nodes.new("ShaderNodeEmission")
g.links.new(visibility, e.inputs[0])
g.links.new(
    e.outputs[0], next(n for n in g.nodes if n.type == "GROUP_OUTPUT").inputs[0]
)
tree, out = plain(ring, "Unit scatter")
traced = ring.data.materials[0]
register = json.loads(B.data.texts["Stations.json"].as_string())
probes = {}
for name in ("north", "unlit"):
    d = register[name]
    card = sc.timeline_markers[name]
    sc.frame_set(card.frame)
    sc.camera = card.camera
    lens = card.camera.data
    S = Vector(d["sunUnit"])
    # Tangency where the ray from 1.78 R just clips Saturn.
    a = Vector((S.x, S.y, 0)).normalized()
    ortho = Vector((-a.y, a.x, 0))
    r = 1.78
    along = -sqrt((r * r - 1) * (1 + (60268**2 / 54364**2 - 1) * S.z**2) / (1 - S.z**2))
    later = sqrt(r * r - along**2)
    eye = Vector(d["cameraKm"]) / 60268
    W = eye.normalized()
    V = Vector(d["cameraUp"])
    U = V.cross(W).normalized()
    Q = max(
        (a * along + ortho * later, a * along - ortho * later), key=lambda q: q.dot(eye)
    )
    toward = Q - eye
    focal = 120000.0
    lens.lens = 36 * focal / sc.render.resolution_x
    lens.shift_x = -focal * toward.dot(U) / toward.dot(W) / sc.render.resolution_x
    lens.shift_y = -focal * toward.dot(V) / toward.dot(W) / sc.render.resolution_x
    kind = "ShaderNodeBsdfDiffuse" if eye.z * S.z > 0 else "ShaderNodeBsdfTranslucent"
    bsdf = tree.nodes.new(kind)
    bsdf.inputs[0].default_value = (
        pi / (next(o for o in sc.objects if o.type == "LIGHT").data.energy * abs(S.z)),
    ) * 3 + (1,)
    tree.links.new(bsdf.outputs[0], out.inputs[0])
    probes[name] = {
        "q": list(Q),
        "solar": list(S),
        "observer": list(eye),
        "focal": focal,
        "shiftX": lens.shift_x,
        "shiftY": lens.shift_y,
        "scatter": kind,
    }
    for key, ma in [("math", analytic), ("rays", traced)]:
        ring.data.materials[0] = ma
        sc.render.filepath = str(OUT / (name + "-" + key + ".png"))
        B.ops.render.render(write_still=True)
(OUT / "angles.json").write_text(json.dumps(probes, indent=2))
