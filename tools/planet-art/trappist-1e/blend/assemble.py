"""The Breakwater. Reuses d's welded cage, feathered gnomonic surveys
and camera mathematics. Run in a fresh background Blender process only.
All longitudes here are body-frame east, measured from the prime meridian.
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
PLANET = 5868.0
RADIUS = 10.0
UNIT = RADIUS / PLANET

CHANNELS = ("albedo", "roughness", "ice", "water", "normal", "height")
WIDE = {
    "strait",
    "clear-strait",
    "pinch",
    "approach",
    "opposite",
    "summits",
    "south-coast",
    "shelf",
    "detail",
    "shore",
    "cut",
    "blade",
    "pair",
    "swell",
    "low-pass",
}
SUN = 0.48309207876445726
HOME = SUN - 52.0


def options():
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--root", required=True, type=Path)
    ap.add_argument("--out", required=True, type=Path)
    ap.add_argument("--device", choices=["METAL", "CPU"], default="CPU")
    ap.add_argument("--size", type=int, default=800)
    ap.add_argument("--samples", type=int, default=6)
    ap.add_argument("--views", default="matched")
    ap.add_argument("--dice", type=float, default=1.65)
    ap.add_argument("--relief", type=float, default=1.72)
    ap.add_argument("--slope", type=float, default=3.15)
    ap.add_argument("--gain", type=float, default=1.08)
    ap.add_argument("--phase", type=float, default=52)
    ap.add_argument("--sun-angle", type=float, default=2.1591196)
    ap.add_argument("--altitude", type=float, default=185)
    ap.add_argument("--setback", type=float, default=766)
    ap.add_argument("--bearing", type=float, default=-16.5)
    ap.add_argument("--approach-fov", type=float, default=71)
    ap.add_argument("--sky", type=float, default=0.081)
    ap.add_argument("--air", type=float, default=1.0)
    ap.add_argument("--micro", type=float, default=1.0)
    ap.add_argument("--normal-source", type=float, default=4.0)
    ap.add_argument("--pack", action="store_true")
    ap.add_argument("--portfolio", action="store_true")
    ap.add_argument("--no-save", action="store_true")
    args = ap.parse_args(sys.argv[sys.argv.index("--") + 1 :])
    args.out = args.out.resolve()
    args.out.mkdir(parents=True, exist_ok=True)
    args.root = args.root.resolve()
    args.maps = args.root / "maps"
    args.tile = []
    for name in ("strait", "south", "summits", "pinch"):
        folder = args.root / name
        if (folder / "bake.json").exists():
            meta = json.loads((folder / "bake.json").read_text())
            args.tile.append(
                (folder, meta["tile_east"] - 90, meta["tile_lat"], meta["width"] * meta["km_step"])
            )
    args.regional_gain = args.approach_gain = 1.0
    return args


def configure(a):
    bpy.ops.wm.read_factory_settings(use_empty=True)
    sc = bpy.context.scene
    sc.name = "TRAPPIST-1 e   /   The Breakwater"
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
    c.transparent_max_bounces = c.min_transparent_bounces = 12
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
        loops = list(f.loops)
        pole = [e for e in loops if abs(e.vert.co.z) > 0.999999 * RADIUS]
        finite = [e for e in loops if e not in pole]
        if min(e[layer].uv.x for e in finite) < 0.25 and max(e[layer].uv.x for e in finite) > 0.75:
            for e in finite:
                if e[layer].uv.x < 0.25:
                    e[layer].uv.x += 1.0
        for e in pole:
            e[layer].uv.x = sum(k[layer].uv.x for k in finite) / len(finite)
    bm.to_mesh(mesh)
    bm.free()
    mesh.update()
    sphere = bpy.data.objects.new("e   /   The grounded and the floating", mesh)
    make_collection(sc, "01   /   Terrain").objects.link(sphere)
    subd = sphere.modifiers.new("Cycles   /   Camera-adaptive relief", "SUBSURF")
    subd.levels = 1
    subd.render_levels = 2
    subd.use_adaptive_subdivision = True
    subd.adaptive_pixel_size = a.dice
    sphere["radius_km"] = PLANET
    sphere["height_gain"] = a.relief
    sphere["source_normals_gain"] = a.normal_source
    sphere["orientation"] = "+X 0 east, +Y 90 east, +Z north, body frame"
    return sphere


def basis(lon, lat):
    lo, la = RAD(lon + 90), RAD(lat)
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

    def station(
        name,
        phase=None,
        lon=0.0,
        lat=0.0,
        width=0.0,
        bearing=None,
        size=0.91,
        star=None,
        exposure=1.0,
        tilt=0.0,
    ):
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
            flight = dict(
                bearing_deg=bearing,
                altitude_km=a.altitude,
                setback_km=a.setback,
                dip_deg=math.degrees(dip),
                sky_fraction=a.sky,
            )
        elif width:
            half_tan = math.tan(RAD(20))
            if tilt:
                axis = (up * math.cos(RAD(tilt)) - east * math.sin(RAD(tilt))).normalized()
                east = north.cross(axis).normalized()
                flight = dict(look_east_deg=tilt)
            pos = up * RADIUS + axis * (width * UNIT / (2 * half_tan))
        camera_data.lens = 0.5 * camera_data.sensor_width / half_tan
        camera.matrix_world = Matrix.Translation(pos) @ Matrix((east, north, axis)).transposed().to_4x4()
        if phase is None:
            star_east = SUN if star is None else star
            light = basis(star_east, 0)[0]
            phase = math.degrees(up.angle(light))
        else:
            light = math.cos(RAD(phase)) * up + math.sin(RAD(phase)) * east
            star_east = math.degrees(math.atan2(light.y, light.x))
        sun.location = 7 * RADIUS * light
        sun.keyframe_insert(data_path="location", frame=index)
        gain = a.approach_gain if flight else (a.regional_gain if width else 1.0)
        sc.view_settings.exposure = math.log2(gain * exposure)
        sc.view_settings.keyframe_insert(data_path="exposure", frame=index)
        marker = sc.timeline_markers.new(label, frame=index)
        marker.camera = camera
        camera["body_longitude"] = lon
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

    station("matched", lon=SUN - a.phase)
    station("full", lon=SUN)
    station("quarter", lon=SUN - 90)
    station("grazing", lon=SUN - 105)
    station("crescent", lon=SUN - 128)
    station("thin", lon=SUN - 151)
    station("east", lon=SUN + 45)
    station("west", lon=SUN - 72)
    station("shift", lon=SUN - 27)
    station("south", lon=HOME, lat=-90)
    station("north", lon=HOME, lat=90)
    station("distant", lon=HOME, size=0.18)
    station("detail", lon=-47, lat=-7, width=4800)
    station("strait", lon=-44.85, lat=-8.70, width=2050)
    station("pinch", lon=-48.559, lat=-6.2225, width=385)
    station("south-coast", lon=-58, lat=-39, width=2700)
    station("summits", lon=-42.3, lat=-12.5, width=1140)
    station("shelf", lon=-43, lat=-6.8, width=740)
    station("approach", lon=-42.90, lat=-7.24, bearing=a.bearing)
    station("opposite", lon=-42.5, lat=-10.5, bearing=a.bearing + 180)
    station("swell", lon=-25.7, lat=8.8, width=1760)
    station("shadow", lon=-36.017, lat=-9.978, width=620.0, tilt=32.0, exposure=0.39)
    station("overcast", lon=SUN - 13, lat=24)
    station("night", lon=HOME + 180)
    station("midnight", lon=180)
    # Diagnostic alternate illumination. Keep the surface and weather fixed.
    station("reverse", lon=HOME, star=HOME - a.phase)
    station("far", lon=HOME + 180, star=SUN + 180)
    station("seam", lon=180, lat=0, width=3600, star=SUN + 132)
    station("south-lit", 48, HOME, -90)
    station("north-lit", 48, HOME, 90)
    station("raking", 74, -44.85, -8.7, 2050)
    station("shore", 65, -48.559, -6.2225, 385)
    station("cut", lon=-48.559, lat=-6.2225, width=120)
    station("blade", lon=-42.2, lat=-7.24, width=325)
    station("pair", lon=-44.67, lat=-12.28, width=250)
    sc.frame_start = 1
    sc.frame_end = len(cameras)
    sc.frame_set(1)
    sc.camera = cameras["matched"][1]
    for key in DIAGNOSTICS:
        stations[key] = stations[DIAGNOSTICS[key]].copy()
    surveys = [dict(east=float(lo), lat=float(la), width_km=float(w)) for _, lo, la, w in a.tile]
    metadata = dict(
        stations=stations,
        surveys=surveys,
        phase=a.phase,
        radius_km=PLANET,
        relief=a.relief,
        sun_angle=a.sun_angle,
        gain=a.gain,
        air=a.air,
        star_east=SUN,
        normal_source=a.normal_source,
        slope=a.slope,
        dice=a.dice,
        micro=a.micro,
        width=a.size,
        samples=a.samples,
        packed=a.pack,
        device=a.device,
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
        im.name = "e   /   " + kind.title()
        images[kind] = im
    mat = bpy.data.materials.new("e   /   Cold water, fast ice, volcanic shields")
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
    ground(net, mat, sun, textures, normal, body, a)
    disp = net.make("Displacement", "Signed radial height   /   ±20 km", 780, -590, 250)
    net.set(disp, "Height", textures["height"])
    # Preserve physical freeboard of floating ice. Only grounded heights gain.
    solid = net.op(
        "SUBTRACT",
        "Land mask",
        0,
        0,
        1,
        net.op("MAXIMUM", "Ice and sea", 0, 0, textures["water"], textures["ice"]),
    )
    amp = net.op("MULTIPLY_ADD", "Land height gain", 0, 0, solid, UNIT * 40 * (a.relief - 1), UNIT * 40)
    net.set(disp, "Scale", amp)
    output = net.make("OutputMaterial", "Cycles surface", 1190, 330)
    net.set(output, "Displacement", disp.outputs[0])
    net.set(output, "Surface", net.tree.nodes["Surface radiance"].outputs[0])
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
    c.set(d, "Scale", UNIT * 40)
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


DIAGNOSTICS = {
    k: "matched"
    for k in (
        "clay",
        "albedo",
        "no-air",
        "bare",
        "no-glint",
        "clear",
        "ground",
        "low",
        "high",
        "warm",
        "no-shadow",
        "only-clouds",
        "air",
        "bare-glint",
    )
}
DIAGNOSTICS.update(
    {
        "clear-strait": "strait",
        "clear-pinch": "pinch",
        "clear-pair": "summits",
        "clear-approach": "approach",
        "raking-pinch": "shore",
        "shadow-off": "shadow",
        "shadow-clear": "shadow",
        "clear-quarter": "quarter",
    }
)
WIDE.update(("clear-approach", "clear-pinch", "clear-pair", "raking-pinch"))


def arrange(tree):
    """Lay out the graph by dependency distance, keeping visible inputs editable."""
    depth = {}

    def count(n, h=0):
        if n in depth and depth[n] >= h:
            return
        depth[n] = h
        for socket in n.inputs:
            for link in socket.links:
                count(link.from_node, h + 1)

    for node in tree.nodes:
        if node.type in ("OUTPUT_MATERIAL", "GROUP_OUTPUT"):
            count(node)
    x = 1000
    for step in range(max(depth.values()) + 1):
        batch = [n for n in tree.nodes if depth.get(n) == step]
        spacing = [
            max(255, 100 + len(n.inputs) * 38 + len(n.outputs) * 32, 360 if n.type == "TEX_IMAGE" else 0)
            for n in batch
        ]
        y = sum(spacing) * 0.5
        for n, dy in zip(batch, spacing):
            n.location = (x, y)
            y -= dy
        x -= max([n.width for n in batch] + [215]) + 88


def solar(net, sun):
    """The same light that illuminates the physical surface controls sky color."""
    n, g, start, end = net.group("Orbit   /   Stellar beam", 0, 0, [], [("v", "Light"), ("v", "Spectrum")])
    for j, obj in enumerate((sun, sun.data)):
        xyz = g.make("CombineXYZ", "Sun location" if j == 0 else "Illuminant", 0, 0)
        for i, axis in enumerate("XYZ"):
            d = xyz.inputs[i].driver_add("default_value").driver
            d.type = "AVERAGE"
            v = d.variables.new()
            if j:
                v.type = "SINGLE_PROP"
                v.targets[0].id_type = "LIGHT"
                v.targets[0].id = obj
                v.targets[0].data_path = f"color[{i}]"
            else:
                v.type = "TRANSFORMS"
                v.targets[0].id = obj
                v.targets[0].transform_type = "LOC_" + axis
                v.targets[0].transform_space = "WORLD_SPACE"
        if j:
            strength = g.make("Value", "Beam energy", 0, 0)
            d = strength.outputs[0].driver_add("default_value").driver
            d.type = "AVERAGE"
            v = d.variables.new()
            v.type = "SINGLE_PROP"
            v.targets[0].id_type = "LIGHT"
            v.targets[0].id = obj
            v.targets[0].data_path = "energy"
            factor = g.op("MULTIPLY", "Flux / π", 0, 0, strength.outputs[0], 1 / math.pi)
            g.set(end, j, g.vec("SCALE", "Daylight", 0, 0, xyz.outputs[0], factor))
        else:
            g.set(end, j, g.vec("NORMALIZE", "Unit light vector", 0, 0, xyz.outputs[0]))
    g.tree.nodes.remove(start)
    arrange(g.tree)
    return n.outputs


class Flow:
    def __init__(self, net):
        self.g = net

    def m(self, label, op, *a):
        return self.g.op(op, label, 0, 0, *a)

    def v(self, label, op, *a):
        return self.g.vec(op, label, 0, 0, *a)

    def mult(self, label, x, y):
        return self.m(label, "MULTIPLY", x, y)

    def light(self, label, x, y):
        return self.v(label, "SCALE", x, y)

    def dot(self, label, x, y):
        return self.v(label, "DOT_PRODUCT", x, y)

    def rev(self, x):
        return self.m("Complement", "SUBTRACT", 1, x)

    def ramp(self, label, x, lo, hi, a, b):
        r = self.g.make("MapRange", label, 0, 0)
        r.interpolation_type = "SMOOTHERSTEP"
        for i, v in enumerate([x, lo, hi, a, b]):
            self.g.set(r, i, v)
        return r.outputs[0]

    def mul(self, label, x, y):
        return self.v(label, "MULTIPLY", x, y)

    def mix(self, label, fac, u, v):
        n = self.g.make("MixRGB", label, 0, 0)
        for i, w in enumerate([fac, u, v]):
            self.g.set(n, i, w)
        return n.outputs[0]

    def shader(self, key, label, *args):
        n = self.g.make(key, label, 0, 0)
        for i, v in enumerate(args):
            self.g.set(n, i, v)
        return n.outputs[0]

    def add(self, label, a, b):
        return self.shader("AddShader", label, a, b)

    def scatter(self, flux, trans):
        # Analytic in-scatter is already premultiplied by opacity. Both paths
        # stay live in Cycles, avoiding a noisy cutout at small optical depth.
        e = self.shader("Emission", "Light scattered to observer", flux)
        t = self.shader("BsdfTransparent", "Direct transmission", trans)
        return self.add("Emergent radiance", e, t)


def ground(net, mat, sun, tex, normal, body, a):
    mat.cycles.emission_sampling = "NONE"
    beam, spectrum = solar(net, sun)
    f = Flow(net)
    eye = net.make("NewGeometry", "Sensor", 0, 0).outputs["Incoming"]
    ww = tex["water"]
    rock = f.rev(f.m("Sea and ice", "MAXIMUM", ww, tex["ice"]))
    g = net
    scale = f.m("Slope emphasis", "MULTIPLY_ADD", rock, a.slope - 1, 1.0)
    scale = f.mult("Tangent gain", scale, 1 / a.normal_source)
    g.set(normal.node, "Slope scale", scale)
    # Fine residual texture, filtered out at orbital distance.
    n, g, start, end = net.group(
        "03   /   Drift, talus and wavelets",
        0,
        0,
        [
            ("v", "Normal", normal),
            ("v", "Position", body),
            ("f", "Rock", rock),
            ("f", "Liquid", ww),
            ("f", "Grain", a.micro),
        ],
        [("v", "Perturbed normal"), ("f", "Wind roughness"), ("f", "Fragment contrast")],
    )
    k = Flow(g)
    base, pos, basalt, sea, amount = start.outputs[:5]
    camera = g.make("CameraData", "Station", 0, 0)
    detail = k.ramp(
        "Fade to orbital view", camera.outputs["View Distance"], 800 * UNIT, 6800 * UNIT, 1.0, 0.0
    )
    noise = g.make("TexNoise", "Spindrift", 0, 0)
    for key, val in [("Vector", pos), ("Scale", PLANET / 1.43), ("Detail", 4.2), ("Roughness", 0.59)]:
        g.set(noise, key, val)
    amp = k.m("Fines and outcrops", "MULTIPLY_ADD", basalt, 0.208, 0.013)
    amp = k.mult("Sheltered", k.rev(sea), amp)
    amp = k.mult("Regional", amp, k.mult("Filter", detail, amount))
    bump = g.make("Bump", "Wind and rock texture", 0, 0)
    for key, val in [
        ("Height", noise.outputs[0]),
        ("Normal", base),
        ("Distance", UNIT * 1.21),
        ("Strength", amp),
    ]:
        g.set(bump, key, val)
    # The striated fabric of a flow is exposed by erosion. Small warps
    # prevent mechanically parallel grooves and preserve an uneven pace.
    skew = k.mul("Variable basalt strike", pos, (1.18, 2.7, 0.69))
    datum = k.v(
        "Crosscutting veins", "ADD", skew, k.light("Offset laminations", noise.outputs[1], 0.65 / PLANET)
    )
    bed = g.make("TexNoise", "Bands of ash", 0, 0)
    for key, val in [
        ("Vector", datum),
        ("Scale", PLANET / 6.45),
        ("Detail", 4.2),
        ("Roughness", 0.57),
        ("Distortion", 0.34),
    ]:
        g.set(bed, key, val)
    flow = k.m("Laminae", "ABSOLUTE", k.m("Breaks", "MULTIPLY_ADD", bed.outputs[0], 2.0, -1.0))
    broken = g.make("Bump", "Eroded flow rock", 0, 0)
    bands = k.mult("On rock", basalt, k.mult("Regional flow", detail, 0.106))
    for key, val in [
        ("Height", flow),
        ("Normal", bump.outputs["Normal"]),
        ("Distance", UNIT * 1.7),
        ("Strength", bands),
    ]:
        g.set(broken, key, val)
    g.set(end, 0, broken.outputs["Normal"])
    gust = g.make("TexNoise", "Gusts over open water", 0, 0)
    for key, val in [("Vector", pos), ("Scale", PLANET / 7), ("Detail", 4)]:
        g.set(gust, key, val)
    delta = k.m("Variable sea state", "MULTIPLY_ADD", gust.outputs[0], 0.135, -0.0675)
    g.set(end, 1, k.mult("Wind texture", delta, k.mult("Fade distant water", detail, sea)))
    variation = k.m("Ash, scree and fines", "MULTIPLY_ADD", noise.outputs[0], 0.83, -0.415)
    rocktone = k.m("Flow structure", "MULTIPLY_ADD", flow, 0.48, -0.095)
    exposure = k.m("Outcrop contrast", "ADD", variation, rocktone)
    rockmask = k.mult("Rock-only detail", basalt, detail)
    g.set(end, 2, k.m("Local variation", "MULTIPLY_ADD", rockmask, exposure, 1.0))
    arrange(g.tree)
    normal, wind, ash = n.outputs
    # The sky reflected by water subtends a broad range of directions.
    # Approximate it separately from the single narrow, finite-star GGX lobe.
    n, g, start, end = net.group(
        "05   /   Swell and reflected skylight",
        0,
        0,
        [
            ("v", "Position", body),
            ("v", "Observer", eye),
            ("v", "Beam", beam),
            ("v", "Spectrum", spectrum),
            ("f", "Water", ww),
            ("f", "Air", a.air),
            ("v", "Bottom color", tex["albedo"]),
        ],
        [("v", "Reflected sky"), ("f", "Wave texture"), ("f", "Foam")],
    )
    k = Flow(g)
    p, obs, light, star, sea, atmosphere = start.outputs[:6]
    mu = k.m("Facing", "ABSOLUTE", k.dot("Emergence", obs, p))
    mu0 = k.ramp("Local day", k.dot("Incidence", light, p), -0.035, 0.52, 0.0, 1.0)
    # Direction-dependent sea texture. Exclude its fine structure at distance.
    q = k.mul("Narrow wavefronts", p, (0.69, 0.62, 2.6))
    swell = g.make("TexNoise", "Windrows", 0, 0)
    for key, val in (
        ("Vector", q),
        ("Scale", PLANET / 2.95),
        ("Detail", 3.45),
        ("Roughness", 0.51),
        ("Distortion", 0.34),
    ):
        g.set(swell, key, val)
    detail = k.ramp(
        "Regional only",
        g.make("CameraData", "Range", 0, 0).outputs["View Distance"],
        475 * UNIT,
        3600 * UNIT,
        1.0,
        0.0,
    )
    balance = k.m("Sea contrast", "MULTIPLY_ADD", swell.outputs[0], 1.68, -0.84)
    texture = k.m("Unresolved breakers", "MULTIPLY_ADD", balance, k.mult("Wave window", detail, sea), 1.0)
    fresnel = k.m("Sky Fresnel", "POWER", k.rev(mu), 4.5)
    Fres = k.m("Effective reflected fraction", "MULTIPLY_ADD", fresnel, 0.33, 0.015)
    sky = k.mul("Cool diffuse sky", star, (0.068, 0.093, 0.130))
    energy = k.mult("Near observer", detail, k.mult("Illuminate", mu0, k.mult("Wet only", sea, atmosphere)))
    # Restrict dawn fill to aerial views where finite sea roughness matters most.
    amp = k.mult("Reflection amplitude", Fres, k.mult("Surface wind", texture, energy))
    g.set(end, 0, k.light("Scattered radiance", sky, amp))
    g.set(end, 1, texture)
    wet = k.ramp("Only submerged", sea, 0.75, 1.0, 0.0, 1.0)
    coastal = g.split(start.outputs[6], 0, 0)
    shoal = k.ramp("Bright nearshore sediment", coastal[1], 0.0119, 0.0165, 0.0, 1.0)
    turbulence = g.make("TexNoise", "Breaking seas", 0, 0)
    for key, val in [
        ("Vector", p),
        ("Scale", PLANET / 0.86),
        ("Detail", 2.75),
        ("Roughness", 0.52),
        ("Distortion", 0.17),
    ]:
        g.set(turbulence, key, val)
    line = k.ramp("Breaking wavelets", turbulence.outputs[0], 0.50, 0.68, 0.008, 0.10)
    active = k.mult("Shallow water", k.mult("Nearshore", wet, shoal), detail)
    g.set(end, 2, k.mult("Broken foam", active, line))
    arrange(g.tree)
    sky_reflection, sea_detail, foam = n.outputs

    # Fresnel at the half-vector of the actual directional light and camera.
    # GGX gets direct lighting through both real shadow paths.
    n, g, start, end = net.group(
        "04   /   Liquid reflection",
        0,
        0,
        [
            ("v", "Incident", beam),
            ("v", "Eye", eye),
            ("f", "Ocean", ww),
            ("f", "Glint", 1.0),
            ("f", "Liquid IOR", 1.333),
        ],
        [("f", "Specular")],
    )
    k = Flow(g)
    light, obs, liquid, gain, ior = start.outputs[:5]
    half = k.v("Mean direction", "NORMALIZE", k.v("To eye and star", "ADD", obs, light))
    fres = g.make("Fresnel", "Reflectance of ocean facets", 0, 0)
    g.set(fres, "IOR", ior)
    g.set(fres, "Normal", half)
    g.set(end, 0, k.mult("Allow liquid only", k.mult("Ocean BRDF", fres.outputs[0], liquid), gain))
    arrange(g.tree)
    diffuse = net.make("BsdfDiffuse", "Oren–Nayar   /   Ice, rock, water", 0, 0)
    cool = f.mix("Diffuse skylight on ice", tex["ice"], (1.0, 1.0, 1.0, 1.0), (1.003, 1.026, 1.074, 1.0))
    tint = f.mix("Deep water transmission", ww, cool, (0.50, 0.78, 0.98, 1.0))
    spectral = f.light("Wave texture", f.mul("Illuminated body", tex["albedo"], tint), sea_detail)
    stone = f.light("Bedrock variation", spectral, ash)
    top = f.mix("Aerated seawater", foam, stone, (0.28, 0.40, 0.49, 1.0))
    color = f.light("Remaining diffuse energy", top, f.rev(n.outputs[0]))
    net.set(diffuse, "Color", color)
    net.set(diffuse, "Normal", normal)
    net.set(diffuse, "Roughness", f.mult("Diffuse roughness", tex["roughness"], 0.42))
    mirror = net.make("BsdfAnisotropic", "Sea   /   GGX", 0, 0)
    mirror.distribution = "GGX"
    net.set(mirror, "Color", n.outputs[0])
    net.set(mirror, "Roughness", f.m("Wind-modulated roughness", "ADD", tex["roughness"], wind))
    net.set(mirror, "Normal", body)
    both = f.add("Liquid and solid", diffuse.outputs[0], mirror.outputs[0])
    mu = f.dot("Solar altitude", body, beam)
    ambient = f.ramp("Diffuse twilight", mu, -0.088, 0.345, 0, 0.088 * a.air)
    sky = f.mul("Cool sky", spectrum, (0.48, 0.82, 1.45))
    fill = f.light("Indirect light", f.mul("Surface response", sky, color), ambient)
    ind = f.shader("Emission", "Diffuse sky approximation", f.v("Sky fill", "ADD", sky_reflection, fill))
    f.add("Surface radiance", both, ind)


def air(a, sun):
    """Single-scatter air using the impact parameter of each actual path."""
    mat = bpy.data.materials.new("e   /   Cool air")
    mat.cycles.emission_sampling = "NONE"
    g = Network(mat.node_tree)
    f = Flow(g)
    beam, spectrum = solar(g, sun)
    geom = g.make("NewGeometry", "Top of atmosphere", 0, 0)
    p, eye = geom.outputs["Position"], geom.outputs["Incoming"]
    radial = f.v("Local zenith", "NORMALIZE", p)
    heading = f.v("Impact", "CROSS_PRODUCT", p, eye)
    r = g.make("VectorMath", "Closest radius", 0, 0)
    r.operation = "LENGTH"
    g.set(r, 0, heading)
    impact = f.m("Normalize radius", "DIVIDE", r.outputs[1], RADIUS)
    elev = f.m("Impact altitude in km", "MULTIPLY_ADD", impact, PLANET, -PLANET)
    above = f.m("Clear of surface", "MAXIMUM", elev, 0)
    density = f.m("Tangent exponential", "EXPONENT", f.mult("9 km scale height", above, -1 / 9))
    mu2 = f.rev(f.mult("Squared radius", impact, impact))
    clipped = f.m("Non-negative μ²", "MAXIMUM", mu2, 0)
    # Effective column, smoothed to the finite one-sided Chapman limit.
    mu = f.m("Spherical column limit", "SQRT", f.m("Scale height / R", "ADD", clipped, 0.00115))
    column = f.m("Equivalent vertical columns", "DIVIDE", density, mu)
    # Exact tangent point on miss, clamped near intersection for ground rays.
    c = f.dot("Emergence", p, eye)
    line = f.v("Closest approach", "SUBTRACT", p, f.light("Distance to tangent", eye, c))
    intercept = f.light(
        "Along sightline", eye, f.mult("Surface chord", RADIUS, f.m("Radial cosine", "SQRT", clipped))
    )
    loc = f.v("Near hemisphere", "NORMALIZE", f.v("Reference point", "ADD", line, intercept))
    day = f.dot("Local sun height", loc, beam)
    flux = f.ramp("Twilight", day, -0.092, 0.22, 0.0, 1.0)
    sunup = f.m("Day side", "MAXIMUM", day, 0.0)
    incident = f.mult("Path illumination", flux, f.m("Slant illumination", "MULTIPLY_ADD", sunup, 0.74, 0.26))
    atten = g.make("Value", "Air column", 0, 0)
    atten.outputs[0].default_value = a.air
    x = f.mult("View optical depth", column, atten.outputs[0])
    Tnode = g.make("CombineXYZ", "Beer-Lambert", 0, 0)
    for i, cross in enumerate((-0.014, -0.026, -0.044)):
        g.set(Tnode, i, f.m("Channel extinction", "EXPONENT", f.mult("Column", cross, x)))
    T = Tnode.outputs[0]
    loss = f.v("Scattering fraction", "SUBTRACT", (1.0,) * 3, T)
    # Dark adaptation over low albedo water. The effective source term rises
    # with slant depth as the lower layers approach the horizon.
    cam = g.make("CameraData", "Air column distance", 0, 0)
    thin = f.ramp("Near-horizon haze", cam.outputs["View Distance"], 1500 * UNIT, 7500 * UNIT, 1.0, 0.0)
    limb = f.ramp("Limb brightening", mu, 0.02, 0.413, 0.265, 0.038)
    haze = f.ramp("Altitude response", mu, 0.05, 0.56, 0.4, 0.074)
    base = f.m(
        "Aerial perspective", "MULTIPLY_ADD", thin, f.m("Aerial contribution", "SUBTRACT", haze, limb), limb
    )
    hue = f.mul("Scatter spectrum", spectrum, (0.9, 0.951, 1.03))
    radiance = f.light(
        "Daylit air", f.mul("In-scattered light", loss, hue), f.mult("Column source", base, incident)
    )
    # Extinct longer slant rays. Reduce the second tangent-path contribution
    # behind the limb when a near-limb ray narrowly clears the surface.
    outgoing = f.dot("Near side", eye, radial)
    backside = f.ramp("Distant edge", outgoing, -0.16, -0.055, 0.0, 1.0)
    combined = f.scatter(f.light("Single tangent contribution", radiance, backside), T)
    out = g.make("OutputMaterial", "Air boundary", 0, 0)
    g.set(out, 0, combined)
    arrange(g.tree)
    return mat


def weather(a, sun, level):
    high = level == "high"
    mat = bpy.data.materials.new("e   /   " + ("Anvils and outflow" if high else "Marine cloud streets"))
    mat.displacement_method = "DISPLACEMENT"
    mat.max_vertex_displacement = UNIT * 16
    mat.cycles.emission_sampling = "NONE"
    g = Network(mat.node_tree)
    f = Flow(g)
    images = []
    for suffix in (".png", "-normal.png"):
        im = bpy.data.images.load(str(a.root / "sky" / (level + suffix)))
        im.name = (
            level.title() + "   /   " + ("Normal" if suffix.startswith("-") else "Coverage, altitude, depth")
        )
        im.colorspace_settings.name = "Non-Color"
        images.append(im)
    uv, body = lonlat(g, images[0].size[1])
    tx = []
    for im in images:
        node = g.make("TexImage", im.name, 0, 0)
        node.image = im
        g.set(node, 0, uv)
        tx.append(node.outputs[0])
    if (a.root / "sky" / "strait" / (level + ".png")).exists():
        from types import SimpleNamespace

        survey = a.root / "sky" / "strait"
        info = json.loads((survey / "weather.json").read_text())
        local = SimpleNamespace(tile=[(survey, info["center_lon"], info["center_lat"], info["extent_km"])])
        data = tile_overlay(g, body, {level: tx[0], level + "-normal": tx[1]}, local, 0, 0)
        tx = list(data.values())
    alpha, h, optical = g.split(tx[0], 0, 0)
    # Local crystal structure creates restrained translucent break-up in the
    # edge of the cirrus, at long-range use the filtered orbital bake alone.
    if high:
        n, k, start, end = g.group(
            "Sheared filaments",
            0,
            0,
            [("v", "Body", body), ("f", "Coverage", alpha), ("f", "Optical depth", optical)],
            [("f", "Coverage")],
        )
        u = Flow(k)
        p, c, o = start.outputs[:3]
        local = u.v("Crosswind", "CROSS_PRODUCT", (0.389, 0.076, 0.852), p)
        q = u.v("Stretch crystals", "ADD", p, u.light("Projected current", local, 0.47))
        roll = u.dot("Warm front", q, (0.332, -0.188, 0.625))
        cloud = u.v(
            "Strands", "ADD", q, u.light("Across front", (0.332, -0.188, 0.625), u.mult("Scale", roll, 3.45))
        )
        tex = k.make("TexNoise", "Cirrus", 0, 0)
        for key, val in (
            ("Vector", cloud),
            ("Scale", PLANET / 17.8),
            ("Detail", 5.3),
            ("Roughness", 0.54),
            ("Distortion", 1.0),
        ):
            k.set(tex, key, val)
        detail = u.ramp(
            "Visible crystals",
            k.make("CameraData", "Range", 0, 0).outputs["View Distance"],
            625 * UNIT,
            4200 * UNIT,
            1.0,
            0.0,
        )
        variation = u.m("Fluctuation", "MULTIPLY_ADD", tex.outputs[0], 2.9, -1.45)
        e = u.mult("Density effects", u.rev(o), variation)
        gain = u.m("Thin veil", "MULTIPLY_ADD", e, detail, 1.0)
        cov = u.mult("Order-independent opacity", c, gain)
        cov.node.use_clamp = True
        k.set(end, 0, cov)
        arrange(k.tree)
        alpha = n.outputs[0]
    else:
        # Break the partly transparent edges into clusters. Keep coverage
        # fixed in world space, so shadow and camera see the same filaments.
        n, k, start, end = g.group(
            "Broken lower deck", 0, 0, [("v", "Body", body), ("f", "Coverage", alpha)], [("f", "Coverage")]
        )
        u = Flow(k)
        p, c = start.outputs[:2]
        texture = k.make("TexNoise", "Detached puffs", 0, 0)
        for key, val in (
            ("Vector", p),
            ("Scale", PLANET / 4.7),
            ("Detail", 5.5),
            ("Roughness", 0.615),
            ("Distortion", 0.23),
        ):
            k.set(texture, key, val)
        variation = u.m("Margins", "MULTIPLY_ADD", texture.outputs[0], 4.55, -2.24)
        fade = u.mult("Broken edges", c, u.rev(c))
        cov = u.m("Soft extinction", "MULTIPLY_ADD", fade, variation, c)
        cov.node.use_clamp = True
        u.g.set(end, 0, u.m("Fractional cover", "POWER", cov, 1.61))
        arrange(k.tree)
        alpha = n.outputs[0]
    normal = tangent(g, tx[1], body, a)
    g.set(normal.node, "Slope scale", 1.1)
    beam, spectrum = solar(g, sun)
    lo, span = (5, 10) if high else (0.5, 3.5)
    km = f.m("Cloud top km", "MULTIPLY_ADD", h, span, lo)
    disp = g.make("Displacement", "Physical cloud relief", 0, 0)
    g.set(disp, "Height", km)
    g.set(disp, "Midlevel", 0.0)
    g.set(disp, "Scale", UNIT)
    # Optical coverage for outgoing and incident light along their own paths.
    geo = g.make("NewGeometry", "Current ray", 0, 0)
    cos = f.dot("Emergence", geo.outputs["Incoming"], body)
    u = f.m("Two-sided extinction", "ABSOLUTE", cos)
    sec = f.m("Long path limit", "DIVIDE", 1.0, f.m("Grazing limit", "MAXIMUM", u, 0.185))
    power = f.m("Subpixel clumping", "MULTIPLY_ADD", sec, 0.28, 0.72)
    T = f.m("Path transmittance", "POWER", f.rev(alpha), power)
    opacity = f.rev(T)
    mu0 = f.dot("Altitude of star", body, beam)
    active = f.ramp("Beyond terminator", mu0, -0.058, 0.105, 0.0, 1.0)
    broad = f.m("Incident energy", "MAXIMUM", mu0, 0.0)
    white = f.mix("Thin ice to thick liquid", optical, (0.34, 0.39, 0.47, 1), (1.0, 0.865, 0.745, 1))
    depth = f.mul("Optical density", white, spectrum)
    m = f.dot("Lit facets", normal, beam)
    directional = f.m("Direct light", "MAXIMUM", m, 0.0)
    # Smooth many-scatter fill in shadowed folds. The top deck has only
    # space above it. Diffuse lighting on the lower deck samples shadows
    # from the physically displaced upper material.
    energy = f.mult("Diffuse fill", broad, 0.127 if high else 0.094)
    fill = f.light("Cool scattered light", f.mul("Multi-scattering", depth, (0.72, 0.91, 1.31)), energy)
    if high:
        main = f.light("Sunlit lobes", depth, f.mult("Direct fraction", directional, 0.975))
        rgb = f.v("Cloud radiance", "ADD", fill, main)
        result = f.scatter(f.light("Premultiply", rgb, f.mult("Opacity", opacity, active)), T)
    else:
        sky = f.scatter(f.light("Low sky fill", fill, f.mult("Daylight", opacity, active)), T)
        deck = g.make("BsdfDiffuse", "Lit through upper layer", 0, 0)
        g.set(deck, "Color", f.light("Reflectance", white, f.mult("Low cloud cover", opacity, 0.685)))
        g.set(deck, "Normal", normal)
        result = f.add("Two-storey weather", sky, deck.outputs[0])
    out = g.make("OutputMaterial", "Weather and relief", 0, 0)
    g.set(out, 0, result)
    g.set(out, "Displacement", disp.outputs[0])
    arrange(g.tree)
    return mat


def main():
    if not bpy.app.background:
        raise RuntimeError("A fresh background process is required")
    sys.dont_write_bytecode = True
    a = options()
    sc = configure(a)
    sphere = shell(sc, a)
    sun, cams = build_rig(sc, a, sphere)
    mat, clay, flat = make_surface(a, sun)
    sphere.data.materials.append(mat)
    arrange(mat.node_tree)
    clouds = make_collection(sc, "04   /   Weather at the playback epoch")
    clouds.hide_viewport = False
    skies = {}
    for level, title in (("low", "Low streets"), ("high", "Anvils and outflow"), ("air", "Atmosphere")):
        if level != "air" and not (a.root / "sky" / (level + ".png")).exists():
            continue
        layer = sphere.copy()
        layer.name = "e   /   " + title
        clouds.objects.link(layer)
        layer.material_slots[0].link = "OBJECT"
        if level == "air":
            layer.scale = (1 + 78 / PLANET,) * 3
            sub = layer.modifiers[0]
            sub.use_adaptive_subdivision = False
            sub.render_levels = 2
            shader = air(a, sun)
        else:
            shader = weather(a, sun, level)
            layer.modifiers[0].adaptive_pixel_size = max(1.8, a.dice)
        layer.material_slots[0].material = shader
        layer.hide_set(True)
        skies[level] = layer
    void = bpy.data.materials.new("Review   /   Absorbing ground")
    mask = Network(void.node_tree)
    dark = mask.make("BsdfDiffuse", "Occluding disk", 0, 0)
    mask.set(dark, "Color", (0.0, 0.0, 0.0, 1.0))
    mout = mask.make("OutputMaterial", "Void", 310, 0)
    mask.set(mout, 0, dark.outputs[0])
    void.use_fake_user = True
    prepare_window(sc, sphere)
    sc.render.filepath = "//render.png"
    sc["packed_channels"] = len([im for im in bpy.data.images if im.source == "FILE"])
    if not a.no_save:
        path = Path(__file__).resolve().parent
        sys.path.insert(0, str(path))
        if (path / "guides.py").exists() and (a.root / "controls.json").exists():
            from guides import create_guides

            create_guides(a.root)
        sc["control_count"] = sum(o.type == "CURVE" for o in sc.objects)
        embed(a, sc)
        prepare_window(sc, sphere)
        if a.pack:
            bpy.ops.file.pack_all()
        bpy.ops.wm.save_as_mainfile(filepath=str(a.out / "TRAPPIST-1e.blend"), relative_remap=True)
    for view in a.views.split(","):
        key = view.strip()
        if key in ("", "none"):
            continue
        station = DIAGNOSTICS.get(key, key)
        idx, cam = cams[station]
        sc.frame_set(idx)
        sc.camera = cam
        hidden = key in ("clay", "albedo")
        sphere.hide_render = False
        for layer, obj in skies.items():
            obj.hide_render = (
                hidden
                or (key in ("ground", "bare", "bare-glint"))
                or ((key in ("air", "clear", "shadow-clear") or key.startswith("clear-")) and layer != "air")
                or (key in ("only-clouds", "no-air") and layer == "air")
                or (key in ("high", "low") and key != layer)
            )
            obj.visible_shadow = key not in ("no-shadow", "shadow-off")
        sphere.data.materials[0] = {"clay": clay, "albedo": flat, "only-clouds": void, "air": void}.get(
            key, mat
        )
        net = mat.node_tree
        net.nodes["04   /   Liquid reflection"].inputs["Glint"].default_value = float(
            key not in ("bare", "no-glint", "clear", "clear-strait", "clear-pinch")
        )
        net.nodes["05   /   Swell and reflected skylight"].inputs["Air"].default_value = (
            0 if key in ("no-air", "bare", "bare-glint", "ground") else a.air
        )
        net.nodes["Diffuse twilight"].inputs[4].default_value = (
            0 if key in ("no-air", "bare", "bare-glint", "ground") else 0.088 * a.air
        )
        sun.data.color = (1.0, 0.631, 0.418) if key == "warm" else (1.0, 0.991, 0.977)
        width = a.size
        if a.portfolio:
            if key in ("approach", "strait", "pinch", "clear-strait"):
                width = 2016
            elif key in ("quarter", "detail", "summits", "clear", "south-coast"):
                width = 1512
            elif key != "matched":
                width = 1080
            sc.cycles.samples = (
                a.samples if key == "matched" else (16 if width >= 1800 else 10 if width >= 1500 else 7)
            )
        sc.render.resolution_x = width
        sc.render.resolution_y = round(width * 2 / 3) if key in WIDE else width
        print("Station:", key, flush=True)
        sc.render.filepath = str(a.out / (key + ".png"))
        if "FINISHED" not in bpy.ops.render.render(write_still=True):
            raise RuntimeError("Render interrupted at " + key)


def embed(a, sc):
    guide = bpy.data.texts.new("00   READ ME   —   The Breakwater")
    guide.write("""TRAPPIST-1 e    /    The Breakwater    /    Orrery

Physical radius 5,868 km. Body +X faces the star at the orbital epoch, +Y east, +Z north.
The moving planet is frozen at the initial midpoint of the Orrery playback interval.
Choose a station by advancing the timeline. F12 renders the current camera.
For wide views, set the Y resolution to two thirds of X. Other views are square.
The first station is the approved 52° phase. The Sun tracks the center.
Change its position to relight all three layers. Some stations move it to test relief.
The solid view shows the ground. F12 includes both weather layers and air.
The eye toggles in collection 04 permit interactive cloud and air previews.

""")
    for key, station in json.loads(sc["station_metadata"])["stations"].items():
        if key not in DIAGNOSTICS:
            guide.write(
                f"{station['frame']:02d}    {key:>15}   {station['aspect']:.1f}   {station['east']:.3f}° E   {station['lat']:.3f}° N\n"
            )
    bpy.data.texts.new("01   assemble.py   —   Assembly source").write(Path(__file__).read_text())


if __name__ == "__main__":
    main()
