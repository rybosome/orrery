"""TRAPPIST-1 h / The Missing Rim. Independent Cycles assembly.

Run through render.sh in a separate, local background process.
Spherical projection, adaptive shell and shader helpers adapted from
the preceding TRAPPIST-1 g / The Comb assembly, in turn derived from
Orrery’s versions for d, e and f. Source texture convention is
north up, east positive and +X at zero, with OpenGL tangent normals.
"""

import argparse
import json
import math
import sys
from pathlib import Path

import bmesh
import bpy
from mathutils import Matrix, Vector

RAD = math.radians
PLANET = 4817.0
RADIUS = 10.0
UNIT = RADIUS / PLANET
CHANNELS = ("albedo", "roughness", "normal", "height")
SURVEYS = [("region", -83.6, 0.3, 1500)]
SCRIPT = Path(__file__).resolve().parent


def options():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--root", type=Path, required=True)
    parser.add_argument("--out", type=Path, required=True)
    parser.add_argument("--views", default="matched")
    parser.add_argument("--size", type=int, default=1024)
    parser.add_argument("--samples", type=int, default=8)
    parser.add_argument(
        "--facet",
        type=float,
        default=3.2,
        help="Global tangent response, separate from displacement",
    )
    parser.add_argument("--inset-facet", type=float, default=1.4, help="Regional tangent response")
    parser.add_argument("--relief", type=float, default=1.0)
    parser.add_argument("--frost", type=float, default=1.0)
    parser.add_argument("--normal-source", type=float, help="Override bake.json encoding gain")
    parser.add_argument("--gain", type=float, default=0.90)
    parser.add_argument("--sun-angle", type=float, default=1.026524)
    parser.add_argument("--ls", type=float, default=0.77)
    parser.add_argument(
        "--stone", type=float, default=0.70, help="Additional low-light return on regolith"
    )
    parser.add_argument(
        "--shelf", type=float, default=2.35, help="Additional low-light return on dark shelves"
    )
    parser.add_argument(
        "--pewter",
        type=float,
        default=4.2,
        help="Additional low-light return on high-albedo grains",
    )
    parser.add_argument(
        "--specular", type=float, default=0.10, help="Principled dielectric IOR level"
    )
    parser.add_argument("--sky", type=float, default=0.205)
    parser.add_argument(
        "--falloff", type=float, default=0.0, help="Diffuse incidence exponent correction"
    )
    parser.add_argument("--dice", type=float, default=1.35)
    parser.add_argument(
        "--save", action="store_true", help="Pack all maps and embed controls and source"
    )
    parser.add_argument("--portfolio", action="store_true")
    parser.add_argument(
        "--global-only", action="store_true", help="Test whole-planet masters alone"
    )
    parser.add_argument("--device", choices=["CPU", "METAL"], default="CPU")
    args = parser.parse_args(sys.argv[sys.argv.index("--") + 1 :])
    if args.normal_source is None:
        metadata = args.root / "maps" / "bake.json"
        args.normal_source = (
            json.loads(metadata.read_text()).get("gain", 4.0) if metadata.is_file() else 4.0
        )
    if (
        min(
            args.facet,
            args.inset_facet,
            args.relief,
            args.normal_source,
            args.gain,
            args.dice,
            args.size,
            args.samples,
        )
        <= 0
        or not 0 <= args.ls <= 1
        or not 0 <= args.falloff < 1
        or not 0 <= args.sky < 1
    ):
        parser.error("Use positive settings and disk fractions from zero to one")
    args.out = args.out.resolve()
    args.root = args.root.resolve()
    args.out.mkdir(parents=True, exist_ok=True)
    args.wide = min(1023, args.size) if args.portfolio else args.size
    args.maps = args.root / "maps"
    args.tile = [] if args.global_only else [(args.root / d, lo, la, w) for d, lo, la, w in SURVEYS]
    for path, lon, lat, span in args.tile:
        config = path / "bake.json"
        if config.is_file():
            field = json.loads(config.read_text())
            if "chart" in field:
                assert field["chart"] == [lon, lat, span]
            assert field.get("gain", args.normal_source) == args.normal_source
    return args


def configure(a):
    bpy.ops.wm.read_factory_settings(use_empty=True)
    sc = bpy.context.scene
    sc.name = "The Missing Rim   /   1x1   /   Globe"
    sc.unit_settings.system = "METRIC"
    sc.unit_settings.scale_length = 1000 / UNIT
    sc.unit_settings.length_unit = "KILOMETERS"
    sc.world = bpy.data.worlds.new("Interplanetary space")
    sc.world.color = (0, 0, 0)
    if sc.world.node_tree:
        for node in sc.world.node_tree.nodes:
            if node.type == "BACKGROUND":
                node.inputs["Color"].default_value = (0.0, 0.0, 0.0, 1.0)
                node.inputs["Strength"].default_value = 0.0
    sc.render.engine = "CYCLES"
    sc.render.resolution_percentage = 100
    sc.render.resolution_x = sc.render.resolution_y = a.size
    sc.render.image_settings.file_format = "PNG"
    sc.render.image_settings.color_mode = "RGB"
    sc.render.image_settings.color_depth = "16" if a.size >= 1350 or a.portfolio else "8"
    sc.render.image_settings.compression = 18
    sc.render.dither_intensity = 0.35
    sc.render.use_persistent_data = True
    sc.render.film_transparent = False
    sc.view_settings.view_transform = "Standard"
    sc.view_settings.look = "None"
    c = sc.cycles
    c.samples = a.samples
    c.preview_samples = 10
    c.use_denoising = c.use_preview_denoising = False
    c.use_adaptive_sampling = False
    c.max_bounces = 0
    c.use_light_tree = False
    c.filter_width = 1.15
    c.dicing_rate = 1.0
    c.seed = 461
    # A narrow 1.83 degree film gate would otherwise dice the entire
    # surrounding planet at nearly regional resolution. Off-screen geometry
    # casts shadows but distant terrain needs fewer micro-polygons.
    c.offscreen_dicing_scale = 56.0
    c.max_subdivisions = 8
    c.preview_dicing_rate = 5.0
    if a.device == "METAL":
        preferences = bpy.context.preferences.addons["cycles"].preferences
        preferences.compute_device_type = "METAL"
        preferences.refresh_devices()
        if not any(d.type == "METAL" for d in preferences.devices):
            raise RuntimeError("No Metal Cycles device. Retry with --device CPU")
        for d in preferences.devices:
            d.use = d.type == "METAL"
        c.device = "GPU"
    return sc


