"""Native, editable node groups for the Neptune V89b reflected radiance."""

from collections import defaultdict

import bpy


# Use scalar and vector expressions independently of GLSL. Socket names and
# groups survive opening the model without any Python execution.
def socket(node, key):
    return node.outputs[key]


class Graph:
    def __init__(self, name, outputs=(), inputs=(), tree=None):
        self.tree = tree or bpy.data.node_groups.new(name, "ShaderNodeTree")
        self.depth = defaultdict(int)
        self.nodes = []
        if tree is None:
            for arg in inputs:
                key, kind, *rest = arg
                s = self.tree.interface.new_socket(
                    name=key, in_out="INPUT", socket_type="NodeSocket" + kind
                )
                if rest:
                    s.default_value = rest[0]
                if len(rest) >= 3:
                    s.min_value, s.max_value = rest[1:3]
            for key, kind in outputs:
                self.tree.interface.new_socket(
                    name=key, in_out="OUTPUT", socket_type="NodeSocket" + kind
                )
            self.args = self.node("NodeGroupInput", "Inputs")

    def node(self, kind, label, width=175):
        n = self.tree.nodes.new(kind)
        n.name = n.label = label
        n.width = width
        self.nodes.append(n)
        return n

    def input(self, node, key, value):
        inp = node.inputs[key]
        if hasattr(value, "node"):
            self.tree.links.new(value, inp)
            self.depth[node] = max(self.depth[node], 1 + self.depth[value.node])
        elif inp.type == "VECTOR" and isinstance(value, (float, int)):
            inp.default_value = (value,) * 3
        else:
            inp.default_value = value

    def math(self, op, name, *args, clamp=False):
        n = self.node("ShaderNodeMath", name)
        n.operation = op
        n.use_clamp = clamp
        for index, arg in enumerate(args):
            self.input(n, index, arg)
        return n.outputs[0]

    def vec(self, op, name, a, b):
        n = self.node("ShaderNodeVectorMath", name)
        n.operation = op
        self.input(n, 0, a)
        self.input(n, 1 if op != "SCALE" else "Scale", b)
        return n.outputs["Value" if op == "DOT_PRODUCT" else "Vector"]

    def split(self, name, a):
        n = self.node("ShaderNodeSeparateXYZ", name)
        self.input(n, 0, a)
        return n.outputs[:3]

    def join(self, name, *channels):
        n = self.node("ShaderNodeCombineXYZ", name)
        for index, arg in enumerate(channels):
            self.input(n, index, arg)
        return n.outputs[0]

    def group(self, group, label, *args):
        n = self.node("ShaderNodeGroup", label, 230)
        n.node_tree = group
        for index, arg in enumerate(args):
            self.input(n, index, arg)
        return n

    def finish(self, *sockets):
        n = self.node("NodeGroupOutput", "Outputs")
        for index, arg in enumerate(sockets):
            self.input(n, index, arg)
        self.layout()
        return self.tree

    def layout(self):
        ranks = defaultdict(list)
        for n in self.nodes:
            n.select = False
            ranks[self.depth[n]].append(n)
        width = max(self.depth.values()) * 265
        for x, col in ranks.items():
            heights = [
                max(
                    280,
                    135
                    + sum(
                        84 if i.type == "VECTOR" and not i.is_linked else 31
                        for i in n.inputs
                        if i.enabled
                    ),
                )
                for n in col
            ]
            y = 0.5 * sum(heights)
            for n, h in zip(col, heights):
                n.location = (265 * x - 0.5 * width, y)
                y -= h


F = "Float"
V = "Vector"


def directions(controller):
    g = Graph("N1 · Sun and sightline", [("Eye cosine", F), ("Solar cosine", F)])
    geo = g.node("ShaderNodeNewGeometry", "World geometry")
    sun = g.node("ShaderNodeTexCoord", "Sun handle coordinates")
    sun.object = controller
    # The handle translates only. Subtracting returns its world-space position.
    v = g.vec(
        "SUBTRACT",
        "Vector to solar center",
        geo.outputs["Position"],
        sun.outputs["Object"],
    )
    unit = g.node("ShaderNodeVectorMath", "Parallel light")
    unit.operation = "NORMALIZE"
    g.input(unit, 0, v)
    m = g.vec(
        "DOT_PRODUCT", "Observer cosine", geo.outputs["Normal"], geo.outputs["Incoming"]
    )
    s = g.vec("DOT_PRODUCT", "Illuminated side", geo.outputs["Normal"], unit.outputs[0])
    m = g.math("MAXIMUM", "Front surface only", m, 0.0, clamp=True)
    return g.finish(m, s)


