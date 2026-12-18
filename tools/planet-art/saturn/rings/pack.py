"""Lossless repacking and radial resolution tests. Uses original atlas bytes."""

import hashlib
import json

import numpy as np
from PIL import Image

STRIDE = 34


def encode(atlas, W):
    L = atlas.shape[1].bit_length() - W.bit_length()
    assert W == 1 << (W.bit_length() - 1)
    tiles = np.zeros((STRIDE * 2, W, 3), dtype="uint8")
    for k in range(W.bit_length()):
        n = W >> k
        y = STRIDE if k else 0
        x = W - 2 * n if k else 0
        src = atlas[(k + L) * STRIDE : (k + L + 1) * STRIDE, :n]
        tiles[y : y + STRIDE, x : x + n] = src
    return tiles


def verify(a, atlas):
    W = a.shape[1]
    for k in range(W.bit_length()):
        n = W >> k
        x = 0 if k == 0 else W - 2 * n
        y = 0 if k == 0 else STRIDE
        j = int(np.log2(atlas.shape[1] / n))
        assert np.array_equal(
            a[y : y + STRIDE, x : x + n], atlas[STRIDE * j : STRIDE * (j + 1), :n]
        )


def bake(source, out):
    atlas = np.asarray(Image.open(source / "web/rings.png"))
    assert atlas.shape == (476, 8192, 3)
    out.mkdir(parents=True, exist_ok=True)
    report = {}
    for W in (128, 256, 512, 1024, 2048, 4096, 8192):
        packed = encode(atlas, W)
        path = out / f"{W}.png"
        Image.fromarray(packed).save(path, compress_level=9)
        with Image.open(path) as image:
            decoded = np.asarray(image.convert("RGBA"))
        verify(decoded[:, :, :3], atlas)
        report[W] = {
            "sha256": hashlib.sha256(path.read_bytes()).hexdigest(),
            "bytes": path.stat().st_size,
            "GPURgba8": decoded.nbytes,
            "sampleKm": 75000 / W,
        }
        print(W, report[W]["bytes"], decoded.nbytes)
    (out / "manifest.json").write_text(json.dumps(report, indent=2) + "\n")
