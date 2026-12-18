"""Stage the pinned Cassini products from the public archive or local copies."""

import argparse
import hashlib
import json
import shutil
from pathlib import Path
from tempfile import TemporaryDirectory
from urllib.request import urlopen

SOURCES = json.loads(Path(__file__).with_name("sources.json").read_text())


def digest(path):
    with path.open("rb") as stream:
        return hashlib.file_digest(stream, "sha256").hexdigest()


def check(path):
    if digest(path) != SOURCES[path.name]["sha256"]:
        raise ValueError(f"SHA-256 mismatch for {path}")


def local_file(root, name):
    """Accept a flat cache or the original art archive with adjacent Jupiter material."""
    if (root / name).is_file():
        return root / name
    if "TAU10KM" in name:
        return root.parent / "Jupiter/foundation/saturn" / name
    if "TAU01KM" in name:
        return root / "production/rings/sources" / name
    if name.endswith(".tif"):
        return root / "studies/rings" / name
    if name.startswith("N147576"):
        return root / "observations/iss/portrait" / name
    return root / "observations/iss" / name


def fetch(directory, archive=None):
    directory.mkdir(parents=True, exist_ok=True)
    for name, product in SOURCES.items():
        path = directory / name
        if path.exists():
            check(path)
        else:
            with TemporaryDirectory(dir=directory) as scratch:
                candidate = Path(scratch) / name
                if archive:
                    shutil.copyfile(local_file(archive, name), candidate)
                else:
                    with (
                        urlopen(product["url"], timeout=120) as response,
                        candidate.open("wb") as output,
                    ):
                        shutil.copyfileobj(response, output)
                check(candidate)
                candidate.replace(path)
        print("Verified", name, flush=True)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("directory", type=Path)
    parser.add_argument(
        "--archive", type=Path, help="Read originals locally without network access"
    )
    args = parser.parse_args()
    fetch(args.directory, args.archive)
