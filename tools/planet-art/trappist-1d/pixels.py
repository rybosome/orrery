"""Compare decoded full precision RGB samples, excluding PNG metadata."""

import argparse
import hashlib
import json
from pathlib import Path
from subprocess import check_output

import numpy as np

cli = argparse.ArgumentParser(description=__doc__)
cli.add_argument("build", type=Path)
root = cli.parse_args().build
info = json.loads((root / "review/reopened.json").read_text())


def decode(file):
    data = check_output(
        ["ffmpeg", "-v", "error", "-i", str(file), "-pix_fmt", "rgb48le", "-f", "rawvideo", "-"]
    )
    return hashlib.sha256(data).hexdigest(), np.frombuffer(data, dtype="<u2").reshape(
        (info["height"], info["width"], 3)
    )


key1, first = decode(root / "blender/matched.png")
key2, second = decode(root / "review/reopened.png")
stats = {
    "format": "RGB48LE",
    "original_sha256": key1,
    "reopened_sha256": key2,
    "pixels_differing": int(np.any(first != second, axis=-1).sum()),
    "max_delta_16bit": int(np.max(np.abs(first.astype("i4") - second))),
}
report = json.dumps(stats, indent=2)
print(report)
(root / "review/pixels.json").write_text(report + "\n")
if key1 != key2:
    raise SystemExit("Reopened render differs. Check the output images and the Blender build.")
