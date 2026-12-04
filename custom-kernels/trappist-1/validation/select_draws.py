"""Extract one whole draw from the second half of each published 2000-step HMC chain."""

import argparse
import hashlib
import random
from pathlib import Path

SOURCE_SHA256 = "db316388d8accaec2e32c1aa4d6bb4d9839800b91d968bf2bfeefb5dbd05fe47"
OUTPUT = Path(__file__).with_name("posterior-draws.tsv")


def select(path):
    rng = random.Random(4060252)
    chosen = {2000 * chain + rng.randint(1001, 2000) for chain in range(112)}
    rows, digest = [], hashlib.sha256()
    with path.open("rb") as source:
        for number, line in enumerate(source, 1):
            digest.update(line)
            if number in chosen:
                values = line.split()
                assert len(values) == 35
                rows.append(b"\t".join([str(number).encode(), *values]) + b"\n")
    if digest.hexdigest() != SOURCE_SHA256 or number != 224000:
        raise ValueError("Unexpected data/state_total.txt from Zenodo 4060252")
    return b"".join(rows)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("source", type=Path)
    parser.add_argument("--check", action="store_true")
    args = parser.parse_args()
    data = select(args.source)
    if args.check:
        if OUTPUT.read_bytes() != data:
            raise ValueError("Retained rows differ from archive")
    else:
        OUTPUT.write_bytes(data)
