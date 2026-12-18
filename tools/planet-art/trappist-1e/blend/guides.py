"""Spherical control editor. Geometry Nodes projection adapted from TRAPPIST-1 d."""

import json
import math
import sys
from pathlib import Path

import bpy

SHELL = 10.036
LABEL = "03  /  Original spherical controls.json"


def display_group():
    """A non-destructive spherical projection of the straight control segments."""
    import bpy

    tree = bpy.data.node_groups.new("Geography   /   Spherical guides", "GeometryNodeTree")
    tree.is_modifier = True
    tree.interface.new_socket(name="Curve", in_out="INPUT", socket_type="NodeSocketGeometry")
    edges = tree.interface.new_socket(name="Show half-widths", in_out="INPUT", socket_type="NodeSocketBool")
    edges.default_value = False
    edges.description = "Draw two flanking lines at the nominal angular half-width"
    color = tree.interface.new_socket(name="Guide color", in_out="INPUT", socket_type="NodeSocketMaterial")
    tree.interface.new_socket(name="Guides", in_out="OUTPUT", socket_type="NodeSocketGeometry")

    def node(cls, label, x, y, **options):
        n = tree.nodes.new(cls)
        n.name = n.label = label
        n.location = (x, y)
        n.width = 176
        for k, v in options.items():
            setattr(n, k, v)
        return n

    def feed(n, *args):
        for index, val in enumerate(args):
            if isinstance(val, bpy.types.NodeSocket):
                tree.links.new(val, n.inputs[index])
            elif val is not None:
                n.inputs[index].default_value = val
        return n.outputs[0]

    def vec(op, label, x, y, a, b=None):
        n = node("ShaderNodeVectorMath", label, x, y, operation=op)
        return feed(n, a, None, None, b) if op == "SCALE" else feed(n, a, b)

    inp = node("NodeGroupInput", "Native control knots", -1430, 650)
    sampled = node("GeometryNodeResampleCurve", "Subdivide chords", -1180, 650)
    sampled.inputs["Mode"].default_value = "Length"
    sampled.inputs["Length"].default_value = 0.007
    path = feed(sampled, inp.outputs["Curve"])
    xyz = node("GeometryNodeInputPosition", "Knot position", -1430, 350).outputs[0]
    up = vec("NORMALIZE", "Radial direction", -1180, 350, xyz)
    tangent = node("GeometryNodeInputTangent", "Course", -1180, 75).outputs[0]
    side = vec("CROSS_PRODUCT", "Cross-track axis", -935, 145, up, tangent)
    unit = vec("NORMALIZE", "Cross-track unit", -685, 145, side)
    r = node("GeometryNodeInputRadius", "Half-width in degrees", -1180, -235).outputs[0]
    rad = feed(node("ShaderNodeMath", "To radians", -935, -215, operation="RADIANS"), r)
    slope = feed(node("ShaderNodeMath", "Tangent", -685, -215, operation="TANGENT"), rad)
    offset = vec("SCALE", "Lateral offset", -440, 135, unit, slope)

    # Normalize each point of the polyline after resampling. This preserves the
    # chord parameter used in terrain.cpp while keeping long spans above ground.
    def wire(label, direction, y, width):
        pos = vec("SCALE", label + " radius", 280, y, direction, SHELL)
        surf = feed(node("GeometryNodeSetPosition", label, 525, y), path, None, pos)
        line = feed(node("GeometryNodeSetCurveRadius", "Reset line weight", 755, y), surf, None, 1.0)
        profile = node("GeometryNodeCurvePrimitiveCircle", "Wire", 755, y - 175)
        profile.inputs["Radius"].default_value = width
        profile.inputs["Resolution"].default_value = 6
        tube = node("GeometryNodeCurveToMesh", "Viewport tube", 990, y)
        tube.inputs["Fill Caps"].default_value = True
        return feed(tube, line, profile.outputs[0])

    center = wire("Axis", up, 640, 0.005)
    sides = node("GeometryNodeJoinGeometry", "Margins", 1220, -80)
    for label, op, y in (("Left", "ADD", 170), ("Right", "SUBTRACT", -305)):
        v = vec(op, label + " offset", -200, y, up, offset)
        v = vec("NORMALIZE", label + " direction", 40, y, v)
        tree.links.new(wire(label, v, y, 0.002), sides.inputs[0])
    show = node("GeometryNodeSwitch", "Width guides", 1440, 0, input_type="GEOMETRY")
    margins = feed(show, inp.outputs["Show half-widths"], None, sides.outputs[0])
    joined = node("GeometryNodeJoinGeometry", "Combine", 1675, 510)
    tree.links.new(margins, joined.inputs[0])
    tree.links.new(center, joined.inputs[0])
    tint = node("GeometryNodeSetMaterial", "Layer color", 1900, 510)
    out = node("NodeGroupOutput", "Display only", 2130, 510)
    tree.links.new(feed(tint, joined.outputs[0], None, inp.outputs["Guide color"]), out.inputs[0])
    return tree, color.identifier


