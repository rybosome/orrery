"""Venus v1. All lighting, transport, sampling and grading are native editable Cycles nodes."""

from math import e, pi

import bpy as B

from graph import Graph, Signal

R = 6121.8
SOLAR_KM = 695700.0
MEAN_KM = 0.72333 * 149597870.7
DEG = pi / 180
H = 4.3 / R
AIR = (0.967, 0.993, 1.04)
CREAM = (0.981, 0.944, 0.838)

# Approved uniform-cloud V-band normalization every five degrees through 160.
# The samples were measured at long range. A near camera must not re-meter.
GAIN = (
    1.031324,
    1.031452,
    1.023114,
    1.008098,
    0.988171,
    0.965012,
    0.940140,
    0.914886,
    0.890383,
    0.867578,
    0.847253,
    0.830061,
    0.816556,
    0.807231,
    0.803376,
    0.805930,
    0.817108,
    0.839490,
    0.873651,
    0.920341,
    0.980604,
    1.055908,
    1.148284,
    1.260524,
    1.396434,
    1.561144,
    1.761352,
    2.018563,
    2.376214,
    2.899951,
    3.719480,
    5.113355,
    7.753879,
)


def ray_geometry(sun):
    g = Graph("01   •   Sightline & sunlight")
    geom = g.node("NewGeometry", "Ray at shell")
    point = Signal(g, geom.outputs["Position"], True)
    view = Signal(g, geom.outputs["Incoming"], True)
    # Use the actual Cycles ray and solve for a sphere. The same expression
    # works at both meshes, independent of their tiny tessellation error.
    b = (point - view * point.dot(view)).named("Impact vector")
    impact2 = b.dot(b)
    mu = (1 - impact2).lo().sqrt().named("View cosine")
    p = (b + view * mu).unit().named("Upper deck or tangent")
    height = (impact2.sqrt() - 1).named("Height / cloud radius")
    lamp = g.node("CombineXYZ", "Movable Sun")
    for i, socket in enumerate(lamp.inputs):
        g.driver(socket, sun, f"location[{i}]")
    light = Signal(g, lamp.outputs[0], True).unit()
    eye = g.node(
        "VectorTransform",
        "Camera origin in body frame",
        (0, 0, 0),
        vector_type="POINT",
        convert_from="CAMERA",
        convert_to="WORLD",
    )
    observer = Signal(g, eye.outputs[0], True).unit()
    # atan2(|L x E|, dot(L, E)) remains well-conditioned near opposition.
    side = g.op("LENGTH", g.op("CROSS_PRODUCT", light, observer))
    phase = (g.op("ARCTAN2", side, observer.dot(light)) / DEG).named("Phase at centre")
    return g.finish(
        Position=p,
        View=view,
        Sun=light,
        Mu=mu,
        Incidence=p.dot(light),
        Height=height,
        Phase=phase,
    )


def wind(clock, controls):
    g = Graph("02   •   Curved flow", [("Point", True), ("Speed", False)])
    p, rate = g.ports
    x, y, z = p.split()
    lon = g.op("ARCTAN2", y, x)
    lat = g.op("ARCSINE", z.lo(-1).hi())

    # Epoch offsets are reduced separately in binary64 at assembly time.
    # Keep timeline retiming and further art direction live on the rig.
    def base(name):
        return g.source(clock, f'["{name}"]', name)

    hours = (
        base("Elapsed h") + g.source(controls, '["Drift h"]', "Scrub in hours")
    ).named("Weather time")
    shear = (0.48 * z * z + 0.11 * (-z).lo()).hi(0.53).named("Latitude shear")
    east = (
        3.325 * DEG * (hours + 11 * g.op("SINE", base("Zone rad") + hours / 11) * shear)
    )
    north = 9 * DEG * g.op("SINE", base("Wave rad") + hours / 9)
    speed = (1 - 0.167 * rate).named("Lower speed ratio")
    u0 = base("Upper turn") * (1 - rate) + base("Lower turn") * rate
    warp = (0.28 * g.op("SINE", 3 * lat) - 0.04) * g.op("COSINE", lat)
    u = u0 + (lon + speed * east) / (2 * pi)
    v = 0.5 + (lat - north * warp) / pi
    # Repeat longitude, hold the pole texels. No north–south wrap.
    half = 0.5 / 2048
    uv = g.xyz("East right   •   north up", u, v.lo(half).hi(1 - half), 0.0)
    return g.finish(UV=uv)


