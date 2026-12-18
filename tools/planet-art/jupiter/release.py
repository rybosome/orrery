"""Verify the six distinct approved runtime maps or export a fresh release directory."""
from argparse import ArgumentParser
from hashlib import sha256
from pathlib import Path
from shutil import copyfile

HERE = Path(__file__).resolve().parent
LIVE = HERE.parents[2] / "public/static/textures/planets/jupiter-2019"
MAPS = {
    "preview/color.jpg": "preview/color.jpg",
    "preview/optics.jpg": "preview/optics.jpg",
    "medium/color.jpg": "2k/color.jpg",
    "medium/optics.jpg": "2k/optics.jpg",
    "full/color.jpg": "4k/color.jpg",
    "full/wake.jpg": "regions/wake.jpg",
}


def main():
    parser = ArgumentParser(description=__doc__)
    parser.add_argument("fields", type=Path, help="Output of fields/bake.py")
    parser.add_argument("--export", type=Path, help="Write to a new directory instead of comparing against Git")
    args = parser.parse_args()
    expected = {}
    for line in (HERE / "fields/approved.sha256").read_text().splitlines():
        digest, name = line.split(maxsplit=1)
        expected[name] = digest
    for name in MAPS.values():
        if sha256((args.fields / name).read_bytes()).hexdigest() != expected[name]:
            raise SystemExit(f"Unexpected field bytes for {name}")
    if args.export:
        args.export.mkdir(parents=True, exist_ok=False)
    dest = args.export or LIVE
    for key, name in MAPS.items():
        target = dest / key
        if args.export:
            target.parent.mkdir(exist_ok=True)
            copyfile(args.fields / name, target)
        if sha256(target.read_bytes()).hexdigest() != expected[name]:
            raise SystemExit(f"Unexpected release bytes for {key}")
        print(expected[name], key)


if __name__ == "__main__":
    main()
