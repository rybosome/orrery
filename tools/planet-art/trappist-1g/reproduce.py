"""Independent rebuild in a fresh directory, then byte and decoded sample checks."""

import hashlib
import json
import os
import subprocess
import sys
import tempfile
from pathlib import Path

from PIL import Image

Image.MAX_IMAGE_PIXELS = 2**30


def fingerprint(f):
    with f.open("rb") as fp:
        binary = hashlib.file_digest(fp, "sha256").hexdigest()
    a = {"sha256": binary, "bytes": f.stat().st_size}
    if f.suffix in [".png", ".jpg"]:
        with Image.open(f) as im:
            digest = hashlib.sha256()
            for y in range(0, im.height, 128):
                digest.update(im.crop((0, y, im.width, min(y + 128, im.height))).tobytes())
            a.update(decoded=digest.hexdigest(), mode=im.mode, size=im.size)
    return a


def inventory(d):
    return {
        str(f.relative_to(d)): fingerprint(f)
        for f in sorted(d.rglob("*"))
        if f.is_file() and f.suffix in [".png", ".jpg", ".bin", ".txt", ".json"]
    }


def compare(d1, d2, retired=None):
    a = inventory(d1)
    b = inventory(d2)
    if retired:
        b.update(retired)
    assert len(a) == 40 and set(a) == set(b), (len(a), set(a) ^ set(b))
    pixels = [key for key in a if "decoded" in a[key]]
    assert len(pixels) == 30
    mismatch = [key for key in a if a[key] != b[key]]
    report = {"files": len(a), "decoded_images": len(pixels), "different": mismatch, "release": a}
    print(json.dumps(report, indent=2), flush=True)
    if mismatch:
        raise ValueError(mismatch)


if __name__ == "__main__":
    here = Path(__file__).resolve().parent
    master = Path(sys.argv[1]).resolve()
    if len(sys.argv) > 2:
        compare(master, Path(sys.argv[2]))
    else:
        with tempfile.TemporaryDirectory(prefix="g-rebuild-") as d:
            dest = Path(d) / "independent"
            import contextlib
            from types import SimpleNamespace

            from bake import build

            retired = {}

            def remember(folder):
                # Restrict retirement to one scratch field created under this TemporaryDirectory.
                raw = folder / "field.bin"
                retired[str(raw.relative_to(dest))] = fingerprint(raw)
                raw.unlink()

            job = SimpleNamespace(
                root=dest,
                pack=False,
                threads=int(os.environ.get("THREADS", 6)),
                sizes=(12288, 4096, 5120),
                samples=4,
                controls=None,
            )
            with contextlib.redirect_stdout(sys.stderr):
                build(job, after_chart=remember)
            subprocess.run(
                [sys.executable, "-B", str(here / "runtime.py"), str(dest)], stdout=sys.stderr, check=True
            )
            compare(master, dest, retired)
