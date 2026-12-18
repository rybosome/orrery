"""Offline controls for the field pipeline. No image or network fixtures needed."""

import io
import unittest
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import patch

import numpy as np

import audit
import bake
import benchmark
import fetch
import recover
import verify


class FieldControls(unittest.TestCase):
    def test_filter_order(self):
        self.assertEqual(recover.NAMES, ("395n", "467m", "502n", "631n", "658n", "547m", "q889n"))
        self.assertEqual(recover.W.shape, (5, 3))
        for band in recover.NAMES:
            spec = fetch.OPAL["fits"][f"2019a-{band}.fits"]
            self.assertEqual(spec["header"]["FILTER"], "F" + band.upper())
            self.assertTrue(spec["url"].endswith("/" + spec["id"]))
            self.assertEqual(len(bytes.fromhex(spec["sha256"])), 32)

    def test_observer_frame(self):
        # The central ray sees the equator, north goes toward lower rows and the Sun
        # projects toward increasing east longitude. A ray beyond the limb misses.
        x = np.array([[0.0, 0.0, 0.25, 1.1]])
        y = np.array([[0.0, 0.25, 0.0, 0.0]])
        west = benchmark.benchmark["centralMeridianW"]
        (rows, cols), mu0, mu, disc = benchmark.geometry(x, y, west)
        self.assertTrue(np.array_equal(disc, [[True, True, True, False]]))
        self.assertAlmostEqual(rows[0, 0], 899.5)
        self.assertAlmostEqual(cols[0, 0], (360 - west) * 10 - 0.5)
        self.assertAlmostEqual(mu[0, 0], 1.0)
        self.assertAlmostEqual(mu0[0, 0], np.cos(np.radians(40)))
        self.assertLess(rows[0, 1], rows[0, 0])
        self.assertGreater(cols[0, 2], cols[0, 0])
        self.assertGreater(mu0[0, 2], mu0[0, 0])

    def test_preserve_originals(self):
        with TemporaryDirectory() as d, patch("fetch.urlopen") as get:
            root = Path(d)
            first = next(iter(fetch.OPAL["fits"]))
            original = root / first
            original.write_bytes(b"outside data")
            with self.assertRaisesRegex(ValueError, "SHA-256 mismatch"):
                fetch.fetch(root)
            get.assert_not_called()
            self.assertEqual(original.read_bytes(), b"outside data")

    def test_bad_archive_response(self):
        with TemporaryDirectory() as d, patch("fetch.urlopen", return_value=io.BytesIO(b"error")):
            root = Path(d)
            with self.assertRaisesRegex(ValueError, "SHA-256 mismatch"):
                fetch.fetch(root)
            self.assertEqual(list(root.iterdir()), [])

    def test_precision_and_color_transfer(self):
        field = np.linspace(0, 1, num=64 * 48 * 3, dtype="f").reshape(64, 48, 3)
        with TemporaryDirectory() as d:
            path = Path(d) / "plane.png"
            bake.png16(path, field, False)
            raw = audit.decode(path)
            np.testing.assert_array_equal(raw, np.rint(field * 65535))
            bake.png16(path, field * 1.2, True)
            self.assertIn(b"sRGB", path.read_bytes())
            color = audit.linear(audit.decode(path).astype("f") / 65535)
            np.testing.assert_allclose(color, field * 1.2, rtol=0, atol=2.2e-5)

    def test_registered_planes(self):
        # Same linear north/east ramp sampled at different pixel centers.
        def plane(size, west, north, arc):
            y, x = np.mgrid[: size // 2, :size]
            e = west + (x + 0.5) * arc / size
            b = north - (y + 0.5) * arc / size
            return np.rint(np.stack([(e + 180) / 360, (b + 90) / 180, e / 180], axis=-1) * 65535).astype("u2")

        p = (32, 16, 20, 1, 16)
        c = (40, 20, 23, -1, 8)
        result = audit.overlap(plane(32, *p[2:]), plane(40, *c[2:]), p, c, False)
        self.assertGreater(result["texels"], 50)
        self.assertLess(max(result["rms"]), 2 / 65535)
        displaced = audit.overlap(plane(32, *p[2:]), plane(40, 24, -1, 8), p, c, False)
        self.assertGreater(max(displaced["rms"]), 0.005)

    def test_longitude_wrap(self):
        data = np.array([[[0.0, 1.0, 2.0], [1.0, 2.0, 3.0], [2.0, 3.0, 4.0]]])
        x = np.array([-0.5, 2.5])
        values = audit.sample(data, x, np.zeros_like(x))
        np.testing.assert_allclose(values, [[1.0, 2.0, 3.0], [1.0, 2.0, 3.0]])

    def test_verify_must_find_all_outputs(self):
        with TemporaryDirectory() as d:
            report = verify.verify(Path(d))
            self.assertEqual(len(report), 38)
            self.assertFalse(any(row["exact"] for row in report.values()))


if __name__ == "__main__":
    unittest.main()
