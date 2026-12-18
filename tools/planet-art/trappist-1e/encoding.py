"""Verify coverage and active atmospheric codes on the actual shipping group."""

import json
import math
import sys
from pathlib import Path

import numpy as np
from PIL import Image

root = Path(sys.argv[1])
results = {}
for key in ["high", "low", "strait-high", "strait-low"]:
    local = key.startswith("strait")
    name = key.split("-")[-1]
    path = root / "sky" / ("strait" if local else "") / (name + ".png")
    with Image.open(root / "web/mixed" / (key + ".png")) as dest, Image.open(path) as master:
        w, h = master.size
        if local:
            ref = master.resize(dest.size, Image.Resampling.LANCZOS)
        else:
            pad = math.ceil(4 * w / dest.width)
            strip = Image.new("RGB", (w + 2 * pad, h))
            for section, x in [
                (master, pad),
                (master.crop((w - pad, 0, w, h)), 0),
                (master.crop((0, 0, pad, h)), pad + w),
            ]:
                strip.paste(section, (x, 0))
            ref = strip.resize(dest.size, Image.Resampling.LANCZOS, box=(pad, 0, pad + w, h))
            del strip
        a = np.asarray(ref)
        b = np.asarray(dest)
        visible = a[:, :, 0] > 0
        err = np.abs(a.astype("i2") - b)
        results[key] = dict(
            active=int(visible.sum()),
            coverage_mismatches=int((err[:, :, 0] != 0).sum()),
            active_max_codes=err[visible].max(axis=0).tolist(),
            active_mae=err[visible].mean(axis=0).tolist(),
            cleared=int((~visible).sum()),
        )
        assert not results[key]["coverage_mismatches"] and err[visible].max() <= 1
        assert not b[~visible].any()
print(json.dumps(results, indent=2))
