"""M first edition. Independent Cycles reference for narrow rings in the IAU body frame."""

from hashlib import sha256
import json
from math import pi, radians, tan, cos, sin
import os
from pathlib import Path
import sys
import time

import bpy as B
import numpy as np
from mathutils import Vector, Matrix

sys.dont_write_bytecode = True
HERE = Path(__file__).resolve().parent
URANUS = HERE.parents[1]
SHARED = URANUS / "studio"
sys.path.insert(0, str(SHARED))
from native import (
    Graph,
    UNIT,
    RE,
    RP,
    BLUE,
    TEAL,
    HONEY,
    WINE,
    bodies,
    object_in,
    cloud_field,
)

BAKE = Path(os.environ["URANUS_BAKE"]).resolve()
MASTER = BAKE / "master.f32"
FIELD = json.loads((URANUS / "manifest.json").read_text())["master"]
OUT = Path(os.environ.get("URANUS_STUDIO_OUT", BAKE / "rings")).resolve()
PROFILE = HERE.parent / "M.json"
M = json.loads(PROFILE.read_text())
STATIONS = json.loads((HERE / "views.json").read_text())
ORBIT = STATIONS.pop("orbit")
STILL_COUNT = len(STATIONS)
LAMP = 64.0
STEM = "Uranus-rings-M"


def globe(ob, sun):
    g, t, norm, d = cloud_field(
        ob, sun, MASTER, "06    Camera    /    nominal display-linear response"
    )
    mul, div, scale, m, sub = g.mul, g.div, g.scale, g.m, g.sub
    g.block(
        "07    Solar illumination    /    trace the finite Sun through the sheet", HONEY
    )
    # Correct the diffuse closure's projected cosine back to C22b. Hand the
    # horizon extension to emission, where the surface is turning into night.
    gain = g.val("Incident flux", 1.0, 3.0)
    split = g.smooth(0.001, 0.005, d, "Twilight handoff")
    k = div(
        mul(gain, split), mul(LAMP, m("MAXIMUM", d, 0.001)), "Correct the solar cosine"
    )
    direct = g.node("BsdfDiffuse", "Direct with traced ring occultation")
    g.wire(direct, 0, scale(t, k))
    g.wire(direct, "Normal", norm)
    ambient = g.shader(
        "Emission", scale(t, mul(gain, sub(1.0, split))), "Twilight residual"
    )
    g.finish(g.sum(direct.outputs[0], ambient, "Globe radiance"))
    g.ma.diffuse_color = (0.46, 0.72, 0.82, 1.0)


# One reusable slab. Sum both weighted moments in lockstep. Normal optical
# depth is physical input and is never interpolated between partial pixels.
class Slab(Graph):
    def __init__(self):
        self.tree = B.data.node_groups.new(
            "03   •   Slant transfer per interval", "ShaderNodeTree"
        )
        self.depth = {}
        self.frames = []
        self.knobs = []
        self.block("01    Filter at the two edges", BLUE)
        self.tree.interface.new_socket(
            name="Accumulated moments", in_out="OUTPUT", socket_type="NodeSocketVector"
        )
        for k in ["Previous", "Geometry", "Depth", "Mu", "Mu0", "Same side", "Gain"]:
            self.tree.interface.new_socket(
                name=k,
                in_out="INPUT",
                socket_type="NodeSocketVector"
                if k in ("Previous", "Geometry")
                else "NodeSocketFloat",
            )
        inp = self.node("NodeGroupInput", "Inputs")
        prev, geo, depth, mu, s, face, p = inp.outputs[:7]
        m, add, sub, mul, div = self.m, self.add, self.sub, self.mul, self.div
        d, w, sigma = self.split(geo, "Offset, width, sigma in km")
        z = div(d, sigma)
        half = div(mul(0.5, w), sigma)

        def phi(x):
            # Independent CDF approximation with bounded output.
            z = m("MINIMUM", 6, m("MAXIMUM", -6, x))
            return m(
                "TANH", mul(0.7978845608, mul(z, add(1, mul(0.044715, mul(z, z)))))
            )

        coverage = mul(0.5, sub(phi(add(z, half)), phi(sub(z, half))), "Projected area")
        self.block(
            "02    One layer    /    no spatial averaging before attenuation", TEAL
        )
        t = div(depth, mu)
        t0 = div(depth, s)
        T = self.ext(t, "Transmission to observer")
        ref = mul(div(s, add(mu, s)), sub(1, self.ext(add(t, t0))), "Reflected")
        delta = sub(mu, s)
        # Both the exact branches and the finite equal-angle limit are evaluated.
        passed = self.pos(mul(div(s, delta), sub(T, self.ext(t0))))
        transition = m("LESS_THAN", m("ABSOLUTE", delta), mul(0.001, add(mu, s)))
        through = self.mix(passed, mul(T, t), transition, "Transmitted")
        sc = mul(p, self.mix(through, ref, face), "Signal")
        raw = self.xyz([sub(1, T), sc, 0.0], "Extinction and radiance")
        self.finish(self.plus(prev, self.scale(raw, coverage), "Add weighted moments"))