def make_collection(sc, name):
    collection = bpy.data.collections.new(name)
    sc.collection.children.link(collection)
    return collection


def shell(sc, a):
    # A welded cubed sphere keeps all control faces quadrilateral. Directional
    # sampling in the material makes its six faces, poles and seam invisible.
    mesh = bpy.data.meshes.new("Cubed sphere   /   24,576 control quads")
    bm = bmesh.new()
    bmesh.ops.create_cube(bm, size=2.0)
    bmesh.ops.subdivide_edges(bm, edges=list(bm.edges), cuts=63, use_grid_fill=True)
    for v in bm.verts:
        x, y, z = v.co

        def radial(axis, i, j):
            return axis * math.sqrt(1 - 0.5 * (i * i + j * j) + i * i * j * j / 3)

        v.co = RADIUS * Vector((radial(x, y, z), radial(y, z, x), radial(z, x, y)))
    # Also provide conventional equirectangular UVs for solid-mode inspection
    # and direct painting. Cycles uses exact directions instead of interpolated UVs.
    layer = bm.loops.layers.uv.new("Orrery · longitude and latitude")
    pi = math.pi
    for v in bm.verts:
        x, y, z = v.co
        u = math.atan2(y, x) / math.tau + 0.5
        latitude = math.asin(max(-1.0, min(1.0, z / RADIUS))) / pi + 0.5
        for loop in v.link_loops:
            loop[layer].uv = (u, latitude)
    for f in bm.faces:
        f.smooth = True
        l = list(f.loops)
        pole = [e for e in l if abs(e.vert.co.z) > 0.999999 * RADIUS]
        finite = [e for e in l if e not in pole]
        if min(e[layer].uv.x for e in finite) < 0.25 and max(e[layer].uv.x for e in finite) > 0.75:
            for e in finite:
                if e[layer].uv.x < 0.25:
                    e[layer].uv.x += 1.0
        for e in pole:
            e[layer].uv.x = sum(k[layer].uv.x for k in finite) / len(finite)
    bm.to_mesh(mesh)
    bm.free()
    mesh.update()
    sphere = bpy.data.objects.new("h   /   The Missing Rim", mesh)
    make_collection(sc, "01   /   Terrain").objects.link(sphere)
    subd = sphere.modifiers.new("Cycles   /   Camera-adaptive relief", "SUBSURF")
    subd.levels = 1
    subd.render_levels = 2
    subd.use_adaptive_subdivision = True
    subd.adaptive_pixel_size = a.dice
    sphere["radius_km"] = PLANET
    sphere["height_gain"] = a.relief
    sphere.id_properties_ui("height_gain").update(
        min=0,
        soft_max=6,
        max=24,
        description="Scale signed terrain heights and directional gradients together. Set to 1 for physical scale.",
    )
    sphere["source_normals_gain"] = a.normal_source
    sphere["orientation"] = "+X 0 east, +Y 90 east, +Z north, matched camera 52.32373589° west"
    return sphere


def basis(lon, lat):
    lo, la = RAD(lon), RAD(lat)
    s, c = math.sin(lo), math.cos(lo)
    up = Vector((c * math.cos(la), s * math.cos(la), math.sin(la)))
    east = Vector((-s, c, 0))
    return up, east, up.cross(east)


