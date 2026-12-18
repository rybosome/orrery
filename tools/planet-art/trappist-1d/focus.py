"""Verify app-focus resolution differences without resampling or color correction."""
import json
import sys
from pathlib import Path

import numpy as np
from PIL import Image

build = Path(sys.argv[1])
report = json.loads((Path(__file__).with_name("focus-boxes.json")).read_text())
left, right = [np.asarray(Image.open(build / path / "focus.png").convert("RGB"), dtype=np.int16)
               for path in ("scene", "scene-6k")]
h, w, _ = left.shape
assert (w, h) == (1280, 900) and left.shape == right.shape
ys, xs = np.ogrid[:h, :w]
d = np.abs(left-right).astype(float)
for box in report["masks"].values():
    good = (xs+.5-box["cx"])**2 + (ys+.5-box["cy"])**2 <= box["r"]**2
    q = d[good]
    p = np.percentile(q, [50, 95, 99])
    box.update(pixels=len(q), mae=float(q.mean()), rmse=float(np.sqrt((q*q).mean())),
               p50=int(p[0]), p95=int(p[1]), p99=int(p[2]), max=int(q.max()))
path = build / "scene-6k/focus-comparison.json"
if path.exists():
    saved = json.loads(path.read_text())
    for name, values in report["masks"].items():
        for label, result in values.items():
            assert np.isclose(saved["masks"][name][label], result), (name, label, result)
    print("All scene comparison measurements agree.")
else:
    path.write_text(json.dumps(report, indent=2)+"\n")
