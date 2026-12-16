"""A locator plate from the same numeric fields that drive displacement and material."""

import argparse
from pathlib import Path

import numpy as np
import tifffile
from PIL import Image, ImageDraw

from sheets import face

p = argparse.ArgumentParser(description=__doc__)
p.add_argument("build", type=Path)
root = p.parse_args().build
maps = root / "maps"
w = 2160
bg = "#111214"
white = "#f2ede6"
soft = "#b5b3b0"
rust = "#e0b081"
sheet = Image.new("RGB", (2320, 2180), bg)
d = ImageDraw.Draw(sheet)


def label(x, y, s, size=27, color=white, anchor="lm"):
    d.text((x, y), s, fill=color, font=face(size), anchor=anchor)


def rule(y):
    d.line((80, y, 2240, y), fill="#444243", width=2)


def field(key, width):
    with Image.open(maps / (key + ".png")) as img:
        return img.resize((width, width // 2), Image.Resampling.BOX)


def rgb(a, knots, colors):
    return Image.fromarray(
        np.stack([np.interp(a, knots, c) for c in zip(*colors)], axis=2).astype("uint8")
    )


label(80, 64, "TRAPPIST-1 b     /     THE DROWNED RING", 25, rust)
label(2240, 64, "SIMULATED GEOGRAPHY     •     NORTH UP", 23, soft, "rm")
rule(111)
label(80, 172, "Exposed crust and lava plains", 47)
label(2240, 176, "Unlit rock color     /     2:1 equirectangular projection", 26, soft, "rm")
x0, y0 = 80, 242
sheet.paste(field("albedo", w), (x0, y0))
for lon in range(-180, 181, 45):
    x = x0 + (lon + 180) * 6
    label(
        x, y0 - 26, str(abs(lon)) + "°" + (" W" if lon < 0 else " E" if lon > 0 else ""), 21, soft, "mm"
    )
    d.line((x, y0, x, y0 + 12), fill=white, width=2)
for lat in [-60, -30, 0, 30, 60]:
    y = y0 + (90 - lat) * 6
    label(x0 - 12, y, ("+" if lat > 0 else "") + str(lat) + "°", 21, soft, "rm")
    d.line((x0, y, x0 + 13, y), fill=white, width=2)
stations = [
    (-97, 13, "Breach", -101, -40),
    (-57.7, 15.7, "Crest", 70, -100),
    (-67, -18, "Uplands", 95, 61),
    (-85.7, -36, "Rays", -62, 75),
    (76, 22, "Vents", 82, -63),
]
for i, (lon, lat, title, dx, dy) in enumerate(stations, 1):
    x, y = x0 + (180 + lon) * 6, y0 + (90 - lat) * 6
    xc, yc = x + dx, y + dy
    d.line((x, y, xc, yc), fill=white, width=2)
    d.ellipse((x - 5, y - 5, x + 5, y + 5), fill=white)
    d.ellipse((xc - 23, yc - 23, xc + 23, yc + 23), fill=white)
    label(xc, yc, str(i), 27, bg, "mm")
    col = 80 + (i - 1) * 438
    label(col, 1372, f"0{i}    {title}", 32)
    label(
        col,
        1419,
        f"{abs(lon):g}° {'E' if lon > 0 else 'W'}    {abs(lat):g}° {'N' if lat > 0 else 'S'}",
        25,
        soft,
    )
rule(1470)
label(80, 1527, "Elevation above the reference sphere", 33)
label(1192, 1527, "Order of resurfacing", 33)
height = tifffile.memmap(maps / "elevation-km.tif", mode="r")
h = height.reshape(512, 16, 1024, 16).mean(axis=(1, 3))
colors = [(23, 26, 48), (37, 69, 103), (75, 141, 157), (171, 154, 117), (219, 168, 108), (249, 236, 218)]


def heightmap(d):
    return rgb(d, [-8, -3, -0.5, 1.3, 3.5, 8], colors)


sheet.paste(heightmap(h), (80, 1572))
sheet.paste(heightmap(np.broadcast_to(np.linspace(-8, 8, 1024), (12, 1024))), (80, 2101))
for i, v in enumerate(["−8 km", "−4", "0", "+4", "+8 km"]):
    label(80 + 256 * i, 2142, v, 21, soft, "lm" if i == 0 else "rm" if i == 4 else "mm")
old = np.array(field("crust", 1024), float) / 255.0
order = np.array(field("flow-age", 1024), float) / 255.0
order = order / np.maximum(0.01, 1 - old)


def layers(d):
    return rgb(d, [0, 0.3, 0.67, 1], [(41, 49, 78), (51, 92, 127), (56, 149, 154), (171, 221, 197)])


rock = (131, 93, 69)
geo = np.asarray(layers(order)) * (1 - old[:, :, None]) + old[:, :, None] * np.array(rock)
sheet.paste(Image.fromarray(geo.astype("uint8")), (1192, 1572))
d.rectangle((1192, 2101, 1414, 2112), fill=rock)
label(1192, 2142, "Surviving crust", 21, soft)
sheet.paste(layers(np.broadcast_to(np.linspace(0, 1, 764), (12, 764))), (1452, 2101))
label(1452, 2142, "Earlier deposits", 21, soft)
label(2216, 2142, "Later deposits", 21, soft, "rm")
sheet.save(root / "review/atlas.png")
