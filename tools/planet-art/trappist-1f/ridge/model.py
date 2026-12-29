"""The Offset • an illustrative, metre-scale cut through a pressure ridge."""

import json
import math
import random
import sys
from math import cos, exp, pi, radians, sin, sqrt, tan
from pathlib import Path

import bpy
import numpy as np
from mathutils import Vector

out, width, samples, views, device = sys.argv[sys.argv.index("--") + 1 :]
out = Path(out)
width, samples = int(width), int(samples)
seed = 63018
rng = random.Random(seed)
U = rng.uniform
N = rng.gauss

bpy.ops.wm.read_factory_settings(use_empty=True)
sc = bpy.context.scene
sc.name = "The Offset    /    A pressure ridge"
sc.unit_settings.system = "METRIC"
sc.unit_settings.scale_length = 1
sc.unit_settings.length_unit = "METERS"
sc.world = bpy.data.worlds.new("Blue fill")
sc.world.color = (0.281, 0.324, 0.401)
if sc.world.node_tree:
    for n in sc.world.node_tree.nodes:
        if n.type == "BACKGROUND":
            n.inputs["Color"].default_value = (0.281, 0.324, 0.401, 1)
            n.inputs["Strength"].default_value = 1.0
sc.render.engine = "CYCLES"
sc.render.resolution_x = width
sc.render.resolution_y = round(width * 2 / 3)
sc.render.resolution_percentage = 100
sc.render.image_settings.file_format = "PNG"
sc.render.image_settings.color_mode = "RGB"
sc.render.image_settings.color_depth = "16" if width > 1450 else "8"
sc.render.image_settings.compression = 38
sc.render.use_persistent_data = True
sc.view_settings.view_transform = "Khronos PBR Neutral"
c = sc.cycles
c.samples = samples
c.use_denoising = False
c.use_adaptive_sampling = False
c.max_bounces = 1
c.diffuse_bounces = 1
c.glossy_bounces = 0
c.use_light_tree = True
c.filter_width = 1.32
c.seed = seed
if device == "METAL":
    p = bpy.context.preferences.addons["cycles"].preferences
    p.compute_device_type = "METAL"
    p.refresh_devices()
    assert any(d.type == "METAL" for d in p.devices)
    for d in p.devices:
        d.use = d.type == "METAL"
    c.device = "GPU"


def collection(name):
    co = bpy.data.collections.new(name)
    sc.collection.children.link(co)
    return co


def attach(co, name, data):
    obj = bpy.data.objects.new(name, data)
    co.objects.link(obj)
    return obj


floe = collection("01    /    Old floe and new ice")
raft = collection("02    /    Buckled sheets")
push = collection("03    /    Pressure rubble")
split = collection("04    /    Recent split")
rig = collection("05    /    Setups")


def material(name, rgba, rough, coarse, fine, spec=0.4):
    m = bpy.data.materials.new(name)
    m.diffuse_color = (*rgba, 1)
    tree = m.node_tree
    tree.nodes.clear()

    def node(t, x, y):
        n = tree.nodes.new("ShaderNode" + t)
        n.location = (x, y)
        return n

    def link(a, b):
        tree.links.new(a, b)

    surf = node("BsdfPrincipled", 580, 160)
    surf.inputs["Specular IOR Level"].default_value = spec
    surf.inputs["IOR"].default_value = 1.31
    surf.inputs["Roughness"].default_value = rough
    link(surf.outputs[0], node("OutputMaterial", 880, 150).inputs[0])
    attr = node("Attribute", -690, 220)
    attr.attribute_name = "Frost"
    tex = node("NewGeometry", -990, -160)
    base = attr.outputs[0]
    prev = None
    for index, (size, strength) in enumerate((coarse, fine)):
        y = -180 - 400 * index
        noise = node("TexNoise", -690, y)
        link(tex.outputs["Position"], noise.inputs["Vector"])
        for k, v in (("Scale", 1 / size), ("Detail", 3.6), ("Roughness", 0.66)):
            noise.inputs[k].default_value = v
        if index == 0:
            gray = node("MapRange", -440, 80)
            gray.inputs[3].default_value = 0.81
            gray.inputs[4].default_value = 1.17
            link(noise.outputs[0], gray.inputs[0])
            mult = node("MixRGB", -150, 160)
            mult.blend_type = "MULTIPLY"
            mult.inputs[0].default_value = 1
            link(base, mult.inputs[1])
            link(gray.outputs[0], mult.inputs[2])
            link(mult.outputs[0], surf.inputs[0])
        bump = node("Bump", -260 + index * 380, y)
        bump.invert = False
        bump.inputs["Strength"].default_value = strength
        bump.inputs["Distance"].default_value = size * 0.19
        link(noise.outputs[0], bump.inputs["Height"])
        if prev is not None:
            link(prev, bump.inputs["Normal"])
        prev = bump.outputs[0]
    link(prev, surf.inputs["Normal"])
    return m


