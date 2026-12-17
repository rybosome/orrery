"""Compare a second independent build of the stored terrain and runtime assets."""

import argparse
import hashlib
import json
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

cli = argparse.ArgumentParser(description=__doc__)
cli.add_argument("build", type=Path)
cli.add_argument("replica", type=Path)
args = cli.parse_args()
if args.build.samefile(args.replica):
    cli.error("Choose two separate build roots.")


def sha(path):
    with path.open("rb") as stream:
        return hashlib.file_digest(stream, "sha256").hexdigest()


def inventory(folder):
    return sorted(
        path.relative_to(folder)
        for group in ("maps", "tile", "crest", "notch", "web/4k", "web/8k")
        for path in (folder / group).iterdir()
        if path.is_file()
    )


files = inventory(args.build)
if files != inventory(args.replica) or len(files) < 68:
    cli.error("Check both sets of full source and runtime maps.")


def compare(rel):
    p, q = args.build / rel, args.replica / rel
    if p.samefile(q):
        raise RuntimeError(f"These are the same file: {rel}")
    return {"file": rel.as_posix(), "bytes": p.stat().st_size, "sha256": sha(p), "replica": sha(q)}


with ThreadPoolExecutor(max_workers=3) as ex:
    hashes = list(ex.map(compare, files))
failed = [f["file"] for f in hashes if f["sha256"] != f["replica"]]
report = dict(files=len(files), bytes=sum(f["bytes"] for f in hashes), changed=failed, checks=hashes)
(args.build / "review/regeneration.json").write_text(json.dumps(report, indent=2) + "\n")
print("Compared", len(hashes), "files.", len(failed), "changed.")
if failed:
    raise SystemExit(", ".join(failed))
