"""Blender 5.3 spherical terrain controls. See controls.md for the editing workflow.

Install by calling controls.install(path_to_geography_hpp) in the build script.
To export from an edited blend, use the embedded controls.py module or run
blender -b file.blend --python-exit-code 1 -P tools/planet-art/trappist-1b/controls.py -- --export new/geography.hpp
"""

import argparse
import math
import re
import sys
from pathlib import Path

SHELL = 10.2  # Editor guides sit 2% above the reference radius.
ROOT = "04   /   Geography controls   ·   Show with eye"
SOURCE = "04   geography.hpp   —   Original control knots"
GUIDE = "03   READ ME   —   Editing geography"
LAYERS = {
    "RIM": ("01   /   Drowned ring", "COLOR_02", (1.0, 0.37, 0.04, 1)),
    "ISLE": ("02   /   Highland islands", "COLOR_03", (0.95, 0.76, 0.09, 1)),
    "TROUGH": ("03   /   Troughs and basins", "COLOR_06", (0.69, 0.31, 0.96, 1)),
    "LAVA": ("04   /   Volcanic sheets", "COLOR_05", (0.07, 0.81, 0.97, 1)),
}
# These six names correspond to the author's arc segments in capture order.
ARC = (
    "Western rim",
    "Northern islets",
    "Northeastern wall",
    "Southern tail",
    "Inner shelf",
    "Outer spur",
)


def strokes(source):
    """Read only literal C++ knots. No evaluation of header expressions."""
    number = r"[+-]?(?:\d+(?:\.\d*)?|\.\d+)(?:[eE][+-]?\d+)?"
    token = rf"({number})[fF]?"
    triplet = re.compile(rf"\{{\s*{token}\s*,\s*{token}\s*,\s*{token}\s*\}}")
    call = re.compile(r"(?m)^[ \t]*line\s*\(\s*(\w+)\s*,\s*(\d+)\s*,\s*\{([^;]+?)\}\s*\)\s*;")
    records = []
    for match in call.finditer(source):
        kind, channel, body = match.groups()
        knots = [tuple(map(float, p.groups())) for p in triplet.finditer(body)]
        if len(knots) < 2 or triplet.sub("", body).strip(", \t\r\n"):
            raise ValueError(f"Expected at least two literal knots at stroke {len(records) + 1}")
        if kind not in LAYERS or not (1 <= int(channel) <= 8 if kind == "LAVA" else int(channel) == 0):
            raise ValueError(f"Unknown terrain layer {kind}, {channel}")
        if any(not 0 < w < 90 or abs(y) > 90 or abs(x) > 180 for x, y, w in knots):
            raise ValueError(f"Invalid width or latitude at stroke {len(records) + 1}")
        records.append((kind, int(channel), knots, match.span(3)))
    calls = re.findall(r"(?m)^[ \t]*line\s*\(", source)
    if not records or len(records) != len(calls):
        raise ValueError("Unrecognized geography.hpp syntax")
    return records


def cartesian(lon, lat):
    lon, lat = math.radians(lon), math.radians(lat)
    r = SHELL * math.cos(lat)
    return (r * math.sin(lon), -r * math.cos(lon), SHELL * math.sin(lat), 1.0)


def display_group():
    """A non-destructive spherical projection of the straight control segments."""
    import bpy

    tree = bpy.data.node_groups.new("Geography   /   Spherical guides", "GeometryNodeTree")
    tree.is_modifier = True
    tree.interface.new_socket(name="Curve", in_out="INPUT", socket_type="NodeSocketGeometry")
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
    sampled = node("GeometryNodeResampleCurve", "Subdivide chords", -1180, 650)
    sampled.inputs["Mode"].default_value = "Length"
    sampled.inputs["Length"].default_value = 0.035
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

    center = wire("Axis", up, 640, 0.027)
    sides = node("GeometryNodeJoinGeometry", "Margins", 1220, -80)
    for label, op, y in (("Left", "ADD", 170), ("Right", "SUBTRACT", -305)):
        v = vec(op, label + " offset", -200, y, up, offset)
        v = vec("NORMALIZE", label + " direction", 40, y, v)
        tree.links.new(wire(label, v, y, 0.013), sides.inputs[0])
    show = node("GeometryNodeSwitch", "Width guides", 1440, 0, input_type="GEOMETRY")
    margins = feed(show, inp.outputs["Show half-widths"], None, sides.outputs[0])
    joined = node("GeometryNodeJoinGeometry", "Combine", 1675, 510)
    tree.links.new(margins, joined.inputs[0])
    tree.links.new(center, joined.inputs[0])
    tint = node("GeometryNodeSetMaterial", "Layer color", 1900, 510)
    out = node("NodeGroupOutput", "Display only", 2130, 510)
    tree.links.new(feed(tint, joined.outputs[0], None, inp.outputs["Guide color"]), out.inputs[0])
    return tree, color.identifier


