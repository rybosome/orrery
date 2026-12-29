"""Read or fetch pinned pairs of JAXA Akatsuki level 3b FITS maps and labels."""

import argparse
import hashlib
import json
import shutil
from pathlib import Path
from tempfile import TemporaryDirectory
from urllib.request import urlopen

PRODUCTS = json.loads(Path(__file__).with_name("sources.json").read_text())["files"]


def verify(path, product):
    with path.open("rb") as stream:
        actual = hashlib.file_digest(stream, "sha256").hexdigest()
    if actual != product["sha256"] or path.stat().st_size != product["bytes"]:
        raise ValueError(f"Unexpected bytes in {path}. Check {product['url']}")


def acquire(folder, download=False):
    if download:
        folder.mkdir(parents=True, exist_ok=True)
    for name, product in PRODUCTS.items():
        path = folder / name
        if download and not path.exists():
            with TemporaryDirectory(dir=folder) as temp:
                candidate = Path(temp) / name
                with (
                    urlopen(product["url"], timeout=120) as response,
                    candidate.open("xb") as file,
                ):
                    shutil.copyfileobj(response, file)
                verify(candidate, product)
                candidate.replace(path)
        verify(path, product)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("folder", type=Path)
    parser.add_argument(
        "--download", action="store_true", help="Download any missing products"
    )
    args = parser.parse_args()
    acquire(args.folder, args.download)
    print("Verified both filters and their labels.")