old_mat = material("Frost rind  •  matte", (0.72, 0.77, 0.83), 0.81, (0.58, 0.44), (0.2, 0.84))
lane_mat = material("Clear ice  •  satin", (0.22, 0.28, 0.37), 0.56, (2.5, 0.017), (0.37, 0.086))
plate_mat = material("Rimed top  •  frost", (0.89, 0.90, 0.91), 0.74, (0.44, 0.40), (0.16, 0.83))
wall_mat = material("Ice revealed  •  scoured", (0.6, 0.74, 0.83), 0.45, (0.36, 0.87), (0.12, 0.83))
shadow_mat = material("Split  •  interior", (0.012, 0.022, 0.038), 0.5, (0.6, 0.25), (0.19, 0.3))


def surface(co, name, V, F, colors, material, smooth=True, slots=None, slot_indices=None):
    mesh = bpy.data.meshes.new(name)
    mesh.from_pydata(V, [], F)
    owner = attach(co, name, mesh)
    mesh.materials.append(material)
    if slots:
        for slot in slots:
            mesh.materials.append(slot)
        mesh.polygons.foreach_set("material_index", np.asarray(slot_indices, np.int32))
    if smooth:
        mesh.polygons.foreach_set("use_smooth", np.ones(len(F), np.bool_))
    mesh.update()
    arr = np.asarray(colors, dtype=np.float32).reshape(-1, 3)
    rgba = np.ones((len(V), 4), np.float32)
    rgba[:, :3] = arr
    attrib = mesh.color_attributes.new("Frost", "FLOAT_COLOR", "POINT")
    attrib.data.foreach_set("color", rgba.ravel())
    return owner


# Compass in metres. x measures distance toward the lead, y runs along it.
# Parameter t subtracts a shallow linear shear. This gives the cut a common datum.
shear = 0.188
origin = 4.0


def fault(x, side):
    # Localised shift. Both lips share the entire centreline.
    rip = (
        0.74 * sin(0.088 * x)
        + 0.27 * sin(0.233 * x + 0.85)
        + 0.164 * sin(0.51 * x + 5)
        + 0.121 * sin(1.27 * x + 1.54)
        + 0.061 * sin(2.13 * x)
        + 0.024 * sin(4.9 * x)
    )
    return rip + side * (
        0.211 + 0.044 * sin(0.64 * x + 0.73) + 0.063 * sin(0.28 * x) + 0.019 * sin(3.2 * x + 2.1)
    )


def mapped(x, y, z, sgn):
    a = y - origin - x * shear
    return (x, y + fault(x, sgn) * exp(-abs(a) * 0.5), z)


def crackside(v):
    return v[1] - origin - shear * v[0]


def shape(knots):
    return sorted([(y - shear * x, x) for x, y in knots])


shore = shape(
    [
        (-19, -250),
        (-23, -160),
        (-27, -114),
        (-20, -95),
        (-16, -69),
        (-15, -57),
        (-5, -47),
        (-10, -28),
        (-3, -13),
        (-6, -5),
        (-7, 11),
        (-2, 30),
        (-14, 54),
        (-13, 79),
        (-16, 88),
        (-6, 99),
        (-3, 160),
        (7, 180),
        (9, 198),
        (32, 252),
        (47, 345),
        (38, 490),
    ]
)
frazil = shape(
    [
        (97, -270),
        (86, -150),
        (73, -97),
        (76, -84),
        (77, -66),
        (70, -53),
        (81, -36),
        (81, -20),
        (64, -9),
        (65, 21),
        (48, 39),
        (58, 60),
        (40, 86),
        (47, 118),
        (24, 147),
        (36, 187),
        (48, 224),
        (67, 263),
        (102, 460),
    ]
)


def curve(knots, t):
    return np.interp(t, *zip(*knots))


def noise(x, y, scale, seed, stretch=1.0):
    # Value noise in metres. The lattice is anchored independently of the tessellation.
    ar = np.random.default_rng(seed).uniform(-1, 1, (512, 512)).astype(np.float32)
    u = x / scale + 53.48
    v = y / (scale * stretch) + 178.51
    ix = np.floor(u).astype(np.int32)
    iy = np.floor(v).astype(np.int32)
    u = u - ix
    v = v - iy
    u *= u * (3 - 2 * u)
    v *= v * (3 - 2 * v)
    i = ix % 512
    j = iy % 512
    k = (i + 1) % 512
    l = (j + 1) % 512
    return (ar[j, i] * (1 - u) + ar[j, k] * u) * (1 - v) + (ar[l, i] * (1 - u) + ar[l, k] * u) * v


def ragged(t):
    return (
        1.54 * noise(t, 0, 5, 7)
        + 0.67 * noise(t, 0, 2.3, 8)
        + 0.31 * noise(t, 0, 1.1, 9)
        + 0.13 * noise(t, 0, 0.4, 10)
    )


def grid(co, title, x, y, z, albedo, mat, back=False, smooth=True):
    n, m = z.shape
    indices = np.arange(n * m, dtype=np.int32).reshape(n, m)[:-1, :-1].ravel()
    f = np.stack((indices, indices + 1, indices + m + 1, indices + m), axis=-1)
    if back:
        f = f[:, ::-1]
    return surface(co, title, np.stack((x, y, z), axis=-1).reshape(-1, 3), f, albedo, mat, smooth)