def layers(advection, controls, images):
    g = Graph(
        "03   •   Parallax & shadow",
        [
            ("Position", True),
            ("View", True),
            ("Sun", True),
            ("Mu", False),
            ("Incidence", False),
            ("Slant", False),
        ],
    )
    p, v, light, mu, u, slant = g.ports
    # Analytic spherical intersections at R and R−9 km. Suppress the
    # lower contribution where the sightline misses the lower sphere.
    depth = g.source(controls, '["Layer km"]', "Deck separation") / R
    area = depth * (2 - depth)
    low_mu = (mu * mu - area).lo().sqrt()
    under = (p - v * (area / (mu + low_mu).lo(0.054))).named("Lower intercept")
    beam = under.dot(light).lo()
    cast = (
        (under + light * (area / ((beam * beam + area).sqrt() + beam)))
        .unit()
        .named("Solar intercept")
    )
    (upper_uv,) = g.call(advection, p, 0.0, label="Upper cloud")
    (lower_uv,) = g.call(advection, under.unit(), 1.0, label="Slower layer")
    (sun_uv,) = g.call(advection, cast, 0.0, label="Shadow caster")
    pigment = (
        1.6 * g.texture(images["weather"], upper_uv, "Weather   /   linear RGB")
    ).named("Linear pigment")

    def optics(uv, index, name):
        return (g.texture(images["optics"], uv, name).split()[index] - 0.5) / 0.8

    cover = optics(upper_uv, 0, "Upper coverage   /   R")
    lower = optics(lower_uv, 2, "Lower variation   /   B")
    shadow = optics(sun_uv, 1, "Soft cast   /   G")
    occlusion = g.source(controls, '["Shadow weight"]', "Shadow strength") * (
        cover - shadow
    )
    visible = mu.smooth(0.045, 0.105) * u.smooth(-0.05, 0.08)
    calm = (-0.045 * (slant - 2)).exp().named("Path contrast")
    detail = pigment - CREAM + visible * (0.15 * lower + occlusion)
    gain = g.source(controls, '["Cloud relief"]', "Relief multiplier")
    color = (CREAM + calm * gain * detail).lo(0.14)
    return g.finish(Reflectance=color)


def phase_law():
    g = Graph("04   •   Relative V curve", [("Phase", False)])
    (alpha,) = g.ports
    # Continuous piecewise-linear curve. Separated positive and negative
    # slope changes avoid a chain of conditionals and preserve editability.
    step = (alpha / 5).hi(32)
    terms = [GAIN[0] + step * (GAIN[1] - GAIN[0])]
    for i in range(1, len(GAIN) - 1):
        delta = GAIN[i + 1] - 2 * GAIN[i] + GAIN[i - 1]
        terms.append(((step - i).lo() * delta).named(f"Δ slope   /   {i * 5}°"))
    while len(terms) > 1:
        terms = [sum(terms[i : i + 2]) for i in range(0, len(terms), 2)]
    return g.finish(Gain=terms[0])


def daylight():
    g = Graph(
        "05   •   Solar disc quadrature",
        [("Incidence", False), ("Phase", False), ("Sun radius", False)],
    )
    u, phase, radius = g.ports
    # Three Gaussian nodes for the semicircular chord profile, normalized to
    # unit area. Tangent-plane displacement projected along the local normal.
    width = (0.030 + 0.018 * phase.smooth(65, 135)).named("Diffuse twilight")
    radius_u = (1 - u * u).lo().sqrt() * radius

    def soft(offset):
        x = u + offset * radius_u
        # Stable log1p(exp(x / width)) without clipping the daylight branch.
        return x.lo() + width * g.op(
            "LOGARITHM", 1 + (-g.op("ABSOLUTE", x) / width).exp(), e
        )

    q = (soft(-(0.5**0.5)) + 2 * soft(0.0) + soft(0.5**0.5)) * 0.25
    sky = (u.lo(0.045) * ((u - 0.045).hi(0) / 0.045).exp()) * u.smooth(-0.17, -0.075)
    return g.finish(Day=q, Sky=sky)


