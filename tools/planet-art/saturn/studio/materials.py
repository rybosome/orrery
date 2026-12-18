"""Visible-light model. Every operation in these builders is a native Cycles node."""

from scene import LAMP, RE, RP, UNIT, B, np, pi

Y = (0.2126, 0.7152, 0.0722)
BLUE = (0.08, 0.17, 0.29)
HONEY = (0.27, 0.15, 0.06)
TEAL = (0.08, 0.23, 0.23)
WINE = (0.24, 0.12, 0.18)


class Graph:
    def __init__(self, body, sun, title):
        self.ma = B.data.materials.new(title)
        body.data.materials.append(self.ma)
        self.ma.cycles.emission_sampling = "NONE"
        canvas = self.ma.node_tree
        canvas.nodes.clear()
        self.tree = B.data.node_groups.new(title, "ShaderNodeTree")
        self.tree.interface.new_socket(
            name="Surface", in_out="OUTPUT", socket_type="NodeSocketShader"
        )
        self.group = canvas.nodes.new("ShaderNodeGroup")
        self.group.node_tree = self.tree
        self.group.label = title
        self.group.width = 315
        self.group.use_custom_color = True
        self.group.color = HONEY if title.startswith("01") else BLUE
        self.group.location = -340, 300
        output = canvas.nodes.new("ShaderNodeOutputMaterial")
        output.location = 80, 300
        canvas.links.new(self.group.outputs[0], output.inputs[0])
        canvas.nodes.active = self.group
        self.knobs = []
        self.frames = []
        self.depth = {}
        self.block("01    Incident geometry    /    IAU_SATURN", BLUE)
        lamp = self.node("CombineXYZ", "Sun   •   follows object")
        for i, inp in enumerate(lamp.inputs):
            d = inp.driver_add("default_value").driver
            d.type = "AVERAGE"
            var = d.variables.new()
            var.type = "TRANSFORMS"
            targ = var.targets[0]
            targ.id = sun
            targ.transform_type = ("LOC_X", "LOC_Y", "LOC_Z")[i]
            targ.transform_space = "WORLD_SPACE"
        self.L = self.vec("NORMALIZE", lamp.outputs[0], name="Toward Sun")
        geom = self.node("NewGeometry", "Hit in body frame")
        self.P = self.vec(
            "SCALE", geom.outputs["Position"], 1.0 / UNIT, "Equatorial units"
        )
        self.V = geom.outputs["Incoming"]
        self.N = geom.outputs["Normal"]
        self.cos = self.vec("DOT_PRODUCT", self.L, self.V, "Cosine of phase")

    def block(self, title, hue):
        fr = self.tree.nodes.new("NodeFrame")
        fr.name = fr.label = title
        fr.label_size = 28
        fr.use_custom_color = True
        fr.color = hue
        self.frames.append((fr, []))

    def node(self, what, title):
        x = self.tree.nodes.new(
            what if what.startswith("NodeGroup") else "ShaderNode" + what
        )
        x.name = x.label = title
        x.width = 225
        x.parent = self.frames[-1][0]
        self.frames[-1][1].append(x)
        self.depth[x] = 0
        return x

    def wire(self, x, i, v):
        s = x.inputs[i]
        if isinstance(v, B.types.NodeSocket):
            self.tree.links.new(v, s)
            if x.parent == v.node.parent:
                self.depth[x] = max(self.depth[x], 1 + self.depth[v.node])
        elif s.type == "VECTOR" and isinstance(v, (float, int)):
            s.default_value = (v, v, v)
        else:
            s.default_value = v

    def m(self, op, a, b=None, name=""):
        n = self.node("Math", name or op.replace("_", " ").title())
        n.operation = op
        self.wire(n, 0, a)
        if b is not None:
            self.wire(n, 1, b)
        return n.outputs[0]

    def vec(self, op, a, b=None, name=""):
        n = self.node("VectorMath", name or op.replace("_", " ").title())
        n.operation = op
        self.wire(n, 0, a)
        if b is not None:
            self.wire(n, 3 if op == "SCALE" else 1, b)
        return n.outputs["Value" if op in ("DOT_PRODUCT", "LENGTH") else "Vector"]

    def val(self, title, value, high=2):
        socket = self.tree.interface.new_socket(
            name=title, in_out="INPUT", socket_type="NodeSocketFloat"
        )
        socket.min_value, socket.max_value = 0.0, float(high)
        socket.default_value = value
        self.group.inputs[title].default_value = value
        x = self.node("NodeGroupInput", title)
        x.use_custom_color = True
        x.color = (0.39, 0.24, 0.08)
        self.knobs.append(x)
        return x.outputs[title]

    def angular_size(self, sun):
        x = self.node("Value", "Sun diameter   •   follows lamp")
        drv = x.outputs[0].driver_add("default_value").driver
        drv.type = "AVERAGE"
        v = drv.variables.new()
        v.type = "SINGLE_PROP"
        v.targets[0].id_type = "LIGHT"
        v.targets[0].id = sun.data
        v.targets[0].data_path = "angle"
        return self.mul(0.5, x.outputs[0], "Angular radius")

    def split(self, v, title="Components"):
        x = self.node("SeparateXYZ", title)
        self.wire(x, 0, v)
        return x.outputs

    def xyz(self, seq, title="Assemble"):
        x = self.node("CombineXYZ", title)
        for i, c in enumerate(seq):
            self.wire(x, i, c)
        return x.outputs[0]

    def image(self, im, coord, nearest=False):
        x = self.node("TexImage", im.name)
        x.image = im
        x.interpolation = "Closest" if nearest else "Linear"
        x.extension = "EXTEND" if nearest else "REPEAT"
        self.wire(x, 0, coord)
        return x.outputs

    def smooth(self, a, b, x, title):
        n = self.node("MapRange", title)
        n.interpolation_type = "SMOOTHSTEP"
        for k, v in enumerate((x, a, b, 0, 1)):
            self.wire(n, k, v)
        return n.outputs[0]

    def shader(self, kind, color, title):
        n = self.node(kind, title)
        self.wire(n, 0, color)
        return n.outputs[0]

    def sum(self, a, b, title):
        n = self.node("AddShader", title)
        self.wire(n, 0, a)
        self.wire(n, 1, b)
        return n.outputs[0]

    def finish(self, result):
        self.wire(self.node("NodeGroupOutput", "Standard sRGB"), 0, result)
        for x in self.knobs:
            for sock in x.outputs:
                if not sock.is_linked:
                    sock.hide = True
        x = 0
        for fr, items in self.frames:
            fr.location = x, 0
            row = {}
            for n in items:
                k = self.depth[n]
                n.location = k * 285, -row.get(k, 0)
                row[k] = row.get(k, 0) + (
                    585 if n.type in ("TEX_IMAGE", "NEW_GEOMETRY", "MAP_RANGE") else 320
                )
                n.select = False
            x += max(row) * 285 + 500
            fr.select = False

    def mul(self, x, y, name=""):
        return self.m("MULTIPLY", x, y, name)

    def add(self, x, y, name=""):
        return self.m("ADD", x, y, name)

    def sub(self, x, y, name=""):
        return self.m("SUBTRACT", x, y, name)

    def div(self, x, y, name=""):
        return self.m("DIVIDE", x, y, name)

    def power(self, x, y, name=""):
        return self.m("POWER", x, y, name)

    def pos(self, x, name=""):
        return self.m("MAXIMUM", 0, x, name)

    def dot(self, x, y, name=""):
        return self.vec("DOT_PRODUCT", x, y, name)

    def scale(self, x, y, name=""):
        return self.vec("SCALE", x, y, name)

    def plus(self, x, y, name=""):
        return self.vec("ADD", x, y, name)

    def ext(self, t, name=""):
        return self.m("EXPONENT", self.mul(-1, t), name=name)

    def mix(self, x, y, a, name=""):
        return self.add(x, self.mul(a, self.sub(y, x)), name)

    def blend(self, x, y, a, name=""):
        return self.plus(x, self.scale(self.vec("SUBTRACT", y, x), a), name)


