"""Generate the Saturn masters, weather masks and runtime JPEGs in a new directory."""

import argparse
import json
import subprocess as sp
import sys
from pathlib import Path

import numpy as np
from cells import cells
from fetch import digest
from PIL import Image
from recover import recover

here = Path(__file__).resolve().parent
settings = json.loads((here / "controls.json").read_text())
W = settings["master"]


def pack(raw, name, n, w, path, q):
    # Average whole blocks in linear light for the web tiers.
    u = np.memmap(raw, dtype="<u2", shape=(n // 2, n, 3), mode="r")
    if w < 2 or w % 2 or n % w:
        raise ValueError("Choose an even target width that divides the master width")
    d = n // w
    dest = np.empty((w // 2, w, 3), dtype=np.uint8)
    lut = np.arange(65536, dtype="f") / 65535.0
    if name == "color":
        lut = np.where(lut < 0.04045, lut / 12.92, ((lut + 0.055) / 1.055) ** 2.4)
    for i in range(0, w // 2, 32):
        a = lut[u[d * i : d * (i + 32)]].reshape(-1, d, w, d, 3).mean((1, 3))
        if name == "color":
            a = np.where(a < 0.0031308, a * 12.92, 1.055 * a ** (1 / 2.4) - 0.055)
        dest[i : i + 32] = np.rint(255 * a).astype("u1")
    im = Image.fromarray(dest)
    if not q:
        return im.save(path, compress_level=3)
    im.save(path, quality=q, subsampling=0, optimize=True)


def bake(out, observations):
    if out.exists() and any(out.iterdir()):
        raise FileExistsError(f"Choose an empty output directory, found files in {out}")
    if sys.byteorder != "little":
        raise RuntimeError("The field generator reads little-endian float arrays.")
    if settings["approval"] != [118, 110, 54, 0, 88]:
        raise ValueError("The pigment law in weather.cpp expects the B2 sliders")
    recover(out, observations)
    cells(out, settings["seed"])
    controls = settings["clouds"]
    order = [
        "jetContrast",
        "vortexContrast",
        "polarContrast",
        "travel",
        "hexagonPhase",
        "hexagonDepth",
    ]
    src = out / "work"
    values = [settings["stratification"], settings["threads"], *(controls[k] for k in order)]
    (src / "controls.txt").write_text(" ".join(map(str, values)))
    (out / "master").mkdir()
    (out / "web").mkdir()
    exe = out / "work/field"
    sp.run(
        [
            "clang++",
            "-std=c++17",
            "-O3",
            "-pthread",
            "-ffp-contract=off",
            here / "weather.cpp",
            "-o",
            exe,
        ],
        check=True,
    )
    sp.run([exe, str(W), str(src) + "/"], check=True)
    items = {}
    for name in ["color", "optics"]:
        raw = out / f"work/{name}.raw"
        png = out / f"master/{name}.png"
        sp.run(
            [
                "ffmpeg",
                "-loglevel",
                "error",
                "-f",
                "rawvideo",
                "-pixel_format",
                "rgb48le",
                "-video_size",
                f"{W}x{W // 2}",
                "-i",
                raw,
                "-frames:v",
                "1",
                "-pix_fmt",
                "rgb48be",
                "-pred",
                "mixed",
                "-compression_level",
                "3",
                "-y",
                png,
            ],
            check=True,
        )
        items[str(png.relative_to(out))] = {
            "bytes": png.stat().st_size,
            "sha256": digest(png),
            "decodedLE": digest(raw),
        }
        for tier, parameters in settings["pack"].items():
            w, quality = parameters[name]
            folder = out / "web" / tier
            folder.mkdir(exist_ok=True)
            path = folder / f"{name}.jpg"
            pack(raw, name, W, w, path, quality)
            items[str(path.relative_to(out))] = {
                "bytes": path.stat().st_size,
                "sha256": digest(path),
            }
        print(name, flush=True)
    (out / "outputs.json").write_text(json.dumps(items, indent=2) + "\n")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("output", type=Path)
    parser.add_argument("--observations", type=Path, required=True)
    args = parser.parse_args()
    bake(args.output.resolve(), args.observations.resolve())
