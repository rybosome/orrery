"""V89b control drawing, in degrees relative to the Great Dark Spot."""

import numpy as np
from clouds import mark
from scipy.ndimage import gaussian_filter
from scipy.ndimage import map_coordinates as sample

rad = np.pi / 180


def smooth(x):
    x = np.clip(x, 0, 1)
    return x * x * (3 - 2 * x)


def bell(x):
    return np.exp(-x * x * 0.5)


def wrap(x):
    return (x + 180) % 360 - 180


def study(S=11):
    # Approximate marks in the observation's own angular units.
    # x is east from the chosen feature, lat is planetographic, north positive.
    seed = 141989
    rng = np.random.default_rng(seed)
    W = 360 * S
    H = 180 * S + 1
    y, x = np.mgrid[0:H, 0:W].astype("f") / S
    x -= 180
    y -= 90

    def noise(sx, sy, u=x, v=y):
        cols = max(4, round(360 / sx))
        rows = max(4, round(180 / sy))
        lattice = rng.normal(size=(rows + 1, cols)).astype("f")
        return (
            sample(
                lattice,
                [(v + 90) * (rows / 180), (u + 180) * (cols / 360)],
                order=3,
                mode="grid-wrap",
                prefilter=False,
            )
            * 2.08
        )

    def cap(x):
        return smooth((88 - np.abs(x)) / 13)

    # Latitudinal winds carry faint variations past the spot. Fine scales
    # continue into the extensive low-contrast interstices between jets.
    bend = cap(y) * (0.41 * noise(22, 7) + 0.18 * noise(9, 3) + 0.071 * noise(2.6, 1.7))
    d = y + 22.0
    bend -= 0.62 * d * bell(d / 7.2) * bell(x / (1.26 * 16.6))
    v = y + bend
    u = x + 1.6 * noise(19, 6, x, v) + 0.48 * noise(4.5, 2.1, x, v)
    fine = noise(0.48, 0.20, u, v)
    shear = noise(4.6, 0.52, u, v) * 0.5 + noise(1.6, 0.25, u, v) * 0.3 + fine * 0.2
    mid = (
        noise(12, 1.6, u, v) * 0.5
        + noise(5, 0.85, u, v) * 0.31
        + noise(2, 0.39, u, v) * 0.19
    )

    # Turbulence falls off toward the pole. Belts stay broad.
    def z(center, width):
        return bell((v - center) / width)

    t = (
        0.029 * z(0, 13)
        - 0.046 * z(27, 7)
        + 0.015 * z(39, 6)
        - 0.014 * z(52, 7)
        + 0.022 * z(68, 8)
        - 0.068 * z(-44, 6)
        - 0.033 * z(-53, 4)
        + 0.029 * z(-65, 6)
        - 0.022 * z(-75, 4)
    )
    t += (
        0.009 * z(-32, 2)
        - 0.015 * z(-38, 1.4)
        + 0.011 * z(-49, 1.65)
        + 0.009 * z(14, 2.5)
    )
    zones = [t * 1.24 + 0.028 * z(-67, 18), t, t * 0.92 - 0.014 * z(-56, 17)]
    belt = noise(44, 0.72, u, v) * 0.0037 + noise(69, 2.6, u, v) * 0.005
    fil = cap(y) * (
        1.24 * belt
        + 0.014 * mid
        + 0.009 * shear
        + 0.0041 * noise(1.5, 0.145, u, v)
        + 0.006 * noise(14, 4, u, v)
    )
    fil += cap(y) * (
        0.0034 * fine + 0.003 * noise(0.47, 0.41) + 0.004 * noise(3.3, 0.14, u, v)
    )
    # Localized deposits. No lighting is used to choose the path of a cloud.
    fleece = noise(0.78, 0.14, x + 0.15 * shear, y + 0.13 * mid + 0.06 * fine)
    clouds = 0 * x
    wisps = 0 * x
    shift = cap(y) * (
        0.33 * noise(6, 4)
        + 0.14 * noise(2.1, 1.1)
        + 0.054 * noise(0.78, 0.47)
        + 0.022 * noise(0.32, 0.21)
    )
    puff = (
        0.16 * noise(1.4, 0.82)
        + 0.13 * noise(0.74, 0.36)
        + 0.095 * noise(0.37, 0.21)
        + 0.079 * fine
    )
    spray = noise(2.6, 1.2)

    # Restrict per-mark work to its own neighborhood
    def cloud(cx, cy, length, width, amp, slope=0, curve=0, fray=1.0, thin=False):
        ex = length * 3.6 + 1
        ey = width * 4.5 + 3.4 + abs(slope) * ex + abs(curve) * 10
        centers = (
            [cx, cx - 360]
            if cx + ex >= 180
            else [cx, cx + 360]
            if cx - ex <= -180
            else [cx]
        )
        for center in centers:
            sl = np.s_[
                max(0, int(S * (cy + 90 - ey))) : int(S * (cy + 90 + ey)) + 1,
                max(0, int(S * (center + 180 - ex))) : int(S * (center + 180 + ex)) + 1,
            ]
            xx = x[sl] - center
            t = (xx + 0.19 * spray[sl]) / length
            yy = (
                y[sl]
                - cy
                - slope * xx
                - curve * t * t
                + shift[sl] * fray
                + 0.062 * shear[sl]
                + 0.021 * fine[sl]
            )
            q = yy / (
                width * (1 + 0.175 * np.sin(2.3 * t + center) + 0.075 * spray[sl])
            )
            m = amp * bell(t) * bell(q)
            f = (
                1
                + puff[sl] * 1.26
                + shear[sl] * 0.37
                + 0.12 * spray[sl]
                + 0.18 * fleece[sl]
                + 0.06 * fine[sl]
            )
            (wisps if thin else clouds)[sl] += m * np.maximum(0.1, f)

    def eddy(cx, cy, a, b, tilt, strength, skew, soft):
        dx = wrap(x - cx)
        dy = y - cy
        X = (dx + 0.29 * mid + 0.12 * shear) / a
        Y = (dy - tilt * dx + shift * 0.54 + 0.16 * mid + 0.046 * shear) / b
        R = np.sqrt(X**2 + (Y * (1 + skew * X) + 0.13 * (X**2 - 0.4)) ** 2)
        return (
            strength
            * (0.5 - 0.5 * np.tanh((R - 1) / soft))
            * (1 + 0.022 * mid + 0.052 * noise(6, 1.65, x, y + 2.65 * bell(X) * Y))
        )

    # ISSN C1105832: asymmetric west tail, broken southern line and an eastward streamer.
    spot = eddy(0, -22, 16.3, 7.15, 0.122, 1, 0.145, 0.21)
    spot += 0.34 * eddy(-15.5, -23.75, 8.8, 3.5, 0.10, 1, -0.08, 0.5)
    spot += 0.19 * eddy(-25, -24.5, 7.8, 2.4, 0.08, 1, 0.15, 0.48)
    spot = np.minimum(1.12, spot)
    cloud(-6, -29.35, 6.6, 0.81, 0.31, 0.04, 0.38)
    cloud(-6.7, -30.22, 3.61, 0.16, 0.71, 0.027, 0.19, 0.29)
    cloud(-9.34, -29.46, 2.16, 0.27, 0.76, -0.066, 0.084, 0.44)
    cloud(-11.34, -29.12, 1.6, 0.18, 0.68, -0.07, 0.059, 0.41)
    cloud(-3.37, -29.18, 3.03, 0.145, 0.70, 0.094, 0.07, 0.37)
    cloud(-4.56, -28.96, 2.24, 0.24, 0.62, 0.08, -0.13, 0.54)
    cloud(-3.42, -28.01, 1.39, 0.14, 0.66, 0.17, 0.019, 0.23)
    cloud(-9.99, -27.89, 2.91, 0.159, 0.63, -0.08, 0.09, 0.49)
    cloud(-11.98, -27.43, 1.86, 0.15, 0.4, -0.19, 0.059, 0.41)
    cloud(-12.47, -26.09, 1.44, 0.21, 0.26, -0.21, -0.093, 0.48)
    cloud(-11.1, -24.4, 1.15, 0.24, 0.23, 0.08)
    cloud(-6.7, -28.37, 1.99, 0.154, 0.49, 0.08)
    cloud(-1.2, -28.69, 1.76, 0.17, 0.65, 0.09, 0, 0.52)
    cloud(-7.5, -31.42, 2.31, 0.11, 0.4, -0.04, 0.05, 0.32)
    cloud(-14.53, -29.8, 1.59, 0.12, 0.35, 0.12, 0.08, 0.33)
    cloud(-15.2, -18.7, 2.9, 0.16, 0.47, 0.14, -0.04, 0.43)
    cloud(-10.22, -16.35, 1.6, 0.145, 0.47, 0.165, -0.057, 0.35)
    cloud(-6.6, -29.1, 3.1, 0.44, 0.63, -0.045, 0.085)
    cloud(-3.5, -29.72, 1.94, 0.38, 0.40, 0.036, 0.16)
    cloud(-10.4, -28.83, 1.95, 0.37, 0.46, -0.15, 0.08)
    cloud(-14.4, -28.64, 3.55, 0.24, 0.23, -0.06, 0.07, 0.58)
    cloud(-15.2, -29.82, 3.45, 0.23, 0.18, 0.045, 0.03, 0.49)
    cloud(-14.1, -25.15, 1.6, 0.44, 0.26, -0.25, 0.07)
    cloud(-16, -24.26, 0.8, 0.23, 0.16, -0.44)
    cloud(3.63, -28.04, 3.45, 0.24, 0.24, 0.24, 0.19, 0.66)
    cloud(9.55, -26.5, 1.95, 0.22, 0.32, 0.28, 0.09, 0.62)
    cloud(1.4, -28.18, 3.28, 0.23, 0.27, 0.16, 0.12, 0.49)
    cloud(-13.3, -18, 3.3, 0.42, 0.48, 0.22, -0.15, 0.74)
    cloud(-10.3, -17.05, 1.52, 0.27, 0.21, 0.23)
    cloud(-20, -19.05, 5.4, 0.37, 0.14, 0.0, 0.02, 0.55)
    cloud(-2.3, -15.1, 6, 0.32, 0.15, 0.13, -0.23, 0.44, True)
    cloud(29, -19.68, 11, 0.37, 0.21, -0.037, -0.02, 0.6)
    cloud(25.7, -19.95, 4.83, 0.37, 0.21, -0.045, -0.14, 0.65)
    cloud(30.2, -21.25, 3.5, 0.25, 0.20, -0.05)
    cloud(47.3, -20.53, 8.9, 0.32, 0.20, -0.04, 0, 0.55)
    cloud(56, -21.42, 4.42, 0.21, 0.13, 0.03)
    cloud(4.3, -37.8, 1.75, 0.77, 0.36, -0.2)
    cloud(4.32, -37.6, 1.23, 0.24, 0.53, -0.21, 0.13, 0.45)
    cloud(3.12, -36.5, 1.55, 0.16, 0.47, 0.117, 0.0, 0.56)
    cloud(3.02, -38.1, 1.23, 0.26, 0.33, -0.05, 0.0, 0.79)
    cloud(7.5, -37.89, 1.8, 0.145, 0.32, 0.04)
    cloud(25.1, -19.2, 4.85, 0.138, 0.33, -0.02, -0.11, 0.35)
    cloud(32.6, -20.8, 2.64, 0.12, 0.43, -0.045, 0.06, 0.28)
    cloud(18.1, -19.7, 2.75, 0.181, 0.32, -0.14, -0.02, 0.51)
    cloud(3.8, -37.1, 1.0, 0.7, 0.40, -0.45)
    cloud(7.1, -36.5, 2.3, 0.22, 0.25, 0.06)
    cloud(8.1, -38.6, 3.2, 0.21, 0.20, -0.04)
    cloud(-5, -70, 7.9, 1.15, 0.41, 0.16, -0.19)
    cloud(-15, -71.9, 5.5, 0.46, 0.21, 0.21)
    # Same day C1107013. Approximate location of the smaller southern oval.
    sid = eddy(173, -54, 11.8, 3.85, -0.025, 0.76, 0.01, 0.27)
    cloud(173.4, -54, 2.85, 0.95, 0.15, 0)
    cloud(164.8, -50.8, 7.6, 0.25, 0.114, 0.11, -0.12, 0.41)
    cloud(187, -56.6, 7.2, 0.24, 0.16, 0.059, 0.25, 0.41)
    cloud(142, -56.1, 14, 0.22, 0.11, 0.023, -0.12, 0.4, True)
    cloud(117, -66.3, 5.4, 0.37, 0.2, 0.05)
    cloud(-92, 21.1, 10, 0.34, 0.17, 0.04)
    cloud(-141, 12, 10, 0.22, 0.13, 0.05)
    # Muted, intermittent tracer veils for unresolved motion cues.
    for lat in [-62, -50, -47, -32, -18, 12, 36, 48]:
        for j in range(4):
            cloud(
                rng.uniform(-170, 170),
                lat + rng.normal() * 1.2,
                rng.uniform(4, 12),
                rng.uniform(0.14, 0.47),
                rng.uniform(0.034, 0.085),
                rng.uniform(-0.05, 0.05),
                rng.uniform(-0.1, 0.1),
                0.59,
                True,
            )

    # Deposit loose, partly resolved fibers above the outlined cloud cores.
    # These marks are illustrative. Their density decreases away from the heads.
    def fan(cx, cy, slope, length, span, n, intensity, curve=0):
        for _ in range(n):
            t = rng.normal() * 0.64
            offset = rng.normal()
            w = rng.uniform(0.055, 0.136)
            L = length * rng.uniform(0.12, 0.52)
            cloud(
                cx + t * length,
                cy + offset * span + t * length * slope + curve * t * t,
                L,
                w,
                intensity * rng.uniform(0.17, 0.78),
                slope + rng.normal() * 0.062 + curve * 2 * t / length,
                curve * (L / length) ** 2 + 0.04 * rng.normal(),
                rng.uniform(0.12, 0.4),
            )

    # Split bright strands from the darker scallops below them.
    clouds *= 0.92
    fan(-8.55, -29.7, -0.009, 6.5, 1.04, 49, 0.49, 0.35)
    fan(-3.1, -28.7, 0.135, 3.95, 0.81, 17, 0.44, 0.109)
    fan(-11.2, -26.5, -0.34, 3.7, 0.66, 21, 0.48, 0.113)
    fan(-15.35, -23.5, -0.42, 1.15, 0.72, 7, 0.32, 0.021)
    fan(-9.6, -17.25, 0.176, 4.8, 0.42, 16, 0.32, -0.134)
    fan(4.4, -37.63, -0.097, 2.45, 0.82, 14, 0.36, 0.029)
    fan(32, -19.9, -0.05, 8.5, 0.54, 13, 0.23, -0.01)
    fan(173, -54, 0.02, 2.7, 0.58, 11, 0.21)
    fan(161, -51, 0.11, 5.7, 0.37, 11, 0.22, -0.16)
    fan(-172, -56.45, 0.095, 7.3, 0.29, 12, 0.17, 0.41)
    # V89b adds quiet-side marks on its own random stream.
    main_stream = rng
    rng = np.random.default_rng(14081989)
    mark(cloud, fan)
    rng = main_stream
    # The sharpest tracer features sit on a faint continuous cloud deck.
    # Local contrast is limited to the marks, excluding the low deck and poles.
    cores = gaussian_filter(clouds, (0.245 * S, 0.315 * S), mode=("nearest", "wrap"))
    clouds = np.maximum(0, clouds + 0.74 * (clouds - cores)) / (1 + 0.038 * clouds)
    storm = spot + sid
    D = np.hypot(x / 16, (y + 22 - 0.117 * x) / 7)
    fil += bell((D - 1.04) / 0.26) * (0.011 * shear + 0.006 * fleece + 0.008 * mid)
    fil += 0.009 * bell((y + 54) / 4) * noise(5, 0.46, u, v)
    cloudlight = 0.89 * (1 - np.exp(-1.19 * clouds)) + 0.21 * clouds + wisps
    anomaly = np.stack(
        [
            1.58 * z + 1.23 * fil * k - s * (0.182 * storm)
            for z, k, s in zip(zones, [1.32, 1, 0.77], [0.83, 1.16, 1.28])
        ]
    )
    weight = np.cos(rad * y)
    for field in anomaly:
        field -= np.average(field, weights=weight)
    return np.array([*anomaly, cloudlight], dtype="f")
