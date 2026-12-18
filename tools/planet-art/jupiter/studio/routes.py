"""Reproduce chosen illumination by changing the simulation time, never the weather."""

import base64
import copy
import json
import zlib
from math import asin, atan, atan2, ceil, cos, degrees, radians, sin, sqrt, tan
from pathlib import Path

import numpy as np
import spiceypy as sp
from scipy.optimize import brentq


def stations(repo):
    root = Path(repo).resolve() / "public/static/kernels/naif"
    for k in ["lsk/naif0012.tls", "pck/pck00011.tpc", "spk/planets/de432s.bsp"]:
        sp.furnsh(str(root / k))
    home = json.loads(Path(__file__).with_name("home.json").read_text())

    def polar(e, b):
        e, b = radians(e), radians(b)
        return np.array([cos(e) * cos(b), sin(e) * cos(b), sin(b)])

    def rotation(t):
        return sp.pxform("IAU_JUPITER", "J2000", t)

    def sun(t):
        d = rotation(t).T @ sp.spkpos("10", t, "J2000", "NONE", "5")[0]
        _r, e, b = sp.reclat(d)
        return degrees(e) % 360, degrees(b)

    # Approximate the equinox, then solve individually for each solar azimuth
    # with the 0.1 s quantum of ordinary Sol snapshots.
    y = 365.25 * 86400.0
    t0 = next(
        brentq(lambda t: sun(t)[1], k * y, (k + 1) * y)
        for k in range(17, 25)
        if sun(k * y)[1] * sun((k + 1) * y)[1] < 0
    )

    def epoch(e):
        def diff(t):
            return (sun(t)[0] - e + 180) % 360 - 180

        center = t0 + diff(t0) * 99.25
        return round(brentq(diff, center - 300, center + 300), 1)

    def unit(a):
        return a / np.linalg.norm(a)

    def route(d):
        buf = zlib.compress(json.dumps(d, separators=(",", ":")).encode(), 9, wbits=-15)
        return "/sol/s/" + base64.urlsafe_b64encode(buf).decode().rstrip("=")

    record = {}

    def view(
        key,
        e,
        phase=40,
        b=0,
        D=4.6,
        n=832,
        width=2.08,
        ny=None,
        offset=(0, 0),
        star=None,
    ):
        ny = ny or n
        t = epoch(e + phase if star is None else star)
        lon, lat = sun(t)
        R = rotation(t)
        direction = R @ polar(e, b)
        right = unit(np.cross([0, 0, 1], direction))
        up = np.cross(direction, right)
        wanted = unit(np.cross(R[:, 2], direction))
        doc = copy.deepcopy(home)
        doc["guides"]["scaleBar"] = False
        doc["camera"].update(
            radius=D * 71492 / 1e6,
            yaw=atan2(direction[1], direction[0]),
            pitch=asin(direction[2]),
            lookRoll=atan2(wanted @ up, wanted @ right),
        )
        doc["player"]["etSec"] = t
        focal = n * sqrt(D**2 - 1) / width
        # Preserve pixel angle and perspective at the viewer's 30-degree minimum field.
        screen = max(ny, ceil(2 * focal * tan(radians(15.02))))
        screen += (screen - ny) % 2
        doc["scale"]["cameraFovDeg"] = degrees(2 * atan(screen / (2 * focal)))
        cam = {
            "longitude": e,
            "latitude": b,
            "sunLongitude": lon,
            "sunLatitude": lat,
            "distance": D,
            "fov": degrees(2 * atan(ny / (2 * focal))),
            "etSec": t,
            "offsetX": offset[0],
            "offsetY": offset[1],
        }
        record[key] = {
            "view": cam,
            "w": n,
            "h": ny,
            "screen": screen,
            "phase": degrees(sp.vsep(polar(e, b), polar(lon, lat))),
            "utc": sp.et2utc(t, "ISOC", 1),
            "doc": doc,
            "link": route(doc),
        }

    meridian = 59.27149552410015
    view("matched", meridian, n=1500)
    view("wake", meridian, n=1080, ny=465, width=0.96, offset=(15.75, 393.75))
    for angle in (0, 35, 95, 135, 154):
        view("phase" + str(angle), meridian, angle, D=8 if angle >= 95 else 4.6)
    view("north", 90, 24, 84)
    view("south", 90, 24, -84)
    view("opposite", meridian + 180)
    view("between", meridian + 90)
    view("seam", 180)
    view("oblique", 21, 50, -12, D=1.54, width=0.80, n=1000)
    view("vortex", 73.27, 24, -19.91, D=1.63, width=0.50, n=940)
    view("quiet", 268, 35, 6, D=1.72, width=0.69, n=900)
    view("oval", 198.5, 22, -37.2, D=1.37, width=0.38, n=860)
    view("hook", 53.7, 30, -15.3, D=1.48, width=0.38, n=1024)
    view("glance", meridian, 40, D=4.6, width=2.08, n=160)
    for i, shift in enumerate([0, 36, 56, 68, 73]):
        view("track" + str(i), 53.7 - shift, shift, 0, D=5.5, n=1152)
    # The five detail stations are off-axis crops of the tracking sequence.
    for i in range(5):
        v = record["track" + str(i)]["view"]
        d = radians(53.7 - v["longitude"])
        t = tan(radians(-17.4))
        q = 66854 / 71492
        r = 1 / sqrt(1 + q * q * t * t)
        f = 6 * 1152 * 0.5 / tan(radians(v["fov"] / 2))
        factor = f / (v["distance"] - r * cos(d))
        crop = (factor * r * sin(d), -factor * r * q * q * t)
        view(
            "detail" + str(i),
            v["longitude"],
            star=53.7,
            D=5.5,
            n=840,
            ny=540,
            width=840 * sqrt(5.5**2 - 1) / f,
            offset=crop,
        )
    for a in (
        0,
        10,
        20,
        30,
        40,
        50,
        60,
        70,
        80,
        90,
        95,
        100,
        110,
        120,
        130,
        135,
        140,
        155,
    ):
        view("phot" + str(a), meridian, a, D=240, n=600)
    return record