def build_rig(sc, a, sphere):
    studio = make_collection(sc, "02   /   Illumination")
    cams = make_collection(sc, "03   /   Camera stations")
    data = bpy.data.lights.new("TRAPPIST-1   /   White-balanced", "SUN")
    data.energy = math.pi * a.gain * (1.0 - a.sky)
    data.angle = RAD(a.sun_angle)
    data.color = (1.0, 1.0, 1.0)
    sun = bpy.data.objects.new("Sun   /   Move to change incidence", data)
    studio.objects.link(sun)
    track = sun.constraints.new("DAMPED_TRACK")
    track.target = sphere
    track.track_axis = "TRACK_NEGATIVE_Z"
    cameras = {}
    stations = json.loads((SCRIPT / "views.json").read_text())
    # Off-axis window shifts use horizontal fit. Both are fractions of
    # sensor width, preserving M1d's fitted globe rays at any resolution.
    for index, (name, row) in enumerate(stations.items(), 1):
        up, east, north = basis(row["lon"], row["lat"])
        camera_data = bpy.data.cameras.new(name)
        camera_data.type = "PERSP"
        camera_data.sensor_width = 36
        camera_data.sensor_fit = "HORIZONTAL"
        camera_data.clip_start = 0.001
        camera_data.clip_end = 1000
        camera_data.display_size = 0.32
        camera_data.passepartout_alpha = 1
        label = f"{index:02d}   /   {name}"
        camera = bpy.data.objects.new(label, camera_data)
        cams.objects.link(camera)
        axis = up
        pos = up * row["distance"] * RADIUS
        camera_data.lens = camera_data.sensor_width / (
            2 * math.tan(RAD(row["fov"] / 2)) * row["aspect"]
        )
        camera_data.shift_x = row.get("shiftX", 0.0)
        camera_data.shift_y = row.get("shiftY", 0.0)
        camera.matrix_world = (
            Matrix.Translation(pos) @ Matrix((east, north, axis)).transposed().to_4x4()
        )
        light = basis(row["sunLon"], row["sunLat"])[0]
        sun.location = 7 * RADIUS * light
        sun.keyframe_insert(data_path="location", frame=index)
        marker = sc.timeline_markers.new(label, frame=index)
        marker.camera = camera
        row.update(
            frame=index,
            incidence=math.degrees(up.angle(light)),
            phase=math.degrees(axis.angle(light)),
            location=list(pos),
        )
        for key, value in row.items():
            camera[key] = value
        cameras[name] = (index, camera)
    sc.frame_start = 1
    sc.frame_end = len(cameras)
    sc.frame_set(1)
    sc.camera = cameras["matched"][1]
    metadata = dict(
        stations=stations,
        surveys=[dict(name=d.name, east=lo, lat=la, width_km=w) for d, lo, la, w in a.tile],
        radius_km=PLANET,
        relief=a.relief,
        facet=a.facet,
        inset_facet=a.inset_facet,
        sun_angle=a.sun_angle,
        gain=a.gain,
        ls=a.ls,
        falloff=a.falloff,
        sky=a.sky,
        pewter=a.pewter,
        stone=a.stone,
        shelf=a.shelf,
        specular=a.specular,
        frost=a.frost,
        normal_source=a.normal_source,
        dice=a.dice,
        width=a.size,
        wide_width=a.wide,
        samples=a.samples,
        packed=a.save,
        device=a.device,
        version=bpy.app.version_string,
        views=[v.strip() for v in a.views.split(",") if v and v != "none"],
    )
    metadata.update(
        max_subdivisions=sc.cycles.max_subdivisions,
        offscreen_dicing_scale=sc.cycles.offscreen_dicing_scale,
        direct_energy=data.energy,
        light_color=list(data.color),
    )
    sc["station_metadata"] = json.dumps(metadata)
    (a.out / "cameras.json").write_text(json.dumps(metadata, indent=2) + "\n")
    return sun, cameras


class Network:
    """Small construction helpers keep each artist-facing node graph editable."""

    def __init__(self, tree):
        self.tree = tree
        tree.nodes.clear()

    def make(self, kind, label, x, y, width=190):
        n = self.tree.nodes.new("ShaderNode" + kind)
        n.name = n.label = label
        n.location = (x, y)
        n.width = width
        return n

    def set(self, node, key, value):
        if isinstance(value, bpy.types.NodeSocket):
            self.tree.links.new(value, node.inputs[key])
        else:
            node.inputs[key].default_value = value

    def op(self, kind, label, x, y, *values):
        n = self.make("Math", label, x, y)
        n.operation = kind
        for i, value in enumerate(values):
            self.set(n, i, value)
        return n.outputs[0]

    def vec(self, kind, label, x, y, *values):
        n = self.make("VectorMath", label, x, y)
        n.operation = kind
        for i, value in enumerate(values):
            self.set(n, 3 if kind == "SCALE" and i == 1 else i, value)
        return n.outputs[1 if kind == "DOT_PRODUCT" else 0]

    def split(self, vec, x, y):
        n = self.make("SeparateXYZ", "Components", x, y)
        self.set(n, 0, vec)
        return n.outputs

    def group(self, name, x, y, inputs, outputs):
        group = bpy.data.node_groups.new(name, "ShaderNodeTree")
        panel = self.make("Group", name, x, y, 250)
        panel.node_tree = group
        types = {"v": "NodeSocketVector", "f": "NodeSocketFloat", "c": "NodeSocketColor"}
        for typ, key, val in inputs:
            group.interface.new_socket(name=key, in_out="INPUT", socket_type=types[typ])
            self.set(panel, key, val)
        for typ, key in outputs:
            group.interface.new_socket(name=key, in_out="OUTPUT", socket_type=types[typ])
        source = group.nodes.new("NodeGroupInput")
        target = group.nodes.new("NodeGroupOutput")
        return panel, subgraph(group), source, target


def subgraph(tree):
    result = Network.__new__(Network)
    result.tree = tree
    return result


def lonlat(net, height):
    co = net.make("TexCoord", "Body coordinates", -1670, 240)
    n, g, start, end = net.group(
        "01   /   East-positive map",
        -1410,
        240,
        [("v", "Local XYZ", co.outputs["Object"])],
        [("v", "UV"), ("v", "Direction")],
    )
    start.location = (-1130, 100)
    unit = g.vec("NORMALIZE", "Undisplaced direction", -900, 120, start.outputs[0])
    u = g.split(unit, -660, 100)
    theta = g.op("ARCTAN2", "Longitude", -395, 220, u[1], u[0])
    phi = g.op("ARCSINE", "Latitude", -395, -60, u[2])
    s = g.op("MULTIPLY_ADD", "−180° to +180°", -155, 220, theta, 1 / math.tau, 0.5)
    t = g.op("MULTIPLY_ADD", "South to north", -155, -60, phi, 1 / math.pi, 0.5)
    # Bicubic displacement taps two rows on either side of a cell boundary.
    clamp = g.make("Clamp", "Stop opposite-pole bleed", 90, -60)
    g.set(clamp, 0, t)
    g.set(clamp, 1, 1.5 / height)
    g.set(clamp, 2, 1.0 - 1.5 / height)
    plane = g.make("CombineXYZ", "Equirectangular UV", 350, 220)
    g.set(plane, 0, s)
    g.set(plane, 1, clamp.outputs[0])
    end.location = (620, 240)
    g.set(end, 0, plane.outputs[0])
    g.set(end, 1, unit)
    return n.outputs