def sheet(ob, sun, apse):
    g = Graph(ob, sun, "02   •   Epsilon and the inner family")
    m, add, sub, mul, div, pw = g.m, g.add, g.sub, g.mul, g.div, g.power
    vec, dot, scale, plus = g.vec, g.dot, g.scale, g.plus
    P, V, L = g.P, g.V, g.L
    normal = (0.0, 0.0, 1.0)
    nr = vec("NORMALIZE", P, name="Radial direction")
    r = mul(RE, vec("LENGTH", P), "IAU radius km")
    sz = dot(L, normal)
    vz = dot(V, normal)
    mu = m("MAXIMUM", m("ABSOLUTE", vz), 1.0e-6)
    sun_mu = m("MAXIMUM", m("ABSOLUTE", sz), 1.0e-6)
    shadow_ray = g.node("LightPath", "Trace actual shadow rays").outputs[
        "Is Shadow Ray"
    ]
    rad = g.angular_size(sun)
    face = g.smooth(mul(-1, rad), rad, mul(sz, m("SIGN", vz)), "Viewing face")
    g.block("02    Apsidal basis    /    dynamic fit in the observer’s frame", TEAL)
    axis = g.node("CombineXYZ", "Periapse direction")
    for i, inp in enumerate(axis.inputs):
        drv = inp.driver_add("default_value").driver
        drv.type = "AVERAGE"
        var = drv.variables.new()
        var.type = "TRANSFORMS"
        target = var.targets[0]
        target.id = apse
        target.transform_type = ("LOC_X", "LOC_Y", "LOC_Z")[i]
        target.transform_space = "WORLD_SPACE"
    axis = vec("NORMALIZE", axis.outputs[0], name="Projected unit vector")
    cf = dot(nr, axis)
    a = M["epsilon"]["aKm"]
    e = M["epsilon"]["aeKm"] / a
    denominator = add(1, mul(e, cf))
    rc = div(a * (1 - e * e), denominator, "Central ellipse")
    width = mul(
        g.val("Width scale", 1, 3), sub(58.574, mul(38.712, cf)), "Aligned width km"
    )
    residual = sub(r, rc, "Physical offset")
    # Gradient of |p| - rc(cos f) on the coplanar sheet.
    tangent = vec("SUBTRACT", axis, scale(nr, cf))
    grad = plus(
        nr, scale(tangent, div(mul(e, rc), mul(r, denominator))), "Eccentric gradient"
    )
    mass = div(g.val("Epsilon integral • km", 43, 150), width)
    f = g.smooth(23, 94, width, "Narrow to broad")
    g.block("03    Footprint    /    eccentric and circular derivatives", BLUE)
    focal = g.node("Value", "Focal pixels   •   keyed").outputs[0]
    z = m("ABSOLUTE", g.node("CameraData", "Axial depth").outputs["View Z Depth"])
    # Box-integrated camera pixels add variance 1/12 to the native prefilter.
    sigma = g.val("Filter sigma • before box", 0.277, 1.0)
    scale_px = mul((RE / UNIT), div(z, focal), "Axial sampling km/px")

    def span(gradient):
        differential = vec(
            "SUBTRACT", gradient, scale(normal, div(dot(gradient, V), vz))
        )
        tr = g.node("VectorTransform", "Ray differential in camera axes")
        tr.vector_type = "VECTOR"
        tr.convert_from, tr.convert_to = "WORLD", "CAMERA"
        g.wire(tr, 0, differential)
        dx, dy, _ = g.split(tr.outputs[0])
        size = mul(mul(scale_px, sigma), m("SQRT", add(mul(dx, dx), mul(dy, dy))))
        # Light rays use their own elevation. The Sun aperture is traced by
        # Cycles so only a small spatial footprint is needed on shadow hits.
        size = g.mix(size, mul(0.27, scale_px), shadow_ray)
        return m("MAXIMUM", size, 0.001)

    ss, es = span(nr), span(grad)
    g.block("04    Visible response    /    independent sightline and sunlight", HONEY)
    angle = mul(180 / pi, m("ARCCOSINE", g.cos))
    q = mul(
        0.05,
        pw(10, mul(-0.4, add(mul(0.03, angle), div(mul(0.5, angle), add(8, angle))))),
        "Visible particles",
    )
    inner = mul(g.val("Inner gain", M["light"]["linearGainInner"], 16), q)
    outer = mul(g.val("Epsilon gain", M["light"]["linearGainEpsilon"], 5), q)
    lam = add(
        inner, mul(g.val("Lambda forward", 0.095, 1.0), pw(g.pos(mul(-1, g.cos)), 65))
    )
    scale_inner = g.val("Inner depth scale", 1.0, 5.0)
    g.block(
        "05    Physical radii    /    6, 5, 4, Alpha, Beta, Eta, Gamma, Delta, Lambda",
        TEAL,
    )
    slab = Slab()
    previous = (0.0, 0.0, 0.0)

    def integrate(name, d, w, sig, tau, p):
        nonlocal previous
        gvec = g.xyz((d, w, sig), name + " geometry")
        node = g.node("Group", name)
        node.node_tree = slab.tree
        for i, inp in enumerate([previous, gvec, tau, mu, sun_mu, face, p]):
            g.wire(node, i, inp)
        previous = node.outputs[0]

    for item in M["circularUniformInner"]:
        d = sub(r, item["radiusKm"], item["name"] + " radius")
        integrate(
            item["name"],
            d,
            item["widthKm"],
            ss,
            mul(scale_inner, item["normalTau"]),
            lam if item["name"] == "Lambda" else inner,
        )
    assert len(M["epsilon"]["narrow"]) == len(M["epsilon"]["broad"]) == 32
    wbin = div(width, 32.0)
    for j, (lo, hi) in enumerate(zip(M["epsilon"]["narrow"], M["epsilon"]["broad"])):
        if j % 8 == 0:
            g.block(
                f"{6 + j // 8:02d}    Epsilon    /    PPS intervals {j + 1}–{j + 8}",
                BLUE if j % 16 == 0 else TEAL,
            )
        d = sub(residual, mul((j + 0.5) - 16.0, wbin))
        t = mul(mass, g.mix(lo, hi, f, f"Shape {j + 1:02d}"))
        integrate(f"PPS {j + 1:02d}", d, wbin, es, t, outer)
    alpha, S, _ = g.split(previous, "Integrated moments")
    g.block("10    Uranus eclipse    /    oblate impact, circular source", WINE)
    # The physical disk tangent construction follows the Saturn v06 studio.
    stretch = (1.0, 1.0, RE / RP)
    direction = vec("MULTIPLY", L, stretch)
    t = g.pos(div(mul(-1, dot(P, direction)), dot(direction, direction)))
    hit = plus(P, scale(direction, t))
    b = vec("LENGTH", hit)
    slope = vec("LENGTH", vec("MULTIPLY", vec("NORMALIZE", hit), stretch))
    half = mul(rad, mul(slope, t))
    u = m("MAXIMUM", -1, m("MINIMUM", 1, div(sub(b, 1.0), m("MAXIMUM", half, 1e-7))))
    chord = m("SQRT", g.pos(sub(1, mul(u, u))))
    visible = add(
        0.5, mul(1 / pi, add(m("ARCSINE", u), mul(u, chord))), "Solar segment"
    )
    tint = tuple(M["light"]["linearTint"])
    returned = g.shader("Emission", scale(tint, mul(S, visible)), "Scattered light")
    transmitted = g.shader(
        "BsdfTransparent", sub(1, m("MINIMUM", 1, alpha)), "Background transmission"
    )
    g.finish(g.sum(returned, transmitted, "Independent transmission and source"))
    g.ma.diffuse_color = (0.028, 0.026, 0.026, 0.4)
    return focal


