"""Compare the full field build with the 38 approved v05 outputs."""

import argparse
import json
from pathlib import Path

from fetch import sha256

REFERENCE = Path(__file__).with_name("approved.sha256")


def verify(root):
    report = {}
    for line in REFERENCE.read_text().splitlines():
        expected, name = line.split(maxsplit=1)
        path = root / name
        digest = sha256(path) if path.is_file() else None
        report[name] = {"expected": expected, "actual": digest, "exact": digest == expected}
    return report


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("root", type=Path)
    parser.add_argument("--report", type=Path)
    args = parser.parse_args()
    report = verify(args.root)
    failed = [name for name, row in report.items() if not row["exact"]]
    if args.report:
        args.report.write_text(json.dumps(report, indent=2) + "\n")
    print(f"{len(report) - len(failed)} of {len(report)} files match the v05 hashes")
    if failed:
        raise SystemExit("Missing or different files\n" + "\n".join(failed))
