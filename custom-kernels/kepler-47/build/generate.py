"""Stage the geometric Kepler-47 FK and type 2 SPK outside the worktree."""

import argparse
import json
import sys
from pathlib import Path

import numpy as np
import spiceypy as spice

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "validation"))
from dynamics import DAY, EPOCH, KM, MODEL, NAMES, ZERO, track

PACK = json.loads((ROOT / "pack.json").read_text())
CENTER = PACK["barycenter"]["id"]
FRAME = PACK["frame"]["name"]


def write_frame(path):
    frame_id = PACK["frame"]["id"]
    lines = [
        "KPL/FK",
        "",
        "Orrery local timing-fit axes. Arbitrary embedding in J2000.",
        "",
        r"\begindata",
        "",
    ]
    for obj in [PACK["barycenter"], *PACK["bodies"]]:
        lines.extend(
            [
                f"NAIF_BODY_NAME += ( '{obj['name']}' )",
                f"NAIF_BODY_CODE += ( {obj['id']} )",
            ]
        )
    lines.extend(
        [
            "",
            f"FRAME_{FRAME} = {frame_id}",
            f"FRAME_{frame_id}_NAME = '{FRAME}'",
            f"FRAME_{frame_id}_CLASS = 4",
            f"FRAME_{frame_id}_CLASS_ID = {frame_id}",
            f"FRAME_{frame_id}_CENTER = {CENTER}",
            f"TKFRAME_{frame_id}_RELATIVE = 'J2000'",
            f"TKFRAME_{frame_id}_SPEC = 'MATRIX'",
            f"TKFRAME_{frame_id}_MATRIX = ( 1 0 0  0 1 0  0 0 1 )",
            "",
            r"\begintext",
            "",
        ]
    )
    path.write_text("\n".join(lines), encoding="ascii")


def build(directory, days, degree):
    assert NAMES == [obj["modelBody"] for obj in PACK["bodies"]]
    assert FRAME == MODEL["frame"]["name"]
    directory.mkdir(parents=True, exist_ok=True)
    fk, spk = [directory / Path(key).name for key in PACK["kernels"][1:]]
    if fk.exists() or spk.exists():
        raise FileExistsError("Choose an empty staging directory")
    write_frame(fk)
    start, end = np.array(PACK["coverageDaysFromEpoch"]) + EPOCH
    records, remainder = divmod(end - start, days)
    assert not remainder
    # Ascending first-kind nodes. The unprimed constant coefficient is the mean.
    count = degree + 1
    theta = (np.arange(count)[::-1] + 0.5) * np.pi / count
    grid = start + days * (np.arange(records)[:, None] + (1 + np.cos(theta)) / 2)
    transform = 2 / count * np.cos(np.outer(theta, np.arange(count)))
    transform[:, 0] *= 0.5
    pos = track(grid.ravel())[:, :, :3].reshape(records, count, 5, 3) * KM
    coeffs = pos.transpose(2, 0, 3, 1) @ transform
    with spice.KernelPool(str(fk)):
        handle = spice.spkopn(str(spk), "ORRERY KEPLER-47", 0)
        try:
            first = float(ZERO + start * DAY)
            for obj, block in zip(PACK["bodies"], coeffs):
                spice.spkw02(
                    handle,
                    obj["id"],
                    CENTER,
                    FRAME,
                    first,
                    float(ZERO + end * DAY),
                    obj["name"],
                    days * DAY,
                    int(records),
                    degree,
                    block.ravel(),
                    first,
                )
        finally:
            spice.spkcls(handle)
    print(days, degree, spk.stat().st_size)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("directory", type=Path)
    parser.add_argument("--days", type=int, default=6)
    parser.add_argument("--degree", type=int, default=25)
    args = parser.parse_args()
    build(args.directory, args.days, args.degree)
