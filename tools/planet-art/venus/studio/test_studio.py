"""Independent checks of the v1 camera registry. No Blender dependency."""

import json
import math
import unittest
from pathlib import Path

HERE = Path(__file__).resolve().parent
R = 6121.8


def dot(a, b):
    return sum(x * y for x, y in zip(a, b, strict=True))


class CameraTests(unittest.TestCase):
    def setUp(self):
        self.poses = json.loads((HERE / "stations.json").read_text())
        self.track = json.loads((HERE / "flight.json").read_text())
        self.reference = json.loads((HERE / "reference.json").read_text())

    def test_pose_registry(self):
        self.assertEqual(list(self.poses), list(self.reference["decodedRGB48"]))
        self.assertEqual(len(self.poses), 42)
        self.assertEqual(sum(k.startswith("sol-") for k in self.poses), 23)
        for name, row in self.poses.items():
            with self.subTest(station=name):
                e, up, right, sun = (row[k] for k in ("eye", "up", "right", "sun"))
                for v in (e, up, right, sun):
                    self.assertAlmostEqual(dot(v, v), 1.0, places=10)
                self.assertAlmostEqual(dot(e, right), 0.0, places=10)
                self.assertAlmostEqual(dot(e, up), 0.0, places=10)
                self.assertAlmostEqual(dot(right, up), 0.0, places=10)
                self.assertAlmostEqual(
                    dot(e, sun), math.cos(math.radians(row["phase"])), places=10
                )
                for i in range(3):
                    j, k = (i + 1) % 3, (i + 2) % 3
                    self.assertAlmostEqual(
                        right[j] * up[k] - right[k] * up[j], e[i], places=10
                    )
                self.assertGreater(row["rangeKm"], R)
                self.assertGreater(row["diameter"], 0)

    def test_focus(self):
        for name in (
            "sol-tilted",
            "sol-focus-j2000",
            "sol-focus-spring",
            "sol-focus-2026",
        ):
            row = self.poses[name]
            self.assertAlmostEqual(row["phase"], 40)
            focal = 0.5 * row["diameter"] * math.sqrt((row["rangeKm"] / R) ** 2 - 1)
            self.assertAlmostEqual(focal, 463 / math.tan(math.radians(25)), places=8)
            self.assertAlmostEqual(row["diameter"] / 926, 0.76)
            lean = math.degrees(math.atan2(row["right"][2], row["up"][2]))
            self.assertAlmostEqual(lean, -21, places=8)
        self.assertEqual(self.poses["sol-focus-j2000"]["etSec"], 0)
        self.assertAlmostEqual(
            self.poses["sol-tilted"]["etSec"], 535760153.36768335, places=1
        )

    def test_flight(self):
        self.assertEqual(len(self.track), 540)
        for i, phase, diameter in [
            (0, 40, 150),
            (84, 40, 295),
            (145, 40, 704),
            (213, 40, 1040),
            (310, 65, 715),
            (353, 90, 704),
            (389, 110, 704),
            (438, 135, 704),
            (510, 155, 704),
        ]:
            self.assertEqual(self.track[i][0], phase)
            self.assertEqual(self.track[i][2], diameter)
        self.assertEqual(self.track[-1][1], 32 * R)
        self.assertEqual(self.track[0], self.track[15])
        self.assertEqual(self.track[-1], self.track[510])
        self.assertTrue(
            all(
                current[0] >= previous[0]
                for previous, current in zip(self.track, self.track[1:])
            )
        )


if __name__ == "__main__":
    unittest.main()
