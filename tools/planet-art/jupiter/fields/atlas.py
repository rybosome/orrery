"""Combine the two RGB16 regional color fields in one WebGL texture."""

import hashlib
import json
import sys
from pathlib import Path

import numpy as np
from PIL import Image

import audit


def rgb(data):
    a = audit.linear(data.astype("f") / 65535)
    a = a.reshape(1024, 2, 2048, 2, 3).mean(axis=(1, 3)) / 1.2
    return np.rint(255 * np.where(a <= 0.0031308, 12.92 * a, 1.055 * a ** (1 / 2.4) - 0.055)).astype("u1")


def digest(path):
    with path.open("rb") as f:
        return hashlib.file_digest(f, "sha256").hexdigest()


def pack(root):
    atlas = np.empty((2048, 2048, 3), "u1")
    regions = root / "regions"
    record = {}
    for i, key in enumerate(["wake", "hook"]):
        path = regions / key / "color.png"
        data = audit.decode(path)
        assert data.shape == (2048, 4096, 3)
        atlas[i * 1024 : (i + 1) * 1024] = rgb(data)
        record[key] = {
            "input": digest(path),
            "row": i * 1024,
            "window": json.loads((path.parent / "measurement.json").read_text())["window"],
        }
    dst = regions / "wake.jpg"
    Image.fromarray(atlas).save(dst, quality=96, subsampling=0, optimize=True)
    arr = np.asarray(Image.open(dst))
    err = np.abs(arr.astype("f") - atlas)
    record["atlas"] = {
        "sha256": digest(dst),
        "bytes": dst.stat().st_size,
        "width": 2048,
        "height": 2048,
        "encoding": "sRGB, multiply 1.2 after decoding",
        "quality": 96,
        "components": "4:4:4",
        "rms": float(np.sqrt(np.mean(err * err))),
        "p95": float(np.quantile(err, 0.95)),
    }
    (regions / "atlas.json").write_text(json.dumps(record, indent=2) + "\n")
    print(record["atlas"])


if __name__ == "__main__":
    pack(Path(sys.argv[1]))
