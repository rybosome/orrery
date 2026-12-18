"""Combine unchanged channels from two tested encodings."""

import json
import shutil
import sys
from pathlib import Path

root = Path(sys.argv[1])
dst = root / "mixed"
dst.mkdir(exist_ok=True)


def load(name):
    return json.loads((root / name / "material.json").read_text())


meta = load("4k")
small = {p["file"]: p for p in load("2k")["maps"]}
for i, item in enumerate(meta["maps"]):
    name = item["file"]
    reduce = name in ("roughness.png", "low-normal.jpg")
    shutil.copyfile(root / ("2k" if reduce else "4k") / name, dst / name)
    if reduce:
        meta["maps"][i] = small[name]
for k, r in [("transfer", "bytes"), ("gpu_rgba_mips", "gpu_rgba_mips")]:
    meta[k] = sum(m[r] for m in meta["maps"])
(dst / "material.json").write_text(json.dumps(meta, indent=2) + "\n")
print(dst, meta["transfer"], meta["gpu_rgba_mips"])