# Tighter mesh spacing over the break. Irregular facets come from common position noise.
for side in (1, -1):
    for old in (True, False):
        name = ("Ancient snow pack" if old else "Two skins of new ice") + (
            "    /    N" if side > 0 else "    /    S"
        )
        t = origin + side * np.r_[0:0.6:0.10, 0.6:170:0.36, 170:260:0.55, 260:420:1.15]
        d = (
            np.r_[-290:-80:1.3, -80:-10:0.44, -10:-0.04:0.16, 0.0]
            if old
            else np.r_[-4:9:0.21, 9:102:0.35, 102:210:0.58, 210:305:1.3]
        )
        t = t[:, None]
        d = d[None, :]
        x = curve(shore, t) + ragged(t) + d
        y = t + x * shear
        off = (
            0.74 * np.sin(0.088 * x)
            + 0.27 * np.sin(0.233 * x + 0.85)
            + 0.164 * np.sin(0.51 * x + 5)
            + 0.121 * np.sin(1.27 * x + 1.54)
            + 0.061 * np.sin(2.13 * x)
            + 0.024 * np.sin(4.9 * x)
        )
        gap = (
            0.211 + 0.044 * np.sin(0.64 * x + 0.73) + 0.063 * np.sin(0.28 * x) + 0.019 * np.sin(3.2 * x + 2.1)
        )
        y += (off + side * gap) * np.exp(-np.abs(t - origin) * 0.5)
        h = np.abs(t - origin)
        crest = np.exp(-np.abs(d) / 3.7)
        fine = noise(x, y, 0.71, 11)
        med = noise(x, y, 2, 6)
        long = noise(x, y, 12, 31)
        suture = np.exp(-h / 0.25)
        if old:
            z = (
                1.15
                + 0.033 * long
                + 0.026 * med
                + 0.022 * fine
                + crest * (0.88 + 0.39 * med + 0.21 * fine)
                + 0.059 * np.exp(-h / 2)
            )
            z += 0.15 * (side > 0) - 0.135 * suture
            light = 0.64 + 0.019 * long + 0.021 * med + 0.022 * fine + 0.101 * crest + 0.097 * suture
            rgb = light[..., None] * np.array([0.93, 0.97, 1.0])
        else:
            # Older outer grey ice interlocks with the smoother slate lane.
            mark = x - curve(frazil, t) + 2.1 * long + 1.12 * noise(x, y, 5, 67) + 0.76 * med + 0.24 * fine
            age = np.clip(0.51 + 0.033 * mark + 0.07 * med, 0, 1)
            precursor = mark * 0.44 + x * 0.56 + 2 * long + med
            tube = precursor - 33 + noise(x, y, 6, 33, 1.24) * 2.3 + 0.52 * fine
            branches = np.sin(precursor * 0.77 + noise(x, y, 11, 211) * 4.66 + 0.6 * med)
            threads = (
                np.exp(-np.abs(tube) / 0.56) * 0.63
                + np.exp(-np.abs(tube - 4.1) / 0.28) * 0.41
                + np.exp(-np.abs(0.4 * branches + med * 0.22 + fine * 0.12) * 30)
                * np.clip((long + fine + noise(x, y, 3.6, 43) - 0.25), 0, 1)
            )
            blush = np.exp(-np.abs(mark) / 1.07)
            uv = x + 0.23 * med + 1.76 * noise(x, y, 6, 5, 2.16) + 1.32 * long
            vein = noise(uv, y, 1.39, 10, 8.0) + 0.4 * noise(uv, y, 0.71, 27, 9.0)
            band = np.exp(-np.abs(mark - 6.82) / 0.43) + 0.6 * np.exp(-np.abs(mark + 8) / 0.48)
            frost = np.clip((med + 0.78 * fine + 0.46 * long + 0.73 * blush - 1.13) * 1.33, 0, 1)
            streak = np.clip((vein - 0.49) * 0.6, 0, 0.45) * (1 - age)
            z = (
                0.067 * age
                + 0.008 * long
                + 0.03 * blush
                + 0.004 * med
                + 0.003 * fine
                + 0.015 * vein
                + 0.059 * frost
                + 0.016 * threads
                - 0.073 * suture
            )
            z += 0.039 * (side > 0) + age * (0.017 * med + 0.011 * fine)
            light = (
                0.295
                + 0.127 * age
                + 0.288 * blush
                + 0.085 * band
                + 0.003 * med
                + 0.001 * fine
                + 0.019 * vein
                + 0.028 * long
                + 0.175 * streak
                + 0.312 * frost
                + 0.143 * suture
                + 0.239 * threads
            )
            rgb = light[..., None] * np.array([0.829, 0.933, 1.05]) + age[..., None] * np.array(
                [0.01, 0.021, 0.007]
            )
        grid(floe, name, x, y, z, rgb, old_mat if old else lane_mat, side < 0)
        xx, yy, zz = x[0, :], y[0, :], z[0, :]
        depth = np.array([0, 0.16, 0.48, 1.27, 3])[:, None]
        wall = zz[None, :] - depth
        grid(
            split,
            name + "    /    Open lip",
            xx + 0 * depth,
            yy + 0 * depth,
            wall,
            (0.008 + 0.057 * np.exp(-depth * 11) + wall * 0)[..., None] * np.array([0.57, 0.73, 1.0]),
            shadow_mat,
            side < 0,
            False,
        )
        if old:
            depth = np.array([0, 0.15, 0.36, 0.67, 0.93, 3.67])[None, :]
            wall = z[:, -1:] - depth
            wr = noise(y[:, -1:], depth, 0.55, 15)
            xx = x[:, -1:] + 0.061 * wr + 0.105 * np.sin(depth * 6)
            yy = y[:, -1:] + wall * 0
            tint = 0.56 + 0.18 * wr + 0.046 * noise(yy, depth, 2, 145)
            grid(
                floe,
                name + "    /    Scar",
                xx,
                yy,
                wall,
                tint[..., None] * np.array([0.83, 0.936, 1]),
                wall_mat,
                side > 0,
            )
