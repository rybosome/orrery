"""Check two fresh builds including Cycles renders reopened from the packed project."""

from hashlib import sha256
from pathlib import Path
import sys
import numpy as np
from PIL import Image

first, repeat = map(Path, sys.argv[1:3])


def digest(path):
    return sha256(path.read_bytes()).hexdigest()


def image(path):
    return np.asarray(Image.open(path))


for name in [
    "master.raw",
    "survey.raw",
    "color.png",
    "optics.png",
    "inset-color.png",
    "inset-optics.png",
] + [p.name for p in sorted(first.glob("kepler-47d-*"))]:
    h = digest(first / name)
    assert h == digest(repeat / name), name
    print(h, name)
for name in [
    "study",
    "neutral",
    "desktop-daylight",
    "junction",
    "along",
    "along-triple",
]:
    pixels = image(first / (name + ".png"))
    assert np.array_equal(pixels, image(repeat / (name + ".png"))), name
    print(name, sha256(pixels.tobytes()).hexdigest())
raw = np.memmap(first / "master.raw", dtype="u1", mode="r", shape=(4096, 8192, 6))
detail = np.memmap(first / "survey.raw", dtype="u1", mode="r", shape=(2048, 4096, 6))
for fields, prefix in [(raw, ""), (detail, "inset-")]:
    for offset, name in [(0, "color"), (3, "optics")]:
        assert np.array_equal(
            image(first / f"{prefix}{name}.png"), fields[:, :, offset : offset + 3]
        )
# Compare corresponding ground points across both grids, including both
# sides of the blend strip. A direction or registration error breaks correlation.
j, i = np.mgrid[1:2048:5, 1:4096:5]
x = (i + 0.5) / 4096 - 0.5
y = (j + 0.5) / 2048 - 0.5
global_values = raw[
    ((104 + 16 * y) * 4096 / 180).astype(int), ((194 + 32 * x) * 8192 / 360).astype(int)
]
local = detail[j, i]
for axis in (x, y):
    for side in (1, -1):
        strip = (axis * side > 0.39) & (axis * side < 0.49)
        delta = abs(local[strip].astype(float) - global_values[strip]).mean(axis=0)
        print("join MAE", delta.round(3))
        assert delta.max() < 7
assert np.corrcoef(local[:, :, 3].flat, global_values[:, :, 3].flat)[0, 1] > 0.99


# Open northern cap, long outer lane and the crown at the inner junction.
def sample(lon, lat):
    return raw[int((90 - lat) * 4096 / 180), int((180 + lon) * 8192 / 360)]


assert sample(0, 23)[3] < 35 and sample(0, 16)[3] > 150
assert sample(34, -6)[3] < 65 and sample(39, -2)[3] > 205
assert sample(14, -15)[5] > 100 and sample(-11, -15)[3] < 45
wrap = abs(raw[:, 0].astype(float) - raw[:, -1]).mean(axis=0)
poles = np.ptp(raw[[0, -1]], axis=1)
print("wrap MAE", wrap.round(3), "polar range", poles)
assert wrap.max() < 2 and poles.max() < 10
# Exact box filter for the linear fields in the shipping pair.
optics = image(first / "kepler-47d-2048-optics.png")
assert np.array_equal(
    optics, np.rint(raw[:, :, 3:].reshape(1024, 4, 2048, 4, 3).mean(axis=(1, 3)))
)
survey = image(first / "kepler-47d-crossing.png")
assert np.array_equal(
    survey,
    np.rint(detail[:, :, 3:].reshape(1024, 2, 2048, 2, 3).mean(axis=(1, 3))),
)