def transfer(law, disc, sun, controls):
    g = Graph(
        "06   •   Deck & spherical air",
        [("Mu", False), ("Incidence", False), ("Height", False), ("Phase", False)],
    )
    mu, u, height, phase = g.ports
    radius = (g.source(sun.data, "angle", "Angular diameter") * 0.5).named("Sun radius")
    energy = g.source(sun.data, "energy", "Relative irradiance")
    (gain,) = g.call(law, phase)
    day, sky = g.call(disc, u, phase, radius)

    def column(x):
        return 1 / (0.0012 + 0.9988 * x * x).sqrt()

    path = column(mu).named("Emergent column")
    slant = path + column(u.lo()).named("Incident column")
    ph = phase.smooth(65, 160)
    tau = g.source(controls, '["Haze scale"]', "Haze multiplier") * (0.041 + 0.022 * ph)
    haze = (1 - (-tau * path).exp()) * (0.47 + 0.53 * ph)
    high = (0.66 * sky**0.60 + 0.34 * sky / (sky + mu + 0.046)) * (
        0.86 + 0.14 * mu.sqrt()
    )
    diffuse = day**0.77 * (0.78 + 0.22 * mu.sqrt()) / (0.87 + 0.13 * mu)
    direct = day / (day + mu + 0.048)
    light = diffuse + 0.60 * ph * (direct - diffuse)
    taper = ((mu + 0.105) / 1.105) ** (0.255 * (1 - ph))
    taper *= 1 - 0.60 * ph * (-5.5 * mu).exp()
    grazing = (1 - (-day / 0.202).exp()).lo(1e-8) ** (0.736 * phase.smooth(75, 130))
    scale = (gain * taper * grazing).named("Apparent phase response")
    # Actual subpixel ray samples integrate the thin annulus. The two sides
    # of the tangent column contribute outside the opaque upper cloud.
    h = height.lo()
    full_column = ((1 + h) * (2 * pi / H)).sqrt() * (-h / H).exp()
    opacity = (1 - (-tau * full_column).exp()).named("Tangent optical thickness")
    inside = g.op("LESS_THAN", height, 0.0).named("Deck intersection")
    visible = inside + (1 - inside) * opacity
    mist = high * (inside * haze + (1 - inside) * opacity) * scale
    reach = (1 - 1 / ((1 + h + H) ** 2)).lo().sqrt()
    lit = u.smooth(-reach - radius, radius + 0.005)
    strength = 0.145 * phase.smooth(150, 177)
    strength += phase.smooth(160, 170) * (4.12 - 1.64 * phase.smooth(174, 179))
    forward = strength * (-mu * mu / 0.006).exp() * lit * visible
    # A front transparent + emissive shell and an occulting deck carry
    # distinct contributions. The outer material rejects its back face.
    air = AIR * (energy * (mist + forward))
    deck = energy * inside * light * (1 - haze) * scale
    return g.finish(Deck=deck, Air=air, Slant=slant)


def finish(controls):
    g = Graph("07   •   Cream shoulder", [("Reflected", True), ("Air", True)])
    deck, air = g.ports
    review = g.source(controls, '["Review curve"]', "One = display, zero = raw")

    def display(linear):
        excess = (linear - 0.81).lo()
        grade = linear.hi(0.81) + 0.183 * excess / (0.183 + excess)
        return linear + review * (grade - linear)

    # Air is added by its own transparent surface. Take its contribution
    # back out of the graded total exactly once on the opaque material.
    return g.finish(
        Reflected=(display(deck + air) - display(air)).lo(), Haze=display(air)
    )


def build(objects, sun, controls, clock, images):
    paths = ray_geometry(sun)
    weather = layers(wind(clock, controls), controls, images)
    lighting = transfer(phase_law(), daylight(), sun, controls)
    shoulder = finish(controls)
    for ob, name, tone, shell in [
        (objects["deck"], "01   •   Two cloud levels", CREAM, False),
        (objects["air"], "02   •   High haze", (0.74, 0.83, 0.97), True),
    ]:
        mat = B.data.materials.new(name)
        mat.diffuse_color = (*tone, 0.12 if shell else 1.0)
        mat.cycles.emission_sampling = "NONE"
        ob.data.materials.append(mat)
        g = Graph(name, material=mat)
        p, view, light, mu, u, height, phase = g.call(paths)
        deck, air, slant = g.call(lighting, mu, u, height, phase)
        if shell:
            geom = g.node("NewGeometry", "Reject far shell")
            front = 1 - Signal(g, geom.outputs["Backfacing"])
            _, graded = g.call(shoulder, 0.0, air)
            emitter = g.node("Emission", "Integrated air", graded, front)
            glass = g.node("BsdfTransparent", "Continue to deck")
            surface = g.node(
                "AddShader", "Single-scatter air", emitter.outputs[0], glass.outputs[0]
            )
        else:
            (reflectance,) = g.call(weather, p, view, light, mu, u, slant)
            result, _ = g.call(shoulder, reflectance * deck, air)
            surface = g.node("Emission", "Sunlit cloud", result)
        g.node("OutputMaterial", "To Cycles", surface.outputs[0])
        g.layout()