def frame():
    B.ops.wm.read_factory_settings(use_empty=True)
    sc = B.context.scene
    sc.name = "Uranus   /   M   /   Following Epsilon"
    sc.render.engine = "CYCLES"
    c = sc.cycles
    c.device = "CPU"
    c.samples = 32
    c.preview_samples = 8
    c.use_preview_denoising = False
    c.use_animated_seed = c.use_adaptive_sampling = c.use_denoising = False
    c.max_bounces = c.diffuse_bounces = c.glossy_bounces = 0
    c.transparent_max_bounces = c.min_transparent_bounces = 8
    c.pixel_filter_type = "BOX"
    c.use_light_tree = False
    c.light_sampling_threshold = 0.0
    r = sc.render
    r.use_persistent_data = True
    r.threads_mode = "FIXED"
    r.threads = 4
    r.film_transparent = False
    r.resolution_percentage = 100
    r.image_settings.file_format = "OPEN_EXR"
    r.image_settings.color_depth = "32"
    r.image_settings.color_mode = "RGBA"
    r.image_settings.exr_codec = "ZIP"
    r.dither_intensity = 0.0
    sc.view_settings.view_transform = "Standard"
    sc.view_settings.look = "None"
    sc.view_settings.exposure = 0.0
    sc.world = B.data.worlds.new("Black")
    sc.world.color = (0, 0, 0)
    sc.world.node_tree.nodes.get("Background").inputs[0].default_value = (0, 0, 0, 1)
    sc.unit_settings.system = "METRIC"
    sc.unit_settings.scale_length = RE * 1000 / UNIT
    r.fps = ORBIT["fps"]
    sc.frame_start, sc.frame_end = 1, len(ORDER)
    r.filepath = "//proof.exr"
    sc["Weather"] = "2022-11-10 • OPAL rotation B • fixed IAU_URANUS"
    sc["Figure (km)"] = [RE, RE, RP]
    sc["Field SHA256"] = sha256(MASTER.read_bytes()).hexdigest()
    assert sc["Field SHA256"] == FIELD
    sc["M SHA256"] = sha256(PROFILE.read_bytes()).hexdigest()
    return sc