def install(path):
    """Add the original header, editing instructions and one editable curve per stroke."""
    import bpy

    path = Path(path)
    if path.is_dir():
        path = path / "geography.hpp"
    source = path.read_text(encoding="utf-8")
    records = strokes(source)
    if bpy.data.collections.get(ROOT) or any(
        k in bpy.data.texts for k in (GUIDE, SOURCE, "controls.py")
    ):
        raise ValueError("Geography controls or their source texts already exist")

    def collection(parent, name, tag):
        group = bpy.data.collections.new(name)
        group.hide_render = True
        group.color_tag = tag
        parent.children.link(group)
        return group

    scene = bpy.context.scene
    root = collection(scene.collection, ROOT, "COLOR_04")
    layers, materials = {}, {}
    for kind, (name, tag, tint) in LAYERS.items():
        layers[kind] = collection(root, name, tag)
        materials[kind] = bpy.data.materials.new("Guide   /   " + kind.title())
        materials[kind].diffuse_color = tint
    episodes = {
        n: collection(layers["LAVA"], f"Sheet {n:02d}   /   Episode {n}", "COLOR_05")
        for n in sorted({c for k, c, _, _ in records if k == "LAVA"})
    }
    group, color_id = display_group()
    arcs = iter(ARC)
    for index, (kind, channel, knots, _) in enumerate(records, 1):
        lon, lat, _ = knots[0]
        description = {"TROUGH": "Basin", "ISLE": "Island", "LAVA": f"Sheet {channel:02d}"}.get(kind)
        if kind == "RIM":
            description = next(arcs, "Rim")
        name = f"{index:03d}   /   {description}   ·   ΔE {lon:+g}°   N {lat:+g}°"
        curve = bpy.data.curves.new(name, "CURVE")
        curve.dimensions = "3D"
        spline = curve.splines.new("POLY")
        spline.points.add(len(knots) - 1)
        for point, (lon, lat, width) in zip(spline.points, knots):
            point.co = cartesian(lon, lat)
            point.radius = width
        obj = bpy.data.objects.new(name, curve)
        (episodes[channel] if kind == "LAVA" else layers[kind]).objects.link(obj)
        obj["stroke_id"] = index
        obj["kind"] = kind
        obj["episode"] = channel
        obj.hide_render = True
        obj.color = LAYERS[kind][2]
        mod = obj.modifiers.new("Spherical view   /   Half-width in degrees", "NODES")
        mod.node_group = group
        mod.show_in_editmode = True
        mod.show_render = False
        getattr(mod.properties.inputs, color_id).value = materials[kind]

    for name, body in (
        (GUIDE, Path(__file__).with_suffix(".md").read_text(encoding="utf-8")),
        ("controls.py", Path(__file__).read_text(encoding="utf-8")),
        (SOURCE, source),
    ):
        block = bpy.data.texts.new(name)
        block.use_module = False
        block.use_fake_user = True
        block.write(body)
        block.cursor_set(0)
    for layer in scene.view_layers:
        layer.layer_collection.children[root.name].hide_viewport = True
    print(f"Installed {len(records)} editable strokes with {sum(len(s[2]) for s in records)} knots")
    return root


def export(path, selected=False):
    """Write a new, complete C++ header. Keep unaffected source lines verbatim."""
    import bpy

    if bpy.context.mode != "OBJECT":
        raise ValueError("Leave Edit Mode before exporting")
    original = bpy.data.texts[SOURCE].as_string()
    records = strokes(original)
    root = bpy.data.collections[ROOT]
    bpy.context.view_layer.update()
    seen = set()
    replacements = []
    for obj in root.all_objects:
        if "stroke_id" not in obj or (selected and not obj.select_get()):
            continue
        index = obj["stroke_id"]
        if not isinstance(index, int) or not 1 <= index <= len(records) or index in seen:
            raise ValueError(f"Invalid or duplicated stroke ID on {obj.name}")
        seen.add(index)
        kind, channel, old, span = records[index - 1]
        if obj["kind"] != kind or obj["episode"] != channel:
            raise ValueError(f"Keep the original layer and episode on {obj.name}")
        if obj.type != "CURVE" or len(obj.data.splines) != 1:
            raise ValueError(f"Expected one curve on {obj.name}")
        spline = obj.data.splines[0]
        if spline.type != "POLY" or spline.use_cyclic_u or len(spline.points) < 2:
            raise ValueError(f"Expected an open polyline with at least two knots on {obj.name}")
        revised = []
        for j, point in enumerate(spline.points):
            x, y, z = obj.matrix_world @ point.co.xyz
            if not math.isfinite(x + y + z) or math.hypot(x, y, z) < 1e-7 or not 0 < point.radius < 90:
                raise ValueError(f"Invalid position or radius at {obj.name} point {j + 1}")
            lon = math.degrees(math.atan2(x, -y))
            lat = math.degrees(math.atan2(z, math.hypot(x, y)))
            values = (lon, lat, point.radius)
            if j < len(old):
                # Float32 Blender points can differ by a few millionths of a
                # degree after conversion. Preserve untouched source literals.
                values = tuple(a if abs(b - a) < 1.0e-5 else b for a, b in zip(old[j], values))
            revised.append(values)
        if revised != old:
            body = ",".join("{" + ",".join(f"{v:.8g}" for v in knot) + "}" for knot in revised)
            replacements.append((*span, body))
    if not seen or (not selected and len(seen) != len(records)):
        raise ValueError("Select geography curves or restore missing strokes")
    for start, end, body in sorted(replacements, reverse=True):
        original = original[:start] + body + original[end:]
    target = Path(bpy.path.abspath(str(path))).expanduser().resolve()
    target.parent.mkdir(parents=True, exist_ok=True)
    with target.open("x", encoding="utf-8") as stream:
        stream.write(original)
    print(f"Exported {len(records)} strokes, {len(replacements)} changed, to {target}")
    return target


if __name__ == "__main__" and "--" in sys.argv:
    parser = argparse.ArgumentParser(description="Export TRAPPIST-1 b terrain controls")
    parser.add_argument("--export", required=True)
    parser.add_argument("--selected", action="store_true")
    args = parser.parse_args(sys.argv[sys.argv.index("--") + 1 :])
    export(args.export, selected=args.selected)
