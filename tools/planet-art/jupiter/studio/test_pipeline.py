"""Small checks for registration, snapshot round trips and the two independent fits."""

import base64
import json
import os
import tempfile
import unittest
import zlib
from pathlib import Path

import numpy as np

import crescent
import phase
from rebuild import HERE
from routes import stations


class Studio(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.views = stations(Path(os.getenv("ORRERY_REPO", HERE.parents[3])))

    def test_station_register(self):
        names = [k for k in self.views if not k.startswith("phot")]
        self.assertEqual(len(names), 28)
        self.assertEqual(
            set(names), set(json.loads((HERE / "cycles.json").read_text()))
        )
        for row in self.views.values():
            token = row["link"].split("/")[-1]
            decoded = json.loads(
                zlib.decompress(base64.urlsafe_b64decode(token + "=="), wbits=-15)
            )
            self.assertEqual(decoded, row["doc"])
            self.assertEqual(decoded["focusBodyId"], "JUPITER")
            fov = decoded["scale"]["cameraFovDeg"]
            self.assertTrue(30 <= fov <= 90)
            self.assertAlmostEqual(
                row["screen"] / np.tan(np.radians(fov / 2)),
                row["h"] / np.tan(np.radians(row["view"]["fov"] / 2)),
            )

    def test_benchmark(self):
        d = self.views["matched"]
        self.assertAlmostEqual(d["phase"], 40, delta=0.001)
        self.assertLess(abs(d["view"]["sunLatitude"]), 0.001)
        self.assertAlmostEqual(d["view"]["longitude"], 59.2714955241)
        self.assertEqual(d["view"]["etSec"], self.views["wake"]["view"]["etSec"])
        self.assertAlmostEqual(d["doc"]["camera"]["radius"], 0.3288632)
        self.assertEqual(d["view"]["etSec"], 673194879.5)

    def test_fixed_sun(self):
        for i in range(5):
            track = self.views[f"track{i}"]["view"]
            crop = self.views[f"detail{i}"]["view"]
            self.assertAlmostEqual(track["sunLongitude"], 53.7, delta=0.001)
            for name in (
                "longitude",
                "distance",
                "sunLongitude",
                "sunLatitude",
                "etSec",
            ):
                self.assertEqual(track[name], crop[name])

    def test_calibration(self):
        with tempfile.TemporaryDirectory() as path:
            root = Path(path)
            phase.calibrate(root)
            crescent.calibrate(root)
            params = json.loads((root / "phase.json").read_text())
            self.assertLess(params["maxResidual"], 0.006)
            profiles = json.loads((root / "crescent-fit.json").read_text())["profiles"]
            for profile in profiles.values():
                before, after = profile["rms"]["1.25"]
                self.assertLess(after, before / 3)
                self.assertLess(abs(profile["peakRow"] - profile["observedPeakRow"]), 5)


if __name__ == "__main__":
    unittest.main()