def transmission():
    g = Graph(
        "N2 · Slant columns and twilight",
        [
            ("Two-way excess", F),
            ("Day", F),
            ("View factor", F),
            ("Limb", F),
            ("Twilight", F),
        ],
        [("Eye cosine", F), ("Solar cosine", F)],
    )
    mu, s = g.args.outputs[:2]
    m = g.math
    q = m("MULTIPLY", "Eye squared", mu, mu)
    p = m("MULTIPLY", "Solar squared", s, s)
    eye = m("INVERSE_SQRT", "Curved observer path", m("ADD", "Finite exit", q, 0.004))
    lobe = m("SQRT", "Finite entrance", m("ADD", "Curved solar path", p, 0.003))
    distance = m(
        "SUBTRACT",
        "Excess over zenith",
        m("ADD", "Total column", eye, m("DIVIDE", "Sunlight column", 1.0, lobe)),
        2.0,
    )
    u = m("MULTIPLY_ADD", "Twilight coordinate", s, 8.0, 0.56, clamp=True)
    v = m(
        "MULTIPLY",
        "Rounded cutoff",
        m("MULTIPLY", "Ramp squared", u, u),
        m("MULTIPLY_ADD", "Hermite slope", u, -2.0, 3.0),
    )
    day = m(
        "MULTIPLY",
        "Projected daylight",
        m("ADD", "Solar and diffuse", s, lobe),
        m("MULTIPLY", "Smooth penumbra", 0.5, v),
    )
    view = m(
        "SQRT", "Diffuse emergence", m("MULTIPLY_ADD", "Oblique view", q, 0.965, 0.035)
    )
    a = m("POWER", "Grazing rolloff", m("SUBTRACT", "Departure", 1.0, mu), 3.0)
    b = m("EXPONENT", "Narrow tangent", m("DIVIDE", "Tangent scale", mu, -0.083))
    limb = m(
        "MULTIPLY",
        "Day limb",
        m("MULTIPLY_ADD", "Broad taper", a, -0.43, 1.0),
        m("MULTIPLY_ADD", "Edge taper", b, -0.63, 1.0),
    )
    halo = m(
        "EXPONENT", "Horizon radiance", m("DIVIDE", "Twilight width", p, -2 * 0.061**2)
    )
    twilight = m("MULTIPLY_ADD", "Night and twilight", halo, 0.0065, 0.0018)
    return g.finish(distance, day, view, limb, twilight)


def layers():
    g = Graph(
        "N3 · Weather and haze",
        [("Relative spectrum", V)],
        [
            ("Deck pigment", V),
            ("Optical fields", V),
            ("Two-way excess", F),
            ("Deck contrast", F, 1.0, 0.0, 2.0),
            ("Cloud brightness", F, 1.0, 0.0, 2.0),
            ("Height response", F, 1.0, 0.0, 2.0),
            ("Haze opacity", F, 1.0, 0.0, 2.0),
        ],
    )
    pigment, raw, path, deck, upper, relief, haze = g.args.outputs[:7]
    m = g.math
    r, h, b = g.split("Cloud · height · haze", raw)
    color = g.vec(
        "SUBTRACT",
        "Signed deck",
        g.vec("SCALE", "Restore linear range", pigment, 0.68),
        0.36,
    )
    cover = m("MULTIPLY", "Restore white cloud", r, 2.5)
    tau = m("MULTIPLY_ADD", "Column variation", b, 0.24, 0.88)
    thick = m(
        "MULTIPLY",
        "Deep extinction",
        tau,
        m("MULTIPLY", "Base optical depth", haze, -0.155),
    )
    alpha = m(
        "MULTIPLY_ADD",
        "Height dependence",
        m("MULTIPLY", "Cloud altitude", h, relief),
        -0.24,
        1.16,
    )
    light = m("MULTIPLY", "Upper extinction", alpha, -0.102)
    lower = m(
        "EXPONENT", "Deck transmission", m("MULTIPLY", "Path through haze", path, thick)
    )
    through = m(
        "EXPONENT", "Cloud transmission", m("MULTIPLY", "Path above cloud", path, light)
    )
    low = g.vec(
        "SCALE", "Hazy deck", color, m("MULTIPLY", "Retain contrast", lower, deck)
    )
    high = g.vec(
        "SCALE",
        "High-cloud spectrum",
        (0.91, 0.485, 0.235),
        m(
            "MULTIPLY",
            "Cloud return",
            upper,
            m("MULTIPLY", "Veiled cloud", cover, through),
        ),
    )
    return g.finish(
        g.vec(
            "ADD",
            "Relative reflectance",
            g.vec("ADD", "Separate returns", low, high),
            1.0,
        )
    )


