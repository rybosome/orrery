"""Fast offline tests for a clean checkout. No renderer or compiler required."""

import os
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

import prepare
from controls import strokes
from edgeviews import offsets


class GeometryTests(unittest.TestCase):
    def test_authoring_controls(self):
        original = (prepare.SOURCE / "geography.hpp").read_text()
        records = strokes(original)
        self.assertEqual((len(records), sum(len(row[2]) for row in records)), (115, 525))
        self.assertEqual(prepare.revised_header(original, original), original)
        changed = original.replace("{-21,45,1.1}", "{-20.95,45,1.1},{-19,43,2}")
        self.assertNotEqual(original, changed)
        self.assertEqual(prepare.revised_header(original, changed), changed)
        for bad in [
            original + "#include <vector>\n",
            original.replace("SCARP,1,", "SCARP,2,"),
            original.replace("line(MASS", "line(PLAIN", 1),
            original.replace("{-21,45,1.1}", "{-21,45,-1}"),
            original.replace("{-21,45,1.1}", "{-21,45,abs(3)}"),
            original.replace("{-21,45,1.1}", "{-15,38,2}"),
            original.replace("{-21,45,1.1}", "{-11,30,4}"),
        ]:
            with self.assertRaises(ValueError):
                prepare.revised_header(original, bad)

    def test_survey_crops(self):
        for span in (1600, 360, 300):
            record = offsets(span, 5026, 2048)
            a, b, c = record["feather_offsets_px"].values()
            self.assertTrue(0 < a < b < c < 1024)
            centers = record["centers_px"]
            step = round(b)
            self.assertEqual(centers["North"], [1024, 1024 - step])
            self.assertEqual(centers["South"], [1024, 1024 + step])
            self.assertEqual(centers["East"], [1024 + step, 1024])
            self.assertEqual(centers["West"], [1024 - step, 1024])


class StagingTests(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.home = Path(temp.name).resolve()
        self.output = self.home / "new output"

    def test_checkout_and_existing_destinations(self):
        alias = self.home / "alias"
        alias.symlink_to(prepare.REPO, target_is_directory=True)
        dangling = self.home / "dangling"
        dangling.symlink_to(self.output)
        for target in (Path("relative"), self.home, alias / "build", prepare.REPO / "build", dangling):
            with self.assertRaises(ValueError):
                prepare.prepare(target)
        self.assertFalse(self.output.exists())

    def test_staged_revision(self):
        original = (prepare.SOURCE / "geography.hpp").read_text()
        revised = self.home / "revision.hpp"
        revised.write_text(original + "#error injected\n")
        with self.assertRaises(ValueError):
            prepare.prepare(self.output, revised)
        self.assertFalse(self.output.exists())
        revised.write_text(original.replace("{-21,45,1.1}", "{-20.5,45,1.1}"))
        prepare.prepare(self.output, revised)
        self.assertEqual(revised.read_bytes(), (self.output / "src/geography.hpp").read_bytes())
        for source in prepare.REFERENCES:
            self.assertEqual(
                (prepare.APPROVED / source).read_bytes(), (self.output / "approved" / source).read_bytes()
            )

        prepare.prepare(self.output, resume=True)
        (self.output / "src/geography.hpp").write_text(original)
        with self.assertRaisesRegex(ValueError, "Source changed"):
            prepare.prepare(self.output, resume=True)

    def test_resume_and_settings(self):
        env = {"PATH": os.environ["PATH"], "PYTHON": sys.executable, "STAGES": "prepare"}

        def launch(**overrides):
            return subprocess.run(
                ["bash", prepare.SOURCE / "rebuild.sh", self.output],
                env={**env, **overrides},
                cwd=self.home,
                capture_output=True,
                text=True,
            )

        created = launch()
        self.assertEqual(created.returncode, 0, created.stderr)
        self.assertTrue((self.output / ".stages/prepare.done").is_file())
        self.assertNotEqual(launch().returncode, 0)
        resumed = launch(RESUME="1")
        self.assertEqual(resumed.returncode, 0, resumed.stderr)
        for name in ("settings.env", "focus-boxes.json", "plates.swift", "terrain.cpp"):
            staged = self.output / "src" / name
            original = (prepare.SOURCE / name).read_bytes()
            self.assertEqual(staged.read_bytes(), original)
            staged.write_text("different source")
            self.assertIn("Source changed", launch(RESUME="1").stderr)
            staged.write_bytes(original)
        (self.output / "approved" / prepare.REFERENCES[0]).write_text("different image")
        self.assertIn("Approved source changed", launch(RESUME="1").stderr)

    def test_missing_benchmark(self):
        with patch.object(prepare, "APPROVED", self.home):
            with self.assertRaisesRegex(ValueError, "Missing approved artwork"):
                prepare.prepare(self.output)
        self.assertFalse(self.output.exists())


if __name__ == "__main__":
    unittest.main()
