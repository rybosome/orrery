"""Independent reopen test of native motion, including every approved flight frame."""

import json
import math
import sys
from pathlib import Path

import bpy as B
from mathutils import Vector

HERE = Path(__file__).resolve().parent
sys.dont_write_bytecode = True
sys.path.insert(0, str(HERE))
import scene

NAMED = {
    0: "glance",
    84: "focus",
    145: "near",
    213: "fork",
    310: "evening",
    353: "quarter",
    389: "dusk",
    438: "crescent",
    510: "thin",
}


def check_packed():
    for file in (
        "scene.py",
        "graph.py",
        "materials.py",
        "flight.json",
        "stations.json",
    ):
        assert (
            B.data.texts[file].as_string().rstrip()
            == (HERE / file).read_text().rstrip()
        )
    assert not B.data.libraries
    for image in B.data.images:
        if image.source == "FILE":
            assert image.packed_file
    for tree in B.data.node_groups:
        if tree.animation_data:
            assert all(d.driver.type == "AVERAGE" for d in tree.animation_data.drivers)
        assert all(n.bl_idname != "ShaderNodeScript" for n in tree.nodes)


def trajectory(sc):
    track = json.loads(B.data.texts["flight.json"].as_string())
    start = sc.timeline_markers["Passage   •   18 s"].frame
    base = scene.STATIONS["portrait"]
    sun = B.data.objects[scene.SUN_NAME]
    clock = B.data.objects[scene.CLOCK_NAME]
    max_phase = max_dia = max_offset = max_range = 0
    for frame, (phase, km, diameter, x, y) in enumerate(track):
        sc.frame_set(start + frame)
        assert clock["Elapsed h"] == 0
        assert (sun.location.normalized() - Vector(base["sun"])).length < 2e-6
        ob = sc.camera
        pos = ob.matrix_world.translation
        d = pos.length
        axis = ob.matrix_world.to_3x3()
        assert (axis.col[2] - pos.normalized()).length < 2e-6
        assert (axis.col[1] - Vector(base["up"])).length < 2e-6
        actual = math.degrees(pos.angle(sun.location))
        max_phase = max(max_phase, abs(actual - phase))
        max_range = max(max_range, abs(km - d * 6121.8))
        camera = ob.data
        focal = 1024 * camera.lens / camera.sensor_width
        projected = 2 * focal / math.sqrt(d * d - 1)
        max_dia = max(max_dia, abs(projected - diameter))
        max_offset = max(
            max_offset,
            abs(camera.shift_x * 1024 - x * diameter / 2),
            abs(camera.shift_y * 1024 - y * diameter / 2),
        )
    assert (
        max_phase < 0.0001
        and max_range < 0.05
        and max_dia < 0.001
        and max_offset < 0.001
    )
    return {
        "frames": len(track),
        "phaseErrorMaxDegrees": max_phase,
        "rangeErrorMaxKm": max_range,
        "diameterErrorMaxPx": max_dia,
        "offsetErrorMaxPx": max_offset,
        "constantSun": True,
        "frozenWeather": True,
    }


def replay(sc, out):
    # Start the persistent Cycles session at the movie sampling rate.
    # Replaying in reverse order catches stateful drift. The one-hour mark
    # must match at 60×, 3,600× and when dialled directly on the control.
    sc.cycles.samples = 4
    sc.render.image_settings.color_depth = "8"
    sc.render.resolution_x = sc.render.resolution_y = 480
    for frame, tag in [
        (scene.SLOW + 60 * scene.FPS, "slow-hour"),
        (scene.FAST + 6 * scene.FPS, "six-hours"),
        (scene.FAST + scene.FPS, "fast-hour"),
        (scene.FAST, "epoch"),
    ]:
        sc.frame_set(frame)
        scene.save(sc, out / "review" / (tag + ".png"))
    control = B.data.objects[scene.ROOT_NAME]
    control["Drift h"] = 1.0
    control.update_tag()
    scene.save(sc, out / "review" / "manual-hour.png")
    control["Drift h"] = 0.0
    control.update_tag()
    scene.save(sc, out / "review" / "restored.png")
    sc.render.image_settings.color_depth = "16"
    sc.cycles.samples = 6
    sc.render.resolution_x, sc.render.resolution_y = 1024, 768
    for index, tag in NAMED.items():
        sc.frame_set(scene.TRAVEL + index)
        scene.save(sc, out / "flight" / (tag + ".png"))


def main():
    out = Path(sys.argv[sys.argv.index("--") + 1])
    sc = B.context.scene
    check_packed()
    report = trajectory(sc)
    scene.write_json(out / "trajectory.json", report)
    print(report, flush=True)
    replay(sc, out)


if __name__ == "__main__":
    main()
