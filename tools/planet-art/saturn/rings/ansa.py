"""Approximate radius sampling through the right ansa of PIA06193.
Use one row band, one angular geometry and independent per-filter translations.
Anchor only B and A. Test Encke and report the local limitations separately.
"""

import csv
import json
import re
from pathlib import Path

import numpy as np

from basis import REG


def load(path):
    raw = path.read_bytes()
    label = path.with_suffix(".LBL").read_text()
    assert "UNITS = 'I/F'" in label and "SAMPLE_TYPE = PC_REAL" in label
    header = raw[:450].decode("ascii")
    fields = {k: int(v) for k, v in re.findall(r"(\w+)=(\d+)", header)}
    assert "FORMAT='REAL'" in header and "REALFMT='RIEEE'" in header
    assert fields["NB"] == 1 and fields["NBB"] == 0 and fields["EOL"] == 0
    off = fields["LBLSIZE"] + fields["NLB"] * fields["RECSIZE"]
    assert off + fields["NL"] * fields["NS"] * 4 == len(raw)
    a = np.frombuffer(raw, dtype="<f4", offset=off).reshape(fields["NL"], fields["NS"])
    assert np.isfinite(a).all()
    return a


def row(inputs, frame, y):
    x0, y0 = frame["mosaic_top_left_yx"][::-1]
    a = load(inputs / Path(frame["local_calibrated"]).name)
    z = np.rot90(a, frame["rotation_ccw_degrees"] // 90)
    m = np.median(z[y - y0 - 3 : y - y0 + 4, :], axis=0)
    return lambda t: np.interp(t - x0, np.arange(len(m)), m, left=np.nan, right=np.nan)


def edge(m, center, before, after):
    level = (np.median(m(np.arange(*before))) + np.median(m(np.arange(*after)))) * 0.5
    delta = np.arange(center - 5, center + 5, 0.02)
    offset = m(delta) - level
    zeros = delta[:-1][np.diff(np.signbit(offset))]
    if len(zeros) != 1:
        raise ValueError((center, zeros))
    return float(zeros[0] + 0.01)


def extract(inputs, out):
    y = 2226
    profiles = []
    meta = {}
    grid = np.arange(74491, 136770, 38)
    for k, name in [(1, "RED"), (0, "GRN"), (2, "BL1")]:
        p, q = (row(inputs, REG["portrait"][i], y) for i in (k, 3 + k))
        outerB = edge(q, 7488, (7471, 7483), (7492, 7500))
        outerA = edge(q, 7995, (7975, 7985), (8001, 8010))
        encke = [
            edge(q, 7907, (7894, 7903), (7910, 7914)),
            edge(q, 7915, (7910, 7914), (7919, 7928)),
        ]
        dx = np.arange(-6, 6, 0.02)
        overlap = np.arange(7050, 7160)
        trial = np.array(
            [np.corrcoef(q(overlap), p(overlap + shift))[0, 1] for shift in dx]
        )
        shift = float(dx[trial.argmax()])
        scale = (136770 - 117570) / (outerA - outerB)
        measured = 117570 + (np.array(encke) - outerB) * scale
        xp = (grid - 117570) / scale + outerB
        sampled = np.where(xp < 7100, p(xp + shift), q(xp))
        assert np.isfinite(sampled).all()
        profiles.append(sampled)
        m = meta[name] = {
            "x_B": outerB,
            "x_A": outerA,
            "local_km_per_pixel": scale,
            "overlap_delta": shift,
            "overlap_ncc": float(trial.max()),
            "measured_Encke_km": measured.tolist(),
            "measured_width_km": float(np.diff(measured)[0]),
        }
        print(name, m)
    with (out / "ansa.csv").open("w", newline="") as stream:
        writer = csv.writer(stream)
        writer.writerow(["r_km_approx", "RED_IF", "GRN_IF", "BL1_IF"])
        for r, *v in zip(grid, *profiles):
            writer.writerow([r, *[f"{a:.7f}" for a in v]])
    (out / "ansa.json").write_text(
        json.dumps(
            {"y": y, "half_height_px": 3, "r_B": 117570, "r_A": 136770, "fit": meta},
            indent=2,
        )
        + "\n"
    )
