import hashlib
import json
import os
import subprocess
import tempfile
import unittest
from pathlib import Path

import numpy as np

from audit import scalar_probes
from controls import plan, ray, save
from drainage import profiles
from surface import fit, xyz
from workspace import CHECKOUT, external, reserve

SOURCE = Path(__file__).resolve().parent
APPROVED = CHECKOUT / "docs/planet-art/trappist-1g/approved"


class Surface(unittest.TestCase):
    def test_projection(self):
        self.assertEqual(ray(626.738, 631.062), [-50.91032, 0])
        a, b = ray(320, 795)
        self.assertAlmostEqual(a, -78.06, delta=0.02)
        self.assertAlmostEqual(b, -13.71, delta=0.02)
        self.assertTrue(ray(702, 631)[0] > -50.91)
        self.assertTrue(ray(627, 227)[1] > 0)

    def test_seam_and_poles(self):
        for lat in (-90, 0, 90):
            p = xyz(np.array([[-180, lat], [180, lat]]))
            np.testing.assert_allclose(p[0], p[1], atol=1.0e-14)

    def test_control_roundtrip(self):
        model, drops = plan()
        self.assertEqual(len(model["paths"]), 241)
        self.assertEqual(len(drops), 12)
        self.assertEqual(len(set(p["id"] for p in model["paths"])), 241)
        with tempfile.TemporaryDirectory() as d:
            path = Path(d) / "controls.json"
            root = reserve(Path(d) / "first")
            save(root / "controls.json")
            save(path, root / "controls.json")
            for file in ("controls.txt", "controls.json", "drainage.json"):
                self.assertEqual((Path(d) / file).read_bytes(), (root / file).read_bytes())
            model["paths"][0]["points"][0][0] = 199
            path.write_text(json.dumps(model))
            with self.assertRaises(ValueError):
                save(path, path)

    def test_terrain_kernel(self):
        with tempfile.TemporaryDirectory() as d:
            root = Path(d)
            model, drops = save(root / "controls.json")
            fit(model, drops, root / "ice.bin")
            result = scalar_probes(root)
            self.assertEqual(result["directions_per_test"], 4097)
            self.assertLess(max(result["wrap_max"], result["pole_max"]), 0.001)

    def test_trace(self):
        with tempfile.TemporaryDirectory() as d:
            out = Path(d) / "trace.json"
            subprocess.run(
                ["node", SOURCE / "trace.cjs", APPROVED / "C3b.png", out], stdout=subprocess.PIPE, check=True
            )
            self.assertEqual(
                json.loads(out.read_text()), json.loads((SOURCE / "shorelines.json").read_text())
            )

    def test_fresh_work_paths(self):
        with self.assertRaises(ValueError):
            external(Path("relative"))
        with self.assertRaises(ValueError):
            external(CHECKOUT / "output")
        with tempfile.TemporaryDirectory() as d, self.assertRaises(FileExistsError):
            reserve(Path(d))

    @unittest.skipUnless(os.environ.get("RELEASE"), "Set RELEASE to a completed numerical bake")
    def test_descending_ice(self):
        lines = profiles(Path(os.environ["RELEASE"]), 5)
        self.assertEqual(len(lines), 12)
        for name, record in lines.items():
            self.assertIn("maps", record["height"])
            for area, data in record["height"].items():
                with self.subTest(path=name, chart=area):
                    self.assertLess(data["worstRise_m"], 0)
                    self.assertLess(data["maxRock"], 0.01)

    def test_approved_files(self):
        for id, sha in [
            ("C3b", "2325bc9058efc97691067051492996b6d2ca6055c4b5de9cbdd728bd73efe008"),
            ("R1", "c5cb44ac86b986b6684873fb9bd8918ce821178aca1b269364d092303047ece4"),
            ("L1", "1d3805d7e82cb6c3427d941003a95bff3734e960acf652bac2f68bb9edc29a1f"),
        ]:
            self.assertEqual(hashlib.sha256((APPROVED / (id + ".png")).read_bytes()).hexdigest(), sha)


if __name__ == "__main__":
    unittest.main()
