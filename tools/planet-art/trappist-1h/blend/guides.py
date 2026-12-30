"""Spherical control editor. Geometry Nodes projection adapted from TRAPPIST-1 e and g."""

import json
import math
import sys
from pathlib import Path

import bpy

SHELL = 10.036
LABEL = "03  /  Original spherical controls.json"


def display_group(point=False):
    """A non-destructive spherical projection of the straight control segments."""

    title = "Crater radii" if point else "Spherical guides"
    tree = bpy.data.node_groups.new("The Missing Rim   /   " + title, "GeometryNodeTree")
    tree.is_modifier = True
    tree.interface.new_socket(name="Curve", in_out="INPUT", socket_type="NodeSocketGeometry")
    if not point:
        edges = tree.interface.new_socket(
            name="Show half-widths", in_out="INPUT", socket_type="NodeSocketBool"
        )
        edges.default_value = False
        edges.description = "Draw two flanking lines at the nominal angular half-width"
    color = tree.interface.new_socket(
        name="Guide color", in_out="INPUT", socket_type="NodeSocketMaterial"
    )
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
    if point:
        # A single editable knot is the impact center. Treat it as an
        # axis, and project a circular angular distance around that axis.
        position = node("GeometryNodeInputPosition", "Position", -1430, 215).outputs[0]
        radius = node("GeometryNodeInputRadius", "Baked radius", -1430, 30).outputs[0]

        def sample(field, name, kind, y):
            n = node("GeometryNodeSampleIndex", name, -1150, y, data_type=kind, domain="POINT")
            tree.links.new(inp.outputs["Curve"], n.inputs["Geometry"])
            tree.links.new(field, n.inputs["Value"])
            n.inputs["Index"].default_value = 0
            return n.outputs["Value"]

        axis = vec(
            "NORMALIZE", "Impact center", -900, 480, sample(position, "Center", "FLOAT_VECTOR", 490)
        )
        degrees = sample(radius, "Angular radius", "FLOAT", 5)
        rad = feed(node("ShaderNodeMath", "Radians", -910, 10, operation="RADIANS"), degrees)
        tan = feed(node("ShaderNodeMath", "Tangent", -660, 10, operation="TANGENT"), rad)
        basis = node("FunctionNodeAlignRotationToVector", "Point outward", -660, 520, axis="Z")
        tree.links.new(axis, basis.inputs["Vector"])
        ring = node("GeometryNodeCurvePrimitiveCircle", "Rim", -380, 150)
        ring.inputs["Resolution"].default_value = 96
        tree.links.new(tan, ring.inputs["Radius"])
        orient = node("GeometryNodeTransform", "Place circle", -110, 525)
        tree.links.new(axis, orient.inputs["Translation"])
        tree.links.new(basis.outputs["Rotation"], orient.inputs["Rotation"])
        tree.links.new(ring.outputs["Curve"], orient.inputs["Geometry"])
        radial = node("GeometryNodeInputPosition", "Rim position", -140, -105).outputs[0]
        unit = vec("NORMALIZE", "Onto sphere", 60, -95, radial)
        pos = vec("SCALE", "Guide shell", 300, -90, unit, SHELL)
        curve = feed(
            node("GeometryNodeSetPosition", "Project rim", 540, 535), orient.outputs[0], None, pos
        )
        profile = node("GeometryNodeCurvePrimitiveCircle", "Wire", 540, 180)
        profile.inputs["Resolution"].default_value = 6
        profile.inputs["Radius"].default_value = 0.003
        tube = feed(
            node("GeometryNodeCurveToMesh", "Viewport tube", 785, 515), curve, profile.outputs[0]
        )
        tint = node("GeometryNodeSetMaterial", "Crater color", 1015, 510)
        out = node("NodeGroupOutput", "Display only", 1240, 510)
        tree.links.new(feed(tint, tube, None, inp.outputs["Guide color"]), out.inputs[0])
        return tree, color.identifier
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
    # chord parameter while keeping long spans above ground.
    def wire(label, direction, y, width):
        pos = vec("SCALE", label + " radius", 280, y, direction, SHELL)
        surf = feed(node("GeometryNodeSetPosition", label, 525, y), path, None, pos)
        line = feed(
            node("GeometryNodeSetCurveRadius", "Reset line weight", 755, y), surf, None, 1.0
        )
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
    return (
        SHELL * math.cos(a) * math.cos(b),
        SHELL * math.sin(a) * math.cos(b),
        SHELL * math.sin(b),
        1.0,
    )


