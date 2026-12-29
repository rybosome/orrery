"""Recover unlit optical fields from the v1, style 4 cloud study."""

import hashlib

import numpy as np

GRID_SHA256 = "3b26612fa0d80f7394018e3013fe73892b16523fcda3288b1fc2eea2ef276603"


def ramp(x):
    t = np.clip(x, 0, 1)
    return t * t * (3 - 2 * t)


def observed(path):
    with path.open("rb") as stream:
        actual = hashlib.file_digest(stream, "sha256").hexdigest()
    if actual != GRID_SHA256:
        raise ValueError(f"Expected the v1 sixteen-channel grid, found {actual}")
    grid = np.memmap(path, dtype="<f4", shape=(1440, 2880, 16), mode="r")
    latitude = 90 - (np.arange(1440, dtype=np.float32)[:, None] + 0.5) / 8
    (
        v,
        m,
        f,
        d,
        cover,
        soft,
        w,
        w2,
        north,
        band,
        focus,
        crease,
        window,
        turn,
        narrow,
        _,
    ) = np.moveaxis(grid, -1, 0)
    midlat = ramp((np.abs(np.sin(np.deg2rad(latitude))) - 0.25) / 0.33)
    # Leave cast shadow, the detached lower layer and path extinction to the shader.
    neutral = 1.12 * v + 2.16 * m + 4.4 * f + 0.31 * d * midlat
    stripe = 1.08 * (0.93 * band + north * (1.12 * m + 0.55 * f))
    cool = 0.57 * north * d
    folds = 0.90 * (1.33 * crease + focus * (0.22 * m + 0.50 * f))
    seam = 0.82 * focus * np.minimum(0, crease + 0.56 * m + 0.23 * d)
    # At coincident rays the fork overlap vanishes and the lower turn equals the upper.
    valley = 0.91 * np.minimum(0, turn) + 1.20 * np.minimum(0, narrow)
    shadow = window * valley / (1 - 1.45 * valley)
    crest = window * (0.80 * np.maximum(0, turn) + 1.12 * np.maximum(0, narrow))
    light = neutral + stripe + folds
    return np.stack(
        [
            0.981
            + light
            + 0.255 * d
            + 0.425 * cool
            + 0.67 * seam
            + 1.02 * shadow
            + crest,
            0.944
            + light
            - 0.065 * d
            - 0.105 * cool
            + 0.32 * seam
            + shadow
            + 0.97 * crest,
            0.838
            + light
            - 0.55 * d
            - 0.75 * cool
            - 0.28 * seam
            + 0.92 * shadow
            + 0.86 * crest,
            cover,
            soft,
            v + 0.96 * m,
            np.minimum(w, w2),
        ],
        axis=0,
    )