surface(
    split,
    "Inside the crack",
    [(-480, -480, -1.85), (480, -480, -1.85), (480, 480, -1.85), (-480, 480, -1.85)],
    [(0, 1, 2, 3)],
    [(0.005, 0.008, 0.017)],
    shadow_mat,
)
print("Base built", flush=True)


# Intersect every sheet with the shared line of youngest fracture.
# The two sides are separated only after geometric clipping.
class Mass:
    def __init__(self, collection, name):
        self.collection = collection
        self.name = name
        self.V = []
        self.F = []
        self.C = []
        self.S = []
        self.count = 0

    def part(self, v, c, sgn):
        self.V.append(mapped(*v, sgn))
        self.C.append(c)
        return len(self.V) - 1

    def poly(self, indices, slot):
        self.F.append(indices)
        self.S.append(slot)

    def finish(self):
        if not self.F:
            return
        obj = surface(
            self.collection,
            self.name,
            self.V,
            self.F,
            self.C,
            plate_mat,
            False,
            [wall_mat, shadow_mat],
            self.S,
        )
        obj["Plate and chip count"] = self.count
        obj["High point • m"] = max(v[2] for v in self.V)
        return obj

    def sheet(self, vs, cs, faces):
        self.count += 1
        d = [crackside(v) for v in vs]
        s = [1 if h > 0 else -1 for h in d]
        idx = [self.part(v, c, g) for v, c, g in zip(vs, cs, s)]
        links = {}
        for face, slot in faces:
            if all(s[i] == s[face[0]] for i in face):
                self.poly([idx[i] for i in face], slot)
                continue
            for g in (-1, 1):
                keep = []
                lip = []
                a = face[-1]
                for b in face:
                    if s[a] != s[b]:
                        pair = (min(a, b), max(a, b), g)
                        if pair not in links:
                            t = d[a] / (d[a] - d[b])
                            pt = tuple((1 - t) * u + t * v for u, v in zip(vs[a], vs[b]))
                            c = tuple((1 - t) * u + t * v for u, v in zip(cs[a], cs[b]))
                            links[pair] = (
                                self.part(pt, c, g),
                                self.part((pt[0], pt[1], -1.3), (0.018, 0.028, 0.04), g),
                            )
                        keep.append(links[pair][0])
                        lip.append(links[pair])
                    if s[b] == g:
                        keep.append(idx[b])
                    a = b
                if len(keep) >= 3:
                    self.poly(keep, slot)
                if len(lip) == 2 and slot == 0:
                    (a, b), (x, y) = lip
                    self.poly((a, b, y, x), 2)


