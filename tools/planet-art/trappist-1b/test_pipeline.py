"""Offline preflight tests. No compiler, Blender or installed browser required."""

import os
import shutil
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

from controls import strokes
from prepare import revised_header

SOURCE = Path(__file__).resolve().parent


class RebuildTests(unittest.TestCase):
    def test_header(self):
        original = (SOURCE / "geography.hpp").read_text()
        records = strokes(original)
        self.assertEqual((len(records), sum(len(item[2]) for item in records)), (92, 408))
        changed = original.replace("{-85,-27,10}", "{-84.95,-27,10}")
        self.assertNotEqual(original, changed)
        self.assertEqual(revised_header(original, changed), changed)
        for invalid in [
            changed + "#include <vector>\n",
            changed.replace("LAVA,8", "LAVA,9"),
            changed.replace("{-84.95,-27,10}", "{-85,-27,-1}"),
        ]:
            with self.assertRaises(ValueError):
                revised_header(original, invalid)

    def test_external_destination(self):
        with tempfile.TemporaryDirectory() as temporary:
            home = Path(temporary)
            repo = home / "sample checkout"
            src = repo / "tools/planet-art/trappist-1b"
            src.mkdir(parents=True)
            for file in SOURCE.iterdir():
                if file.is_file():
                    shutil.copyfile(file, src / file.name)
            alias = home / "alias"
            alias.symlink_to(repo, target_is_directory=True)
            for target in ["relative", repo / "build", alias / "build", home]:
                result = subprocess.run(
                    ["bash", src / "rebuild.sh", target],
                    cwd=repo,
                    env=dict(os.environ, MAPS_ONLY="1", PYTHON=sys.executable, CXX="false"),
                    capture_output=True,
                    check=False,
                    text=True,
                )
                self.assertEqual(result.returncode, 2, result.stderr)
                self.assertIn("output directory", result.stderr)
            self.assertFalse((repo / "build").exists())
            output = home / "new output"
            subprocess.run(
                [sys.executable, "-B", src / "prepare.py", output, src / "geography.hpp"],
                check=True,
                capture_output=True,
            )
            self.assertEqual(
                (src / "geography.hpp").read_bytes(), (output / "src/geography.hpp").read_bytes()
            )


if __name__ == "__main__":
    unittest.main()
