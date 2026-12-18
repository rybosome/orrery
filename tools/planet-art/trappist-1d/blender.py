"""Build an editable Cycles planet for Orrery. Use Blender 5.3.1 or newer.

Run in a fresh Blender background process. Example for a map-only test without insets:
blender -b --factory-startup --python-exit-code 1 -P src/blender.py -- \
    --maps work/maps --out work/blender --views matched,quarter,wedge --size 512 --samples 3

Use angle offsets in degrees from the matched meridian (90W). Height is
16-bit normalized displacement over [-20,+20] km at true scale. Stock
OpenGL normals express the slopes magnified by --normal-source.
"""

import argparse
import json
import math
import re
import sys
from pathlib import Path

import bmesh
import bpy
from mathutils import Matrix, Vector

RAD = math.radians
PLANET = 5026.0
RADIUS = 10.0
UNIT = RADIUS / PLANET
CHANNELS = ("albedo", "roughness", "crust", "ejecta", "normal", "height")
WIDE = {"wedge", "bronze", "approach", "opposite", "pass", "shelf", "excavation"}


def options():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--maps", type=Path, required=True)
    parser.add_argument("--out", type=Path, required=True)
    parser.add_argument("--views", default="matched")
    parser.add_argument("--size", type=int, default=960)
    parser.add_argument("--samples", type=int, default=8)
    parser.add_argument("--phase", type=float, default=44)
    parser.add_argument("--relief", type=float, default=3.2)
    parser.add_argument("--normal-source", type=float, default=4)
    parser.add_argument("--gain", type=float, default=1.08)
    parser.add_argument("--regional-gain", type=float, default=1.0)
    parser.add_argument("--approach-gain", type=float, default=1.0)
    parser.add_argument("--sun-angle", type=float, default=2.853)
    parser.add_argument("--ls", type=float, default=0.40)
    parser.add_argument("--dice", type=float, default=2.0)
    parser.add_argument("--save", action="store_true")
    parser.add_argument("--pack", action="store_true")
    parser.add_argument(
        "--portfolio", action="store_true", help="Use a larger pixel budget for selected beauty shots"
    )
    parser.add_argument("--micro", type=float, default=1.0)
    for key, setting in (
        ("detail", (13.0, 1.0, 4200.0)),
        ("wedge", (16.92, 4.69, 1200.0)),
        ("rim", (16.48, 5.32, 320.0)),
        ("bronze", (8.0, 35.6, 1200.0)),
    ):
        parser.add_argument("--" + key, nargs=3, type=float, default=setting,
                            metavar=("EAST", "LAT", "KM"))
    parser.add_argument("--approach", nargs=2, type=float, metavar=("EAST", "LAT"),
                        help="Ground track passes through this position. Defaults to a point 10 km east of the old rim center.")
    parser.add_argument("--altitude", type=float, default=210, metavar="KM")
    parser.add_argument("--setback", type=float, default=732, metavar="KM",
                        help="Arc distance from subcamera point to track anchor")
    parser.add_argument("--bearing", type=float, default=23, help="Degrees east of north at anchor")
    parser.add_argument("--approach-fov", type=float, default=36, help="Horizontal field in degrees")
    parser.add_argument("--sky", type=float, default=0.05, help="Fraction of height above horizon")
    parser.add_argument(
        "--tile",
        nargs=4,
        action="append",
        default=[],
        metavar=("DIR", "EAST", "LAT", "WIDTH_KM"),
        help="Blend in an aligned, high-resolution gnomonic survey",
    )
    parser.add_argument("--device", choices=["CPU", "METAL"], default="CPU")
    parser.add_argument("--name", default="TRAPPIST-1d")
    parser.add_argument(
        "--shot",
        nargs=5,
        type=str,
        action="append",
        default=[],
        metavar=("NAME", "EAST", "LAT", "WIDTH", "PHASE"),
    )
    args = parser.parse_args(sys.argv[sys.argv.index("--") + 1 :])
    args.views = ",".join(v.strip() for v in args.views.split(","))
    args.approach = args.approach or [16.60, 5.32]
    if min(args.relief, args.normal_source, args.gain, args.regional_gain, args.approach_gain,
           args.dice, args.size, args.samples, args.altitude, args.setback) <= 0 or not 0 <= args.ls <= 1:
        parser.error("Use positive settings and an LS fraction from zero to one")
    if not 1 < args.approach_fov < 150 or not 0 <= args.sky < .5:
        parser.error("Invalid approach field of view or sky fraction")
    if args.pack and not args.save:
        parser.error("--pack requires --save")
    args.out = args.out.resolve()
    args.out.mkdir(parents=True, exist_ok=True)
    args.maps = args.maps.resolve()
    return args