def axis(s):
    angles = s["report"]
    xyz = np.asarray(angles["observer"], float)
    back = xyz / np.linalg.norm(xyz)
    w, h = s["original"]["width"], s["original"]["height"]
    if s["viewer"] == "orbit":
        return xyz, np.asarray(s["orientation"]), w, h, 0, 0, s["focal"]
    if s["viewer"] == "sol":
        # Project J2000 north into IAU_URANUS. The original orbit camera
        # rolls about its local +Z after orienting to the central target.
        w, h = 1406, 926
        ra, dec = radians(257.311), radians(-15.175)
        angle = radians(203.81 - 501.1600928 * angles["et"] / 86400)
        pole = np.array([cos(ra) * cos(dec), sin(ra) * cos(dec), sin(dec)])
        node = np.array([-sin(ra), cos(ra), 0])
        axis = node * cos(angle) + np.cross(pole, node) * sin(angle)
        matrix = np.array([axis, np.cross(pole, axis), pole])
        north = matrix[:, 2]
        c = s["settings"]["camera"]
        pos = np.array(
            [
                cos(c["yaw"]) * cos(c["pitch"]),
                sin(c["yaw"]) * cos(c["pitch"]),
                sin(c["pitch"]),
            ]
        )
        assert np.linalg.norm(matrix @ pos - back) < 1e-7
        assert abs(c["lookPitch"]) + abs(c["lookYaw"]) < 1e-9
        roll = -c["lookRoll"]
        x, y, fov = 0, 0, s["settings"]["scale"]["cameraFovDeg"]
    else:
        north = np.array([0.0, 0.0, 1.0])
        p = s.get("settings", s.get("pose"))
        roll = radians(p["roll"])
        x, y, fov = p.get("offsetX", p.get("x")), p.get("offsetY", p.get("y")), p["fov"]
    east = np.cross(north, back)
    east /= np.linalg.norm(east)
    north = np.cross(back, east)
    right = east * cos(roll) - north * sin(roll)
    top = east * sin(roll) + north * cos(roll)
    return (
        xyz,
        np.array([right, top, back]).T,
        w,
        h,
        x,
        y,
        0.5 * h / tan(0.5 * radians(fov)),
    )


