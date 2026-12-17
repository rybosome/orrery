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


class GeometryTests(unittest.TestCase):
    def test_authoring_controls(self):
        original = (prepare.SOURCE / "geography.hpp").read_text()
        records = strokes(original)
        self.assertEqual((len(records), sum(len(row[2]) for row in records)), (113, 464))
        self.assertEqual(prepare.revised_header(original, original), original)
        changed = original.replace("{-35,-2,3}", "{-34.95,-2,3},{-33,0,4.5}")
        self.assertNotEqual(original, changed)
        self.assertEqual(prepare.revised_header(original, changed), changed)
        for bad in [
            original + "#include <vector>\n",
            original.replace("THRUST,1,", "THRUST,2,"),
            original.replace("line(PLAIN", "line(CRAG", 1),
            original.replace("{-35,-2,3}", "{-35,-2,-1}"),
            original.replace("{-35,-2,3}", "{-35,-2,abs(3)}"),
            original.replace("{-35,-2,3}", "{-26,0,2}"),
            original.replace("{-35,-2,3}", "{-19,-2,4}"),
        ]:
            with self.assertRaises(ValueError):
                prepare.revised_header(original, bad)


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
        revised.write_text(original.replace("{-35,-2,3}", "{-34.5,-2,3}"))
        prepare.prepare(self.output, revised)
        self.assertEqual(revised.read_bytes(), (self.output / "src/geography.hpp").read_bytes())
        for source in ("crossing-study.png", "mixed.png"):
            self.assertEqual(
                (prepare.APPROVED / source).read_bytes(), (self.output / "approved" / source).read_bytes()
            )

    def test_resume_and_settings(self):
        # The optional sibling stage is skipped when B_PRODUCTION is unset.
        # This exercises real staging, settings and resumption at negligible cost.
        env = {"PATH": os.environ["PATH"], "PYTHON": sys.executable, "STAGES": "pair"}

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
        self.assertFalse((self.output / ".stages/pair.done").exists())
        self.assertNotEqual(launch().returncode, 0)
        resumed = launch(RESUME="1")
        self.assertEqual(resumed.returncode, 0, resumed.stderr)
        self.assertIn("changed visual parameters", launch(RESUME="1", PHASE="65").stderr)
        (self.output / "src/terrain.cpp").write_text("different source")
        self.assertIn("Source changed", launch(RESUME="1").stderr)

    def test_missing_benchmark(self):
        with patch.object(prepare, "APPROVED", self.home):
            with self.assertRaisesRegex(ValueError, "Missing approved artwork"):
                prepare.prepare(self.output)
        self.assertFalse(self.output.exists())


if __name__ == "__main__":
    unittest.main()