def tangent(net, normal, direction, weight, a):
    n, g, start, end = net.group(
        "02   /   East, north, out",
        -390,
        -370,
        [
            ("c", "OpenGL normal", normal),
            ("v", "Direction", direction),
            ("f", "Slope scale", a.relief / a.normal_source),
            ("f", "Survey weight", weight),
            ("f", "Global contrast", a.facet),
            ("f", "Inset contrast", a.inset_facet),
        ],
        [("v", "World normal")],
    )
    start.location = (-980, 110)
    vec = g.vec(
        "MULTIPLY_ADD", "Decode UNORM", -760, 400, start.outputs[0], (2.0,) * 3, (-1.0,) * 3
    )
    nx, ny, nz = g.split(vec, -520, 420)
    up = start.outputs[1]
    east = g.vec("CROSS_PRODUCT", "Parallels", -760, -40, (0, 0, 1), up)
    east = g.vec("NORMALIZE", "East", -520, -80, east)
    north = g.vec("CROSS_PRODUCT", "North", -260, -290, up, east)
    dx = g.vec("SCALE", "Along east", 0, 570, east, nx)
    dy = g.vec("SCALE", "Along north", 0, 270, north, ny)
    dz = g.vec("SCALE", "Radial", 0, -45, up, nz)
    slope = g.vec("ADD", "Tangent", 240, 420, dx, dy)
    diff = g.op("SUBTRACT", "Inset minus globe", -520, -520, start.outputs[5], start.outputs[4])
    blend = g.op(
        "MULTIPLY_ADD",
        "Interpolated contrast",
        -245,
        -565,
        diff,
        start.outputs[3],
        start.outputs[4],
    )
    fac = g.op("MULTIPLY", "Slope conversion", 125, -500, blend, start.outputs[2])
    slope = g.vec("SCALE", "Display gain", 490, 420, slope, fac)
    vec = g.vec("ADD", "Tangent + radial", 720, 300, slope, dz)
    unit = g.vec("NORMALIZE", "Unit normal", 960, 300, vec)
    world = g.make("VectorTransform", "Object to world", 1220, 300)
    world.vector_type = "NORMAL"
    world.convert_from = "OBJECT"
    world.convert_to = "WORLD"
    g.set(world, 0, unit)
    end.location = (1480, 300)
    g.set(end, 0, world.outputs[0])
    return n.outputs[0]


def radius_correction(net, displacement, coord, x, y):
    """Return the Catmull-Clark limit surface to the datum before adding relief."""
    node, g, source, end = net.group(
        "05   /   Radius datum",
        x,
        y,
        [("v", "Local coordinate", coord), ("v", "Displacement", displacement)],
        [("v", "Corrected relief")],
    )
    source.location = (-1110, 250)
    length = g.make("VectorMath", "Subdivided radius", -845, 510)
    length.operation = "LENGTH"
    g.set(length, 0, source.outputs[0])
    error = g.op("SUBTRACT", "Relaxation", -600, 500, RADIUS, length.outputs[1])
    unit = g.vec("NORMALIZE", "Direction", -600, 225, source.outputs[0])
    offset = g.vec("SCALE", "Return to datum", -360, 380, unit, error)
    world = g.make("VectorTransform", "Object to world", -110, 380)
    world.vector_type = "VECTOR"
    world.convert_from = "OBJECT"
    world.convert_to = "WORLD"
    g.set(world, 0, offset)
    corrected = g.vec("ADD", "Datum plus relief", 170, 320, world.outputs[0], source.outputs[1])
    end.location = (420, 320)
    g.set(end, 0, corrected)
    return node.outputs[0]


def control(socket, sphere, scale):
    """One editable height control drives physical scale and tangent gradients."""
    d = socket.driver_add("default_value").driver
    d.type = "SCRIPTED"
    var = d.variables.new()
    var.name = "height_gain"
    var.type = "SINGLE_PROP"
    var.targets[0].id = sphere
    var.targets[0].data_path = '["height_gain"]'
    d.expression = f"height_gain * {scale:.12f}"


def frost(net, normal, body, roughness, a):
    """Subkilometre grit and frost catch light at close range only."""
    panel, g, source, end = net.group(
        "03   /   Near-surface grain",
        0,
        -380,
        [
            ("v", "World normal", normal),
            ("v", "Body direction", body),
            ("f", "Roughness", roughness),
            ("f", "Frost", a.frost),
        ],
        [("v", "Detail normal")],
    )
    source.location = (-1100, 350)
    tex = g.make("TexNoise", "Frost and grit", -785, 680)
    g.set(tex, "Vector", source.outputs[1])
    g.set(tex, "Scale", PLANET / 0.73)
    g.set(tex, "Detail", 2.0)
    g.set(tex, "Roughness", 0.49)
    wt = g.make("MapRange", "Rough margins", -770, 55)
    wt.interpolation_type = "SMOOTHERSTEP"
    for i, val in enumerate((source.outputs[2], 0.46, 0.82, 0.18, 1.0)):
        g.set(wt, i, val)
    eye = g.make("CameraData", "Camera", -1090, -320)
    filt = g.make("MapRange", "Fade before orbit", -780, -290)
    filt.interpolation_type = "SMOOTHERSTEP"
    for i, val in enumerate((eye.outputs["View Distance"], 400 * UNIT, 1450 * UNIT, 1.0, 0.0)):
        g.set(filt, i, val)
    local = g.op("MULTIPLY", "Crystals", -470, 100, wt.outputs[0], source.outputs[3])
    strength = g.op("MULTIPLY", "Near surface", -205, 65, local, filt.outputs[0])
    bump = g.make("Bump", "Fine grain", 120, 485)
    g.set(bump, "Height", tex.outputs[0])
    g.set(bump, "Strength", strength)
    g.set(bump, "Distance", 0.010 * UNIT)
    g.set(bump, "Normal", source.outputs[0])
    end.location = (400, 440)
    g.set(end, 0, bump.outputs["Normal"])
    return panel.outputs[0]


