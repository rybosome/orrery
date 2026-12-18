"""Offline controls for the OPAL recovery, coordinate system, packaging and approval lock."""

import io
import json
import unittest
import warnings
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import patch

import bake
import fetch
import numpy as np
import phase
import verify
import views
from PIL import Image


class FieldControls(unittest.TestCase):
    def test_archive_inventory(self):
        products = fetch.OPAL["fits"]
        self.assertEqual(len(products), 11)
        self.assertEqual(len(fetch.OPAL["notes"]), 2)
        for name, item in products.items():
            self.assertIn(item["id"], name)
            self.assertIn(item["notes"], fetch.OPAL["notes"])
            self.assertEqual((item["width"], item["height"]), (1800, 900))
            self.assertEqual(len(bytes.fromhex(item["sha256"])), 32)
            self.assertTrue(item["url"].endswith("/" + name))
            self.assertGreater(item["end"], item["start"])

    def test_reject_changed_local_file(self):
        with TemporaryDirectory() as tmp, patch("fetch.urlopen") as network:
            root = Path(tmp)
            note = root / next(iter(fetch.OPAL["notes"]))
            note.write_text("unrecognized")
            with self.assertRaisesRegex(ValueError, "SHA-256 mismatch"):
                fetch.fetch(root)
            self.assertEqual(note.read_text(), "unrecognized")
            network.assert_not_called()
            with self.assertRaises(FileExistsError):
                bake.bake(root, root)

    def test_bad_download_leaves_no_partial_file(self):
        with TemporaryDirectory() as tmp, patch("fetch.urlopen", return_value=io.BytesIO(b"bad")):
            with self.assertRaisesRegex(ValueError, "SHA-256 mismatch"):
                fetch.fetch(Path(tmp))
            self.assertEqual(list(Path(tmp).iterdir()), [])

    def test_incomplete_archive_stays_offline(self):
        with TemporaryDirectory() as tmp, patch("fetch.urlopen") as network:
            root = Path(tmp)
            with self.assertRaises(FileNotFoundError):
                fetch.fetch(root / "subset", root)
            network.assert_not_called()
            self.assertEqual(list((root / "subset").iterdir()), [])

    def test_spectral_weights(self):
        # The four laboratory pivots constrain a piecewise linear spectrum.
        # Verify the fixed quadrature independently of the source images.
        with warnings.catch_warnings():
            warnings.filterwarnings("ignore", message='"Matplotlib" related API features')
            import colour

        palette = json.loads(Path(__file__).with_name("palette.json").read_text())
        nm = palette["pivots"]
        shape = colour.SpectralShape(380, 780, 1)
        xyz = colour.MSDS_CMFS["CIE 1931 2 Degree Standard Observer"].copy().align(shape).values
        light = colour.SDS_ILLUMINANTS["D65"].copy().align(shape).values
        basis = np.column_stack([np.interp(np.arange(380, 781), nm, row) for row in np.eye(4)])
        matrix = (
            basis.T @ (light[:, None] * xyz) @ colour.RGB_COLOURSPACES["sRGB"].matrix_XYZ_to_RGB.T
        )
        matrix /= matrix.sum(axis=0)
        np.testing.assert_allclose(matrix, palette["matrix"], rtol=0, atol=1e-12)

    def test_eastward_motion_across_the_seam(self):
        a = np.zeros((1, 1800))
        a[0, -2] = 1
        b = np.roll(a, 5, axis=1)
        self.assertEqual(phase.correlate(a, b).argmax(), 5)
        self.assertEqual(phase.correlate(b, a).argmax(), 1795)
        np.testing.assert_array_equal(phase.correlate(a, 0 * a), 0)

    def test_wrap_longitude_and_clamp_latitude(self):
        m = np.zeros((2, 4, 3), dtype="u2")
        m[0, 0, :] = 65535
        lon = np.array([180, -180, -135, -135])
        lat = np.array([90, 90, 45, -90])
        values = views.mapsample(m, lon, lat)
        np.testing.assert_allclose(values[:, 1], [0.5, 0.5, 1.0, 0.0])

    def test_harmonic_phase_in_east_longitude(self):
        longitude = 360 * (np.arange(1800) + 0.5) / 1800 - 180
        color = 0.6 + 0.03 * np.cos(np.radians(6 * longitude + 149))
        rgb = np.repeat(np.rint(65535 * color)[None, :, None], 3, axis=2)
        result = verify.analyze(rgb, np.array([78.5]), 78.5, 6)
        self.assertEqual(result["peakOrder"], 6)
        self.assertAlmostEqual(result["phaseDeg"], 149, places=2)

    def test_reduce_color_and_optics_in_linear_light(self):
        # Alternating white and black columns average to half the linear signal.
        with TemporaryDirectory() as tmp:
            path = Path(tmp)
            raw = path / "field.raw"
            field = np.zeros((64, 128, 3), dtype="<u2")
            field[:, ::2] = 65535
            field.tofile(raw)
            for name, code in [("color", 188), ("optics", 128)]:
                png = path / (name + ".png")
                bake.pack(raw, name, 128, 64, png, 0)
                with Image.open(png) as im:
                    self.assertEqual(im.size, (64, 32))
                    np.testing.assert_array_equal(np.asarray(im), code)

    def test_benchmark_controls_and_missing_data(self):
        b2 = json.loads(views.benchmark.read_text())
        self.assertEqual(b2["sliders"], bake.settings["approval"])
        self.assertEqual(b2["preset"]["name"], bake.settings["preset"])
        with TemporaryDirectory() as tmp:
            report = verify.approved(Path(tmp))
            self.assertEqual(len(report), 23)
            self.assertFalse(any(row["exact"] for row in report.values()))


if __name__ == "__main__":
    unittest.main()