def descent():
    """Rotate the eye and its axes toward IAU north, keeping the Sun fixed."""
    start = STATIONS[ORBIT["base"]]
    xyz, orientation, w, h, _, _, focal = axis(start)
    normal = np.cross(xyz, [0.0, 0.0, 1.0])
    normal /= np.linalg.norm(normal)
    cross = np.cross(normal, np.eye(3)).T
    count = ORBIT["frames"]
    for i in range(count):
        t = 0.5 * (1 - cos(pi * i / (count - 1)))
        theta = radians(ORBIT["sweepDegrees"] * t)
        rotation = np.eye(3) + sin(theta) * cross + (1 - cos(theta)) * (cross @ cross)
        STATIONS[f"orbit-{i:03d}"] = {
            "frame": i,
            "viewer": "orbit",
            "original": {"width": w, "height": h},
            "report": {**start["report"], "observer": (rotation @ xyz).tolist()},
            "orientation": (rotation @ orientation).tolist(),
            "focal": focal,
        }


descent()
ORDER = list(STATIONS)


def build():
    sc = frame()
    ob, ring = bodies(sc, 1024, carrier_km=(37500.0, 55000.0))
    rig = B.data.collections.new("II    M   /   solar disc, periapse and cameras")
    sc.collection.children.link(rig)
    light = B.data.lights.new("Sol   /   finite source", "SUN")
    light.energy = pi * LAMP
    sun = object_in(rig, "Sun   /   move to relight", light)
    origin = object_in(rig, "IAU_URANUS   /   reference origin", None)
    apse = object_in(rig, "Periapse   /   direction from center", None)
    apse.empty_display_type = "SPHERE"
    apse.empty_display_size = 0.2
    target = sun.constraints.new(type="TRACK_TO")
    target.target = origin
    target.track_axis = "TRACK_NEGATIVE_Z"
    target.up_axis = "UP_Y"
    globe(ob, sun)
    focal_px = sheet(ring, sun, apse)
    single = B.data.collections.new("III    M   /   Still cameras")
    sc.collection.children.link(single)
    motion = B.data.collections.new("IV    M   /   Six-second fixed-Sun descent")
    sc.collection.children.link(motion)
    for i, key in enumerate(ORDER, 1):
        s = STATIONS[key]
        xyz, orient, w, h, x, y, focal = axis(s)
        report = s["report"]
        orbit = s["viewer"] == "orbit"
        if not orbit or i == STILL_COUNT + 1:
            title = "Descent   /   24fps" if orbit else f"{i:02d}  {key}"
            cam = B.data.cameras.new(f"{title}  •  {w} × {h}")
            lens = object_in(motion if orbit else single, cam.name, cam)
        lens.location = Vector(xyz) * (UNIT / RE)
        lens.rotation_mode = "QUATERNION"
        lens.rotation_quaternion = Matrix(orient).to_quaternion()
        if orbit:
            lens.keyframe_insert("location", frame=i)
            lens.keyframe_insert("rotation_quaternion", frame=i)
        cam.sensor_fit = "HORIZONTAL"
        cam.sensor_width = 36.0
        cam.lens = 36 * focal / w
        cam.shift_x = x / w
        cam.shift_y = -y / w
        cam.clip_start = max(0.1, lens.location.length - 3 * UNIT)
        cam.clip_end = lens.location.length + 3 * UNIT
        cam.display_size = 0.25
        lens["Output pixels"] = [w, h]
        lens["Focal pixels"] = focal
        lens["ET seconds"] = report["et"]
        lens["Solar radius rad"] = report["solar"]
        if not orbit or s["frame"] in (0, 72, 144):
            card = sc.timeline_markers.new(key, frame=i)
            card.camera = lens
        sun.location = Vector(report["sun"]) * 50.0
        sun.keyframe_insert("location", frame=i)
        sun.data.angle = 2 * report["solar"]
        sun.data.keyframe_insert("angle", frame=i)
        apse.location = Vector([*report["apse"], 0.0]) * 20.0
        apse.keyframe_insert("location", frame=i)
        focal_px.default_value = focal
        focal_px.keyframe_insert("default_value", frame=i)
    sc.frame_set(1)
    sc.camera = sc.timeline_markers["arrival"].camera
    sc.render.resolution_x, sc.render.resolution_y = sc.camera["Output pixels"]
    for area in B.context.screen.areas:
        if area.type == "VIEW_3D":
            v = area.spaces.active
            v.overlay.show_overlays = False
            v.clip_end = 5000.0
            v.region_3d.view_perspective = "CAMERA"
    B.data.texts.new("00   •   Read me first").write((HERE / "START.md").read_text())
    B.data.texts.new("M.json").write(json.dumps(M, indent=2))
    B.data.texts.new("Cameras.json").write(json.dumps(STATIONS, indent=2))
    for f in (SHARED / "native.py", HERE / "reference.py", HERE / "views.json"):
        B.data.texts.new(f.name).write(f.read_text())
    B.context.preferences.filepaths.save_version = 0
    B.ops.wm.save_as_mainfile(filepath=str(OUT / (STEM + ".blend")), compress=True)


