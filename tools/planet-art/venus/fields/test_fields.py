"""Small offline controls. Run verify.py for full checks of a regenerated field."""

import io
import unittest
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import patch

import numpy as np

from bake import bake
from observed import observed, ramp
from sources import PRODUCTS, acquire
from verify import seam_test


class FieldControls(unittest.TestCase):
    def test_reject_unpinned_download(self):
        with (
            TemporaryDirectory() as temp,
            patch("sources.urlopen", return_value=io.BytesIO(b"incomplete")),
        ):
            folder = Path(temp)
            with self.assertRaises(ValueError):
                acquire(folder, download=True)
            self.assertEqual(list(folder.iterdir()), [])

    def test_verify_only_and_preserve_local_work(self):
        with TemporaryDirectory() as temp, patch("sources.urlopen") as network:
            folder = Path(temp)
            with self.assertRaises(FileNotFoundError):
                acquire(folder)
            first = folder / next(iter(PRODUCTS))
            first.write_bytes(b"local change")
            with self.assertRaises(ValueError):
                acquire(folder, download=True)
            network.assert_not_called()
            self.assertEqual(first.read_bytes(), b"local change")
            with self.assertRaises(ValueError):
                observed(first)
            with self.assertRaises(FileExistsError):
                bake(first, folder)

    def test_support_taper(self):
        conf = np.linspace(0.0, 1.0, 1001)
        weight = ramp((conf - 0.045) / 0.77)
        np.testing.assert_array_equal(weight[conf <= 0.045], 0)
        np.testing.assert_array_equal(weight[conf >= 0.815], 1)
        self.assertTrue(np.all(np.diff(weight) >= 0))

    def test_seam_distinguishes_a_jump(self):
        lon = 2 * np.pi * (np.arange(1024) + 0.5) / 1024
        even = np.stack([np.cos(lon), np.sin(lon)], axis=0)
        self.assertAlmostEqual(seam_test(even), 1.0, places=8)
        self.assertGreater(seam_test(lon[None, :]), 1000.0)


if __name__ == "__main__":
    unittest.main()
