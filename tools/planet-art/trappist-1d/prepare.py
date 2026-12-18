"""Stage an isolated build, accepting only numeric edits in the optional curve export."""

import argparse
from hashlib import sha256
import math
from pathlib import Path
from shutil import copyfile

from controls import cartesian, strokes

SOURCE = Path(__file__).resolve().parent
REPO = SOURCE.parents[2]
APPROVED = REPO / "docs/planet-art/trappist-1d/approved"
REFERENCES = ("C4b-bronze.png", "R4-sunken-rim.png", "O2-low-pass.png", "N1-bronze.png")


def revised_header(template, revision):
    old = strokes(template)
    new = strokes(revision)
    if [(r[0], r[1]) for r in old] != [(r[0], r[1]) for r in new]:
        raise ValueError("Geography layers, fault IDs and order must match the Blender export")
    # Never compile arbitrary text from the optional input. Only literal knot
    # lists recognized by the same parser as the Blender importer may differ.
    for (_, _, _, (start, end)), (_, _, _, (a, b)) in reversed(list(zip(old, new))):
        template = template[:start] + revision[a:b] + template[end:]
    if template != revision:
        raise ValueError("Only the coordinates and widths of Blender strokes may change")
    # The spline builder normalizes each segment and its end tangents.
    # Coincident, opposing or immediately reversed strokes would divide by zero.
    for _, _, knots, _ in new:
        points = [cartesian(x, y)[:3] for x, y, _ in knots]
        for i, point in enumerate(points):
            for other in points[i + 1 : i + 3]:
                if math.dist(point, other) < 1e-5 or math.dist(point, [-v for v in other]) < 1e-5:
                    raise ValueError("Degenerate stroke. Check neighboring knots or a turn back on itself")
    return template


def prepare(folder, header=None, resume=False):
    output = folder.resolve()
    if not folder.is_absolute() or folder.is_symlink() or any(c in str(output) for c in "\n\r"):
        raise ValueError(
            "Provide an absolute output directory without line breaks or a symlink destination"
        )
    if any(p.exists() and p.samefile(REPO) for p in (output, *output.parents)):
        raise ValueError("Choose an output directory outside the checkout")

    src = output / "src"
    if resume:
        if header or not (output / ".stages").is_dir() or not (src / "settings.env").is_file():
            raise ValueError("Resume an existing build without an edited header")
        if any(p.is_symlink() for p in output.rglob("*") if ".cache" not in p.relative_to(output).parts[:-1]):
            raise ValueError("Unexpected symlink in build")
        header = src / "geography.hpp"
    elif folder.exists():
        raise ValueError("Choose a fresh output directory or resume your build")

    original = (SOURCE / "geography.hpp").read_text(encoding="utf-8")
    geography = revised_header(original, header.read_text(encoding="utf-8") if header else original)
    stamp = output / ".stages/geography.sha256"
    digest = sha256(geography.encode("utf-8")).hexdigest() + "\n"
    sources = [
        p
        for p in SOURCE.iterdir()
        if p.suffix in {".py", ".cpp", ".hpp", ".mjs", ".sh", ".md", ".txt", ".json", ".env", ".swift"}
        and p.name not in {"geography.hpp", "prepare.py", "README.md", "test_pipeline.py"}
    ]
    images = [APPROVED / name for name in REFERENCES]
    if not all(p.is_file() for p in images):
        raise ValueError(f"Missing approved artwork under {APPROVED}")

    if resume:
        if stamp.read_text() != digest:
            raise ValueError("Source changed at geography.hpp. Use an edited header in a fresh build")
        for p in images:
            if p.read_bytes() != (output / "approved" / p.name).read_bytes():
                raise ValueError(f"Approved source changed at {p.name}")
        for p in sources:
            if p.read_bytes() != (src / p.name).read_bytes():
                raise ValueError(f"Source changed at {p.name}. Start a new build")
        return output

    output.mkdir(parents=True, exist_ok=False)
    for name in ("src", "review", "approved", ".stages"):
        (output / name).mkdir()
    stamp.write_text(digest)
    for p in sources:
        copyfile(p, src / p.name)
    (src / "geography.hpp").write_text(geography, encoding="utf-8")
    for p in images:
        copyfile(p, output / "approved" / p.name)
    return output


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--resume", action="store_true")
    parser.add_argument("output", type=Path)
    parser.add_argument("header", nargs="?", type=Path)
    args = parser.parse_args()
    try:
        print(prepare(args.output, args.header, args.resume))
    except (OSError, ValueError) as error:
        parser.error(str(error))