def angular():
    g = Graph(
        "N4a · Minnaert response",
        [("Response", F)],
        [
            ("Day", F),
            ("View factor", F),
            ("Limb", F),
            ("Twilight", F),
            ("Exponent", F, 0.8, 0.5, 1.1),
        ],
    )
    day, view, limb, twi, k = g.args.outputs[:5]
    m = g.math
    A = m("POWER", "Incidence", day, k)
    B = m("POWER", "Emergence", view, m("SUBTRACT", "Return exponent", k, 1.0))
    sky = m(
        "MULTIPLY_ADD",
        "Day and twilight",
        m("MULTIPLY", "Angular product", A, B),
        limb,
        twi,
    )
    return g.finish(
        m("MULTIPLY", "Disk normalization", sky, m("ADD", "Center gain", k, 0.5))
    )


def reflected(linear):
    g = Graph(
        "N4 · Reflected sunlight",
        [("Outgoing RGB", V)],
        [
            ("Relative spectrum", V),
            ("Day", F),
            ("View factor", F),
            ("Limb", F),
            ("Twilight", F),
            ("Solar albedo", V, tuple(linear), 0.0, 1.0),
            ("Illuminance", F, 1.015, 0.0, 3.0),
        ],
    )
    ratio, day, view, limb, twi, solar, gain = g.args.outputs[:7]
    channel = angular()
    spectrum = [
        g.group(channel, n, day, view, limb, twi, k).outputs[0]
        for n, k in zip(["Red", "Green", "Blue"], [0.762, 0.81, 0.868])
    ]
    light = g.vec(
        "MULTIPLY",
        "Spectral albedo",
        solar,
        g.join("Color of the illumination", *spectrum),
    )
    return g.finish(
        g.vec(
            "SCALE",
            "Incident intensity",
            g.vec("MULTIPLY", "Local albedo", light, ratio),
            gain,
        )
    )


def highlights():
    g = Graph(
        "N5 · Display shoulder",
        [("Linear display", V)],
        [
            ("Outgoing RGB", V),
            ("Rolloff onset", F, 0.86, 0.5, 1.0),
            ("Headroom", F, 0.132, 0.01, 0.5),
        ],
    )
    rgb, onset, top = g.args.outputs[:3]
    tone = g.vec("MAXIMUM", "Nonnegative RGB", rgb, 0.0)
    base = g.vec("MINIMUM", "Linear shadows and midtones", tone, onset)
    excess = g.vec("SUBTRACT", "Excess over knee", tone, base)
    soft = g.vec(
        "DIVIDE",
        "Compress highlights",
        g.vec("SCALE", "Scaled excess", excess, top),
        g.vec("ADD", "Knee width", excess, top),
    )
    return g.finish(g.vec("ADD", "Display-linear output", base, soft))


def material(controller, inputs, linear):
    material = bpy.data.materials.new("Neptune • 14 August 1989 | V89b")
    mat = material
    mat.use_nodes = True
    mat.diffuse_color = (0.295, 0.483, 0.585, 1.0)
    mat.node_tree.nodes.clear()
    g = Graph("Neptune", tree=mat.node_tree)
    uv = g.node("ShaderNodeUVMap", "Planetographic UV")
    uv.uv_map = "East • planetographic"
    textures = []
    for path, label, cs in inputs:
        img = bpy.data.images.load(str(path), check_existing=False)
        img.name = label
        img.colorspace_settings.name = cs
        img.pack()
        img.filepath = "//maps/" + path.name
        tex = g.node("ShaderNodeTexImage", label, 275)
        tex.image = img
        tex.interpolation = "Linear"
        tex.extension = "REPEAT"
        g.input(tex, 0, uv.outputs[0])
        textures.append(tex)
    normal = g.group(directions(controller), "01   Direction cosines")
    paths = g.group(transmission(), "02   Atmosphere", *normal.outputs)
    weather = g.group(
        layers(),
        "03   Cloud controls",
        *[t.outputs[0] for t in textures],
        paths.outputs[0],
    )
    source = g.group(
        reflected(linear),
        "04   Incident sunlight",
        weather.outputs[0],
        *paths.outputs[1:],
    )
    shoulder = g.group(highlights(), "05   Highlight rolloff", source.outputs[0])
    emit = g.node("ShaderNodeEmission", "Outgoing radiance")
    g.input(emit, 0, shoulder.outputs[0])
    output = g.node("ShaderNodeOutputMaterial", "Neptune")
    g.input(output, "Surface", emit.outputs[0])
    for node, pos in zip(
        g.nodes,
        [
            (-1280, 130),
            (-1030, 520),
            (-1030, 170),
            (-1030, -240),
            (-690, -180),
            (-350, 310),
            (-30, 280),
            (290, 280),
            (590, 280),
            (830, 280),
        ],
    ):
        node.location = pos
        node.select = False
    for n, color in [
        (weather, (0.18, 0.34, 0.38)),
        (source, (0.41, 0.29, 0.16)),
        (shoulder, (0.28, 0.23, 0.33)),
    ]:
        n.use_custom_color = True
        n.color = color
    mat.node_tree.nodes.active = textures[0]
    return material