def block(group, outline, datum, thickness, gx=0, gy=0, rough=0.1, step=0.41, hot=0.76, detail=False):
    pts = list(outline)
    area = sum(pts[i - 1][0] * y - x * pts[i - 1][1] for i, (x, y) in enumerate(pts))
    if area < 0:
        pts = pts[::-1]
    ox = sum(x for x, y in pts) / len(pts)
    oy = sum(y for x, y in pts) / len(pts)
    perimeter = []
    scale = sqrt(abs(area) / 2)
    for k, (x, y) in enumerate(pts):
        x0, y0 = pts[k - 1]
        dx, dy = x - x0, y - y0
        length = max(0.001, math.hypot(dx, dy))
        n = max(1, round(length / step))
        offsets = U(0, 6.28), U(0, 6.28)
        for i in range(n):
            t = i / n
            phase = t * length
            drift = (
                (sin(phase * 0.82 + offsets[0]) + sin(phase * 2.5 + offsets[1]) * 0.53 + N(0, 0.60)) * rough
                if i
                else 0
            )
            # Keep the control polygon's angular ordering even on the longest thin slivers.
            u = x0 + dx * t - ox
            v = y0 + dy * t - oy
            f = 1 + drift / max(scale * 0.38, math.hypot(u, v))
            perimeter.append((ox + u * f, oy + v * f))
    n = len(perimeter)
    vs = []
    cs = []
    faces = []

    def point(x, y, z, fresh):
        vs.append((x, y, datum + gx * (x - ox) + gy * (y - oy) + z))
        cs.append((fresh * 0.948, fresh * 0.972, fresh))

    # Recessed base, irregular cut wall, narrow fresh broken rim.
    bevel = min(0.19, thickness * 0.19)
    r = min(0.10, bevel / scale * 1.9)
    for x, y in perimeter:
        t = 1 + U(-r * 0.35, r * 0.35)
        point(ox + (x - ox) * t, oy + (y - oy) * t, -thickness * U(0.94, 1.08), hot * U(0.57, 0.81))
    for x, y in perimeter:
        point(x, y, -U(0.57, 1.6) * bevel, hot * U(0.83, 1.07))
    shrink = r * U(0.74, 1.11)
    for x, y in perimeter:
        t = 1 - shrink * U(0.63, 1.41)
        point(ox + (x - ox) * t, oy + (y - oy) * t, 0, hot)
    for i in range(n):
        j = (i + 1) % n
        for ring in (0, n):
            faces.append(((ring + i, ring + j, ring + j + n, ring + i + n), 1))
    center = len(vs)
    point(ox, oy, -thickness, hot * 0.6)
    for i in range(n):
        faces.append(((i, center, (i + 1) % n), 1))
    # A narrow through cut needs enough mesh density to follow the same meander.
    last = 2 * n
    spans = math.ceil(scale / 0.86) if detail else 1
    for rix in range(1, spans):
        start = len(vs)
        t = (1 - rix / spans) * (1 - shrink)
        for x, y in perimeter:
            point(ox + (x - ox) * t, oy + (y - oy) * t, 0, hot)
        for i in range(n):
            j = (i + 1) % n
            faces.append(((last + i, last + j, start + j, start + i), 0))
        last = start
    center = len(vs)
    point(ox, oy, 0, hot)
    for i in range(n):
        faces.append(((last + i, last + (i + 1) % n, center), 0))
    group.sheet(vs, cs, faces)


# Larger sheets. Coordinates in metres, top centre height, thickness, cross and along grades.
large = [
    (
        "01    /    South underthrust",
        [(-18, -131), (19, -142), (27, -115), (18, -88), (7, -74), (-13, -75)],
        1.04,
        1.51,
        -0.043,
        -0.009,
    ),
    (
        "02    /    Scored triangular toe",
        [(8.8, -91.6), (9.3, -61.7), (13.6, -61.2), (25.7, -56.6), (29.5, -97.5), (29.9, -111.0)],
        1.91,
        1.34,
        -0.057,
        0.012,
    ),
    (
        "03    /    Splinter",
        [(24.4, -76.9), (23.1, -62.8), (26.3, -63.3), (40.6, -69.9), (39.1, -72.2)],
        1.69,
        0.98,
        -0.117,
        -0.048,
    ),
    (
        "04    /    Tucked edge",
        [(-11, -68), (-5, -43), (19, -34), (16, -58), (4, -67)],
        1.14,
        1.56,
        -0.042,
        -0.004,
    ),
    ("05    /    Long sliver", [(-11, -68), (-5, -53), (21, -36), (17, -47)], 2.38, 0.99, 0.006, 0.038),
    (
        "06    /    Counterthrust",
        [
            (-4, -27.6),
            (6.8, -5.4),
            (10.2, -3.1),
            (23.1, -4.2),
            (30.3, -9.9),
            (27.1, -20.3),
            (4.7, -41.5),
            (-1.6, -39.2),
        ],
        1.32,
        1.38,
        -0.063,
        0.017,
    ),
    (
        "07    /    Lifted lip",
        [(-7, -43), (-3, -32), (14, -18), (23, -16), (21, -21), (5, -40)],
        1.86,
        1.24,
        0.006,
        -0.018,
    ),
    (
        "08    /    Through the old ridge",
        [
            (1.8, -4.7),
            (1.1, 5.3),
            (3.9, 8.4),
            (21.1, 15.4),
            (25.2, 15.9),
            (33.8, 10.2),
            (34.3, 7.6),
            (18.9, 2.2),
        ],
        1.21,
        1.52,
        -0.033,
        0.023,
    ),
    (
        "09    /    Folded remnant",
        [(-6, -17), (-5, -2), (-2, 11), (-2, 1), (-3, -13)],
        1.52,
        1.22,
        -0.093,
        0.008,
    ),
    (
        "10    /    North end",
        [(3.2, 27.4), (15.2, 46.7), (22.5, 48.1), (23.5, 41), (16.3, 27), (10.8, 24.6)],
        1.24,
        1.32,
        -0.041,
        -0.016,
    ),
    ("11    /    Nose", [(-2, 19), (-6, 42), (6, 36), (8, 30)], 1.54, 1.17, -0.117, -0.01),
    ("12    /    Dragged under", [(14, 17), (22, 8), (27, 20), (21, 22)], 0.35, 0.81, 0.046, -0.009),
    ("13    /    Small raft", [(19, -53), (27, -67), (34, -61), (28, -45)], 1.32, 1.42, -0.096, -0.053),
    (
        "14    /    North underthrust",
        [(-11, 99), (-14, 80), (5, 85), (17, 103)],
        0.72,
        1.06,
        0.013,
        -0.05,
    ),
    ("15    /    Upper tail", [(-6, 111), (-11, 86), (3, 91), (5, 104)], 1.4, 1.11, -0.1, 0.06),
]
for title, pts, datum, h, gx, gy in large:
    group = Mass(raft, title)
    block(group, pts, datum, h, gx, gy, U(0.094, 0.186), 0.19, U(0.77, 0.91), True)
    group.finish()