def direction(x, y):
    a, b = math.radians(x), math.radians(y)
    return (SHELL * math.cos(a) * math.cos(b), SHELL * math.sin(a) * math.cos(b), SHELL * math.sin(b), 1.0)


def create_guides(root):
    source = (Path(root) / "controls.json").read_text()
    bpy.data.texts.new(LABEL).write(source)
    bpy.data.texts.new("04  /  Export coast controls.py").write(Path(__file__).read_text())
    bpy.data.texts.new(
        "02  /  Editing the islands"
    ).write("""The hidden Shore and relief collection contains the spherical design.
Reveal the parent collection in the Outliner. Separate subcollections contain
the ocean outline, lobes, floes, shields, summit anchors and basement ridges.
A curve point is one longitude and latitude. Move it around the origin in Edit
Mode, keeping radial direction. The display modifier returns the line to its
editor shell. Peak centers are single-point curves. Use their origin rays in
Edit Mode. Change width_km and strength_km in Object Properties where present.
The line is a guide. Detail and the cardinal smoothing are added on rebuild.
Use the command line with the exporter in tools/planet-art/trappist-1e/blend/guides.py.
Export to a fresh file, supply it to ground.sh via CUSTOM, and rebuild from
that directory. The untouched survey is embedded here as text block 03.
The original meshes and controls are never required to write over a prior build.
""")
    group = bpy.data.collections.new("Shore and relief   /   Show with eye")
    bpy.context.scene.collection.children.link(group)
    group.hide_render = True
    graph, slot = display_group()
    colors = {
        "sea": (0.12, 0.67, 1),
        "rock": (0.98, 0.35, 0.06),
        "ice": (0.36, 0.92, 0.85),
        "rise": (0.62, 0.25, 0.82),
        "peak": (1, 0.82, 0.35),
        "floe": (0.93, 0.34, 0.75),
    }
    layers = {}
    for index, row in enumerate(json.loads(source)):
        k = row["kind"]
        if k not in layers:
            layer = bpy.data.collections.new("Shape   /   " + k.title())
            group.children.link(layer)
            mat = bpy.data.materials.new("Guide   /   " + k.title())
            mat.diffuse_color = (*colors[k], 1)
            layers[k] = (layer, mat)
        layer, mat = layers[k]
        name = f"{index + 1:02d}   {k}   /   " + row["name"]
        data = bpy.data.curves.new(name, "CURVE")
        data.dimensions = "3D"
        data.resolution_u = 1
        data.materials.append(mat)
        spline = data.splines.new("POLY")
        pts = row["points"]
        spline.points.add(len(pts) - 1)
        for pt, (x, y) in zip(spline.points, pts):
            pt.co = direction(x, y)
            pt.radius = math.degrees(row.get("radius", 1) / 5868)
        spline.use_cyclic_u = k in {"sea", "rock", "ice", "floe"}
        obj = bpy.data.objects.new(name, data)
        layer.objects.link(obj)
        obj.color = mat.diffuse_color
        obj.hide_render = True
        obj["control_index"] = index
        if k in {"rock", "peak", "rise"}:
            obj["strength_km"] = row["strength"]
        if "radius" in row:
            obj["width_km"] = row["radius"]
        if len(pts) > 1:
            mod = obj.modifiers.new("Follow the sphere", "NODES")
            mod.node_group = graph
            getattr(mod.properties.inputs, slot).value = mat
            mod.show_render = False
            mod.show_in_editmode = True
        else:
            obj.show_name = True
    for block in bpy.data.texts:
        block.use_fake_user = True
        block.cursor_set(0)
    bpy.context.view_layer.update()

    def find(layer):
        if layer.collection == group:
            layer.hide_viewport = True
        else:
            for child in layer.children:
                find(child)

    find(bpy.context.view_layer.layer_collection)


def export(path):
    rows = json.loads(bpy.data.texts[LABEL].as_string())
    seen = set()
    for ob in bpy.context.scene.objects:
        if "control_index" not in ob:
            continue
        i = ob["control_index"]
        assert i not in seen and len(ob.data.splines) == 1
        seen.add(i)
        row = rows[i]
        pts = []
        if "strength_km" in ob:
            row["strength"] = ob["strength_km"]
        if "width_km" in ob:
            row["radius"] = ob["width_km"]
        for j, v in enumerate(ob.data.splines[0].points):
            xyz = ob.matrix_world @ v.co.xyz
            if xyz.length < 0.00001:
                raise ValueError(ob.name)
            x, y, z = xyz
            q = [
                round(math.degrees(math.atan2(y, x)), 7),
                round(math.degrees(math.atan2(z, math.hypot(x, y))), 7),
            ]
            if (
                j < len(row["points"])
                and math.dist(direction(*row["points"][j])[:3], tuple(xyz.normalized() * SHELL)) < 3e-6
            ):
                q = row["points"][j]
            pts.append(q)
        row["points"] = pts
    assert len(rows) == len(seen)
    with Path(path).open("x") as stream:
        stream.write(json.dumps(rows, indent=2) + "\n")


if __name__ == "__main__" and "--export" in sys.argv:
    export(sys.argv[sys.argv.index("--export") + 1])