def configure(a):
    bpy.ops.wm.read_factory_settings(use_empty=True)
    sc = bpy.context.scene
    sc.name = "TRAPPIST-1 d   /   The Cleft"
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
    sc.render.image_settings.color_depth = "16" if a.size >= 1500 else "8"
    sc.render.image_settings.compression = 18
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
    c.preview_dicing_rate = 4.0
    c.dicing_rate = 1.0
    c.offscreen_dicing_scale = 12.0
    c.max_subdivisions = 10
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
    sphere = bpy.data.objects.new("d   /   Rifted crust and dark plains", mesh)
    make_collection(sc, "01   /   Terrain").objects.link(sphere)
    subd = sphere.modifiers.new("Cycles   /   Camera-adaptive relief", "SUBSURF")
    subd.levels = 1
    subd.render_levels = 2
    subd.use_adaptive_subdivision = True
    subd.adaptive_pixel_size = a.dice
    sphere["radius_km"] = PLANET
    sphere["height_gain"] = a.relief
    sphere["source_normals_gain"] = a.normal_source
    sphere["orientation"] = "+X 0 east, +Y 90 east, +Z north, camera -Y"
    return sphere


def basis(lon, lat):
    lo, la = RAD(lon), RAD(lat)
    s, c = math.sin(lo), math.cos(lo)
    up = Vector((s * math.cos(la), -c * math.cos(la), math.sin(la)))
    east = Vector((c, s, 0))
    return up, east, up.cross(east)


