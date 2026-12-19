"""Package the raw spherical fields into lossless masters and review levels."""

from pathlib import Path
from hashlib import sha256
import sys
import numpy as np
from PIL import Image

root = Path(sys.argv[1])
raw = np.memmap(root / "master.raw", dtype="u1", mode="r", shape=(4096, 8192, 6))
# Exact area averages in linear light. Store coverage, brightness and
# warmth as independent scalars. Never run the data through an sRGB curve.
v = np.arange(256, dtype="f4") / 255
rgb = np.where(v <= 0.04045, v / 12.92, ((v + 0.055) / 1.055) ** 2.4)

for name, channel in [("color", 0), ("optics", 3)]:
    master = raw[:, :, channel : channel + 3]
    Image.fromarray(master).save(root / f"{name}.png", compress_level=2)
    for size in [4096, 2048]:
        step = 8192 // size
        field = np.empty((size // 2, size, 3), dtype="u1")
        for r in range(0, size // 2, 64):
            block = master[r * step : (r + 64) * step].reshape(64, step, size, step, 3)
            if name == "color":
                c = rgb[block].mean(axis=(1, 3))
                avg = 255 * np.where(
                    c <= 0.0031308, c * 12.92, 1.055 * c ** (1 / 2.4) - 0.055
                )
            else:
                avg = block.mean(axis=(1, 3))
            field[r : r + 64] = np.rint(avg).astype("u1")
        out = root / f"kepler-47b-{size}-{name}"
        if name == "color":
            Image.fromarray(field).save(
                out.with_suffix(".jpg"), quality=94, subsampling=0, optimize=True
            )
        else:
            Image.fromarray(field).save(out.with_suffix(".png"), compress_level=8)
# Survey covers 6 W to 26 E, 8 S to 8 N. The small runtime inset
# stores just coverage, brightness and the lower deck's scalar pigment.
detail = np.memmap(root / "survey.raw", dtype="u1", mode="r", shape=(2048, 4096, 6))
for name, offset in [("color", 0), ("optics", 3)]:
    Image.fromarray(detail[:, :, offset : offset + 3]).save(
        root / f"inset-{name}.png", compress_level=2
    )
scalar = np.clip((detail[:, :, 0].astype("f4") - 17) * (255 / 71), 0, 255)
survey = np.stack([detail[:, :, 3], detail[:, :, 4], scalar], axis=2)
inset = survey.reshape(1024, 2, 2048, 2, 3).mean(axis=(1, 3))
Image.fromarray(np.rint(inset).astype("u1")).save(root / "kepler-47b-crossing.png")
for file in sorted(root.glob("*")):
    if file.suffix in [".jpg", ".png", ".raw"]:
        print(sha256(file.read_bytes()).hexdigest(), file.name)