def load_weather(path, data=False):
    im = B.data.images.load(str(path))
    im.name = "Haze • coverage and convection" if data else "August A • Honey and pearl"
    im.colorspace_settings.name = "Non-Color" if data else "sRGB"
    im.use_half_precision = False
    im.pack()
    return im


def pack_slab(path):
    # Direct data image. 375 columns × 200 rows, no interpolation between detector bins.
    fields = np.load(path)
    assert np.array_equal(fields["km"], 66500.5 + np.arange(75000))
    im = B.data.images.new(
        "UVIS • scatter RGB + depth", 375, 200, alpha=True, float_buffer=True
    )
    im.colorspace_settings.name = "Non-Color"
    im.alpha_mode = "CHANNEL_PACKED"
    im.use_half_precision = False
    values = np.column_stack([fields["scatter"], fields["tau"]]).astype(np.float32)
    im.pixels.foreach_set(values.ravel())
    im.update()
    im.pack()
    return im


def globe(ob, sun, fields):
    g = Graph(ob, sun, "01   •   Weather and path haze")
    P, V, L = g.P, g.V, g.L
    m, mul, add, sub, div = g.m, g.mul, g.add, g.sub, g.div
    N = g.vec(
        "NORMALIZE",
        g.vec("MULTIPLY", P, (1, 1, (RE / RP) ** 2)),
        name="One-bar gradient",
    )
    x, y, z = g.split(N, "Planetographic normal")
    u = add(0.5, mul(1 / (2 * pi), m("ARCTAN2", y, x)), "East-positive")
    v = add(0.5, mul(1 / pi, m("ARCSINE", z)), "North up")
    st = g.xyz((u, v, 0), "Graphic longitude and latitude")
    g.block("02    Weather    /    B2 at nadir", HONEY)
    color = g.image(load_weather(fields / "color.png"), st)[0]
    optics = g.image(load_weather(fields / "optics.png", True), st)[0]
    cover, haze, fine = g.split(optics, "Upper • haze • convection")
    pigment = g.scale(color, g.val("Linear headroom", 1.20), "Cloud reflectance")
    gray = g.dot(pigment, Y, "Linear Y")
    mu = g.pos(g.dot(N, V), "Outward cosine")
    s = g.dot(N, L, "Solar cosine")
    day = g.pos(s, "Incidence")
    g.block("03    Slant columns    /    upper haze", BLUE)

    def column(c):
        return m("INVERSE_SQRT", add(0.015, mul(c, c)))

    columns = add(column(mu), column(s), "Oblique columns")
    path = g.pos(sub(columns, 2.1), "Excess path")
    separation = add(g.val("Deck contrast", 0.065), mul(0.045, sub(fine, 0.5)))
    upper = sub(
        1,
        g.power(sub(1, cover), add(1, mul(0.035, sub(columns, 2)))),
        "Upper deck overlap",
    )
    deck = g.plus(pigment, mul(separation, sub(upper, cover)), "Deep and upper decks")
    tau = mul(
        g.val("Haze thickness", 0.066),
        add(1, mul(0.4, sub(haze, 0.5))),
        "Haze extinction",
    )
    tr = g.ext(mul(path, tau), "Column transmission")
    src = g.scale((0.82, 0.96, 1.16), gray, "Upper haze source")
    ms = g.scale(src, sub(1, tr), "Scattered spectrum")
    darkening = sub(1, mul(0.12, g.ext(div(mul(mu, mu), 0.0095))), "Finite rim")
    weather = g.plus(g.scale(deck, tr), ms, "Emergent spectrum")
    pz = g.split(P, "Position")[2]
    sz = g.split(L, "Sun direction")[2]
    winter = g.smooth(0.018, 0.132, mul(-1, mul(pz, sz)), "Shaded hemisphere")
    grazing = sub(
        1, g.smooth(0.03, 0.58, m("MINIMUM", mu, day), "Long solar or camera path")
    )
    cool = mul(g.val("Grazing blue", 0.75), mul(winter, grazing))

    def winter_light(color):
        return g.blend(
            color, g.scale((0.58, 0.86, 1.45), g.dot(color, Y)), cool, "Cool veil"
        )

    weather = winter_light(weather)
    ms = winter_light(ms)
    g.block("04    Crescent    /    champagne forward haze", BLUE)
    degrees = mul(180 / pi, m("ARCCOSINE", g.cos), "Local phase degrees")
    forward = g.smooth(105, 150, degrees, "Thin crescent")
    forwardHaze = mul(
        g.val("Champagne forward haze", 0.74, 1),
        forward,
    )
    aerosol = g.mix(
        gray, 0.64, mul(g.val("High aerosol", 0.86, 1), forward), "Upper haze source"
    )
    warm = g.scale((1.14, 1.02, 0.72), aerosol, "High phase source")
    weather = g.blend(weather, warm, forwardHaze, "Crescent spectrum")
    g.block("05    Day side    /    finite Sun and ray-traced ring shadows", TEAL)
    k = add(
        g.val("Zenith exponent", 0.83),
        sub(mul(0.04, sub(fine, 0.5)), mul(0.08, sub(cover, 0.5))),
        "Deck exponent",
    )
    facing = add(0.84, mul(0.16, g.pos(g.cos)), "Phase response")
    angular = mul(facing, g.power(add(0.1, mul(0.9, mu)), 0.158), "Limb response")
    ms = g.scale(ms, sub(1, forwardHaze), "Visible sky fraction")
    g.block("06    Phase transfer    /    extended Barkstrom law", HONEY)

    def ramp(low, high, limit=1):
        return m("MINIMUM", limit, g.pos(div(sub(degrees, low), high - low)))

    tail = ramp(120, 150, 1.6)
    A = add(add(1.34, mul(0.03, ramp(90, 120))), mul(0.86, tail), "Barkstrom A")
    Bx = sub(sub(1.46, mul(0.10, ramp(60, 120))), mul(0.02, tail), "Barkstrom B")
    viewing = m("MAXIMUM", 0.015, mu, "Finite tangent")
    z = mul(
        g.val("Crescent law", 0.94, 1), g.smooth(50, 120, degrees, "Phase transition")
    )
    intensity = mul(g.val("Direct beam", 1), darkening, "Angular correction")

    def beam_law(d):
        basin = div(mul(d, viewing), add(d, viewing), "Effective column")
        factor = div(
            mul(A, g.power(basin, Bx)), mul(0.64, viewing), "High phase response"
        )
        return mul(
            intensity, g.mix(mul(angular, g.power(d, k)), factor, z, "Crescent kernel")
        )

    # Cycles supplies one cosine of incidence. Keep the finite solar disc
    # bounded as it rises. The twilight residual can survive a ring shadow.
    d = m("MAXIMUM", day, 0.0005, "Finite Sun")
    kernel = div(beam_law(d), d, "Lambert correction")
    twilight = mul(
        0.006, g.power(g.pos(sub(1, div(m("ABSOLUTE", s), 0.024))), 2), "Twilight"
    )
    extra = g.pos(sub(beam_law(add(day, twilight)), mul(day, kernel)), "Horizon light")
    g.block("07    Returned light    /    local to the ring belt", WINE)
    u = m("ABSOLUTE", pz, name="Height above rings")
    ss = m("ABSOLUTE", sz, name="Solar opening")
    radial = g.vec("NORMALIZE", g.vec("MULTIPLY", P, (1, 1, 0)))
    sx = g.vec("NORMALIZE", g.vec("MULTIPLY", L, (1, 1, 0)))
    az = g.dot(radial, sx, "Relative azimuth")
    peak = mul(
        ss, g.mix(0.0186, 0.0897, m("GREATER_THAN", mul(pz, sz), 0)), "Illuminated face"
    )
    belt = mul(
        sub(1, g.ext(div(u, add(0.00829, mul(0.754, ss))))),
        mul(g.power(g.pos(sub(1, g.power(div(u, 0.815), 3))), 2), g.ext(mul(2.3, u))),
        "Visible surface integral",
    )
    midnight = add(0.0793, mul(1.31, mul(ss, ss)), "Return at midnight")
    arc = g.mix(
        midnight,
        1,
        g.smooth(
            0,
            m("MAXIMUM", 0.10, sub(0.562, mul(0.358, ss))),
            add(1, az),
            "Illuminated arc",
        ),
    )
    return_factor = mul(
        mul(peak, belt), mul(arc, sub(1, mul(0.616, az))), "Day to night"
    )
    irradiance = mul(g.val("Ringshine", 1), return_factor, "Return")
    # Keep a small independently scattered fraction under ring shadow. Remove
    # the same fraction from the direct path before the BSDF below is sampled.
    veil = g.val("Diffuse sky fraction", 0.024, 1)
    beam = mul(day, kernel)
    sky = g.scale(ms, mul(veil, beam), "High haze")
    diffuse = g.scale(
        g.vec("SUBTRACT", weather, g.scale(ms, veil)),
        mul(mul(1 / LAMP, g.smooth(-0.001, 0, s, "Solar horizon")), kernel),
        "Single scatter correction",
    )
    direct = g.shader("BsdfDiffuse", diffuse, "Direct through UVIS")
    scatter = g.plus(sky, g.scale(weather, add(irradiance, extra)), "Indirect radiance")
    secondary = g.shader("Emission", scatter, "Haze and ringshine")
    g.finish(g.sum(direct, secondary, "Visible light"))


