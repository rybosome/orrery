"""Construct an annotated locator sheet from the north-up maps and actual camera table."""

import argparse
from pathlib import Path

import numpy as np
import tifffile
from PIL import Image, ImageDraw

from sheets import face, name, read_json


def coordinates(lon, lat):
    def format_axis(value, signs):
        suffix = signs[value > 0] if value and abs(value) < 180 else ""
        return f"{abs(value):g}°{suffix}"

    return format_axis(lon, "WE") + "   " + format_axis(lat, "SN")


def stations(cameras):
    """One tag per geographic area. The two survey centers take priority."""
    table = cameras.get("stations", {})
    used = []
    for key in ["junction", "crest", "far", "seam", *list(table)]:
        s = table.get(key)
        if not s or key != "far" and not s.get("width_km"):
            continue
        loc = (float(s["east"]) + 90) % 360 - 180, float(s["lat"])
        # Cluster almost coincident cameras into one label.
        if any(np.hypot(((a - loc[0] + 180) % 360) - 180, b - loc[1]) < 9 for a, b in used):
            continue
        yield key, loc
        used.append(loc)
        if len(used) == 5:
            break


def colorize(values, steps, colors):
    return Image.fromarray(
        np.stack([np.interp(values, steps, c) for c in zip(*colors)], axis=-1).astype("u1")
    )


