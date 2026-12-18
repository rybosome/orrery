"""Exercise the station register and light calculations without Blender or source data."""

import json
import unittest

import numpy as np

from checks.exchange import cloud_ring, ring_cloud, slab
from checks.verify import APPROVED, crossings
from rebuild import BENCHMARK, HERE


class Studio(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.views = json.loads(BENCHMARK.read_text())["views"]
        cls.extra = json.loads((HERE / "additional.json").read_text())

    def test_camera_geometry(self):
        views = self.views | self.extra
        self.assertEqual(len(views), 38)
        self.assertEqual(views.keys(), APPROVED["stations"].keys())
        for name, row in views.items():
            with self.subTest(view=name):
                eye = np.array(row["cameraKm"]) / 60268
                back = eye / row["distanceEquatorial"]
                up = np.array(row["cameraUp"])
                sun = np.array(row["sunUnit"])
                for vector in (back, up, sun):
                    self.assertAlmostEqual(np.linalg.norm(vector), 1)
                self.assertAlmostEqual(back @ up, 0)
                phase = np.degrees(np.arccos(np.clip(back @ sun, -1, 1)))
                self.assertAlmostEqual(phase, row["phaseDeg"], delta=1e-5)
                fov = np.degrees(2 * np.arctan(row["height"] / (2 * row["focalPx"])))
                self.assertAlmostEqual(fov, row["fovBeforeCrop"])

    def test_registered_webgl_preview(self):
        browser = json.loads((HERE.parent / "stations.json").read_text())["stations"]
        self.assertEqual(browser.keys(), self.views.keys())
        for name, row in self.views.items():
            with self.subTest(view=name):
                entry = browser[name]
                self.assertEqual(entry["cropXYWH"][2:], [row["width"], row["height"]])
                self.assertAlmostEqual(
                    entry["studyRollDeg"], row["rollFromNorthTowardEast"]
                )
                for field, other in (
                    ("offsetX", "offsetX"),
                    ("offsetY", "offsetY"),
                    ("fov", "fovBeforeCrop"),
                    ("longitude", "lonE"),
                    ("latitude", "latCentric"),
                    ("distance", "distanceEquatorial"),
                    ("sunLongitude", "sunLon"),
                    ("sunLatitude", "sunLat"),
                ):
                    self.assertAlmostEqual(entry["preview"][field], row[other])

    def test_equal_elevation_and_grazing_limit(self):
        mu = np.array([0, 1e-5, 0.1, 0.3, 0.8])
        for illuminated in (True, False):
            np.testing.assert_array_equal(slab(0, mu, mu, illuminated, 0.5), 0)
            same = slab(0.3, mu, mu, illuminated, -0.5)
            # At grazing incidence, preserving the ratio of the cosines
            # matters even as both approach zero.
            close = slab(0.3, mu * (1 + 1.1e-5), mu, illuminated, -0.5)
            self.assertTrue(np.isfinite(same).all())
            self.assertTrue((same >= 0).all())
            np.testing.assert_allclose(same, close, atol=2e-6)

    def test_single_exchange(self):
        tau = np.full(75000, 0.2)
        material = np.ones_like(tau)
        ringshine = ring_cloud(tau, material, k=10)
        self.assertEqual(ringshine(0, 20, 60)[-2], 0)
        self.assertGreater(ringshine(15, 20, 60)[-2], ringshine(-15, 20, 60)[-2])
        saturnshine = cloud_ring(tau, np.ones(40), k=10)
        self.assertEqual(saturnshine(1.5, 20, 60, 12, 0, 0)[-2], 0)
        self.assertGreater(saturnshine(1.5, 20, 60, 12, 0, 0.3)[-2], 0)

    def test_penumbra_width(self):
        ramp = np.broadcast_to(np.linspace(1, 0, 101), (20, 101))
        np.testing.assert_allclose(crossings(ramp), [[10, 50, 90]] * 4)


if __name__ == "__main__":
    unittest.main()