def photometry(net, sun, albedo, body, a):
    n, g, start, end = net.group(
        "04   /   Particulate response",
        430,
        330,
        [
            ("c", "Base color", albedo),
            ("v", "Body direction", body),
            ("f", "Lommel–Seeliger fraction", a.ls),
            ("f", "Dusk correction", a.falloff),
            ("f", "Scattered return", a.sky * a.gain),
            ("f", "Pewter at low light", a.pewter),
            ("f", "Rock at low light", a.stone),
            ("f", "Dark shelves", a.shelf),
        ],
        [("c", "Diffuse reflectance"), ("c", "Local return")],
    )
    start.location = (-860, 100)
    # Light location channels directly track the physical Sun position.
    vector = g.make("CombineXYZ", "TRAPPIST-1 direction", -1370, 550)
    for i, axis in enumerate("XYZ"):
        d = vector.inputs[i].driver_add("default_value").driver
        d.type = "AVERAGE"
        v = d.variables.new()
        v.type = "TRANSFORMS"
        v.targets[0].id = sun
        v.targets[0].transform_type = "LOC_" + axis
        v.targets[0].transform_space = "WORLD_SPACE"
    light = g.vec("NORMALIZE", "Sun vector", -1110, 540, vector.outputs[0])
    geo = g.make("NewGeometry", "Observer", -850, -180)
    # The disk law sees the large-scale spherical normal. The direct BSDF
    # keeps the full displaced terrain gradient, including sharp faces.
    radial = g.make("VectorTransform", "Body to world", -845, 95)
    radial.vector_type = "NORMAL"
    radial.convert_from = "OBJECT"
    radial.convert_to = "WORLD"
    g.set(radial, 0, start.outputs[1])
    mu0 = g.vec("DOT_PRODUCT", "Illumination", -570, 330, radial.outputs[0], light)
    mu1 = g.vec("DOT_PRODUCT", "Emergence", -570, 0, radial.outputs[0], geo.outputs["Incoming"])
    cos_sum = g.op("ADD", "Sum of cosines", -340, 280, mu0, mu1)
    denom = g.op("MAXIMUM", "Grazing limit", -100, 280, cos_sum, 0.55)
    factor = g.op("DIVIDE", "Particulate response", 140, 280, 2.0, denom)
    delta = g.op("SUBTRACT", "Relative to Lambert", 380, 280, factor, 1.0)
    ratio = g.op("MULTIPLY_ADD", "Disk function", 610, 280, delta, start.outputs[2], 1.0)
    # Keep dark terrain legible at dusk. The diffuse incidence term becomes
    # mu0**(1-falloff) away from the horizon. Clamp before exponentiation.
    safe = g.op("MAXIMUM", "Horizon rolloff", 140, -80, mu0, 0.075)
    neg = g.op("MULTIPLY", "Negative exponent", 140, -340, start.outputs[3], -1.0)
    factor = g.op("POWER", "Regolith at low incidence", 405, -125, safe, neg)
    total = g.op("MULTIPLY", "Phase adjustment", 880, 195, ratio, factor)
    corrected = g.vec("SCALE", "Reflected spectrum", 1130, 400, start.outputs[0], total)
    # Low-level hemispheric fill approximates light returned by nearby terrain.
    # It follows the star and softened solar horizon. No nightside wash.
    horizon = g.op(
        "MAXIMUM",
        "Night cutoff",
        130,
        -590,
        g.op("ADD", "Finite disk", -130, -590, mu0, math.sin(RAD(a.sun_angle / 2))),
        0.0,
    )
    incident = g.op("MULTIPLY", "Local irradiance", 650, -290, horizon, total)
    # An artistic model of reflected light from adjacent walls. The most
    # reflective grains receive extra diffuse return at low incidence.
    # This is a legibility control, not a physical transport calculation.
    shaded = g.make("MapRange", "Dark rock return", -725, -890)
    shaded.interpolation_type = "SMOOTHERSTEP"
    for i, v in enumerate((start.outputs[0], 0.016, 0.065, start.outputs[7], start.outputs[6])):
        g.set(shaded, i, v)
    r = g.make("MapRange", "Bright grains", -425, -890)
    r.interpolation_type = "SMOOTHERSTEP"
    for i, v in enumerate((start.outputs[0], 0.15, 0.34, shaded.outputs[0], start.outputs[5])):
        g.set(r, i, v)
    glint = r.outputs[0]
    gap = g.op("SUBTRACT", "Below normal", 375, -650, 1.0, horizon)
    dusk = g.op("POWER", "Only grazing", 650, -680, gap, 3.0)
    response = g.op("MULTIPLY_ADD", "Multiple return", 890, -625, glint, dusk, 1.0)
    budget = g.op("MULTIPLY", "Fill fraction", 890, -280, incident, start.outputs[4])
    watts = g.op("MULTIPLY", "Effective fraction", 1140, -280, budget, response)
    cool = g.vec("MULTIPLY", "Wall scattering", 1140, -530, start.outputs[0], (1.08, 1.00, 0.95))
    fill = g.vec("SCALE", "Local return", 1400, -215, cool, watts)
    end.location = (1670, 400)
    g.set(end, 0, corrected)
    g.set(end, 1, fill)
    return n.outputs