def create_guides(root):
    source = (Path(root) / "controls.json").read_text()
    bpy.data.texts.new(LABEL).write(source)
    bpy.data.texts.new("04  /  Export basin controls.py").write(Path(__file__).read_text())
    bpy.data.texts.new(
        "02  /  Editing the terrain"
    ).write("""Reveal the Basin geography collection. Each control path corresponds to one
entry in the embedded controls.json. Select a curve and move its knots in
Edit Mode. The projection modifier returns each knot to the sphere. Insert
knots for tighter turns. Keep all curves and their original identifiers.
Edit width_km and strength where supported. Rendered terrain updates
after an external rebuild with these controls. The visible guide centerline
interpolates the controls only. Closed loops mark the floor, the
younger cut, the three hollows and the frost. The open curves mark rim
remnants and ribs. One knot at the center of each crater controls its
projected circular guide. Width and crater radius previews are fixed at
the last bake. Relief, wall damage
and smaller scars appear after baking.
To export run Blender in the background against the saved revision with
-P tools/planet-art/trappist-1h/blend/guides.py -- --export new-controls.json
Use the new file as input when rebaking. Export always writes
a new file. Preserve the original packed Blender project as a checkpoint.
""")
    group = bpy.data.collections.new("Basin geography   /   Show with eye")
    bpy.context.scene.collection.children.link(group)
    group.hide_render = True
    path_graph = display_group()
    point_graph = display_group(True)
    colors = {
        "basin": (1.0, 0.55, 0.16),
        "rim": (1.0, 0.88, 0.59),
        "bite": (1.0, 0.21, 0.18),
        "hollow": (0.20, 0.65, 0.98),
        "frost": (0.34, 0.99, 0.89),
        "rib": (0.66, 0.44, 1.0),
        "crater": (0.44, 0.66, 0.76),
    }
    layers = {}
    for index, row in enumerate(json.loads(source)["paths"]):
        k = row["kind"]
        if k not in layers:
            layer = bpy.data.collections.new("Shape   /   " + k.title())
            group.children.link(layer)
            mat = bpy.data.materials.new("Guide   /   " + k.title())
            mat.diffuse_color = (*colors.get(k, (0.72, 0.83, 0.94)), 1)
            layers[k] = (layer, mat)
        layer, mat = layers[k]
        name = f"{index + 1:02d}   {k}   /   " + row["id"]
        data = bpy.data.curves.new(name, "CURVE")
        data.dimensions = "3D"
        data.resolution_u = 1
        data.materials.append(mat)
        spline = data.splines.new("POLY")
        pts = row["points"]
        spline.points.add(len(pts) - 1)
        for pt, (x, y) in zip(spline.points, pts):
            pt.co = direction(x, y)
            pt.radius = math.degrees(row["width"] / 4817)
        spline.use_cyclic_u = row["closed"]
        obj = bpy.data.objects.new(name, data)
        layer.objects.link(obj)
        obj.color = mat.diffuse_color
        obj.hide_render = True
        obj["control_index"] = index
        obj["strength"] = float(row["strength"])
        obj["width_km"] = float(row["width"])
        obj.id_properties_ui("strength").update(min=0, max=1.99999)
        obj.id_properties_ui("width_km").update(min=0.001, max=1399.999)
        graph, slot = path_graph if len(pts) > 1 else point_graph
        mod = obj.modifiers.new("Follow the sphere", "NODES")
        mod.node_group = graph
        getattr(mod.properties.inputs, slot).value = mat
        mod.show_render = False
        mod.show_in_editmode = True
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
    source = json.loads(bpy.data.texts[LABEL].as_string())
    rows = source["paths"]
    seen = set()
    for ob in bpy.context.scene.objects:
        if "control_index" not in ob:
            continue
        i = ob["control_index"]
        assert i not in seen and len(ob.data.splines) == 1
        seen.add(i)
        row = rows[i]
        if row["kind"] == "crater" and len(ob.data.splines[0].points) != 1:
            raise ValueError(f"{ob.name} needs exactly one center")
        pts = []
        for key, label in (("strength", "strength"), ("width", "width_km")):
            if row[key] != ob[label]:
                row[key] = ob[label]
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
                and math.dist(direction(*row["points"][j])[:3], tuple(xyz.normalized() * SHELL))
                < 3e-6
            ):
                q = row["points"][j]
            pts.append(q)
        row["points"] = pts
    assert len(rows) == len(seen)
    with Path(path).open("x") as stream:
        stream.write(json.dumps(source, indent=2) + "\n")


if __name__ == "__main__" and "--export" in sys.argv:
    export(sys.argv[sys.argv.index("--export") + 1])
