"""Unit checks for the spherical model and optional full release tests."""

import json
import math
import os
import tempfile
import unittest
from pathlib import Path

from controls import export, layout, mark, reg
from rebuild import SOURCE, compare_releases, compile_terrain, digest, directions
from shadows import verify as horizon
from verify import REFERENCE, verify
from workspace import CHECKOUT, reserve

APPROVED = CHECKOUT / "docs/planet-art/trappist-1h/approved"


class MissingRim(unittest.TestCase):
    def test_fixed_reference_inputs(self):
        hashes = {
            "M1d.png": "9d002bf47a6701a2ed63910c0dba5db3ba80c98c8b1df3024992e75720848735",
            "R2.png": "e2ee36cffd8eab3a55ce3e7888a470a352ed77c07240562c1f301640039786e9",
            "L3.png": "9e9b8ba933ae52b5fa260eb643a6b0c0e030f30aece3742e5a48e069b17e55de",
            "THE-MISSING-RIM.md": "898c87d5898ea41e96f671f955d7b3e945225be6f1811757d1c404e9eb01d6ce",
        }
        for name, expected in hashes.items():
            self.assertEqual(digest(APPROVED / name), expected, name)

    def test_spherical_controls(self):
        source = layout()
        self.assertEqual(source["radius"], 4817)
        paths = {p["id"]: p for p in source["paths"]}
        self.assertEqual(len(paths), 121)
        self.assertEqual(sum(p["kind"] == "frost" for p in paths.values()), 18)
        self.assertLess(paths["Cluster"]["points"][0][0], paths["Little witness"]["points"][0][0])
        self.assertLess(paths["Little witness"]["width"], paths["Cluster"]["width"])
        self.assertEqual(paths["Younger eastern basin"]["kind"], "bite")

    def test_projection(self):
        self.assertEqual(mark(627.394, 628.197), [-52.32373589, 0])
        self.assertEqual(reg(768, 512), mark(268, 625))
        cameras = json.loads((SOURCE / "blend/views.json").read_text())
        self.assertEqual(len(cameras), 28)
        station = cameras["window"]
        self.assertEqual(station["sunLon"] - station["lon"], 52)
        self.assertAlmostEqual(station["shiftX"], (268 - 627.394) / 114)
        self.assertAlmostEqual(station["shiftY"], (628.197 - 625) / 114)
        self.assertAlmostEqual(
            76
            / math.tan(math.radians(station["fov"] / 2))
            / math.sqrt(station["distance"] ** 2 - 1),
            1140.778,
        )

    def test_controls_round_trip(self):
        with tempfile.TemporaryDirectory() as folder:
            root = Path(folder)
            export(root)
            copy = reserve(root / "copy")
            export(copy, root / "controls.json")
            for name in ("controls.json", "controls.txt"):
                self.assertEqual(digest(root / name), REFERENCE["release"][name])
                self.assertEqual((copy / name).read_bytes(), (root / name).read_bytes())
            for change in (
                {"points": [[181, 0]]},
                {"points": [[1, 2], [3, 4]]},
                {"strength": -1},
                {"id": "renamed"},
            ):
                model = layout()
                crater = next(path for path in model["paths"] if path["kind"] == "crater")
                crater.update(change)
                edited = root / "edit.json"
                edited.write_text(json.dumps(model))
                with self.assertRaises(ValueError):
                    export(copy, edited)
        with self.assertRaises(ValueError):
            reserve(SOURCE)

    def test_seam_and_poles(self):
        with tempfile.TemporaryDirectory() as folder:
            root = Path(folder)
            export(root)
            data = directions(compile_terrain(root), root, root)
        self.assertEqual(data["count"], 2049)
        wrap, north, south = data["max_difference"]
        self.assertLess(wrap, 0.001)
        self.assertEqual((north, south), (0, 0))

    def test_comparison_detects_pixels_and_encoding(self):
        from PIL import Image

        with tempfile.TemporaryDirectory() as folder:
            a, b = [reserve(Path(folder) / name) for name in ("a", "b")]
            image = Image.new("L", (16, 16), 67)
            image.save(a / "map.png", compress_level=0)
            image.save(b / "map.png", compress_level=6)
            result = compare_releases(a, b)
            self.assertFalse(result["allEqual"])
            self.assertTrue(result["files"][0]["pixelsEqual"])
            image.putpixel((0, 0), 68)
            image.save(b / "map.png")
            self.assertFalse(compare_releases(a, b)["files"][0]["pixelsEqual"])

    def test_shipped_maps(self):
        self.assertEqual(verify()["totalBytes"], 4707563)

    @unittest.skipUnless(os.getenv("RELEASE"), "Set RELEASE to a completed bake")
    def test_complete_release(self):
        root = Path(os.environ["RELEASE"])
        self.assertEqual(verify(root)["releaseFiles"], 34)
        data = {chart: horizon(root, chart) for chart in ("maps", "upper", "region", "south")}
        for chart, group in [("upper", "upper"), ("region", "middle"), ("south", "south")]:
            proof = data[chart][group]["majority"]
            self.assertGreater(proof["pass_count"] / proof["cells"], 0.998)
            full = data["maps"][group]["majority"]
            self.assertEqual(full["cells"], full["pass_count"])
        middle = data["region"]["middle"]["trace"]
        self.assertEqual(middle["pass_count"], middle["cells"])
        self.assertEqual(middle["cells"], 28565)


if __name__ == "__main__":
    unittest.main()