def tile_overlay(tree, body, data, a, x, y):
    """Apply feathered gnomonic surveys of the same terrain, even for shadows."""
    for k, (path, lon, lat, width) in enumerate(a.tile):
        names = list(data)
        n, g, start, end = tree.group(
            f"Inset {k + 1}   /   {int(float(width)):,} km",
            x + 300 * k,
            y,
            [("v", "Direction", body)] + [("c", key.title(), data[key]) for key in names],
            [("c", key.title()) for key in names] + [("f", "Survey weight")],
        )
        start.location = (-1400, 500)
        patch, p, pin, pout = g.group(
            "Gnomonic survey",
            -980,
            700,
            [("v", "Direction", start.outputs[0])],
            [("v", "UV"), ("f", "Blend")],
        )
        pin.location = (-1210, 0)
        pout.location = (1400, 200)
        up, east, north = basis(float(lon), float(lat))
        q = pin.outputs[0]
        den = p.vec("DOT_PRODUCT", "Facing", -910, -110, q, up)
        side = p.vec("DOT_PRODUCT", "East", -910, 590, q, east)
        above = p.vec("DOT_PRODUCT", "North", -910, 235, q, north)
        safe = p.op("MAXIMUM", "Projection limit", -630, -110, den, 0.001)
        inv = p.op("DIVIDE", "Local magnification", -390, -110, PLANET / float(width), safe)
        xx = p.op("MULTIPLY", "Tangent U", -110, 570, side, inv)
        yy = p.op("MULTIPLY", "Tangent V", -110, 290, above, inv)
        uu = p.op("ADD", "Image U", 210, 720, xx, 0.5)
        vv = p.op("ADD", "Image V", 210, 480, yy, 0.5)
        uv = p.make("CombineXYZ", "Tile coordinates", 570, 700)
        p.set(uv, 0, uu)
        p.set(uv, 1, vv)
        absu = p.op("ABSOLUTE", "Width", 210, 220, xx)
        absv = p.op("ABSOLUTE", "Height", 210, -30, yy)
        bounds = p.op("MAXIMUM", "Outer edge", 480, 90, absu, absv)
        mask = p.make("MapRange", "Feathered join", 755, 90)
        mask.interpolation_type = "SMOOTHERSTEP"
        for idx, v in enumerate((bounds, 0.385, 0.495, 1.0, 0.0)):
            p.set(mask, idx, v)
        gate = p.op("GREATER_THAN", "Front hemisphere", 480, -205, den, 0.0)
        valid = p.op("MULTIPLY", "Survey footprint", 1080, 70, mask.outputs[0], gate)
        p.set(pout, 0, uv.outputs[0])
        p.set(pout, 1, valid)
        end.location = (70, 470)
        g.set(end, len(names), patch.outputs[1])
        data["survey"] = n.outputs[len(names)]
        for i, key in enumerate(names):
            # Keep a single Blender image data-block per source file.
            image = bpy.data.images.load(
                str(Path(path).resolve() / (key + ".png")), check_existing=True
            )
            image.name = f"Inset {k + 1}   /   {key.title()}"
            image.colorspace_settings.name = "sRGB" if key == "albedo" else "Non-Color"
            tx = g.make("TexImage", key.title(), -620, 770 - i * 355, 260)
            tx.image = image
            tx.interpolation = "Cubic" if key == "height" else "Linear"
            tx.extension = "EXTEND"
            g.set(tx, 0, patch.outputs[0])
            mix = g.make("MixRGB", "Blend   /   " + key.title(), -265, 680 - i * 355)
            g.set(mix, 0, patch.outputs[1])
            g.set(mix, 1, start.outputs[i + 1])
            g.set(mix, 2, tx.outputs[0])
            g.set(end, i, mix.outputs[0])
            data[key] = n.outputs[i]
    return data