def build(root):
    here = root / "maps"
    out = root / "review"
    out.mkdir(exist_ok=True)
    if not (here / "albedo.png").is_file() or not any(
        (here / p).is_file() for p in ("elevation-km.tif", "height.png")
    ):
        return
    cfg = read_json(root / "blender/cameras.json")
    title, muted, gold, dark = "#f4f0e7", "#b8b6b0", "#dab485", "#101113"
    width = 2160
    board = Image.new("RGB", (2320, 2200), dark)
    draw = ImageDraw.Draw(board)

    def label(x, y, text, size=26, color=title, anchor="lm", strong=False):
        draw.text((x, y), text, fill=color, font=face(size, strong), anchor=anchor)

    def head(y):
        draw.line((80, y, 2240, y), fill="#48443d", width=2)

    def field(key, w):
        with Image.open(here / (key + ".png")) as im:
            return im.resize((w, w // 2), Image.Resampling.BOX)

    with Image.open(here / "albedo.png") as image:
        w, h = image.size
        if w != 2 * h:
            raise ValueError("The global albedo should be north-up, in 2:1 format.")
    label(80, 63, "ORRERY      /      TRAPPIST-1 c      /      THE CROSSING", 25, gold)
    label(2240, 63, "SYNTHETIC SURFACE     ·     NORTH UP", 23, muted, "rm")
    head(112)
    label(80, 171, "Basins and broken ridges", 46)
    label(
        2240,
        173,
        f"Unlit rock color    /    {w:,} × {h:,}    /    East-positive longitude",
        26,
        muted,
        "rm",
    )
    x0, y0 = 80, 247
    board.paste(field("albedo", width), (x0, y0))
    for lon in range(-180, 181, 30):
        x = x0 + (lon + 180) * 6
        label(x, y0 - 25, coordinates(lon, 0).split()[0], 21, muted, "mm")
        draw.line((x, y0, x, y0 + 12), fill=title, width=2)
    for lat in [-60, -30, 0, 30, 60]:
        y = y0 + (90 - lat) * 6
        label(x0 - 12, y, coordinates(0, lat).split()[1], 21, muted, "rm")
        draw.line((x0, y, x0 + 13, y), fill=title, width=2)
    offsets = [(94, 83), (-88, -84), (80, -100), (75, 88), (-87, 55)]
    for i, (key, (lon, lat)) in enumerate(stations(cfg)):
        x = x0 + (lon + 180) * 6
        y = y0 + (90 - lat) * 6
        dx, dy = offsets[i]
        xx, yy = np.clip(x + dx, x0 + 48, x0 + width - 48), np.clip(y + dy, y0 + 48, y0 + width / 2 - 48)
        draw.line((x, y, xx, yy), fill=dark, width=5)
        draw.line((x, y, xx, yy), fill=title, width=2)
        draw.ellipse((x - 6, y - 6, x + 6, y + 6), fill=title, outline=dark, width=2)
        draw.ellipse((xx - 25, yy - 25, xx + 25, yy + 25), fill=dark, outline=title, width=2)
        label(xx, yy, str(i + 1), 24, title, "mm", True)
        px = 80 + i * 435
        label(px, 1380, f"0{i + 1}    {name(key)}", 30)
        label(px, 1427, coordinates(lon, lat), 24, muted)
    head(1485)

    # Reduce a physical elevation field using the actual source dimensions.
    # tifffile.memmap avoids a 512 MiB copy at 16K.
    dx = float(cfg.get("radius_km", 6995))
    label(80, 1542, f"Height relative to a {dx:,.0f} km sphere", 32)
    if (here / "elevation-km.tif").is_file():
        arr = tifffile.memmap(here / "elevation-km.tif", mode="r")
        if arr.shape[0] % 512 or arr.shape[1] % 1024:
            data = np.asarray(Image.fromarray(arr).resize((1024, 512), Image.Resampling.BOX))
        else:
            data = arr.reshape(512, arr.shape[0] // 512, 1024, arr.shape[1] // 1024).mean(axis=(1, 3))
    else:
        meta = read_json(here / "bake.json")
        low, high = meta.get("height_range_km", [-20, 20])
        data = np.asarray(field("height", 1024), dtype="f") * ((high - low) / 65535.0) + low
    scale = max(1, int(np.ceil(np.max(np.abs(data)))))
    table = [(29, 37, 60), (41, 90, 122), (87, 138, 151), (169, 160, 131), (215, 163, 102), (255, 239, 215)]
    stops = np.array([-1, -0.45, -0.1, 0.13, 0.5, 1]) * scale
    board.paste(colorize(data, stops, table), (80, 1586))
    bar = np.broadcast_to(np.linspace(-scale, scale, 1024), (12, 1024))
    board.paste(colorize(bar, stops, table), (80, 2119))
    for i, value in enumerate(np.linspace(-scale, scale, 5)):
        anchor = "lm" if i == 0 else "rm" if i == 4 else "mm"
        caption = f"{value:+g} km" if value else "0"
        label(80 + 256 * i, 2161, caption, 21, muted, anchor)

    if (here / "mantle.png").is_file() and (here / "thrust.png").is_file():
        label(1192, 1542, "Surface cover and fault belts", 32)
        mantle = np.asarray(field("mantle", 1024), dtype="f")[:, :, None] / 255
        thrust = np.asarray(field("thrust", 1024), dtype="f")[:, :, None] / 255
        keys = [
            ("Exposed crust", (78, 95, 112)),
            ("Pale mantle", (231, 218, 189)),
            ("Thrusts", (238, 132, 77)),
        ]
        base = (1 - mantle) * np.array(keys[0][1]) + mantle * np.array(keys[1][1])
        merged = (1 - thrust) * base + thrust * np.array(keys[2][1])
        board.paste(Image.fromarray(merged.astype("u1")), (1192, 1586))
        for i, (key, c) in enumerate(keys):
            left = 1192 + i * 350
            draw.rectangle((left, 2119, left + 322, 2130), fill=c)
            label(left, 2161, key, 21, muted)
    elif (here / "roughness.png").is_file():
        label(1192, 1542, "Roughness", 32)
        board.paste(field("roughness", 1024), (1192, 1586))
        label(1192, 2161, "The lightest pixels are the roughest.", 21, muted)
    board.save(out / "atlas.png", compress_level=3)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("root", type=Path)
    build(parser.parse_args().root.resolve())