def build_rig(sc, a, sphere):
    studio = make_collection(sc, "02   /   Illumination")
    cams = make_collection(sc, "03   /   Camera stations")
    data = bpy.data.lights.new("TRAPPIST-1   /   White-balanced broadband", "SUN")
    data.energy = math.pi * a.gain
    data.angle = RAD(a.sun_angle)
    data.color = (1.0, 0.991, 0.977)
    sun = bpy.data.objects.new("Sun   /   Move to change incidence", data)
    studio.objects.link(sun)
    track = sun.constraints.new("DAMPED_TRACK")
    track.target = sphere
    track.track_axis = "TRACK_NEGATIVE_Z"
    cameras = {}
    stations = {}

    def station(name, phase=None, lon=0.0, lat=0.0, width=0.0, bearing=None, size=0.91, star=None, exposure=1.0):
        # A missing phase preserves the actual matched star vector, even off the equator.
        # An explicit phase re-lights the target in its own vertical/east plane.
        if not re.fullmatch(r"[a-z][a-z0-9_-]*", name) or name in cameras or name in ("albedo", "clay"):
            raise ValueError(f"Invalid or duplicate station {name!r}")
        up, east, north = basis(lon, lat)
        camera_data = bpy.data.cameras.new(name.title())
        camera_data.type = "PERSP"
        camera_data.sensor_width = 36
        camera_data.clip_start = 0.002
        camera_data.clip_end = 1000
        camera_data.display_size = 0.5
        camera_data.passepartout_alpha = 1
        index = len(cameras) + 1
        label = f"{index:02d}   /   {name.title()}"
        camera = bpy.data.objects.new(label, camera_data)
        cams.objects.link(camera)
        axis = up.copy()
        pos = up * 4.3 * RADIUS
        half_tan = 1.0 / (size * math.sqrt(4.3**2 - 1.0))
        aspect = 1.5 if name in WIDE else 1.0
        flight = {}
        if bearing is not None:
            # Fly a great circle. Bearing is defined at the anchor, not the camera.
            travel = north * math.cos(RAD(bearing)) + east * math.sin(RAD(bearing))
            east = travel.cross(up).normalized()
            delta = a.setback / PLANET
            radial = up * math.cos(delta) - travel * math.sin(delta)
            forward = travel * math.cos(delta) + up * math.sin(delta)
            pos = radial * (RADIUS + a.altitude * UNIT)
            half_tan = math.tan(RAD(a.approach_fov / 2))
            horizon = math.acos(PLANET / (PLANET + a.altitude))
            dip = horizon + math.atan((1 - 2 * a.sky) * half_tan / aspect)
            axis = radial * math.sin(dip) - forward * math.cos(dip)
            north = axis.cross(east).normalized()
            flight = dict(bearing_deg=bearing, altitude_km=a.altitude, setback_km=a.setback,
                          dip_deg=math.degrees(dip), sky_fraction=a.sky)
        elif width:
            half_tan = math.tan(RAD(20))
            pos = up * (RADIUS + width * UNIT / (2 * half_tan))
        camera_data.lens = 0.5 * camera_data.sensor_width / half_tan
        camera.matrix_world = Matrix.Translation(pos) @ Matrix((east, north, axis)).transposed().to_4x4()
        if phase is None:
            star_east = a.phase if star is None else star
            light = basis(star_east, 0)[0]
            phase = math.degrees(up.angle(light))
        else:
            light = math.cos(RAD(phase)) * up + math.sin(RAD(phase)) * east
            star_east = math.degrees(math.atan2(light.x, -light.y))
        sun.location = 7 * RADIUS * light
        sun.keyframe_insert(data_path="location", frame=index)
        gain = a.approach_gain if flight else (a.regional_gain if width else 1.0)
        sc.view_settings.exposure = math.log2(gain * exposure)
        sc.view_settings.keyframe_insert(data_path="exposure", frame=index)
        marker = sc.timeline_markers.new(label, frame=index)
        marker.camera = camera
        camera["east_of_matched"] = lon
        camera["latitude"] = lat
        camera["sun_angle_to_local_vertical"] = math.degrees(up.angle(light))
        camera["field_width_km"] = float(width)
        camera["incidence_gain"] = gain * exposure
        camera["aspect"] = aspect
        for key, value in flight.items():
            camera[key] = value
        stations[name] = dict(
            frame=index,
            east=lon,
            lat=lat,
            width_km=width,
            phase=phase,
            star_east=star_east,
            star_lat=math.degrees(math.asin(max(-1, min(light.z, 1)))),
            incidence_deg=camera["sun_angle_to_local_vertical"],
            **flight,
            aspect=camera["aspect"],
            gain=gain * exposure,
            horizontal_fov_deg=math.degrees(2 * math.atan(half_tan)),
        )
        cameras[name] = (index, camera)

    station("matched")
    station("full", 0.0)
    station("quarter", lon=a.phase - 90.0)
    station("grazing", lon=a.phase - 105.0)
    station("reverse", -a.phase)
    station("far", a.phase, 180.0)
    station("east", a.phase, 90.0)
    station("west", a.phase, -90.0)
    station("north", 58.0, 0.0, 90.0)
    station("south", 58.0, 0.0, -90.0)
    station("seam", 55.0, -90.0, 0.0, 2400.0)
    station("distant", size=0.18)
    station("detail", None, *a.detail)
    station("wedge", None, *a.wedge)
    station("rim", None, *a.rim)
    station("bronze", None, *a.bronze)
    station("approach", None, *a.approach, bearing=a.bearing)
    station("opposite", None, *a.approach, bearing=a.bearing + 180)
    station("raking", 78.0, *a.wedge)
    # Alternative incidences are relief tests, independent of tidal locking.
    station("pass", None, *a.approach, bearing=a.bearing, star=69, exposure=1.18)
    station("shelf", None, *a.wedge, star=69, exposure=1.18)
    station("excavation", None, *a.bronze, star=53, exposure=1.09)
    station("remnants", None, 14.08, 1.58, 220, star=61, exposure=1.12)
    station("scarp", None, 16.48, 5.32, 320, star=69, exposure=1.18)
    for name, lon, lat, width, phase in a.shot:
        station(name, float(phase), float(lon), float(lat), float(width))
    sc.frame_start = 1
    sc.frame_end = len(cameras)
    sc.frame_set(1)
    sc.camera = cameras["matched"][1]
    for key in ("clay", "albedo"):
        stations[key] = stations["matched"].copy()
    surveys = [dict(east=float(lo), lat=float(la), width_km=float(w)) for _, lo, la, w in a.tile]
    metadata = dict(
        stations=stations,
        surveys=surveys,
        phase=a.phase,
        radius_km=PLANET,
        relief=a.relief,
        sun_angle=a.sun_angle,
        gain=a.gain,
        ls=a.ls,
        normal_source=a.normal_source,
        dice=a.dice,
        micro=a.micro,
        width=a.size,
        samples=a.samples,
        packed=a.pack,
        views=[v for v in a.views.split(",") if v and v != "none"],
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


def tangent(net, normal, direction, a):
    n, g, start, end = net.group(
        "02   /   East, north, out",
        -390,
        -370,
        [
            ("c", "OpenGL normal", normal),
            ("v", "Direction", direction),
            ("f", "Slope scale", a.relief / a.normal_source),
        ],
        [("v", "World normal")],
    )
    start.location = (-980, 110)
    vec = g.vec("MULTIPLY_ADD", "Decode UNORM", -760, 400, start.outputs[0], (2.0,) * 3, (-1.0,) * 3)
    nx, ny, nz = g.split(vec, -520, 420)
    up = start.outputs[1]
    east = g.vec("CROSS_PRODUCT", "Parallels", -760, -40, (0, 0, 1), up)
    east = g.vec("NORMALIZE", "East", -520, -80, east)
    north = g.vec("CROSS_PRODUCT", "North", -260, -290, up, east)
    dx = g.vec("SCALE", "Along east", 0, 570, east, nx)
    dy = g.vec("SCALE", "Along north", 0, 270, north, ny)
    dz = g.vec("SCALE", "Radial", 0, -45, up, nz)
    slope = g.vec("ADD", "Tangent", 240, 420, dx, dy)
    slope = g.vec("SCALE", "Display gain", 490, 420, slope, start.outputs[2])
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


def photometry(net, sun, albedo, normal, crust, a):
    n, g, start, end = net.group(
        "04   /   Particulate response",
        430,
        330,
        [
            ("c", "Base color", albedo),
            ("v", "World normal", normal),
            ("f", "Lommel–Seeliger fraction", a.ls),
            ("f", "Exposed rock", crust),
        ],
        [("c", "Diffuse reflectance")],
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
    mu0 = g.vec("DOT_PRODUCT", "Illumination", -570, 330, start.outputs[1], light)
    mu1 = g.vec("DOT_PRODUCT", "Emergence", -570, 0, start.outputs[1], geo.outputs["Incoming"])
    cos_sum = g.op("ADD", "Sum of cosines", -340, 280, mu0, mu1)
    denom = g.op("MAXIMUM", "Grazing limit", -100, 280, cos_sum, 0.55)
    factor = g.op("DIVIDE", "Particulate response", 140, 280, 2.0, denom)
    delta = g.op("SUBTRACT", "Relative to Lambert", 380, 280, factor, 1.0)
    # A larger single-scattering component in fractured, darker bedrock.
    # Reflective fines contribute more of the broadly diffused component.
    bias = g.op("MULTIPLY_ADD", "Bedrock scattering", -250, -225, start.outputs[3], -0.65, 1.10)
    local = g.op("MULTIPLY", "Rock and fines", 0, -225, start.outputs[2], bias)
    weight = g.op("MINIMUM", "Fraction", 260, -225, local, 1.0)
    ratio = g.op("MULTIPLY_ADD", "Disk function", 610, 280, delta, weight, 1.0)
    corrected = g.vec("SCALE", "Reflected spectrum", 860, 400, start.outputs[0], ratio)
    end.location = (1110, 400)
    g.set(end, 0, corrected)
    return n.outputs[0]


def grain(net, normal, direction, crust, ejecta, a):
    n, g, start, end = net.group(
        "03   /   Regolith",
        0,
        -350,
        [
            ("v", "World normal", normal),
            ("v", "Direction", direction),
            ("f", "Crust", crust),
            ("f", "Ejecta", ejecta),
            ("f", "Strength", a.micro),
        ],
        [("v", "Perturbed normal")],
    )
    start.location = (-800, 250)
    texture = g.make("TexNoise", "Fragments in fines", -540, 580)
    g.set(texture, "Vector", start.outputs[1])
    g.set(texture, "Scale", PLANET / 0.78)
    g.set(texture, "Detail", 3.0)
    g.set(texture, "Roughness", 0.55)
    amp = g.op("MULTIPLY_ADD", "More on uplifted crust", -520, 30, start.outputs[2], 0.089, 0.014)
    amp = g.op("MULTIPLY_ADD", "Fresh debris", -260, 30, start.outputs[3], 0.026, amp)
    # Suppress relief finer than a pixel on approach to whole-globe distances.
    view = g.make("CameraData", "Viewing distance", -545, -225)
    filt = g.make("MapRange", "Regional detail", -260, -225)
    filt.interpolation_type = "SMOOTHERSTEP"
    for i, v in enumerate((view.outputs["View Distance"], 1800 * UNIT, 6800 * UNIT, 1.0, 0.0)):
        g.set(filt, i, v)
    raw = g.op("MULTIPLY", "Local strength", 0, 30, amp, start.outputs[4])
    val = g.op("MULTIPLY", "Filter", 0, -170, raw, filt.outputs[0])
    bump = g.make("Bump", "Regolith and scree", 270, 400)
    g.set(bump, "Height", texture.outputs[0])
    g.set(bump, "Strength", val)
    g.set(bump, "Distance", UNIT * 1.4)
    g.set(bump, "Normal", start.outputs[0])
    end.location = (540, 400)
    g.set(end, 0, bump.outputs["Normal"])
    return n.outputs[0]


def tile_overlay(tree, body, data, a, x, y):
    """Apply feathered gnomonic surveys of the same terrain, even for shadows."""
    for k, (path, lon, lat, width) in enumerate(a.tile):
        names = list(data)
        n, g, start, end = tree.group(
            f"Inset {k + 1}   /   {int(float(width)):,} km",
            x + 300 * k,
            y,
            [("v", "Direction", body)] + [("c", key.title(), data[key]) for key in names],
            [("c", key.title()) for key in names],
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
        for i, key in enumerate(names):
            # Keep a single Blender image data-block per source file.
            image = bpy.data.images.load(str(Path(path).resolve() / (key + ".png")), check_existing=True)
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


def make_surface(a, sun):
    images = {}
    for kind in CHANNELS:
        im = bpy.data.images.load(str(a.maps / (kind + ".png")), check_existing=True)
        im.colorspace_settings.name = "sRGB" if kind == "albedo" else "Non-Color"
        im.name = "d   /   " + kind.title()
        images[kind] = im
    mat = bpy.data.materials.new("d   /   Silver highlands, slate basalts and bronze exposures")
    mat.displacement_method = "DISPLACEMENT"
    mat.max_vertex_displacement = UNIT * 21 * a.relief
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
    normal = tangent(net, textures["normal"], body, a)
    if a.micro:
        normal = grain(net, normal, body, textures["crust"], textures["ejecta"], a)
    color = photometry(net, sun, textures["albedo"], normal, textures["crust"], a)
    roughness = net.op("MULTIPLY", "Regolith roughness", -375, 610, textures["roughness"], 0.47)
    shader = net.make("BsdfDiffuse", "Rough diffuse", 795, 340, 220)
    net.set(shader, "Color", color)
    net.set(shader, "Roughness", roughness)
    net.set(shader, "Normal", normal)
    disp = net.make("Displacement", "Signed radial height   /   ±20 km", 780, -590, 250)
    net.set(disp, "Height", textures["height"])
    net.set(disp, "Scale", UNIT * 40 * a.relief)
    output = net.make("OutputMaterial", "Cycles surface", 1190, 330)
    net.set(output, "Displacement", disp.outputs[0])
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
    c.set(d, "Scale", UNIT * 40 * a.relief)
    cbsdf = c.make("BsdfDiffuse", "Plaster", 300, 260)
    c.set(cbsdf, "Color", (0.34, 0.33, 0.31, 1))
    c.set(cbsdf, "Roughness", 0.35)
    cout = c.make("OutputMaterial", "Clay", 600, 180)
    c.set(cout, "Displacement", d.outputs[0])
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
        f"{i:02d}  {name.title():<14}  {obj['east_of_matched']:>5.1f}°   "
        f"{obj['latitude']:>5.1f}°   {obj['sun_angle_to_local_vertical']:>5.1f}°"
        for name, (i, obj) in cameras.items()
    )
    guide = bpy.data.texts.new("00   READ ME   —   The Cleft")
    guide.write(f"""TRAPPIST-1 d     /     The Cleft     /     Orrery

An interpretation of one possible surface. No resolved geography has been observed.
Crater locations, normal faults, buried flows and rock colors are speculative.

OPENING VIEW
The solid view shows unlit color only. F12 renders the current station in Cycles.
Use Z → Rendered to preview the displaced surface and moving shadows.
Step one frame at a time to switch viewpoints and incident light.
Wedge, Bronze, Approach, Opposite, Pass, Shelf and Excavation use 3:2. Set
Resolution Y to two thirds of X. Other stations use square framing.

FRAME   VIEW            Δ EAST     LAT     SUN*
{stations}

* Camera stations are observational tests, independent of orbital time.
Δ east means degrees east of the matched view centered on 90°W.
Sun is the light angle to the target's local vertical.

EDITING THE MODEL
Use the single Sun object's location for illumination. Its direction tracks
the planet center. Insert a key on the chosen frame to keep your adjustment.
The material uses the same direction to evaluate a partly particulate disk law.
The origin must remain centered when positioning the Sun.

The cubed sphere is a welded control cage. A subdivision modifier and explicit
height displacement generate camera-dependent 3D terrain at render time.
Change the modifier's pixel width to refine the silhouette and terrain shadows.
World radius {PLANET:g} km. Heights span ±20 km. Display multiplier {a.relief:g}×.
The slope and displacement gains should be adjusted together. Normal maps
encode {a.normal_source:g}× physical slopes in local east, north, up coordinates.

Use the Shader Editor for color, grain and illumination groups. Switch the
surface material to Review / Clay for geometric relief alone. Review / Unlit
albedo shows the base map independently of surface normals and illumination.
The broad western block and narrow eastern shoulder frame the dark cleft.
Look for the stranded wedge, the incomplete crater rim and the isolated bronze
exposures near the small northern crater. For Approach and Opposite the listed
position is the track anchor. Both cameras fly {a.altitude:g} km above the nominal
radius. Inspect cameras.json for exact positions, track parameters and angles.

Matched, Quarter, Grazing, Distant, Wedge, Rim, Bronze, Approach, Opposite and
Detail share one stellar direction. The final five tests move the light. Use the Geography
controls collection for edits and rebake as described in the editing guide.

The original external scripts and high-resolution surface maps live with the
artwork. The embedded authoring script documents the scene assembly.
""")
    src = bpy.data.texts.new("01   blender.py   —   Assembly source")
    src.write(Path(__file__).read_text())


def main():
    if not bpy.app.background:
        raise RuntimeError("Use a separate background process to protect open documents")
    a = options()
    sc = configure(a)
    sphere = shell(sc, a)
    sun, cameras = build_rig(sc, a, sphere)
    mat, clay, flat = make_surface(a, sun)
    sphere.data.materials.append(mat)
    prepare_window(sc, sphere)
    sc.render.filepath = "//render.png"
    if a.save:
        embed_guide(a, cameras)
        sys.path.insert(0, str(Path(__file__).resolve().parent))
        import controls

        guides = controls.install(Path(__file__).resolve().with_name("geography.hpp"))
        sc["control_count"] = len(guides.all_objects)
        sc["packed_channels"] = len(CHANNELS) * (1 + len(a.tile))
        bpy.context.view_layer.objects.active = sphere
        sphere.select_set(True)
        if a.pack:
            bpy.ops.file.pack_all()
        bpy.ops.wm.save_as_mainfile(filepath=str(a.out / (a.name + ".blend")), relative_remap=True)
    for view in a.views.split(","):
        key = view.strip()
        if not key or key == "none":
            continue
        idx, camera = cameras["matched" if key in ("albedo", "clay") else key]
        sc.frame_set(idx)
        sc.camera = camera
        sphere.data.materials[0] = {"clay": clay, "albedo": flat}.get(key, mat)
        width = a.size
        if a.portfolio:
            if key in ("approach", "wedge", "pass", "shelf"):
                width = 2592
            elif key in ("opposite", "bronze", "rim", "excavation", "remnants", "scarp"):
                width = 2160
            elif key in ("detail", "far", "quarter", "full", "raking"):
                width = 2048
            elif key != "matched":
                width = 1664
            sc.cycles.samples = a.samples if key == "matched" else (16 if width >= 2048 else 12)
        sc.render.resolution_x = width
        sc.render.resolution_y = round(width * 2 / 3) if key in WIDE else width
        sc.render.filepath = str(a.out / (key + ".png"))
        print("Station:", key, flush=True)
        if "FINISHED" not in bpy.ops.render.render(write_still=True):
            raise RuntimeError(f"Render interrupted at station {key}")


if __name__ == "__main__":
    main()
