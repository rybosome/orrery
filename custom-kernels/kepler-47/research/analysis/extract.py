"""Verify AJ 157:174 revision1 bytes outside Git, then extract numeric fields."""

import argparse
import csv
import hashlib
import io
from pathlib import Path
from urllib.request import urlopen

RESULTS = Path(__file__).resolve().parents[1] / "results"
BASE = "https://content.cld.iop.org/journals/1538-3881/157/5/174/revision1/"
DIGESTS = {
    1: "c139448f5446f39bb522f8c29723dfbe1e378337b6f26bdd85740746cc81d954",
    2: "f74a14415d73fde03da7585b9c0273f42695f8ff94c43bd5d692cda5fb093ef6",
    3: "8d7dfcb5f1c1503b32170317846ddfe1cb02727125afe1fccd90d2d0b404dd67",
    5: "7c8e82318254a2b8c37c0ddb6d1f3090ff28cd69720190656844e539aa959d4b",
    6: "0b37eca9b1853cc1f77bcf01f4ae5e1dd3e3e7e86bcae4b2b13447dad2da43f0",
    7: "10d0c29a0de972cf400398f2056796946aab36ddadd2532cb819010b23ee704a",
    8: "cb79781ddb9d08171dfd9d2aa8d784332e76a56a36fc2bf301a1e89a68f9d4d0",
}


def fetch(cache, filename, url, digest):
    path = cache / filename
    if not path.exists():
        cache.mkdir(parents=True, exist_ok=True)
        with urlopen(url, timeout=60) as response:
            data = response.read()
    else:
        data = path.read_bytes()
    if hashlib.sha256(data).hexdigest() != digest:
        raise ValueError(f"Unexpected bytes for {url}")
    if not path.exists():
        path.write_bytes(data)
    return data


def retain(name, header, rows, write):
    text = io.StringIO()
    writer = csv.writer(text, lineterminator="\n")
    writer.writerow(header.split())
    writer.writerows(rows)
    path = RESULTS / f"{name}.csv"
    if write:
        path.write_text(text.getvalue())
    elif path.read_text() != text.getvalue():
        raise ValueError(f"{path} differs from extraction")


def extract(cache, write):
    t = {}
    for n, digest in DIGESTS.items():
        suffix = "mrt" if n <= 3 else "ascii"
        url = f"{BASE}ajab0ca0t{n}_{suffix}.txt"
        t[n] = fetch(cache, f"t{n}", url, digest).decode().splitlines()

    for n, name, fields, offset, ids in [
        (7, "states", "mass x y z vx vy vz", 5, "ABbdc"),
        (8, "jacobi", "a e i omega node f M lambda", 6, "Bbdc"),
    ]:
        rows = [
            line.strip().split("\t")[1:]
            for line in t[n][offset : offset + len(fields.split())]
        ]
        retain(name, "body " + fields, zip(ids, *rows, strict=True), write)

    # Fixed widths from the MRTs preserve missing fields. Convert 1-based starts.
    for n, name, header, starts, count in [
        (
            1,
            "rv",
            "time raw raw_error corrected error instrument",
            [24, 35, 43, 49, 57, 63],
            15,
        ),
        (
            2,
            "transits",
            "body cycle time error_min hours error_h fit fit_h impact note",
            [1, 3, 8, 19, 25, 31, 36, 47, 53, 58],
            43,
        ),
        (
            3,
            "eclipses",
            "cycle raw corrected error_min cycle2 secondary error2_min",
            [1, 7, 18, 29, 34, 45, 56],
            197,
        ),
    ]:
        rows = []
        for line in t[n][-count:]:
            fields = [
                line[a - 1 : b - 1].strip() for a, b in zip(starts, starts[1:] + [100])
            ]
            if n == 2:
                fields[0] = dict(i="b", m="d", o="c")[fields[0]]
            rows.append(fields)
        retain(name, header, rows, write)

    # Preserve signed limits, including the missing minus on d's period.
    import re

    limits = []
    for n, index, label, bodies in [
        (5, 5, "period_d", "Bbdc"),
        (5, 6, "conj_d", "Bbdc"),
        (5, 7, "ecosw", "Bbdc"),
        (5, 8, "esinw", "Bbdc"),
        (5, 9, "inc_deg", "Bbdc"),
        (5, 10, "node_deg", "Bbdc"),
        (5, 11, "mass_ratio", "B"),
        (5, 14, "r_over_a", "AB"),
        (5, 15, "ra_over_r", "ABbdc"),
        (6, 12, "mass", "ABbdc"),
        (6, 13, "radius", "ABbdc"),
    ]:
        for body, value in zip(bodies, t[n][index].split("\t")[1:]):
            if "cdots" in value:
                continue
            limits.append(
                [body, label, *re.findall(r"[-+]?\d+\.?\d*", value.replace("{", ""))]
            )
    limits = [r + [""] * (5 - len(r)) for r in limits]
    retain("limits", "body parameter value lower upper", limits, write)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("cache", type=Path)
    parser.add_argument("--write", action="store_true")
    args = parser.parse_args()
    extract(args.cache, args.write)