def sheet(ob, sun, path):
    g = Graph(ob, sun, "02   •   Ice and dust")
    P, V, L = g.P, g.V, g.L
    m, mul, add, sub, div = g.m, g.mul, g.add, g.sub, g.div
    R = g.vec("LENGTH", P, name="Radial coordinate")
    km = mul(R, RE, "True radius in km")
    j = m("FLOOR", sub(km, 66500.0), name="1 km bin")
    x = div(add(0.5, m("MODULO", j, 375)), 375)
    y = div(add(0.5, m("FLOOR", div(j, 375))), 200)
    st = g.xyz((x, y, 0), "Unfold radial data")
    channels = g.image(pack_slab(path), st, True)
    scatter = channels[0]
    depth = mul(channels[1], g.val("Depth calibration", 1), "Normal optical depth")
    g.block("02    Two faces    /    finite columns", HONEY)
    obs = g.split(V, "Observer")[2]
    solar = g.split(L, "Sun")[2]
    theta = g.angular_size(sun)
    lit = g.smooth(mul(-1, theta), theta, mul(m("SIGN", obs), solar), "Same face")
    mu = m("MAXIMUM", 0.00001, m("ABSOLUTE", obs), "Opening to observer")
    s = m(
        "MAXIMUM",
        m("MAXIMUM", 0.00001, mul(0.424413, theta)),
        m("ABSOLUTE", solar),
        "Opening to Sun",
    )
    T = g.ext(div(depth, mu), "Sightline transmission")
    T0 = g.ext(div(depth, s), "Direct transmission")
    refl = mul(div(s, add(mu, s)), sub(1, mul(T, T0)), "Near side")
    delta = sub(mu, s)
    # Stable l'Hôpital limit near common observer and solar elevation.
    middle = mul(0.5, add(mu, s))
    limit = mul(div(depth, middle), g.ext(div(depth, middle)))
    ordinary = mul(s, div(sub(T, T0), delta))
    passed = g.mix(
        limit,
        ordinary,
        g.smooth(0.0001, 0.0006, m("ABSOLUTE", delta), "Equal elevations"),
        "Through ice",
    )
    g.block("03    Phase    /    opposition and forward lobe", WINE)
    angle = m("ARCCOSINE", g.cos)
    broad = mul(0.39, g.ext(mul(angle, 1.28)))
    peak = mul(g.val("Opposition surge", 0.12), g.ext(mul(angle, 30)))
    xx = mul(0.5, sub(1, g.cos), "Half angle squared sine")
    forward = sub(
        mul(g.val("Forward lobe", 0.12), g.power(xx, 80)),
        mul(0.217, g.smooth(0.29, 0.95, xx, "High phase")),
    )
    phase = add(add(0.265, broad), add(peak, forward), "Main ring phase")
    outside = add(
        m("LESS_THAN", km, 74491),
        m("GREATER_THAN", km, 136770),
        "Outside main sequence",
    )
    dust = add(
        add(0.19, mul(0.10, g.power(sub(1, xx), 4))),
        add(mul(0.4, g.power(xx, 4)), mul(4, g.power(xx, 18))),
        "Fine material phase",
    )
    phase = g.mix(phase, dust, outside, "Phase response")
    g.block("04    Multiple scattering    /    both faces", WINE)
    rear = add(
        0.002,
        mul(
            mul(0.088, add(0.4, mul(0.6, m("SQRT", m("MINIMUM", 1, div(s, 0.4)))))),
            mul(g.ext(depth), sub(1, T)),
        ),
        "Diffuse rear component",
    )
    multi = mul(
        mul(refl, sub(1, T0)), g.mix(rear, mul(0.15, phase), lit), "Multiple scattering"
    )
    slab = add(
        mul(phase, g.mix(passed, refl, lit)),
        mul(g.val("Scattering gain", 1), multi),
        "Emergent slab",
    )
    g.block("05    Planetary shadow    /    oblate tangent and penumbra", BLUE)
    # Flatten z by a/c. The angular separation at the solar rim follows
    # from the minimum distance to the transformed axis and its derivative.
    stretch = (1, 1, RE / RP)
    axis = g.vec("MULTIPLY", L, stretch)
    d = g.pos(div(mul(-1, g.dot(P, axis)), g.dot(axis, axis)), "Forward distance")
    hit = g.plus(P, g.scale(axis, d), "Closest approach")
    b = g.vec("LENGTH", hit, name="Impact parameter")
    deriv = g.vec("LENGTH", g.vec("MULTIPLY", g.vec("NORMALIZE", hit), stretch))
    width = mul(theta, mul(deriv, d), "Solar half width")
    limb = div(sub(b, 1), m("MAXIMUM", width, 1e-6))
    u = m("MAXIMUM", -1, m("MINIMUM", 1, limb), "Signed solar offset")
    chord = m("SQRT", g.pos(sub(1, mul(u, u))), name="Projected half chord")
    segment = add(m("ARCSINE", u), mul(u, chord), "Circular segment")
    vis = add(0.5, mul(1 / pi, segment), "Solar visibility")
    vis = g.mix(1, vis, g.val("Planet shadow", 1, 1), "Visible fraction")
    direct = g.scale(
        scatter, mul(g.val("Direct slab", 1), mul(slab, vis)), "Illuminated slab"
    )
    g.block("06    Saturnshine    /    directional disk integral", TEAL)
    p = div(g.dot(P, L), R, "Day-facing direction")
    b = div(g.dot(P, V), R, "Viewer orientation")
    shape = div(
        g.power(g.pos(div(add(p, 0.157), 1.157)), 1.07),
        g.power(R, 2.98),
        "Visible phase and size",
    )
    opening = add(1, mul(0.807, mul(mul(solar, m("SIGN", obs)), sub(R, 1))))
    view = mul(
        mul(sub(1, mul(0.711, b)), opening),
        sub(1, mul(0.374, m("ABSOLUTE", solar))),
        "Angular correction",
    )
    opacity = mul(
        sub(1, T),
        div(add(1, mul(1.29, g.ext(mul(1.91, depth)))), add(1, mu)),
        "Diffuse path",
    )
    back = mul(
        mul(0.0916, g.val("Saturnshine", 1)),
        mul(shape, mul(view, opacity)),
        "Returned light",
    )
    light = g.plus(
        direct,
        g.scale(g.vec("MULTIPLY", scatter, (1.10, 1, 0.78)), back),
        "Linear radiance",
    )
    g.block("07    Compositing    /    direct + transmitted background", BLUE)
    # The separate high-altitude shell lies between this ring and the eye
    # only on the far side. Cycles applies its transmission in ray order.
    emission = g.shader("Emission", light, "Slab radiance")
    transparent = g.shader("BsdfTransparent", T, "Camera or shadow ray")
    g.finish(g.sum(emission, transparent, "I + T × background"))