def audit(sc):
    src = next(im for im in B.data.images if im.name.startswith("10 Nov"))
    assert src.packed_file
    decoded = np.empty(2048 * 4096 * 4, dtype=np.float32)
    src.pixels.foreach_get(decoded)
    field = decoded.reshape((2048, 4096, 4))[::-1]
    data = {
        "blender": B.app.version_string,
        "fieldSHA256": sha256(field.tobytes()).hexdigest(),
        "M SHA256": sc["M SHA256"],
        "nodes": {g.name: len(g.nodes) for g in B.data.node_groups},
        "packed": [x.name for x in B.data.images if x.packed_file],
    }
    assert data["fieldSHA256"] == FIELD
    assert json.loads(B.data.texts["M.json"].as_string()) == M
    assert json.loads(B.data.texts["Cameras.json"].as_string()) == STATIONS
    globe, ring, sun, apse = [
        next(o for o in sc.objects if o.name.startswith(n))
        for n in ("Uranus", "Rings", "Sun", "Periapse")
    ]

    def points(ob):
        xyz = np.empty(len(ob.data.vertices) * 3, dtype=np.float32)
        ob.data.vertices.foreach_get("co", xyz)
        return xyz.reshape(-1, 3).astype(float) * RE / UNIT

    xyz = points(globe)
    r = points(ring)
    err = np.max(np.abs(np.linalg.norm(xyz / [RE, RE, RP], axis=1) - 1)) * RE
    assert err < 0.005
    data["maxVertexErrorM"] = float(err * 1000)
    assert np.max(np.abs(r[:, 2])) == 0
    radii = np.linalg.norm(r, axis=1)
    assert np.max(np.abs(radii - np.where(radii > 46000.0, 55000.0, 37500.0))) < 0.005
    data["carrierRadiiKm"] = [float(radii.min()), float(radii.max())]
    data["frames"] = {}
    for frame_number, key in enumerate(ORDER, 1):
        marker = sc.timeline_markers["orbit-000" if key.startswith("orbit-") else key]
        sc.frame_set(frame_number)
        s = STATIONS[key]
        r = s["report"]
        xyz, orient, w, h, x, y, f = axis(s)
        assert sc.camera == marker.camera
        assert (sun.location.normalized() - Vector(r["sun"])).length < 2e-6
        assert (apse.location.normalized() - Vector([*r["apse"], 0])).length < 2e-6
        assert abs(sun.data.angle - 2 * r["solar"]) < 1e-9
        c = sc.camera
        assert np.linalg.norm(np.array(c.location) * RE / UNIT - xyz) < 0.05
        assert np.max(np.abs(np.array(c.matrix_world)[:3, :3] - orient)) < 2e-6
        real = np.asarray(c.matrix_world.inverted())

        def xy_at(v):
            q = (real @ np.append(v * UNIT / RE, 1))[:3]
            f_px = c.data.lens * w / c.data.sensor_width
            return (
                np.array([w / 2 - c.data.shift_x * w, h / 2 + c.data.shift_y * w])
                + np.array([-q[0], q[1]]) * f_px / q[2]
            )

        err = []
        for u, b in ((0, 0), (w, h), (w / 2, h / 2)):
            ray = orient @ np.array([(u - w / 2 + x) / f, (-b + h / 2 - y) / f, -1])
            point = xyz + ray * np.linalg.norm(xyz)
            err.append(float(np.linalg.norm(xy_at(point) - np.array([u, b]))))
        data["frames"][key] = {
            "size": [w, h],
            "maxCameraErrorPx": max(err),
            "focalPx": f,
            "sunRadiusRad": sun.data.angle / 2,
        }
        assert max(err) < 0.01, (key, err)
    (OUT / "audit.json").write_text(json.dumps(data, indent=2) + "\n")
    print("AUDIT PASS", len(data["frames"]), data["nodes"], flush=True)


