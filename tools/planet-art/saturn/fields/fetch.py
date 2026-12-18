"""Download the eleven pinned OPAL maps and both calibration tables into a local archive."""

import argparse
import hashlib
import json
import shutil
from pathlib import Path
from tempfile import TemporaryDirectory
from urllib.request import urlopen

OPAL = json.loads(Path(__file__).with_name("opal.json").read_text())


def digest(path):
    with path.open("rb") as stream:
        return hashlib.file_digest(stream, "sha256").hexdigest()


def check(path, product):
    if digest(path) != product["sha256"]:
        raise ValueError(f"SHA-256 mismatch for {path}. Check {product['url']}")


def local_file(archive, name):
    """Read flat archives and the split study and production input folders."""
    for folder in [archive, archive / "studies/opal", archive / "production/fields/inputs"]:
        if (folder / name).is_file():
            return folder / name
    raise FileNotFoundError(f"Missing {name} under {archive}")


def fetch(directory, archive=None):
    products = OPAL["notes"] | OPAL["fits"]
    directory.mkdir(parents=True, exist_ok=True)
    for name, product in products.items():
        path = directory / name
        if path.exists():
            check(path, product)
        else:
            with TemporaryDirectory(dir=directory) as scratch:
                candidate = Path(scratch) / name
                if archive:
                    shutil.copyfile(local_file(archive, name), candidate)
                else:
                    with (
                        urlopen(product["url"], timeout=90) as response,
                        candidate.open("wb") as output,
                    ):
                        shutil.copyfileobj(response, output)
                check(candidate, product)
                candidate.replace(path)
        print("Verified", name, flush=True)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("directory", type=Path)
    parser.add_argument("--archive", type=Path, help="Read a local archive without network access")
    args = parser.parse_args()
    fetch(args.directory, args.archive)