def atmosphere(body, sun):
    """Separate transparent oblate shell. One integrated tangent column per ray."""
    shell = body.copy()
    shell.data = body.data.copy()
    shell.data.materials.clear()
    shell.name = "Haze   /   separate tangent column"
    shell.data.name = "Upper boundary   /   1.011 Re"
    body.users_collection[0].objects.link(shell)
    shell.scale = (1.011,) * 3
    shell.visible_shadow = False
    shell.display_type = "WIRE"
    shell.select_set(False)
    g = Graph(shell, sun, "03   •   Haze beyond the one-bar limb")
    m, mul, add, sub, div = g.m, g.mul, g.add, g.sub, g.div
    P, V, L = g.P, g.V, g.L
    geom = g.tree.nodes["Hit in body frame"]
    front = sub(1, geom.outputs["Backfacing"], "Single integration")
    stretch = (1, 1, RE / RP)
    ray = g.vec("MULTIPLY", V, stretch)
    origin = g.vec("MULTIPLY", P, stretch)
    offset = div(mul(-1, g.dot(origin, ray)), g.dot(ray, ray))
    near = g.plus(origin, g.scale(ray, offset), "Tangent in scaled space")
    h = sub(g.vec("LENGTH", near), 1, "Altitude in equatorial radii")
    norm = g.vec(
        "NORMALIZE", g.vec("MULTIPLY", near, stretch), name="Geographic tangent normal"
    )
    point = g.vec("MULTIPLY", near, (1, 1, RP / RE), "Tangent in body space")
    g.block("02    Chord optical depth    /    one-bar level to space", BLUE)
    visible = mul(
        front,
        mul(g.smooth(-0.00001, 0, h, "Beyond cloud limb"), m("LESS_THAN", h, 0.010)),
    )
    falloff = g.ext(
        div(mul(g.pos(h), RE), g.val("Scale height km", 0.00118 * RE, 200)),
        "Exponential column",
    )
    extinguish = sub(1, g.ext(mul(g.val("Tangent extinction", 2.6, 8), falloff)))
    alpha = mul(visible, extinguish, "Integrated opacity")
    g.block("03    Projected shadow    /    tangent ring footprint", TEAL)
    pz = g.split(point, "Tangent height")[2]
    sz = g.split(L, "Apparent Sun")[2]
    t = div(mul(-1, pz), sz, "Forward range")
    q = g.plus(point, g.scale(L, t), "Plane intersection")
    km = mul(RE, g.vec("LENGTH", q), "Tangent shadow km")
    use = mul(
        mul(m("GREATER_THAN", t, 0), m("LESS_THAN", t, 4)),
        mul(m("GREATER_THAN", km, 66500), m("LESS_THAN", km, 141500)),
    )
    ice = next(im for im in B.data.images if im.name.startswith("UVIS"))

    def transmission(delta):
        j = m("FLOOR", sub(km, 66500 - delta))
        x = div(add(0.5, m("MODULO", j, 375)), 375)
        y = div(add(0.5, m("FLOOR", div(j, 375))), 200)
        depth = g.image(ice, g.xyz((x, y, 0), "Tangent sample"), True)[1]
        return g.ext(div(depth, m("MAXIMUM", 0.0001, m("ABSOLUTE", sz))))

    direct = mul(
        0.2,
        add(
            add(transmission(-72), transmission(72)),
            add(transmission(0), add(transmission(-36), transmission(36))),
        ),
    )
    shadow = g.mix(1, g.mix(0.04, 1, direct), use, "Solar transmittance")
    g.block("04    Tangent light    /    actual foreground and background order", HONEY)
    s = g.dot(norm, L, "Incidence")
    day = g.power(g.pos(add(s, 0.028)), 0.78, "Grazing illumination")
    f = g.power(g.pos(mul(0.5, sub(1, g.cos))), 5, "Forward haze")
    tint = g.blend((0.93, 0.99, 1.05), (1.14, 1.02, 0.72), f, "Haze source")
    angular = add(g.val("Haze radiance", 0.215), mul(g.val("High phase", 0.39), f))
    light = g.scale(tint, mul(mul(alpha, shadow), mul(day, angular)))
    emission = g.shader("Emission", light, "Scattered light")
    transparent = g.shader("BsdfTransparent", sub(1, alpha), "Through limb")
    g.finish(g.sum(emission, transparent, "Attenuated background"))
