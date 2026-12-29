"""Check two verified production-build captures and the full-body preview."""

import argparse
import hashlib
import json
from pathlib import Path

import numpy as np
from PIL import Image

parser = argparse.ArgumentParser(description=__doc__)
parser.add_argument(
    "run", type=Path, help="Directory holding stations.json and capture folders"
)
parser.add_argument("benchmark", type=Path, help="Approved camera/tilted.png")
parser.add_argument("preview", type=Path, help="Folder containing sol-*.png")
args = parser.parse_args()
root = args.run
stations = json.loads((root / "stations.json").read_text())["stations"]


def read(group):
    return json.loads((root / group / "capture.json").read_text())


def img(p):
    return np.asarray(Image.open(p).convert("RGB"))


def metrics(a, b, mask=None):
    assert a.shape == b.shape
    if mask is not None:
        a, b = a[mask], b[mask]
    d = np.abs(a.astype("int16") - b)
    return {
        "pixels": d.size // 3,
        "changed": int(np.count_nonzero(d.max(axis=-1))),
        "meanAbs": float(d.mean()),
        "rms": float(np.sqrt(np.mean(d.astype(float) ** 2))),
        "p99": float(np.percentile(d, 99)),
        "max": int(d.max()),
    }


def checksum(p):
    return hashlib.sha256(p.read_bytes()).hexdigest()


first, final = read("baseline"), read("production")
proof = read("proof")
assert first["baseRevision"] == final["baseRevision"]
for group, data in [("baseline", first), ("production", final), ("proof", proof)]:
    assert data["complete"] and not data["errors"]
    for key, item in data["frames"].items():
        assert checksum(root / group / (key + ".png")) == item["sha256"]
        if item.get("cropSHA256"):
            assert (
                checksum(root / group / "crops" / (key + ".png")) == item["cropSHA256"]
            )
assert proof["hashes"] == final["hashes"]
preview = json.loads((args.preview / "web.json").read_text())
assert not preview["errors"]
for name, digest in preview["hashes"].items():
    assert digest == final["hashes"][name]["sha256"]
assert set(first["frames"]) == set(final["frames"])
report = {
    "base": first["baseRevision"],
    "gpu": final["hardware"]["gpu"],
    "browser": final["browser"],
    "protected": {},
    "viewerVsPreview": {},
}
for name, actual in final["frames"].items():
    if name.startswith("protected/"):
        prior = first["frames"][name]
        assert (
            actual["doc"] == prior["doc"] and not actual["doc"]["system"]["animatedSky"]
        )
        a, b = [
            img(root / group / (name + ".png")) for group in ("baseline", "production")
        ]
        report["protected"][name] = dict(
            identicalPNG=actual["sha256"] == prior["sha256"], **metrics(a, b)
        )

crop = root / "production/crops/sol"
y, x = np.ogrid[-399.5:400, -399.5:400]
for key, s in stations.items():
    name = "sol/" + key
    assert first["frames"][name]["doc"] == final["frames"][name]["doc"]
    a = img(crop / (key + ".png"))
    b = img(args.preview / ("sol-" + key + ".png"))
    assert (
        checksum(args.preview / ("sol-" + key + ".png"))
        == preview["frames"]["sol-" + key]["sha256"]
    )
    radius = 0.97 * s["diameter"] / 2
    mask = x * x + y * y < radius**2
    report["viewerVsPreview"][key] = dict(radiusPx=radius, **metrics(a, b, mask))
    lo = final["frames"][name]["textures"]
    assert all(t["path"].startswith("/static/textures/planets/venus/") for t in lo)
    assert len(lo) == (2 if key == "thumbnail" else 4), key
a = img(crop / "tilted.png")
mask = x * x + y * y < 340**2
report["benchmark"] = dict(radiusPx=340, **metrics(a, img(args.benchmark), mask))
report["scale800"] = dict(radiusPx=340, **metrics(a, img(crop / "enlarged.png"), mask))
report["opening"] = metrics(
    img(root / "baseline/opening.png"), img(root / "production/opening.png")
)
report["opening"]["note"] = (
    "Animated sky enabled. See protected/sol-EARTH for the frozen comparison."
)
report["interactions"] = {}
for key, path in [
    ("swaps", "proof/crops/swaps/refocused.png"),
    ("startupRetry", "proof/crops/failures/startup-retry.png"),
    ("detailRecovery", "proof/crops/failures/detail-recovered.png"),
    ("linkRestore", "proof/crops/scrub/restored.png"),
    ("stepRoundtrip", "proof/crops/scrub/roundtrip.png"),
]:
    report["interactions"][key] = metrics(a, img(root / path))
report["previewFallbackVsLowMemory"] = metrics(
    img(root / "proof/crops/failures/detail-unavailable.png"),
    img(root / "proof/crops/failures/low-memory.png"),
)
old = img(root / "proof/legacy/old-crescent.png")
yy, xx = np.ogrid[-479.5:480, -719.5:720]
report["oldPoseAliases"] = {
    alias: metrics(
        old, img(root / "proof/legacy" / (alias + ".png")), xx * xx + yy * yy < 142**2
    )
    for alias in ("2", "299", "VENUS")
}
assert "Venus" in proof["labels"]
(root / "comparison.json").write_text(json.dumps(report, indent=2) + "\n")
print(
    "Protected identical PNGs:",
    sum(v["identicalPNG"] for v in report["protected"].values()),
)
print("Benchmark", report["benchmark"], "800x", report["scale800"])
print("Preview mean absolute difference and maximum difference in 8-bit RGB")
for key, row in report["viewerVsPreview"].items():
    print(key, round(row["meanAbs"], 4), row["max"])
for group in ["protected", "interactions", "oldPoseAliases"]:
    assert not any(r["changed"] for r in report[group].values())
assert not report["previewFallbackVsLowMemory"]["changed"]
