"""Reconstruct the Sol test cameras in a separate output directory from the approved register."""

import argparse
import base64
import copy
import hashlib
import json
import zlib
from math import asin, atan2, cos, degrees, hypot, radians, sin, tan
from pathlib import Path

import numpy as np
import spiceypy as spice

parser = argparse.ArgumentParser(description=__doc__)
parser.add_argument("benchmark", type=Path, help="Approved camera/cameras.json")
parser.add_argument("output", type=Path)
args = parser.parse_args()
repo = Path(__file__).resolve().parents[4]
reference = json.loads(args.benchmark.read_text())
for name, checksum in reference["kernels"].items():
    path = repo / "public/static/kernels/naif" / name
    assert hashlib.sha256(path.read_bytes()).hexdigest() == checksum
    spice.furnsh(str(path))

solid = spice.bodvrd("299", "RADII", 3)[1][0]
deck = reference["cloudDeckKm"]
assert abs(deck - solid - 70) < 1e-9
epoch = round(reference["ET"], 1)  # Sol's time quantum
stations = {}
pole = np.array([0.0, 0.0, 1.0])
w, h = reference["canvasPx"]


def unit(a):
    return a / np.linalg.norm(a)


def basis(n):
    east = unit(np.cross(pole, n))
    return east, np.cross(n, east)


def encode(doc):
    raw = zlib.compress(json.dumps(doc, separators=(",", ":")).encode(), 9, wbits=-15)
    return "/sol/s/" + base64.urlsafe_b64encode(raw).decode().rstrip("=")


def angle_view(sun, phase, roll):
    """Analytic observer coordinates in the body frame for the given apparent north tilt."""
    if roll is None:
        up = unit(pole - sun[2] * sun)
        return cos(phase) * sun - sin(phase) * np.cross(up, sun), up
    c, s = cos(phase), sin(phase) * sin(roll)
    lat = asin(sun[2] / hypot(c, s)) - atan2(s, c)
    lon = atan2(sun[1], sun[0]) - atan2(
        sin(phase) * cos(roll), c * cos(lat) - s * sin(lat)
    )
    eye = spice.latrec(1.0, lon, lat)
    east, north = basis(eye)
    return eye, north * cos(roll) - east * sin(roll)


def add(
    name,
    t=epoch,
    phase=40.0,
    north=-21,
    diameter=0.76 * h,
    fov=50,
    location=None,
    scale=1,
):
    matrix = spice.pxform("IAU_VENUS", "J2000", t)
    sun_km = matrix.T @ spice.spkpos("10", t, "J2000", "NONE", "2")[0]
    sun = unit(sun_km)
    if location:
        eye = spice.latrec(1.0, *map(radians, location))
        up = basis(eye)[1]
        phase = degrees(spice.vsep(sun, eye))
    else:
        eye, up = angle_view(
            sun, radians(phase), None if north is None else radians(north)
        )
        assert (
            abs(degrees(spice.vsep(sun, eye)) - phase) < 1e-7 and abs(up @ sun) < 1e-12
        )
    right = np.cross(up, eye)
    tilt = degrees(atan2(right[2], up[2]))
    n = matrix @ eye
    right0, up0 = basis(n)
    distance = hypot(1, h / diameter / tan(radians(fov * 0.5)))
    range_km = distance * deck
    doc = copy.deepcopy(reference["cases"]["tilted"]["snapshot"])
    doc["camera"] = {
        "target": [0, 0, 0],
        "radius": range_km * scale / 1e6,
        "yaw": atan2(n[1], n[0]),
        "pitch": asin(n[2]),
        "lookYaw": 0,
        "lookPitch": 0,
        "lookRoll": atan2(-right0 @ (matrix @ up), up0 @ (matrix @ up)),
    }
    doc["player"]["etSec"] = t
    doc["scale"].update(cameraFovDeg=fov, planetScaleMultiplier=scale)
    doc["system"]["animatedSky"] = False
    lon, lat = np.degrees(spice.reclat(eye)[1:])
    sl, sb = np.degrees(spice.reclat(sun)[1:])
    stations[name] = {
        "utc": spice.et2utc(t, "ISOC", 3) + "Z",
        "etSec": t,
        "lon": lon % 360,
        "lat": lat,
        "roll": tilt,
        "sunLongitude": sl,
        "sunLatitude": sb,
        "sunDistanceKm": np.linalg.norm(sun_km),
        "distance": distance,
        "rangeKm": range_km,
        "fov": fov,
        "phase": phase,
        "diameter": diameter,
        "eye": eye.tolist(),
        "right": right.tolist(),
        "up": up.tolist(),
        "sun": sun.tolist(),
        "positionKmJ2000": (range_km * n).tolist(),
        "upJ2000": (matrix @ up).tolist(),
        "canvasPx": [w, h],
        "viewportPx": [w + 34, h + 34],
        "doc": doc,
        "link": encode(doc),
    }


add("focus-j2000", t=0)
add("tilted")
add("focus-spring", t=112 * 86400)
add("focus-2026", t=round(spice.str2et("2026-12-18T12:00:00"), 1))
add("standard", north=None)
add("thumbnail", diameter=150)
add("approach", diameter=1600)
add("enlarged", scale=800)
for key, angle, size, fov in [
    ("full", 0, 704, 50),
    ("quarter", 90, 704, 50),
    ("crescent", 135, 704, 50),
    ("thin", 155, 704, 30),
    ("hairline", 170, 280, 30),
    ("backlit", 177, 280, 30),
]:
    add(key, phase=angle, diameter=size, fov=fov, north=None)
for key, lon, lat in [
    ("seam", 180, 0),
    ("east", 90, 0),
    ("west", -90, 0),
    ("prime", 0, 0),
    ("north", -110, 86),
    ("south", -110, -86),
]:
    add(key, location=(lon, lat))
for key, delta in [("past", -3600), ("hour", 3600), ("six-hours", 21600)]:
    add(key, t=epoch + delta)
for key in ("tilted", "standard"):
    assert (
        np.linalg.norm(np.array(reference["cases"][key]["eye"]) - stations[key]["eye"])
        < 1e-7
    )
    assert (
        np.linalg.norm(np.array(reference["cases"][key]["up"]) - stations[key]["up"])
        < 1e-7
    )

record = {
    "frame": "IAU_VENUS",
    "eye": "unit vector from Venus to camera",
    "observer": "2",
    "physicalBody": "299",
    "lightSource": "10",
    "aberration": "NONE",
    "radiusKm": solid,
    "cloudDeckKm": deck,
    "distanceUnit": "cloud deck radii",
    "rollUnit": "degrees with projected north leaning right positive",
    "kernels": reference["kernels"],
    "stations": stations,
}
args.output.write_text(json.dumps(record, indent=2) + "\n")
