"""Build the TRAPPIST-1 release in a staging directory using the adopted solution."""

import argparse
import json
import math
import sys
from pathlib import Path

import numpy as np
import spiceypy as spice

SYSTEM = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(SYSTEM / "validation"))
from dynamics import CLOCK, DAY, EPOCH, KM, MODEL, NAMES, nominal, state

PACK = json.loads((SYSTEM / "pack.json").read_text())
BODIES = PACK["bodies"]
CENTER = PACK["barycenter"]["id"]
FRAME = PACK["frame"]["name"]
START = (EPOCH + (CLOCK["jd_offset"] - CLOCK["j2000_jd"])) * DAY
DURATION = 1600
END = START + DURATION * DAY
DEGREE = 25
RECORD_DAYS = (4, 1, 1, 1, 2, 2, 2, 4)


def frame_fields(name, frame_id, kind, class_id, center):
    return [
        f"FRAME_{name} = {frame_id}",
        f"FRAME_{frame_id}_NAME = '{name}'",
        f"FRAME_{frame_id}_CLASS = {kind}",
        f"FRAME_{frame_id}_CLASS_ID = {class_id}",
        f"FRAME_{frame_id}_CENTER = {center}",
    ]


def write_frames(fk, pck):
    frame_id = PACK["frame"]["id"]
    frames = [
        "KPL/FK",
        "",
        "Orrery project-local TRAPPIST-1 frames and body IDs.",
        "The J2000 alignment is an arbitrary embedding of the timing-fit axes.",
        "",
        r"\begindata",
        "",
    ]
    for obj in [PACK["barycenter"], *BODIES]:
        frames.extend(
            [
                f"NAIF_BODY_NAME += ( '{obj['name']}' )",
                f"NAIF_BODY_CODE += ( {obj['id']} )",
            ]
        )
    frames.extend(
        [
            "",
            *frame_fields(FRAME, frame_id, 4, frame_id, CENTER),
            f"TKFRAME_{frame_id}_RELATIVE = 'J2000'",
            f"TKFRAME_{frame_id}_SPEC = 'MATRIX'",
            f"TKFRAME_{frame_id}_MATRIX = ( 1 0 0  0 1 0  0 0 1 )",
        ]
    )
    spin = [
        "KPL/PCK",
        "",
        "Orrery assumed synchronous spins. Angles in degrees, rates in degrees/day.",
        "",
        r"\begindata",
        "",
    ]
    initial = state(nominal())[:, :3]
    pole = MODEL["spin"]["pole_in_model_frame"]
    # For pole +Y (RA 90, DEC 0), the PCK zero-twist equator axes are -X,+Z.
    if pole != [0, 1, 0]:
        raise ValueError("Re-derive the PCK zero-twist basis for the new pole")
    for i, body in enumerate(BODIES[1:], 1):
        body_id = body["id"]
        frames.extend(
            [
                "",
                *frame_fields(body["fixedFrame"], body["frameId"], 2, body_id, body_id),
            ]
        )
        starward = initial[0] - initial[i]
        w_epoch = math.degrees(math.atan2(starward[2], -starward[0]))
        rate = 360 / MODEL["spin"]["period_days"][body["modelBody"]]
        w_j2000 = (w_epoch - rate * (START / DAY)) % 360
        spin.extend(
            [
                f"BODY{body_id}_POLE_RA  = ( 90 0 0 )",
                f"BODY{body_id}_POLE_DEC = (  0 0 0 )",
                f"BODY{body_id}_PM = ( {w_j2000:.16f} {rate:.16f} 0 )",
                "",
            ]
        )
    for path, lines in [(fk, frames), (pck, spin)]:
        path.write_text("\n".join([*lines, "", r"\begintext", ""]), encoding="ascii")


def write_spk(path, record_days):
    # Ordered first-kind Chebyshev nodes, with the cosine transform that maps
    # the sampled positions to NAIF's unprimed coefficient convention.
    count = DEGREE + 1
    theta = (np.arange(count)[::-1] + 0.5) * math.pi / count
    nodes = (1 + np.cos(theta)) / 2
    transform = 2 / count * np.cos(np.outer(np.arange(count), theta))
    transform[0] *= 0.5
    handle = spice.spkopn(str(path), "ORRERY TRAPPIST-1", 0)
    try:
        for days in sorted(set(record_days)):
            if days <= 0 or DURATION % days:
                raise ValueError(
                    "Record duration must divide the full integration interval"
                )
            indices = [i for i, width in enumerate(record_days) if width == days]
            records = DURATION // days
            coefficients = np.empty((records, len(indices), 3, count))
            sim = nominal(1e-12)
            positions = np.empty((len(BODIES), 3))
            samples = np.empty((count, len(indices), 3))
            for record in range(records):
                for j, fraction in enumerate(nodes):
                    sim.integrate((record + fraction) * days)
                    sim.serialize_particle_data(xyz=positions)
                    samples[j] = positions[indices] * KM
                coefficients[record] = samples.transpose(1, 2, 0) @ transform.T
            for j, i in enumerate(indices):
                body = BODIES[i]
                spice.spkw02(
                    handle,
                    body["id"],
                    CENTER,
                    FRAME,
                    START,
                    END,
                    body["name"],
                    days * DAY,
                    records,
                    DEGREE,
                    coefficients[:, j].ravel(),
                    START,
                )
    finally:
        spice.spkcls(handle)


def build(directory, uniform_days):
    if [b["modelBody"] for b in BODIES] != NAMES or FRAME != MODEL["frame"]["name"]:
        raise ValueError("Pack identities disagree with the adopted solution")
    directory.mkdir(parents=True, exist_ok=True)
    fk, pck, spk = [directory / Path(key).name for key in PACK["kernels"][1:]]
    if any(path.exists() for path in (fk, pck, spk)):
        raise FileExistsError("Use a fresh staging directory for a build")
    write_frames(fk, pck)
    with spice.KernelPool(str(fk)):
        write_spk(spk, [uniform_days] * len(BODIES) if uniform_days else RECORD_DAYS)
    print(f"{spk.name} {spk.stat().st_size:,} bytes")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "directory", type=Path, help="staging directory for FK, PCK, SPK"
    )
    parser.add_argument(
        "--uniform-days",
        type=int,
        choices=(1, 2, 4),
        help="compare uniform record lengths",
    )
    args = parser.parse_args()
    build(args.directory, args.uniform_days)