def fragment(group, x, y, L, w, h, direction, tilt, base, hot, irregular=0.12):
    # The lowest edge is pressed down to a support datum. Heading follows a local jam.
    n = rng.choice([3, 3, 4, 4, 4, 5, 6])
    a = U(0, 6.28)
    raw = []
    for j in range(n):
        angle = a + (j + U(-0.22, 0.22)) * 2 * pi / n
        raw.append((cos(angle), sin(angle)))
    left, right = min(u for u, v in raw), max(u for u, v in raw)
    bottom, top = min(v for u, v in raw), max(v for u, v in raw)
    ax, ay = cos(direction), sin(direction)
    rise = min(4.67 - base, w * sin(tilt))
    rise = max(0.05, rise)
    w0 = w * cos(tilt)
    pts = []
    for u, v in raw:
        along = (0.5 - (right - u) / (right - left)) * L
        across = (0.5 - (top - v) / (top - bottom)) * w0
        pts.append((x + ax * along - ay * across, y + ay * along + ax * across))
    drift = sum((v - bottom) / (top - bottom) for u, v in raw) / n
    block(
        group,
        pts,
        base + rise * drift,
        h,
        -ay * rise / w0,
        ax * rise / w0,
        min(0.19, w0 * irregular * 0.38),
        max(0.31, L / 9) if L > 2.8 else 1.8,
        hot,
    )


# Arching centres of compression. x, y, radii, height above the plane, principal bearing.
jams = [
    (21, -127, 14, 12, 1.9, 2.7),
    (21, -112, 11, 9, 1.4, 2.3),
    (31, -99, 8, 12, 1.7, 1.25),
    (18, -85, 9, 13, 1.8, 2.2),
    (9, -71, 9, 11, 2.2, 1.45),
    (3, -55, 6, 9, 1.6, 1.7),
    (26, -39, 11, 9, 2.3, 1.6),
    (30, -28, 13, 12, 3.1, 1.37),
    (41, -20, 9, 7, 2.6, 2.9),
    (37, 4, 6, 6, 1.5, 0.8),
    (4, 19, 7, 10, 1.6, 2.2),
    (0, 46, 12, 8, 2.1, 2.9),
    (-6, 56, 10, 11, 3.5, 1.6),
    (6, 64, 14, 14, 3.8, 2.69),
    (11, 78, 10, 9, 2.5, 1.7),
    (-7, 82, 11, 11, 3.7, 1.7),
    (-3, 102, 9, 12, 2.3, 2.8),
    (6, 111, 10, 14, 3.1, 1.1),
    (6, 134, 11, 8, 2.7, 1.5),
    (1, 147, 9, 11, 1.9, 1.12),
    (3, 166, 10, 9, 3.0, 2.4),
    (8, 185, 12, 12, 1.6, 1.5),
    (15, 202, 16, 16, 2.9, 1.1),
    (25, 225, 12, 19, 2.4, 1.57),
    (34, 247, 13, 13, 2.9, 2.7),
    (33, 265, 11, 18, 2.7, 1.42),
    (37, 280, 9, 9, 1.8, 2.12),
]
for num, (cx, cy, rx, ry, peak, az) in enumerate(jams):
    group = Mass(push, f"Pile {num + 1:02d}    /    {cy:.0f} m along")
    # Low ridges of packed fines support the projecting shards. A warped basal skin
    # feathers into trapped spotty frost before the last larger blade.
    n = int(15 * rx)
    m = int(15 * ry)
    u = np.linspace(-1.42, 1.42, n)[None, :]
    v = np.linspace(-1.42, 1.42, m)[:, None]
    X = cx + u * rx + v * 0
    Y = cy + v * ry + u * 0
    q = noise(X, Y, 0.41, 343 + num)
    r = noise(X, Y, 1.42, 767 + num)
    s = noise(X, Y, 4.62, 31 + num)
    d = np.hypot(u, v)
    slope = 1 - d**1.68 + 0.089 * q + 0.107 * r + 0.194 * s
    Z = peak * 0.71 * slope - 0.105
    intensity = 0.83 + 0.063 * q + 0.03 * s
    color = intensity[..., None] * np.array([0.85, 0.92, 0.98])
    # Only packed fines that do not reach the open cut are merged with intact ice.
    if abs(cy - origin - shear * cx) > 1.45 * (ry + rx * shear):
        grid(push, f"Fines {num + 1:02d}", X, Y, Z, color, plate_mat)
    else:
        seat_limit = 0.015
    for grade, density in [(0, 8), (1, 46), (2, 605)]:
        for i in range(round(density * rx * ry / 121)):
            phase = U(0, 6.28)
            r = U(0.12, 1.18) ** (0.68 if grade < 2 else 0.46) * (1.36 if grade == 2 else 1.0)
            x = cx + rx * r * cos(phase)
            y = cy + ry * r * sin(phase)
            if grade == 0:
                L = U(0.34, 0.86) * min(rx, ry)
                w = L * U(0.41, 0.76)
                h = U(0.66, 1.19)
                angle = U(0.11, 0.82)
            elif grade == 1:
                L = U(1.32, 4.4)
                w = L * U(0.24, 0.82)
                h = U(0.35, 0.84)
                angle = U(0.08, 0.95)
            else:
                L = 0.22 + 1.31 * rng.random() ** 1.96
                w = L * U(0.3, 1.0)
                h = L * U(0.23, 0.62)
                angle = U(0.01, 1.1)
            amount = max(0, 1 - r**1.57)
            # The basal body is compacted. Small angular pieces gather at the contact.
            seat = peak * amount * U(0.24, 0.68) if grade == 0 else peak * amount * U(0.36, 0.76)
            base = max(-0.15, seat - h * 0.33)
            if grade == 2:
                base = min(base, peak * 0.60 * amount)
            if abs(cy - origin - shear * cx) <= 1.45 * (ry + rx * shear):
                base = min(base, seat_limit)
            fragment(group, x, y, L, w, h, N(az, 0.9 if grade == 2 else 0.38), angle, base, U(0.64, 0.83))
    group.finish()
