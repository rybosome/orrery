"""Check the two linear RGB anchors from local, independently obtained spectra."""

import hashlib
import json
from argparse import ArgumentParser
from pathlib import Path

import numpy as np

inputs = {
    "ASTMG173.csv": "91964ac23c0ec82dbbda4a7f160a5f5faf551dfe18ffae7e2446d74b57ee7859",
    "CIE_xyz_1931_2deg.csv": "fa663e3535a7e0763a745993a1f0a192eb0275ac46ad2d1befd7626841e713c1",
    "uranus_albedo.csv": "dc537c2de42b286df46d86e88af47b47d6077e3310a9884bb32e6930e05d866d",
    "neptune_albedo.csv": "62f3ccf7399644ad6132844a775b3fc92b18ff3c4f5ea1be6f40ecbdab8275c2",
}


def load(directory, filename, header):
    path = directory / filename
    assert hashlib.sha256(path.read_bytes()).hexdigest() == inputs[filename], path
    return np.loadtxt(path, delimiter=",", skiprows=header).T


if __name__ == "__main__":
    parser = ArgumentParser(description=__doc__)
    parser.add_argument(
        "directory", type=Path, help="Folder with the four CSVs listed in README.md"
    )
    source = parser.parse_args().directory
    expected = json.loads(Path(__file__).with_name("albedo.json").read_text())

    # Trapezoidal weights on a 0.1 nm grid. The spacing cancels in Y normalization.
    w = np.linspace(360, 830, 4701)
    xyz = load(source, "CIE_xyz_1931_2deg.csv", 0)
    cmfs = np.array([np.interp(w, xyz[0], row) for row in xyz[1:]])
    cmfs[:, [0, -1]] *= 0.5
    sun = np.interp(w, *load(source, "ASTMG173.csv", 2)[:2])
    white_y = (cmfs @ sun)[1]
    # CSS Color 4 XYZ to linear sRGB, without a chromatic adaptation step.
    matrix = np.array(
        [
            [12831 / 3959, -329 / 214, -1974 / 3959],
            [-851781 / 878810, 1648619 / 878810, 36519 / 878810],
            [705 / 12673, -2585 / 12673, 705 / 667],
        ]
    )
    for planet, anchor in expected.items():
        um, albedo = load(source, planet + "_albedo.csv", 1)
        assert np.all(np.diff(um) >= 0)
        reflected = sun * np.interp(w, 1000 * um, albedo)
        rgb = matrix @ (cmfs @ reflected / white_y)
        np.testing.assert_allclose(rgb, anchor, rtol=0, atol=1e-12)
        print(planet, rgb)
