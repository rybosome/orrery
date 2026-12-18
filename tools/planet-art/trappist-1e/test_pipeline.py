"""Fast offline checks. Standard library only, no Blender, compiler or prior build."""

import json
import math
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

import controls
import stage
import verify


class Geometry(unittest.TestCase):
    def test_registration(self):
        self.assertEqual(controls.ray(596.345, 626.958), (-51.51690792, 0))
        self.assertEqual(controls.regional(0, 0), controls.ray(554, 655))
        self.assertEqual(controls.inner(1536, 1024), controls.regional(629, 419))
        center = controls.regional(768, 512)
        self.assertAlmostEqual(center[0], -44.85, delta=0.15)
        self.assertAlmostEqual(center[1], -8.70, delta=0.15)

    def test_controls(self):
        guides = controls.guides
        self.assertEqual(len(guides), 82)
        self.assertEqual(len({(row["kind"], row["name"]) for row in guides}), len(guides))
        self.assertEqual(sum(row["kind"] == "peak" for row in guides), 10)
        self.assertEqual(sum(row["kind"] == "rise" for row in guides), 9)
        for row in guides:
            for lon, lat in row["points"]:
                self.assertLessEqual(abs(lon), 180)
                self.assertLessEqual(abs(lat), 90)


class Workspace(unittest.TestCase):
    def setUp(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.root = Path(folder.name).resolve()

    def test_isolation(self):
        with self.assertRaises(ValueError):
            stage.stage(Path("relative"))
        with self.assertRaises(ValueError):
            stage.stage(stage.SOURCE / "generated")
        with self.assertRaises(FileExistsError):
            stage.stage(self.root)
        link = self.root / "link"
        link.symlink_to(stage.SOURCE, target_is_directory=True)
        with self.assertRaises(ValueError):
            stage.stage(link / "output")

    def test_custom_controls(self):
        controls.save(self.root, controls.guides)
        src = self.root / "controls.json"
        rows = controls.read_controls(src)
        row = next(row for row in rows if row["kind"] == "peak")
        row["points"][0][0] += 0.004
        src.write_text(json.dumps(rows))
        out = self.root / "fresh build"
        stage.stage(out, src)
        self.assertEqual(controls.read_controls(out / "controls.json"), rows)
        self.assertTrue((out / "src/terrain.cpp").is_file())
        self.assertTrue((out / "src/weather/guides.hpp").is_file())
        self.assertTrue((out / "src/blend/assemble.py").is_file())
        for bad in [0, -1, math.inf]:
            row["radius"] = bad
            src.write_text(json.dumps(rows))
            with self.assertRaises(ValueError):
                controls.read_controls(src)
        src.write_text(json.dumps(list(reversed(controls.guides))))
        with self.assertRaises(ValueError):
            controls.read_controls(src)

    def test_mix_and_verify(self):
        web = self.root / "web"
        public = self.root / "textures"
        public.mkdir()
        for group, size in [("2k", 2048), ("4k", 4096)]:
            folder = web / group
            folder.mkdir(parents=True)
            maps = []
            for name in sorted(verify.CHANNELS):
                tile = name.startswith("strait-")
                target = folder / name
                target.write_bytes((group + name).encode())
                if group == ("2k" if name in verify.REDUCED else "4k"):
                    (public / (verify.PREFIX + name)).write_bytes(target.read_bytes())
                maps.append(
                    {
                        "file": name,
                        "bytes": target.stat().st_size,
                        "sha256": verify.digest(target),
                        "gpu_rgba_mips": 1,
                        "width": size // 2 if tile else size,
                        "height": size // 2,
                        "color": "sRGB" if name.endswith("albedo.jpg") else "linear",
                    }
                )
            (folder / "material.json").write_text(json.dumps({"maps": maps}))
        subprocess.run(
            [sys.executable, "-B", stage.SOURCE / "mixed.py", web], check=True, capture_output=True
        )
        self.assertEqual(verify.check_release(self.root, public)["matches"], 14)
        (public / (verify.PREFIX + "water.png")).write_bytes(b"different")
        with self.assertRaisesRegex(ValueError, "water.png"):
            verify.check_release(self.root, public)


if __name__ == "__main__":
    unittest.main()
