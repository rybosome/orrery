"""Reserve a new directory for a bake or render, outside the repository."""

import sys
from pathlib import Path

CHECKOUT = Path(__file__).resolve().parents[3]


def external(path):
    if not path.is_absolute():
        raise ValueError("Pass an absolute output path")
    root = path.resolve()
    if root.is_relative_to(CHECKOUT):
        raise ValueError("Keep generated files outside the repository")
    return root


def reserve(path):
    root = external(path)
    root.mkdir(parents=True, exist_ok=False)
    return root


if __name__ == "__main__":
    try:
        if sys.argv[1] == "--existing":
            root = external(Path(sys.argv[2]))
            if not root.is_dir():
                raise ValueError(f"Expected an existing output directory at {root}")
        else:
            reserve(Path(sys.argv[1]))
    except (OSError, ValueError) as error:
        sys.exit(str(error))