def shoot(keys):
    sc = B.context.scene
    audit(sc)
    for key in keys:
        sc.frame_set(ORDER.index(key) + 1)
        sc.render.film_transparent = True
        sc.render.resolution_x, sc.render.resolution_y = sc.camera["Output pixels"]
        dst = OUT / "linear" / (key + ".exr")
        dst.parent.mkdir(exist_ok=True, parents=True)
        sc.render.filepath = str(dst)
        sc.cycles.samples = {
            "arrival": 32,
            "holdout": 24,
            "north150": 32,
            "day": 24,
            "back": 24,
            "shadow": 16,
            "intersection": 24,
            "epsilon": 24,
            "ridges": 8,
            "family": 16,
            "arc": 16,
            "veil": 16,
            "transit": 24,
            "plane": 24,
            "cross": 24,
        }.get(key, 16 if key in M["sequence"] else 8)
        start = time.monotonic()
        B.ops.render.render(write_still=True)
        print(
            "RENDER",
            key,
            sc.cycles.samples,
            "spp",
            round(time.monotonic() - start, 3),
            "s",
            flush=True,
        )


if __name__ == "__main__":
    mode, *keys = sys.argv[sys.argv.index("--") + 1 :]
    unknown = set(keys).difference(STATIONS)
    if unknown:
        raise ValueError(f"Unknown cameras: {sorted(unknown)}")
    if not B.app.background:
        raise RuntimeError("Run the builder in a separate background process")
    if OUT.is_relative_to(HERE.parents[4]):
        raise ValueError("Choose an output directory outside the checkout")
    OUT.mkdir(parents=True, exist_ok=True)
    if mode == "build":
        if (OUT / (STEM + ".blend")).exists():
            raise FileExistsError(
                "Choose a fresh URANUS_STUDIO_OUT to preserve the existing scene"
            )
        build()
    elif mode != "reopen":
        raise ValueError(mode)
    shoot(keys)
