"""Offline regression checks using synthetic samples and the pinned control records."""

import unittest
from pathlib import Path
from tempfile import TemporaryDirectory

import numpy as np
from PIL import Image

import ansa
import bake
import basis
import fetch
import pack
import photometry
import precision
import verify


class RingPipeline(unittest.TestCase):
    def test_inputs(self):
        for name, record in fetch.SOURCES.items():
            self.assertEqual(name, Path(record["url"]).name)
            self.assertTrue(record["url"].startswith("https://"))
            self.assertRegex(record["sha256"], r"^[a-f0-9]{64}$")
        with TemporaryDirectory() as folder:
            cache = Path(folder)
            first = cache / next(iter(fetch.SOURCES))
            first.write_bytes(b"incorrect")
            with self.assertRaisesRegex(ValueError, "SHA-256 mismatch"):
                fetch.fetch(cache)
            self.assertEqual(first.read_bytes(), b"incorrect")

    def test_iss_header(self):
        # A detached label alone would put the image on the second record.
        with TemporaryDirectory() as folder:
            path = Path(folder) / "synthetic.IMG"
            path.with_suffix(".LBL").write_text("UNITS = 'I/F'\nSAMPLE_TYPE = PC_REAL")
            label = b"FORMAT='REAL' REALFMT='RIEEE' LBLSIZE=512 RECSIZE=8 NLB=1 NB=1 NBB=0 EOL=0 NS=2 NL=2"
            data = np.array([[-0.001, 0.06], [0.09, 0.18]], dtype="<f4")
            path.write_bytes(label.ljust(512) + b"metadata" + data.tobytes())
            np.testing.assert_array_equal(ansa.load(path), data)

    def test_grid_and_region_ids(self):
        np.testing.assert_array_equal(basis.X, 66500.5 + np.arange(75000))
        for radius, i in [
            (66900, 6),
            (74491, 1),
            (91975, 2),
            (117570, 3),
            (122050, 4),
            (136770, 7),
            (139500, 0),
            (140224, 5),
            (140840, 0),
        ]:
            self.assertEqual(basis.REGIONS[radius - 66500], i)

    def test_fractional_cell_weights(self):
        samples = np.array([[1.0], [0.0], [0.0], [0.0], [1.0]])
        np.testing.assert_allclose(bake.down(samples, 3)[:, 0], [0.6, 0, 0.6])
        self.assertAlmostEqual(bake.down(samples, 1).item(), samples.mean())

    def test_transmission_precedes_filtering(self):
        # Half of each radial bin is empty, half has a finite optical depth.
        depth = np.tile([0.0, 0.17], len(basis.X) // 2)
        scatter = np.full((len(depth), 3), 0.5)
        atlas = bake.pyramid(depth, scatter, width=4)
        packed = pack.encode(atlas, 2)
        pack.verify(packed, atlas)
        for knot in (0, 7, 19, 31):
            mu = (knot / 31) ** 4
            u = 0.17 / mu if knot else 600
            r, g, b = packed[knot, 0] / 255
            self.assertAlmostEqual(
                r + (b - 128 / 255) / 254, (1 + np.exp(-u)) / 2, delta=8e-6
            )
            self.assertAlmostEqual(g / np.e, 0.5 * u * np.exp(-u), delta=0.00075)

    def test_quadrature_and_equal_angles(self):
        comparison = precision.gauss()
        self.assertEqual(comparison["casesEach"], 810)
        for face in ("lit", "unlit"):
            self.assertLess(comparison[face]["max"], 1e-10)
        tau = np.array([0.0, 0.05, 0.5, 5.0])
        m = 0.25
        single, _, T = photometry.emergent(tau, m, m, 0.0, False)
        np.testing.assert_allclose(single, photometry.phase(0.0) * T * tau / m)

    def test_oblate_shadow(self):
        # Along the equator of the viewing plane, the 1-bar figure extends
        # farther from the center than it does toward the north pole.
        points = np.array([[-100000.0, 56000, 0], [-100000, 0, 56000], [100000, 0, 0]])
        np.testing.assert_array_equal(
            photometry.rays(points, np.array([1.0, 0, 0])), [True, False, False]
        )

    def test_encoded_and_decoded_hashes(self):
        with TemporaryDirectory() as folder:
            path = Path(folder) / "profile.png"
            im = Image.fromarray(np.zeros((68, 128, 3), dtype=np.uint8))
            im.save(path, compress_level=1)
            a = verify.fingerprint(path)
            im.save(path, compress_level=9)
            b = verify.fingerprint(path)
            self.assertNotEqual(a["sha256"], b["sha256"])
            self.assertEqual(a["decodedSha256"], b["decodedSha256"])
            im.putpixel((31, 1), (0, 0, 1))
            im.save(path)
            self.assertNotEqual(
                a["decodedSha256"], verify.fingerprint(path)["decodedSha256"]
            )


if __name__ == "__main__":
    unittest.main()
