"""Write a deterministic production inventory after all renders, gallery and audits."""
import hashlib
import re
import sys
from pathlib import Path
from urllib.parse import unquote

root = Path(sys.argv[1]).resolve()
target = root / "SHA256SUMS"
assert (root / "review.html").is_file()
paths = sorted(p for p in root.rglob("*") if p.is_file() and p != target
               and not any(s.startswith(".") or s == "__pycache__" for s in p.relative_to(root).parts))
for p in paths:
    if p.is_symlink():
        raise RuntimeError(f"External reference at {p}")
    if p.suffix == ".md":
        for address in re.findall(r"\]\(([^\)]+)\)", p.read_text()):
            if address.startswith(("https:", "http:", "#", "mailto:")):
                continue
            rel = unquote(address.split("#")[0])
            here = (p.parent / rel).resolve()
            if here == target:
                continue
            if not (here.exists() and here.is_relative_to(root)):
                raise RuntimeError(f"Missing or external path from {p.name} to {rel}")
rows = []
for p in paths:
    with p.open("rb") as f:
        digest = hashlib.file_digest(f, "sha256").hexdigest()
    rows.append(f"{digest}  {p.relative_to(root).as_posix()}\n")
target.write_text("".join(rows))
print(f"{len(rows)} files  {sum(p.stat().st_size for p in paths):,} bytes  {target}")
