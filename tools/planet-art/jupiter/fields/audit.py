"""Inspect high precision exported fields and nested registrations."""

import argparse
import json
import struct
import zlib
from pathlib import Path

import numpy as np
from PIL import Image
from scipy.ndimage import map_coordinates


def decode(file):
    with file.open("rb") as f:
        if f.read(8) != b"\x89PNG\r\n\x1a\n":
            raise ValueError(f"Invalid PNG signature in {file}")
        z = zlib.decompressobj()
        chunks = []
        while True:
            size, name = struct.unpack(">I4s", f.read(8))
            msg = f.read(size)
            if zlib.crc32(name + msg) != struct.unpack(">I", f.read(4))[0]:
                raise ValueError(f"Bad {name} checksum in {file}")
            if name == b"IHDR":
                w, h, b, c, *_ = struct.unpack(">IIBBBBB", msg)
                if (b, c) != (16, 2):
                    raise ValueError(f"Expected a 16-bit RGB master, got {file}")
            if name == b"IDAT":
                chunks.append(z.decompress(msg))
            if name == b"IEND":
                break
    a = np.frombuffer(b"".join(chunks), "u1").reshape(h, 6 * w + 1)
    if not (a[:, 0] == 1).all():
        raise ValueError(f"Expected the Sub filter on all rows in {file}")
    pixels = a[:, 1:].reshape(h, w, 6).cumsum(axis=1, dtype="u1").view(">u2")
    return pixels


def linear(a):
    return np.where(a < 0.04045, a / 12.92, ((a + 0.055) / 1.055) ** 2.4) * 1.2


def show(a):
    return np.clip(np.rint(a / 257), 0, 255).astype("u1")


def sample(plane, x, y):
    # Crops and projections of unlit field data. Keep high precision.
    return np.stack(
        [map_coordinates(b, [y, x], order=1, mode="grid-wrap") for b in plane.transpose(2, 0, 1)], axis=-1
    )


def maps(plane, review, label):
    h, w = plane.shape[:2]
    u, v = np.mgrid[-1:1:720j, -1:1:720j]
    panels = []
    for sense in [1, -1]:
        # Looking straight down on the appropriate pole.
        lon = np.arctan2(-u * sense, v)
        lat = (90 - np.hypot(u, v) * 17) * sense
        y = (90 - lat) * h / 180 - 0.5
        x = (lon + np.pi) * w / (2 * np.pi) - 0.5
        panels.append(show(sample(plane, x, np.clip(y, 0, h - 1))))
    Image.fromarray(np.concatenate(panels, 1)).save(review / ("poles-" + label + ".png"))
    for title, east, north in [
        ("western-seam", -180, -25),
        ("join", 60, -20),
        ("polar-join", -90, 70),
        ("oval", -171, -34),
        ("shadow", -65, 47),
    ]:
        x, y = round((east + 180) * w / 360), round((90 - north) * h / 180)
        crop = plane[y - 210 : y + 210, (np.arange(x - 420, x + 420) % w)]
        Image.fromarray(show(crop)).save(review / (title + "-" + label + ".png"))


def smoothness(a, lon):
    h, w = a.shape[:2]
    x = round((lon + 180) * w / 360) % w
    data = a[h // 8 : -h // 8, (np.arange(x - 48, x + 48) % w)].astype("f")
    grad = np.abs(np.diff(data, axis=1)).mean(axis=(0, 2))
    return {
        "ratio": float(grad[47] / np.median(grad)),
        "worstAdjacent": float(grad[45:50].max() / np.median(grad)),
    }


def overlap(parent, child, boundsA, boundsB, color):
    w, h, lon, lat, arc = boundsB
    W, H, Lon, Lat, Arc = boundsA
    # Integrate child over the parent footprint at sample centers. Compare
    # the wide and narrow plates in their common latitude/longitude frame.
    step = Arc / W
    east = np.arange(Lon + step * 0.5, Lon + Arc, step)
    north = np.arange(Lat - step * 0.5, Lat - step * H, -step)
    xs = np.where((east >= lon + step) & (east <= lon + arc - step))[0]
    ys = np.where((north <= lat - step) & (north >= lat - arc * h / w + step))[0]
    sub = parent[np.ix_(ys, xs)].astype("f") / 65535
    if color:
        sub = linear(sub)
    sampled = np.zeros_like(sub)
    cy, cx = np.meshgrid((lat - north[ys]) * w / arc - 0.5, (east[xs] - lon) * w / arc - 0.5, indexing="ij")
    for i in range(4):
        for j in range(4):
            x = cx + (i - 1.5) * step * w / arc / 4
            y = cy + (j - 1.5) * step * w / arc / 4
            pix = sample(child, x, y).astype("f") / 65535
            sampled += (linear(pix) if color else pix) / 16
    diff = sampled - sub
    return {
        "texels": sub.shape[0] * sub.shape[1],
        "rms": np.sqrt(np.mean(diff**2, axis=(0, 1))).tolist(),
        "bias": diff.mean(axis=(0, 1)).tolist(),
        "p99": np.percentile(abs(diff), 99, axis=(0, 1)).tolist(),
    }


def review(root, dst):
    dst.mkdir(parents=True, exist_ok=True)
    report = {}
    for label in ["color", "optics"]:
        record = report[label] = {}
        coarse = window = None
        for view in ["master", "regions/wake", "regions/hook"]:
            key = root / view
            pixels = decode(key / (label + ".png"))
            region = json.loads((key / "measurement.json").read_text())["window"]
            assert list(pixels.shape) == [region[1], region[0], 3]
            if coarse is None:
                record["seams"] = {str(lon): smoothness(pixels, lon) for lon in [-180.0, 0.0, 61.2, 57.1]}
                maps(pixels, dst, label)
            else:
                record[view] = overlap(coarse, pixels, window, region, label == "color")
                w = pixels.shape[1]
                cx = int(w * (53.8 - region[2]) / region[4])
                cy = int(w * (region[3] + 17.4) / region[4])
                Image.fromarray(show(pixels[cy - 228 : cy + 228, cx - 450 : cx + 450])).save(
                    dst / (view.split("/")[-1] + "-" + label + ".png")
                )
            coarse, window = pixels, region
        del coarse, pixels
    (dst / "quality.json").write_text(json.dumps(report, indent=2) + "\n")


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("root", type=Path)
    parser.add_argument("review", type=Path)
    opt = parser.parse_args()
    review(opt.root, opt.review)
