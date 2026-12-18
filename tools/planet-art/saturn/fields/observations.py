"""Verify OPAL geometry, observation times and release calibrations before recovering I/F."""

import re

from astropy.io import fits
from fetch import OPAL, check


def get(directory):
    notes = {}
    for name, item in OPAL["notes"].items():
        path = directory / name
        check(path, item)
        notes[name] = path.read_text()
    maps = {}
    for name, item in OPAL["fits"].items():
        path = directory / name
        check(path, item)
        band = item["id"].split("_")[1].upper()
        row = re.search(r"^" + band + r"\s+([.\d]+)\s+([.\d]+)", notes[item["notes"]], re.MULTILINE)
        if row is None or tuple(map(float, row.groups())) != (item["k"], item["scale"]):
            raise ValueError(f"Unexpected I/F calibration for {name}")
        with fits.open(path, checksum=True) as hdul:
            hdr = hdul[0].header
            if (hdr["FILTER"], hdr["EXPSTART"], hdr["EXPEND"]) != (
                band,
                item["start"],
                item["end"],
            ):
                raise ValueError(f"Unexpected band or exposure for {name}")
            a = hdul[0].data.astype(float) * item["scale"]
            if a.shape != (item["height"], item["width"]):
                raise ValueError(f"Unexpected dimensions for {name}")
            maps[item["id"]] = a
    return maps