def make_surface(a, sun, sphere):
    images = {}
    for kind in CHANNELS:
        im = bpy.data.images.load(str(a.maps / (kind + ".png")), check_existing=True)
        im.colorspace_settings.name = "sRGB" if kind == "albedo" else "Non-Color"
        im.name = "h   /   " + kind.title()
        images[kind] = im
    mat = bpy.data.materials.new("h   /   Charcoal plain and sheltered frost")
    mat.displacement_method = "DISPLACEMENT"
    mat.max_vertex_displacement = UNIT * 8.4 * max(6.0, a.relief)
    net = Network(mat.node_tree)
    uv, body = lonlat(net, images["albedo"].size[1])
    textures = {}
    for i, (kind, image) in enumerate(images.items()):
        t = net.make("TexImage", kind.title(), -980, 880 - i * 320, 245)
        t.image = image
        t.interpolation = "Cubic" if kind == "height" else "Linear"
        net.set(t, 0, uv)
        textures[kind] = t.outputs[0]
    for node in net.tree.nodes:
        node.location.x -= 325 * len(a.tile)
    textures = tile_overlay(net, body, textures, a, -925 - 325 * (len(a.tile) - 1), 380)
    normal = tangent(net, textures["normal"], body, textures.get("survey", 0.0), a)
    control(normal.node.inputs["Slope scale"], sphere, 1.0 / a.normal_source)
    if a.frost:
        normal = frost(net, normal, body, textures["roughness"], a)
    color, fill = photometry(net, sun, textures["albedo"], body, a)[:2]
    # Vary IOR from light-absorbing mineral surfaces to bright water ice.
    # Classify on the unlit colors, independent of the incident angle.
    ior = net.make("MapRange", "Rock 1.48 to frost 1.31", 510, -85)
    ior.interpolation_type = "SMOOTHERSTEP"
    for i, value in enumerate((textures["albedo"], 0.10, 0.34, 1.48, 1.31)):
        net.set(ior, i, value)
    shader = net.make("BsdfPrincipled", "Cold regolith", 795, 340, 220)
    net.set(shader, "Base Color", color)
    net.set(shader, "Emission Color", fill)
    net.set(shader, "Emission Strength", 1.0)
    mat.cycles.emission_sampling = "NONE"
    net.set(shader, "Roughness", textures["roughness"])
    net.set(shader, "IOR", ior.outputs[0])
    net.set(shader, "Specular IOR Level", a.specular)
    net.set(shader, "Normal", normal)
    disp = net.make("Displacement", "Signed radial height   /   ±8.192 km", 785, -450, 250)
    net.set(disp, "Height", textures["height"])
    net.set(disp, "Scale", UNIT * 16.384 * a.relief)
    control(disp.inputs["Scale"], sphere, UNIT * 16.384)
    output = net.make("OutputMaterial", "Cycles surface", 1450, 330)
    xyz = next(n for n in net.tree.nodes if n.type == "TEX_COORD").outputs["Object"]
    net.set(output, "Displacement", radius_correction(net, disp.outputs[0], xyz, 1110, -400))
    net.set(output, "Surface", shader.outputs[0])
    mat.node_tree.nodes.active = next(n for n in mat.node_tree.nodes if n.type == "TEX_IMAGE")
    clay = bpy.data.materials.new("Review   /   Clay and true relief")
    clay.displacement_method = mat.displacement_method
    clay.max_vertex_displacement = mat.max_vertex_displacement
    c = Network(clay.node_tree)
    co = c.make("TexCoord", "Body", -600, 0)
    ll = c.make("Group", "East-positive", -330, 0)
    ll.node_tree = uv.node.node_tree
    c.set(ll, 0, co.outputs["Object"])
    ht = c.make("TexImage", "Relief", 0, 0)
    ht.image = images["height"]
    ht.interpolation = "Cubic"
    c.set(ht, 0, ll.outputs[0])
    d = c.make("Displacement", "Relief", 300, 0)
    for node in [co, ll, ht]:
        node.location.x -= 310 * len(a.tile)
    h = tile_overlay(c, ll.outputs[1], {"height": ht.outputs[0]}, a, 280 - 310 * len(a.tile), 0)
    c.set(d, "Height", h["height"])
    c.set(d, "Scale", UNIT * 16.384 * a.relief)
    control(d.inputs["Scale"], sphere, UNIT * 16.384)
    cbsdf = c.make("BsdfDiffuse", "Plaster", 300, 260)
    c.set(cbsdf, "Color", (0.34, 0.33, 0.31, 1))
    c.set(cbsdf, "Roughness", 0.35)
    cout = c.make("OutputMaterial", "Clay", 930, 180)
    c.set(cout, "Displacement", radius_correction(c, d.outputs[0], co.outputs["Object"], 600, 0))
    c.set(cout, "Surface", cbsdf.outputs[0])
    flat = bpy.data.materials.new("Review   /   Unlit albedo")
    f = Network(flat.node_tree)
    co = f.make("TexCoord", "Body", -600, 0)
    ll = f.make("Group", "East-positive", -330, 0)
    ll.node_tree = uv.node.node_tree
    f.set(ll, 0, co.outputs["Object"])
    al = f.make("TexImage", "Reflectance", 0, 0)
    al.image = images["albedo"]
    f.set(al, 0, ll.outputs[0])
    emission = f.make("Emission", "Unlit", 310, 0)
    for node in [co, ll, al]:
        node.location.x -= 310 * len(a.tile)
    base = tile_overlay(f, ll.outputs[1], {"albedo": al.outputs[0]}, a, 280 - 310 * len(a.tile), 0)
    f.set(emission, 0, base["albedo"])
    fout = f.make("OutputMaterial", "Albedo", 570, 0)
    f.set(fout, 0, emission.outputs[0])
    flat.use_fake_user = clay.use_fake_user = True
    return mat, clay, flat


def prepare_window(sc, sphere):
    bpy.context.view_layer.objects.active = sphere
    sphere.select_set(True)
    for screen in bpy.data.screens:
        for area in screen.areas:
            if area.type == "VIEW_3D":
                space = area.spaces.active
                space.clip_start = 0.002
                space.clip_end = 1000
                space.overlay.show_overlays = False
                space.shading.color_type = "TEXTURE"
                space.shading.light = "FLAT"
                space.shading.show_specular_highlight = False
                space.shading.background_type = "WORLD"
                space.region_3d.view_distance = 31
                space.region_3d.view_perspective = "CAMERA"
                space.region_3d.view_camera_zoom = 19