print("Jams built", flush=True)

# Narrow beds of shattered ice trapped where the refreeze met older ice.
chips = Mass(push, "Ice prisms at the freeze line")
for i in range(245):
    t = U(-130, 237)
    x0 = float(curve(frazil, t))
    cx = x0 + N(0, 1.07)
    cy = t + shear * x0
    az = U(1.03, 2.12)
    for j in range(rng.randint(3, 25)):
        r = U(-4.2, 4.2)
        x = cx + r * cos(az) + N(0, 0.4)
        y = cy + r * sin(az) + N(0, 0.44)
        L = 0.044 + 0.47 * U(0, 1) ** 2
        fragment(
            chips,
            x,
            y,
            L,
            L * U(0.24, 0.87),
            L * U(0.26, 0.54),
            N(az, 0.32),
            U(0.13, 0.98),
            U(-0.071, 0.024),
            U(0.47, 0.76),
        )
chips.finish()

# Tall remnants only where an earlier overridden sheet found support.
sails = Mass(push, "Slivers along the shear face")
for x, y, L, W, A, tilt, base in [
    (-9, 58, 9.6, 5.9, 1.47, 1.05, 0.65),
    (2, 52, 9.5, 4.3, 2.1, 0.79, 0.71),
    (3, 65, 9.4, 5.6, 2.57, 0.62, 0.7),
    (-12, 76, 9.2, 4.6, 1.6, 1.06, 0.94),
    (4, 91, 14, 4.0, 2.02, 0.37, 1.1),
    (-1, 105, 11, 6, 1.45, 0.69, 0.92),
    (5, 140, 9, 4.5, 1.66, 0.69, 0.23),
    (8, 161, 10.3, 3.1, 2.92, 1.02, 0.26),
    (-3, 15, 11, 4.3, 1.24, 0.66, 0.44),
    (36, 3, 7.7, 3.2, 2.69, 0.82, 0.18),
    (28, -32, 6.8, 5.0, 1.52, 0.89, 0.53),
    (27, -23, 9, 4.3, 2.35, 0.55, 0.75),
    (5, -59, 8, 4.4, 1.7, 0.59, 0.29),
    (27, -91, 7, 4.1, 1.6, 0.74, 0.34),
]:
    fragment(sails, x, y, L, W, U(0.72, 1.35), A, tilt, base, U(0.72, 0.91), 0.16)
for x, y, L, w, A, tilt, base in [
    (-10, 50, 7, 5.1, 1.67, 1.28, 1.03),
    (-13, 54, 11, 5.3, 1.53, 0.92, 0.87),
    (-10, 78, 8, 5.3, 1.58, 0.74, 1.22),
    (-8, 86, 11, 5.3, 1.32, 0.91, 1.2),
    (1, 72, 13, 5.9, 2.99, 0.74, 1.11),
    (15, 62, 6, 6, 0.41, 0.56, 0.91),
    (14, 116, 8, 5.7, 1.24, 0.68, 1.01),
    (31, -21, 7, 4.8, 1.39, 0.73, 0.8),
    (-2, -32, 11, 5.1, 1.14, 0.46, 0.69),
    (-2, -36, 14, 4.8, 1.02, 0.47, 1.12),
    (-5, -47, 8, 3.8, 1.73, 0.68, 0.81),
]:
    fragment(sails, x, y, L, w, U(0.91, 1.44), A, tilt, base, 0.76, 0.16)
