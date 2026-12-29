"""Fast control, model and surface tests. Works without a bake or graphics."""

import json
import os
import shutil
import subprocess
import tempfile
import unittest
from pathlib import Path

import numpy as np

from bake import normals
from controls import plan, ray, save
from verify import verify
from workspace import CHECKOUT, reserve


class TestSurface(unittest.TestCase):
    def test_ray(self):
        np.testing.assert_allclose(ray(588.142, 631.651), [-52.145916, 0])
        self.assertGreater(ray(680, 620)[0], ray(615, 620)[0])
        self.assertGreater(ray(660, 450)[1], ray(660, 520)[1])

    def test_controls(self):
        paths = plan()["paths"]
        self.assertEqual(len(paths), len({p["id"] for p in paths}))
        sheets = [x for x in paths if x["kind"] == "plate"]
        self.assertEqual([s["id"] for s in sheets], ["Crown", "Keel"])
        self.assertTrue(all(p["closed"] for p in sheets))
        self.assertTrue((np.mean(sheets[0]["points"], axis=0) > np.mean(sheets[1]["points"], axis=0)).all())
        self.assertTrue(
            any(abs(a[0] - b[0]) > 180 for p in paths for a, b in zip(p["points"], p["points"][1:]))
        )

    def test_archive(self):
        with tempfile.TemporaryDirectory() as t:
            folder = Path(t)
            save(folder / "one.json")
            save(folder / "two.json", folder / "one.json")
            self.assertEqual((folder / "one.txt").read_bytes(), (folder / "two.txt").read_bytes())
            invalid = plan()
            invalid["paths"][1]["points"][1][1] = 91
            path = folder / "invalid.json"
            path.write_text(json.dumps(invalid))
            with self.assertRaises(ValueError):
                save(folder / "bad.json", path)
            invalid = plan()
            invalid["paths"][0]["width"] = 0
            path.write_text(json.dumps(invalid))
            with self.assertRaises(ValueError):
                save(folder / "bad.json", path)

    def test_normal_orientation(self):
        x, y = np.meshgrid(np.arange(80, dtype="f"), np.arange(40, dtype="f"))
        # Surface rises east and north. Outward normal points west and south.
        for key in ["maps", "step", "edge"]:
            a = normals(1200 * (x - y), 80, 40, key, 10.0)
            self.assertTrue((a[20, 40, :2] < 127).all())
            self.assertGreater(a[20, 40, 2], 128)

    def test_spherical_identity(self):
        src = Path(__file__).parent
        with tempfile.TemporaryDirectory() as t:
            work = Path(t)
            save(work / "test.json")
            subprocess.run(
                [
                    os.getenv("CXX", "clang++"),
                    "-std=c++17",
                    "-O2",
                    "-ffp-contract=off",
                    str(src / "probe.cpp"),
                    "-o",
                    str(work / "probe"),
                ],
                check=True,
            )
            checks = json.loads(subprocess.check_output([str(work / "probe"), str(work / "test.txt")]))
            self.assertLess(max(checks["wrap_max"], checks["pole_max"]), 1e-3)


class TestBuild(unittest.TestCase):
    def test_reserve(self):
        with tempfile.TemporaryDirectory() as t:
            root = Path(t)
            link = root / "checkout"
            link.symlink_to(CHECKOUT, target_is_directory=True)
            for path in (Path("relative"), CHECKOUT / "maps", link / "maps"):
                with self.subTest(path=path), self.assertRaises(ValueError):
                    reserve(path)
            out = reserve(root / "maps")
            self.assertTrue(out.is_dir())
            with self.assertRaises(FileExistsError):
                reserve(out)

    def test_release(self):
        with tempfile.TemporaryDirectory() as t:
            release = Path(t)
            web = release / "web"
            for size in ("2k", "4k", "lean"):
                (web / size).mkdir(parents=True)
            for channel, size, extension in (
                ("albedo", "4k", "jpg"),
                ("normal", "2k", "jpg"),
                ("roughness", "2k", "png"),
            ):
                src = CHECKOUT / f"public/static/textures/planets/trappist-1f-{channel}-{size}.{extension}"
                for folder in ("lean", size):
                    shutil.copyfile(src, web / folder / f"{channel}.{extension}")
            self.assertEqual(verify(release)["totalBytes"], 1_792_364)
            extra = web / "lean/height.png"
            extra.touch()
            with self.assertRaisesRegex(ValueError, "channel set"):
                verify(release)
            extra.unlink()
            for path in (web / "lean/normal.jpg", web / "2k/roughness.png"):
                original = path.read_bytes()
                path.write_bytes(original[:-1])
                with self.subTest(path=path), self.assertRaisesRegex(ValueError, "SHA-256 mismatch"):
                    verify(release)
                path.write_bytes(original)
            (web / "lean/normal.jpg").unlink()
            with self.assertRaisesRegex(ValueError, "channel set"):
                verify(release)


if __name__ == "__main__":
    unittest.main()
