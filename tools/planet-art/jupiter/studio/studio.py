"""Blender 5.3. Run in a factory background process. All shading is native nodes."""

import json
import math
import sys
from math import cos, pi, radians, sin, tan
from pathlib import Path

import bpy as B
from mathutils import Vector

field_arg, out_arg, *selected = sys.argv[sys.argv.index("--") + 1 :]
fields = Path(field_arg).resolve()
out = Path(out_arg).resolve()
stations = json.loads((out / "routes.json").read_text())


def unit(e, b):
    e, b = map(radians, (e, b))
    return Vector((cos(e) * cos(b), sin(e) * cos(b), sin(b)))


def fitted(a):
    u = (min(140, a) - 40) / 100
    rows = [
        list(map(float, line.split()))
        for line in Path(__file__).with_name("fit.txt").read_text().splitlines()
    ]
    return [sum(c * u**i for i, c in enumerate(channel)) for channel in zip(*rows)]


def build():
    B.ops.wm.read_factory_settings(use_empty=True)
    sc = B.context.scene
    sc.name = "Jupiter • OPAL 2019 A • v05"
    sc.render.engine = "CYCLES"
    sc.cycles.samples = 12
    sc.render.use_persistent_data = True
    sc.cycles.use_denoising = False
    sc.cycles.use_adaptive_sampling = False
    sc.cycles.use_animated_seed = False
    sc.cycles.max_bounces = 1
    sc.cycles.filter_width = 1.0
    sc.render.resolution_percentage = 100
    sc.render.image_settings.file_format = "PNG"
    sc.render.image_settings.color_depth = "16"
    sc.render.image_settings.color_mode = "RGB"
    sc.view_settings.view_transform = "Standard"
    sc.view_settings.look = "None"
    sc.view_settings.exposure = 0.0
    sc.world = B.data.worlds.new("Black • clear of stars")
    sc.world.color = (0, 0, 0)
    sc.world.node_tree.nodes.get("Background").inputs["Color"].default_value = (
        0,
        0,
        0,
        1,
    )
    sc.unit_settings.system = "METRIC"
    sc.unit_settings.scale_length = 7149200.0
    sc.render.fps = 1
    sc["Reference"] = (
        "B3 • 2019-06-26 • System III • Simulation times reproduce illumination only"
    )
    globe = B.data.collections.new("I    Weather at the one-bar figure")
    rig = B.data.collections.new("II   View stations • north up")
    sc.collection.children.link(globe)
    sc.collection.children.link(rig)
    B.ops.mesh.primitive_uv_sphere_add(segments=768, ring_count=384, radius=10.0)
    ob = B.context.object
    ob.name = "Jupiter • 71,492 × 66,854 km"
    for c in list(ob.users_collection):
        c.objects.unlink(ob)
    globe.objects.link(ob)
    mesh = ob.data
    mesh.name = "1 bar • geographic normals • east-positive"
    q = 66854 / 71492
    for v in mesh.vertices:
        v.co.z *= q
    mesh.update()
    uv = mesh.uv_layers.active
    uv.name = "System III • east + • graphic"
    # Parameterize the normal of the oblate spheroid, not the radial vector.
    # Choose the longitude branch per face to avoid interpolating across the world.
    xy = []
    for v in mesh.vertices:
        x, y, z = v.co
        xy.append(
            (
                0.5 + math.atan2(y, x) / (2 * pi)
                if math.hypot(x, y) > 0.0001
                else None,
                0.5 + math.atan2(z / (q * q), math.hypot(x, y)) / pi,
            )
        )
    for p in mesh.polygons:
        p.use_smooth = True
        ii = list(p.loop_indices)
        loc = [xy[mesh.loops[j].vertex_index] for j in ii]
        u = [k[0] for k in loc if k[0] is not None]
        seam = max(u) - min(u) > 0.5
        mid = sum(x + 1 if seam and x < 0.5 else x for x in u) / len(u)
        for j, (x, y) in zip(ii, loc):
            uv.data[j].uv = (mid if x is None else x + 1 if seam and x < 0.5 else x, y)
    mesh.update()
    ma = B.data.materials.new("Jovian weather • layered radiance")
    ob.data.materials.append(ma)
    if not ma.node_tree:
        ma.use_nodes = True
    tree = ma.node_tree
    nodes = tree.nodes
    nodes.clear()
    blocks = []
    depths = {}

    def block(label, hue):
        node = nodes.new("NodeFrame")
        node.label = node.name = label
        node.label_size = 28
        node.use_custom_color = True
        node.color = hue
        blocks.append((node, []))

    def node(kind, label):
        n = nodes.new("ShaderNode" + kind)
        n.parent = blocks[-1][0]
        blocks[-1][1].append(n)
        n.label = n.name = label
        n.width = 198 if kind != "TexImage" else 235
        depths[n] = 0
        return n

    def wire(n, i, v):
        sock = n.inputs[i]
        if isinstance(v, B.types.NodeSocket):
            tree.links.new(v, sock)
            if n.parent == v.node.parent:
                depths[n] = max(depths[n], depths[v.node] + 1)
        elif sock.type == "VECTOR" and isinstance(v, (float, int)):
            sock.default_value = (v, v, v)
        else:
            sock.default_value = v

    def m(op, x, y=None, label=""):
        n = node("Math", label or op.title())
        n.operation = op
        wire(n, 0, x)
        if y is not None:
            wire(n, 1, y)
        return n.outputs[0]

    def vec(op, x, y=None, label=""):
        n = node("VectorMath", label or op.title())
        n.operation = op
        wire(n, 0, x)
        if y is not None:
            wire(n, 3 if op == "SCALE" else 1, y)
        return n.outputs["Value" if op == "DOT_PRODUCT" else "Vector"]

    def val(label, x):
        n = node("Value", label)
        n.outputs[0].default_value = x
        return n.outputs[0]

    def scale(a, b, name=""):
        return vec("SCALE", a, b, name)

    def add(a, b, name=""):
        return vec("ADD", a, b, name)

    def sub(a, b, name=""):
        return vec("SUBTRACT", a, b, name)

    def mul(a, b, name=""):
        return vec("MULTIPLY", a, b, name)

    def mix(a, b, t, name=""):
        return add(a, scale(sub(b, a), t), name)

    def split(s, name="Components"):
        n = node("SeparateXYZ", name)
        wire(n, 0, s)
        return list(n.outputs)

    def combine(triple, name):
        n = node("CombineXYZ", name)
        for i, z in enumerate(triple):
            wire(n, i, z)
        return n.outputs[0]

    def exponential(x, name):
        return combine([m("EXPONENT", d) for d in split(x)], name)

    def picture(path, st, label, data=False):
        n = node("TexImage", label)
        n.image = B.data.images.load(str(path))
        n.image.name = label
        n.image.colorspace_settings.name = "Non-Color" if data else "sRGB"
        n.extension = (
            "EXTEND" if "regions" in path.relative_to(fields).parts else "REPEAT"
        )
        n.image.pack()
        wire(n, 0, st)
        return n.outputs[0]

    def pair(root, st, title):
        return (
            picture(root / "color.png", st, title + " • color"),
            picture(root / "optics.png", st, title + " • optics", True),
        )

    block("01    Rotating weather     /     B3 at nadir", (0.10, 0.21, 0.30))
    st = node("TexCoord", "Graphic longitude and latitude").outputs["UV"]
    C, optics = pair(fields / "master", st, "Global")
    for i, name in enumerate(["wake", "hook"]):
        block(
            "02." + str(i + 1) + "    Registered survey     /     " + name,
            (0.12, 0.27, 0.30),
        )
        root = fields / "regions" / name
        _, _, lo, top, w = json.loads((root / "measurement.json").read_text())["window"]
        local = scale(
            sub(st, ((lo + 180) / 360, (top - w / 2 + 90) / 180, 0)),
            360 / w,
            "Survey coordinates",
        )
        x, y, _ = split(local)
        r = m(
            "MAXIMUM",
            m("ABSOLUTE", m("SUBTRACT", x, 0.5)),
            m("ABSOLUTE", m("SUBTRACT", y, 0.5)),
        )
        edge = node("MapRange", "Smooth inner eight percent")
        edge.interpolation_type = "SMOOTHSTEP"
        for k, a in enumerate((r, 0.42, 0.5, 1.0, 0.0)):
            wire(edge, k, a)
        weight = m("MULTIPLY", val("Enable " + name, 1.0), edge.outputs[0])
        c, o = pair(root, local, name.title())
        C = mix(C, c, weight, "Inset color")
        optics = mix(optics, o, weight, "Inset optics")
    block(
        "03    Camera rays     /     incident Sun and finite columns",
        (0.28, 0.20, 0.09),
    )
    C = scale(C, val("Linear headroom", 1.20), "Normal reflectance")
    cov, g, b = split(optics, "Upper • haze • convection")
    geom = node("NewGeometry", "Oblate gradient")
    N, V = geom.outputs["Normal"], geom.outputs["Incoming"]
    sun = node("CombineXYZ", "Sun direction • keyed")
    light = vec("NORMALIZE", sun.outputs[0])
    phase = node("CombineXYZ", "Cassini residual • keyed")
    mu = m("MAXIMUM", vec("DOT_PRODUCT", N, V), 0.0, "View cosine")
    s = vec("DOT_PRODUCT", N, light, "Incidence")
    mu0 = m("MAXIMUM", s, 0.0)
    day = m(
        "ADD",
        mu0,
        m(
            "MULTIPLY",
            0.007,
            m(
                "POWER",
                m("MAXIMUM", 0, m("SUBTRACT", 1, m("DIVIDE", m("ABSOLUTE", s), 0.028))),
                2,
            ),
        ),
        "Soft horizon",
    )

    def col(z):
        return m(
            "INVERSE_SQRT", m("ADD", 0.0016, m("MULTIPLY", 0.9984, m("MULTIPLY", z, z)))
        )

    cv = col(mu)
    paths = m("ADD", cv, col(mu0), "Two slant columns")
    forward = m(
        "POWER",
        m("MULTIPLY", 0.5, m("SUBTRACT", 1, vec("DOT_PRODUCT", V, light))),
        6,
        "Forward lobe",
    )
    block(
        "04    Deep cloud     /     rising plumes     /     upper fraction",
        (0.27, 0.15, 0.08),
    )
    tau = scale(
        (0.032, 0.043, 0.061),
        m("ADD", 0.4, m("MULTIPLY", 1.15, g)),
        "Haze optical depth",
    )
    src = vec("MINIMUM", (0.70, 0.694, 0.69), scale(C, 4.0), "Haze source RGB")
    ref = scale(tau, val("Reference column", 2.36))
    base = add(
        C,
        mul(sub(C, src), sub(exponential(ref, "Reference inversion"), 1)),
        "Inferred cloud color",
    )
    spread = vec(
        "MINIMUM",
        add(
            add(0.08, scale(sub(0.82, C), 0.11)),
            m("MULTIPLY", 0.1, m("SUBTRACT", b, 0.5)),
        ),
        scale(base, 0.65),
        "Convective contrast",
    )
    deep = sub(base, scale(spread, cov), "Optically thick cloud")
    top = add(base, scale(spread, m("SUBTRACT", 1, cov)), "Upper plumes")
    cover = m(
        "SUBTRACT",
        1,
        m(
            "POWER",
            m("SUBTRACT", 1, cov),
            m("ADD", 1, m("MULTIPLY", 0.086, m("SUBTRACT", paths, 2))),
        ),
        "Path coverage",
    )
    deck = mix(deep, top, cover, "Overlapping decks")
    block("05    Haze     /     transmission and in-scatter", (0.12, 0.17, 0.31))
    tr = exponential(
        scale(tau, m("MULTIPLY", paths, val("Haze • −1 on, 0 off", -1.0))),
        "Extinction RGB",
    )
    scatter = scale(
        mul(sub(1, tr), src),
        m("ADD", 1, m("MULTIPLY", 1.25, forward)),
        "Scattered component",
    )
    result = add(mul(tr, deck), scatter, "Radiance before phase")
    block("06    Spectral phase     /     Standard sRGB", (0.24, 0.16, 0.25))
    angular = combine(
        [
            m("MULTIPLY", m("POWER", day, k), m("POWER", cv, 1 - k))
            for k in (1.0, 0.98, 0.94)
        ],
        "Minnaert RGB",
    )
    limb = val("Crescent correction • keyed", 0.0)
    tail = m("POWER", m("DIVIDE", mu, 0.2248), 3)
    outer = m(
        "SUBTRACT",
        1,
        m("MULTIPLY", limb, m("EXPONENT", m("MULTIPLY", -1, tail))),
        "Grazing transmission",
    )
    linear = scale(
        mul(mul(result, angular), phase.outputs[0]), outer, "Emergent radiance"
    )
    emission = node("Emission", "Linear radiance • no second lamp")
    wire(emission, "Color", linear)
    wire(emission, "Strength", val("Solar intensity", 1))
    wire(node("OutputMaterial", "Calibrated view"), 0, emission.outputs[0])
    X = 0
    for frame, items in blocks:
        rank = {}
        frame.location = (X, 0)
        for n in items:
            j = depths[n]
            n.location = (j * 298, -rank.get(j, 0))
            rank[j] = rank.get(j, 0) + (
                585
                if n.type in ("TEX_IMAGE", "TEX_COORD", "NEW_GEOMETRY", "MAP_RANGE")
                else 360
            )
        X += max(rank.keys()) * 298 + 550
    for n in nodes:
        n.select = False
    for i, (name, r) in enumerate(stations.items(), 1):
        if name.startswith("phot"):
            break
        v = r["view"]
        cam = B.data.cameras.new(f"{i:02d} • {name}")
        obj = B.data.objects.new(cam.name, cam)
        rig.objects.link(obj)
        obj.location = unit(v["longitude"], v["latitude"]) * (v["distance"] * 10)
        obj.rotation_euler = (-obj.location).to_track_quat("-Z", "Y").to_euler()
        cam.sensor_fit = "HORIZONTAL"
        cam.sensor_width = 36
        cam.lens = 36 * r["h"] / (2 * r["w"] * tan(radians(v["fov"] / 2)))
        cam.shift_x = v["offsetX"] / r["w"]
        cam.shift_y = -v["offsetY"] / r["w"]
        cam.clip_start = 0.01
        cam.clip_end = 5000.0
        cam.display_size = 1.0
        obj["Output pixels"] = [r["w"], r["h"]]
        obj["Solar phase"] = r["phase"]
        obj["Equivalent UTC"] = r["utc"]
        marker = sc.timeline_markers.new(name, frame=i)
        marker.camera = obj
        if i == 1:
            sc.camera = obj
        for sockets, xyz in [
            (sun.inputs, unit(v["sunLongitude"], v["sunLatitude"])),
            (phase.inputs, fitted(r["phase"])),
        ]:
            for inp, value in zip(sockets, xyz):
                inp.default_value = value
                inp.keyframe_insert("default_value", frame=i)
        a = max(0, min(1, (0.5 - 0.5 * cos(radians(r["phase"])) - 0.13) / 0.62))
        limb.default_value = 0.3854 * a * a * (3 - 2 * a)
        limb.keyframe_insert("default_value", frame=i)
        sc.frame_end = i
    sc.frame_start = 1
    sc.frame_set(1)
    sc.render.resolution_x = sc.render.resolution_y = 1500
    ob.select_set(True)
    B.context.view_layer.objects.active = ob
    manual = B.data.texts.new("Start here • Jupiter")
    manual.write(
        "Jupiter  /  26 June 2019 cloud state  /  NASA, ESA, A. A. Simon, M. H. Wong and the OPAL team\n\nNative Cycles radiance nodes. Use Standard. One marker per view. Sun vector and RGB phase residual are keyed together. The timeline steps through camera stations with static weather. For each camera, set dimensions from Output pixels. Frame 1 is the 1500 px approved view. Frame 2 is the off-axis 1080 × 465 wake.\n\nUse the Shading workspace on the selected one-bar globe. The green survey frames include independent switches. In the blue haze frame, set Haze to zero to remove extinction and in-scatter. Camera and Sun changes outside the station list require a new phase correction via studio.py.\n"
    )
    for area in B.context.screen.areas:
        if area.type == "VIEW_3D":
            area.spaces.active.region_3d.view_perspective = "CAMERA"
    sc.render.filepath = "//proof.png"
    notes = B.data.texts.new("Station register.json")
    notes.write(
        json.dumps(
            {
                k: {
                    "w": row["w"],
                    "h": row["h"],
                    "view": row["view"],
                    "utc": row["utc"],
                    "phase": row["phase"],
                }
                for k, row in stations.items()
                if not k.startswith("phot")
            },
            indent=2,
        )
    )
    for file in ["weather.json", "filaments.json", "circulation.json"]:
        if (fields / "src" / file).is_file():
            B.data.texts.new(file).write((fields / "src" / file).read_text())
    for file in ["studio.py", "phase.py", "fit.txt"]:
        B.data.texts.new(file).write(Path(__file__).with_name(file).read_text())
    manual.write(
        "\nThe station register gives lens, phase and solar geometry in body coordinates. Weather controls stored here document the baked state. For edits to the circulation use a copy of the matching external fields source and rebake. The packed maps, radiance tree, cameras, keyed controls and opacity fields work on their own. No scripts run on open.\n"
    )
    B.context.preferences.filepaths.save_version = 0
    B.ops.wm.save_as_mainfile(filepath=str(out / "Jupiter.blend"), compress=False)


def render(names):
    sc = B.context.scene
    dest = out / "cycles"
    dest.mkdir(exist_ok=True)
    for name in names:
        marker = sc.timeline_markers[name]
        sc.frame_set(marker.frame)
        sc.camera = marker.camera
        w, h = sc.camera["Output pixels"]
        sc.render.resolution_x = w
        sc.render.resolution_y = h
        sc.render.filepath = str(dest / (name + ".png"))
        B.ops.render.render(write_still=True)
        print("Station", name, flush=True)


build()
render(selected)