sails.finish()

# Flecks embedded along the exposed lower perimeter of the larger white plates.
# Their position follows the same overridden slabs, including the youngest cut.
rime = Mass(push, "Frost at broken contacts")
for label, pts, datum, h, gx, gy in large:
    ox = sum(x for x, y in pts) / len(pts)
    oy = sum(y for x, y in pts) / len(pts)
    for k, (x1, y1) in enumerate(pts):
        x0, y0 = pts[k - 1]
        L = math.hypot(x1 - x0, y1 - y0)
        az = math.atan2(y1 - y0, x1 - x0)
        for i in range(int(2.85 * L)):
            t = U(0, 1)
            x = x0 + (x1 - x0) * t + N(0, 0.171)
            y = y0 + (y1 - y0) * t + N(0, 0.171)
            z = datum + gx * (x - ox) + gy * (y - oy)
            size = 0.083 + 0.57 * U(0, 1) ** 1.8
            if z > 0.04:
                fragment(
                    rime,
                    x,
                    y,
                    size,
                    size * U(0.35, 0.9),
                    size * 0.64,
                    N(az, 0.52),
                    U(0.24, 0.89),
                    z - size * 0.39,
                    U(0.74, 0.88),
                )
rime.finish()
# Three camera stations use the same geometry.
A = radians(32)
B = radians(27.5)
target = Vector((39.0, 0.0, 0.0))
forward = Vector((-sin(A) * cos(B), cos(A) * cos(B), -sin(B)))


def camera(label, pos, aim, span):
    data = bpy.data.cameras.new(label)
    data.sensor_fit = "HORIZONTAL"
    data.clip_end = 2500
    data.lens = 36 * (aim - pos).length / span
    ob = attach(rig, label, data)
    ob.location = pos
    ob.rotation_euler = (aim - pos).to_track_quat("-Z", "Y").to_euler()
    return ob


cam = camera("L1    /    Grazing", target - forward * 295, target, 182)
top = Vector((20.0, 2.0, 0.0))
nadir = camera("L1    /    Trace the split", top + Vector((0, 0, 376)), top, 259)
sun_data = bpy.data.lights.new("TRAPPIST-1    /    Low sun", type="SUN")
sun_data.angle = radians(1.65266)
sun_data.energy = 6.95
sun_data.color = (1.0, 0.95, 0.864)
sun = attach(rig, "TRAPPIST-1    /    Experiment", sun_data)
sun.location = (81, 40, 130)
sc.frame_start = 1
sc.frame_end = 3
poses = {}
for i, (key, camera_obj, turn) in enumerate(
    [("matched", cam, 1), ("overhead", nadir, 1), ("reverse", cam, -1)], 1
):
    mark = sc.timeline_markers.new(key, frame=i)
    mark.camera = camera_obj
    sun_dir = Vector((turn * cos(A + 0.32), turn * sin(A + 0.32), tan(radians(6.29)))).normalized()
    sun.rotation_euler = (-sun_dir).to_track_quat("-Z", "Y").to_euler()
    sun.keyframe_insert(data_path="rotation_euler", frame=i)
    poses[key] = {"frame": i, "origin": list(camera_obj.location), "sun": list(sun_dir)}
sc.camera = cam
sc.frame_set(1)
sc.render.filepath = "//matched.png"
sc["Description"] = (
    "A material study at metre scale. 1 grazing • 2 overhead • 3 reversed. A typical location, not a mapped site."
)
sc["Reference"] = "L1    /    The Offset    /    TRAPPIST-1 f"
for area in bpy.context.screen.areas:
    if area.type == "VIEW_3D":
        area.spaces.active.region_3d.view_perspective = "CAMERA"
        area.spaces.active.overlay.show_overlays = False
        area.spaces.active.shading.color_type = "VERTEX"
        area.spaces.active.clip_end = 2500
bpy.context.preferences.filepaths.save_version = 0
stats = {
    "blender": bpy.app.version_string,
    "device": device,
    "seed": seed,
    "views": poses,
    "samples": samples,
    "size": [width, sc.render.resolution_y],
    "vertices": sum(len(m.vertices) for m in bpy.data.meshes),
    "faces": sum(len(m.polygons) for m in bpy.data.meshes),
}
(out / "settings.json").write_text(json.dumps(stats, indent=2) + "\n")
print(stats, flush=True)
bpy.ops.wm.save_as_mainfile(filepath=str(out / "Pressure-ridge.blend"), compress=True)
for name in views.split(","):
    sc.frame_set(poses[name]["frame"])
    sc.render.filepath = str(out / (name + ".png"))
    print("Camera", name, sc.camera.name, flush=True)
    bpy.ops.render.render(write_still=True)
