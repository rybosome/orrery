"""Verify file bytes and decoded measurements against the approved ring reduction."""

import argparse
import hashlib
import json
from pathlib import Path

import numpy as np
from PIL import Image

from fetch import digest


def decoded(arrays):
    """Hash logical arrays including keys, shapes and dtypes in stable order."""
    h = hashlib.sha256()
    for key in sorted(arrays):
        x = arrays[key]
        h.update(json.dumps([key, x.shape, x.dtype.str]).encode("ascii"))
        h.update(x.tobytes())
    return h.hexdigest()


def fingerprint(path):
    record = {"sha256": digest(path)}
    if path.suffix == ".png":
        with Image.open(path) as im:
            record["decodedSha256"] = decoded({im.mode: np.asarray(im)})
    elif path.suffix == ".npz":
        with np.load(path) as archive:
            record["decodedSha256"] = decoded(archive)
    return record


def verify(output, report=None):
    approved = json.loads(Path(__file__).with_name("approved.json").read_text())
    actual = {name: fingerprint(output / name) for name in approved}
    if report:
        report.write_text(json.dumps(actual, indent=2) + "\n")
    failed = []
    for name, record in approved.items():
        for field, expected in record.items():
            if actual[name].get(field) != expected:
                failed.append(f"{name} ({field})")
    if failed:
        raise ValueError("Differences from the approved build in " + ", ".join(failed))
    count = sum("decodedSha256" in entry for entry in actual.values())
    print(f"Verified {len(actual)} file hashes and {count} decoded hashes.")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("output", type=Path)
    parser.add_argument("--report", type=Path)
    args = parser.parse_args()
    verify(args.output, args.report)