def embed_guide(a, cameras):
    stations = "\n".join(
        f"{i:02d}  {name:<15}  {obj['lon']:>7.2f}°  {obj['lat']:>6.2f}°   "
        f"{obj['incidence']:>5.1f}°   {'3:2' if obj['aspect'] > 1 else '1:1'}"
        for name, (i, obj) in cameras.items()
    )
    guide = bpy.data.texts.new("00  /  The Missing Rim")
    guide.write(f"""TRAPPIST-1 h    /    THE MISSING RIM    /    ORRERY

From orbit, look for the charcoal plain and the scoop through its eastern
wall. The two northern outcrops stop short. Follow the three pewter marks
down the western side. "window" frames the middle hollow through the same
rays as the 114 x 76 pixel crop of M1d. See how the smaller shelves and the
low ridge divide the pale deposits. "region" looks down from overhead.
All relief, impact history and frost locations are speculative.
No surface detail has been resolved on this planet.

Frame 1 shows the model against the approved globe framing. The opening
solid view displays unlit global color. Press F12 to render displacement,
incident light and the inset. Choose the linked 3x2 / Hollows scene to
render the wide views. It opens on window. Return to 1x1 / Globe for
square views below. Each timeline marker changes the camera and light.

FRAME  STATION            EAST      NORTH    LIGHT    RATIO
{stations}

Light gives incidence at the anchor. For the window series use globe center.
The opening Sun is at 0.323736° W. Day, quarter, east and west move the
observer under that star. Full, reverse, grazing, far and the other window
lights are diagnostics. Move and key the Sun to relight the terrain.

The radius is {PLANET:g} km. Body +Z points north, +X to 0° east. East runs
toward +Y. A welded quad shell uses adaptive subdivision and displacement.
Displacement, reflectance, roughness and normal all use body coordinates.
The inset uses gnomonic projection with a feathered perimeter. Image data
are packed. The unlit and clay materials isolate color and true relief.
Height range ±8.192 km before display gain. This version uses {a.relief:g}×
displacement and slope. Set the globe object’s custom height_gain
to 1 for physical scale. This controls both displacement and slope.
Normal contrast is {a.facet:g}× on the globe and {a.inset_facet:g}× in the inset.
Set both contrasts and height_gain to 1 for unenhanced relief.
Stored normals encode {a.normal_source:g}× physical slopes. Close grain adds a fine
normal only below 1450 km distance.
The star is white balanced. Approximate light return follows incidence.
The illustrative "Pewter at low light" and "Dark shelves" inputs lift
scattered return in weak light. It fades out at night.
Set "Scattered return" to zero to see direct illumination alone.
The direct response mixes a particulate disk law and rough dielectric reflection.
These are illustrative photometric choices. See the editing notes in 02
for control point changes. A rebake updates the terrain.
""")
    bpy.data.texts.new("01  /  Assemble.py").write(Path(__file__).read_text())
    bpy.data.texts.new("05  /  Camera stations.json").write((SCRIPT / "views.json").read_text())


def main():
    if not bpy.app.background:
        raise RuntimeError("Use a separate background process to protect open documents")
    sys.dont_write_bytecode = True
    a = options()
    sc = configure(a)
    sphere = shell(sc, a)
    sun, cameras = build_rig(sc, a, sphere)
    mat, clay, flat = make_surface(a, sun, sphere)
    sphere.data.materials.append(mat)
    prepare_window(sc, sphere)
    sc.render.filepath = "//render.png"
    if a.save:
        embed_guide(a, cameras)
        sys.path.insert(0, str(SCRIPT))
        import guides

        guides.create_guides(a.root)
        sc["control_count"] = sum(o.type == "CURVE" for o in sc.objects)
        sc["packed_channels"] = len(CHANNELS) * (1 + len(a.tile))
        bpy.context.view_layer.objects.active = sphere
        sphere.select_set(True)
        # Preserve the 3:2 camera gate in a linked scene. Resolution cannot
        # be animated per timeline marker. Both scenes share the same globe.
        sc.render.filepath = "//globe.png"
        landscape = sc.copy()
        landscape.use_fake_user = True
        landscape.name = "The Missing Rim   /   3x2   /   Hollows"
        landscape.render.resolution_x = a.wide
        landscape.render.resolution_y = round(a.wide / 1.5)
        landscape.render.filepath = "//hollows.png"
        frame, station = cameras["window"]
        landscape.frame_set(frame)
        landscape.camera = station
        sc.frame_set(1)
        sc.camera = cameras["matched"][1]
        assert bpy.context.scene == sc and sphere in list(landscape.objects)
        if (a.out / "TRAPPIST-1h.blend").exists():
            raise FileExistsError("Choose a fresh output folder for the packed project")
        bpy.ops.file.pack_all()
        bpy.ops.wm.save_as_mainfile(filepath=str(a.out / "TRAPPIST-1h.blend"), relative_remap=True)
    results = []
    for view in a.views.split(","):
        key = view.strip()
        if not key or key == "none":
            continue
        idx, camera = cameras[
            {
                "clay": "matched",
                "albedo": "matched",
                "clayWindow": "window",
                "albedoWindow": "window",
            }.get(key, key)
        ]
        sc.frame_set(idx)
        sc.camera = camera
        sphere.data.materials[0] = {
            "clay": clay,
            "clayWindow": clay,
            "albedo": flat,
            "albedoWindow": flat,
        }.get(key, mat)
        width = a.size
        sc.cycles.samples = a.samples
        if a.portfolio and key != "matched":
            if camera["aspect"] > 1.0:
                width = a.wide
            elif key in ("full", "quarter", "far", "grazing", "reverse", "glints", "albedo"):
                width = min(a.size, 1152)
            else:
                width = min(a.size, 924)
            if key not in (
                "window",
                "region",
                "approach",
                "windowReverse",
                "windowFull",
                "windowLow",
            ):
                sc.cycles.samples = min(a.samples, 10 if width >= 1000 else 8)
        sc.render.resolution_x = width
        sc.render.resolution_y = round(width / camera["aspect"])
        sc.render.filepath = str(a.out / (key + ".png"))
        print("Station:", key, flush=True)
        if "FINISHED" not in bpy.ops.render.render(write_still=True):
            raise RuntimeError(f"Render interrupted at station {key}")
        results.append(
            dict(
                id=key,
                frame=idx,
                camera=camera.name,
                size=[width, sc.render.resolution_y],
                samples=sc.cycles.samples,
                bit_depth=int(sc.render.image_settings.color_depth),
                material=sphere.data.materials[0].name,
                relief=a.relief,
            )
        )
    (a.out / "renders.json").write_text(json.dumps(results, indent=2) + "\n")


if __name__ == "__main__":
    main()
