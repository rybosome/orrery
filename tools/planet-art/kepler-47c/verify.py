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
] + [p.name for p in sorted(first.glob("kepler-47c-*"))]:
    h = digest(first / name)
    assert h == digest(repeat / name), name
    print(h, name)
for name in [
    "study",
    "neutral",
    "desktop-daylight",
    "tips",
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
    ((70 + 16 * y) * 4096 / 180).astype(int), ((192 + 32 * x) * 8192 / 360).astype(int)
]
local = detail[j, i]
for axis in (x, y):
    for side in (1, -1):
        strip = (axis * side > 0.39) & (axis * side < 0.49)
        delta = abs(local[strip].astype(float) - global_values[strip]).mean(axis=0)
        print("join MAE", delta.round(3))
        assert delta.max() < 7
assert np.corrcoef(local[:, :, 3].flat, global_values[:, :, 3].flat)[0, 1] > 0.99


# Open passage, higher northern lip and the opposing taper of the two ends.
def sample(lon, lat):
    # Average a degree around each landmark so individual wisps at
    # the tip don't determine the handedness of an entire shelf.
    y, x = int((90 - lat) * 4096 / 180), int((180 + lon) * 8192 / 360)
    return raw[y - 11 : y + 12, x - 11 : x + 12].mean(axis=(0, 1))


assert sample(12, 20)[3] < 35 and sample(12, 20)[1] < 65
assert sample(12, 26)[5] > sample(12, 14)[5] > 50
assert sample(-13, 26)[3] > 120 and sample(-13, 14)[3] < 35
assert sample(25, 15)[3] - sample(25, 25)[3] > 35
# A continuous path through the overlap must remain exposed.
for line in [
    raw[int(70 * 4096 / 180), int(184 * 8192 / 360) : int(200 * 8192 / 360), 3],
    detail[1024, 1024:3072, 3],
]:
    print("maximum cover on the path", line.max())
    assert line.max() < 50
wrap = abs(raw[:, 0].astype(float) - raw[:, -1]).mean(axis=0)
poles = np.ptp(raw[[0, -1]], axis=1)
print("wrap MAE", wrap.round(3), "polar range", poles)
assert wrap.max() < 2 and poles.max() < 10
# Exact box filter for the linear fields in the shipping pair.
optics = image(first / "kepler-47c-2048-optics.png")
assert np.array_equal(
    optics, np.rint(raw[:, :, 3:].reshape(1024, 4, 2048, 4, 3).mean(axis=(1, 3)))
)
survey = image(first / "kepler-47c-crossing.png")
assert np.array_equal(
    survey,
    np.rint(detail[:, :, 3:].reshape(1024, 2, 2048, 2, 3).mean(axis=(1, 3))),
)
