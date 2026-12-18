"""Fetch the seven pinned OPAL archive products. No other script needs the network."""

import argparse
import hashlib
import json
import shutil
from pathlib import Path
from tempfile import TemporaryDirectory
from urllib.request import urlopen

OPAL = json.loads(Path(__file__).with_name("opal.json").read_text())


def sha256(path):
    with path.open("rb") as stream:
        return hashlib.file_digest(stream, "sha256").hexdigest()


def check(path, product):
    if sha256(path) != product["sha256"]:
        raise ValueError(f"SHA-256 mismatch for {path}. Check the file against {product['id']}.")


def fetch(directory):
    directory.mkdir(parents=True, exist_ok=True)
    for name, product in OPAL["fits"].items():
        path = directory / name
        if path.exists():
            check(path, product)
        else:
            with TemporaryDirectory(dir=directory) as scratch:
                candidate = Path(scratch) / name
                with urlopen(product["url"], timeout=90) as response, candidate.open("wb") as output:
                    shutil.copyfileobj(response, output)
                check(candidate, product)
                candidate.replace(path)
        print("Verified", name, flush=True)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("directory", type=Path)
    fetch(parser.parse_args().directory)
