"""Build a registered master and a packed angular transmission pyramid."""

import json
from argparse import ArgumentParser
from pathlib import Path

import numpy as np
from PIL import Image

import ansa
import material
import pack
import photometry
import precision
import probe
import through
from basis import REGIONS, X
from fetch import SOURCES, check, digest


def down(field, width):
    # Exact piecewise constant 1 km cells. Integrate before quantization.
    edge = np.linspace(0, len(field), width + 1)
    whole = np.floor(edge).astype(int).clip(max=len(field) - 1)
    prefix = np.vstack([np.zeros((1, field.shape[1])), field.cumsum(axis=0)])
    return np.diff(prefix[whole] + (edge - whole)[:, None] * field[whole], axis=0) * (
        width / len(field)
    )


def pyramid(depth, scatter, width=8192):
    levels = width.bit_length()
    assert width == 1 << (levels - 1)
    atlas = np.zeros((levels * 34, width, 3), dtype=np.uint8)
    mu = (np.arange(32) / 31) ** 4
    u = np.minimum(600.0, depth[:, None] / np.maximum(mu, 1e-16))
    T = np.exp(-u)
    # Angular limits at normal, grazing and empty radii are exact at knots.
    payload = np.column_stack(
        [T, T * u * np.e, scatter, T[:, -1], (REGIONS > 4), depth / 10]
    )
    for level in range(levels):
        w = width >> level
        z = down(payload, w)
        t = z[:, :32].T
        R = np.rint(t * 255)
        B = 128 + np.rint((t * 255 - R) * 254)
        G = np.rint(z[:, 32:64].T * 255)
        rows = atlas[34 * level : 34 * level + 34, :w]
        rows[:32] = np.stack([R, G, B], axis=2).clip(0, 255)
        rows[32] = np.rint(z[:, 64:67] * 255).clip(0, 255)
        rows[33] = np.rint(z[:, 67:] * 255).clip(0, 255)
    return atlas


def bake(inputs, out):
    if not __debug__:
        raise RuntimeError("Run with assertions enabled for the optical checks.")
    for name in SOURCES:
        check(inputs / name)
    out.mkdir(parents=True, exist_ok=False)
    ansa.extract(inputs, out)

    master = out / "master"
    web = out / "web"
    master.mkdir(parents=True, exist_ok=True)
    web.mkdir(parents=True, exist_ok=True)
    depth, checks, src = material.recover(inputs)
    scatter, data, fields = material.appearance(depth, inputs, out / "ansa.csv")
    np.savez_compressed(master / "masks.npz", **src, **fields)
    assert np.all((depth >= 0) & (depth < 10)) and np.isfinite(scatter).all()
    np.savez_compressed(
        master / "fields.npz", km=X, tau=depth, scatter=scatter, region=REGIONS
    )
    atlas = pyramid(depth, scatter)
    Image.fromarray(atlas).save(web / "rings.png", compress_level=9)
    data.update(
        checks=checks,
        encodedRange=[float(scatter.min()), float(scatter.max())],
        clamped=int((scatter > 1).sum()),
        textureBytes=(web / "rings.png").stat().st_size,
        files={
            str(f.relative_to(out)): digest(f)
            for f in (master / "fields.npz", master / "masks.npz", web / "rings.png")
        },
    )
    (out / "report.json").write_text(json.dumps(data, indent=2) + "\n")
    print({k: v for k, v in data.items() if k != "checks"}, checks["F"])

    pack.bake(out, out / "compact")
    precision.validate(out, out, 4)
    (out / "through.json").write_text(
        json.dumps(through.validate(out, 4), indent=2) + "\n"
    )

    photometry.compare(inputs, out)
    probe.export(out)


if __name__ == "__main__":
    p = ArgumentParser(description=__doc__)
    p.add_argument("output", type=Path)
    p.add_argument("--observations", required=True, type=Path)
    args = p.parse_args()
    bake(args.observations, args.output)
