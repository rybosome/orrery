"""Stage an isolated build, accepting only numeric edits in the optional curve export."""

import argparse
from pathlib import Path
from shutil import copyfile

from controls import strokes


def revised_header(template, revision):
    old = strokes(template)
    new = strokes(revision)
    if [(r[0], r[1]) for r in old] != [(r[0], r[1]) for r in new]:
        raise ValueError("Geography layers, episode IDs and order must match the Blender export")
    # Never compile arbitrary text from the optional input. Only literal knot
    # lists recognized by the same parser as the Blender importer may differ.
    for (_, _, _, (start, end)), (_, _, _, (a, b)) in reversed(list(zip(old, new))):
        template = template[:start] + revision[a:b] + template[end:]
    if template != revision:
        raise ValueError("Only the coordinates and widths of Blender strokes may change")
    return template


def prepare(folder, header, full):
    source = Path(__file__).resolve().parent
    repo = source.parents[2]
    if not folder.is_absolute() or folder.exists() or folder.is_symlink():
        raise ValueError("Choose an absolute path to a fresh output directory")
    output = folder.resolve()
    if any(p.exists() and p.samefile(repo) for p in (output, *output.parents)):
        raise ValueError("Choose an output directory outside the checkout")
    if any(c in str(output) for c in "\n\r"):
        raise ValueError("Unsupported line break in output path")
    geography = (source / "geography.hpp").read_text(encoding="utf-8")
    if header:
        geography = revised_header(geography, header.read_text(encoding="utf-8"))
    approved = repo / "docs/planet-art/trappist-1b/approved"
    files = [approved / f"A3-{name}.png" for name in ["flooded-basin", "breach-study"]]
    if full and not all(p.is_file() for p in files):
        raise ValueError(f"Missing A3 artwork under {approved}")
    output.mkdir(parents=True, exist_ok=False)
    src = output / "src"
    src.mkdir()
    for name in ("terrain.cpp", "breach.hpp", "impacts.hpp", "blender.py", "controls.py", "controls.md"):
        copyfile(source / name, src / name)
    (src / "geography.hpp").write_text(geography, encoding="utf-8")
    if full:
        (output / "approved").mkdir()
        (output / "review").mkdir()
        for path in files:
            copyfile(path, output / "approved" / path.name)
    return output


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--full", action="store_true")
    parser.add_argument("output", type=Path)
    parser.add_argument("header", nargs="?", type=Path)
    args = parser.parse_args()
    try:
        print(prepare(args.output, args.header, args.full))
    except (OSError, ValueError) as error:
        parser.error(str(error))
