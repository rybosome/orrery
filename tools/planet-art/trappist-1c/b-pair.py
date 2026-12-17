"""Render b under c's review conditions in an isolated Blender process.

Run with b's packed .blend in background mode and an external --out directory.
This script has no save operations on the source scene.
"""

import argparse
import json
import math
import sys
from pathlib import Path

import bpy

cli = argparse.ArgumentParser(description=__doc__)
cli.add_argument("--out", type=Path, required=True)
cli.add_argument("--phase", type=float, default=39.0)
cli.add_argument("--gain", type=float, default=1.08)
cli.add_argument("--sun-angle", type=float, default=4.02)
cli.add_argument("--size", type=int, default=1920)
cli.add_argument("--samples", type=int, default=16)
args = cli.parse_args(sys.argv[sys.argv.index("--") + 1 :])

scene = bpy.context.scene
source = Path(bpy.data.filepath).resolve()
out = args.out.resolve()
if not bpy.app.background or source.name != "TRAPPIST-1b.blend" or scene.render.engine != "CYCLES":
    raise ValueError("Expected a background process with b's packed Cycles source")
if out == source.parent or source.parent in out.parents:
    raise ValueError("Choose a destination outside the source directory")
out.mkdir(parents=True, exist_ok=True)
names = ("matched", "distant", "quarter")
for name in (*[key + ".png" for key in names], "comparison.json"):
    if (out / name).exists():
        raise FileExistsError(out / name)
cameras = {o.data.name.lower(): o for o in scene.objects if o.type == "CAMERA"}
[sun] = [o for o in scene.objects if o.type == "LIGHT" and o.data.type == "SUN"]
scene.frame_set(1)
# Keep the public frame poses intact in the source file. Remove just the light
# location keys in this in-memory instance, retaining tracking and material drivers.
sun.animation_data_clear()
sun.data.energy = math.pi * args.gain
sun.data.angle = math.radians(args.sun_angle)
scene.cycles.device = "CPU"
scene.cycles.samples = args.samples
scene.render.resolution_x = scene.render.resolution_y = args.size
scene.render.resolution_percentage = 100
scene.render.image_settings.color_depth = "16"
scene.render.use_persistent_data = True
record = dict(
    blender=bpy.app.version_string,
    source=source.name,
    samples=args.samples,
    pixels=args.size,
    gain=args.gain,
    sun_angle=args.sun_angle,
    sun_color=list(sun.data.color),
    device=scene.cycles.device,
    stations={},
)
for name in names:
    # Use the physical station frame to keep the camera and the render marker in sync.
    camera = cameras[name]
    marker = next(m for m in scene.timeline_markers if m.camera == camera)
    scene.frame_set(marker.frame)
    scene.camera = camera
    phase = 90.0 if name == "quarter" else args.phase
    theta = math.radians(phase)
    sun.location = (70 * math.sin(theta), -70 * math.cos(theta), 0.0)
    bpy.context.view_layer.update()
    assert abs(scene.view_settings.exposure) < 1e-6
    scene.render.filepath = str(out / (name + ".png"))
    if "FINISHED" not in bpy.ops.render.render(write_still=True):
        raise RuntimeError(f"Render interrupted at station {name}")
    assert scene.camera == camera
    actual = math.degrees(camera.location.angle(sun.location))
    assert abs(phase - actual) < 0.001, (phase, actual)
    record["stations"][name] = dict(
        frame=marker.frame,
        phase=phase,
        actual_phase=actual,
        exposure=scene.view_settings.exposure,
        light=list(sun.location),
        camera=list(camera.location),
        lens_mm=camera.data.lens,
    )
(out / "comparison.json").write_text(json.dumps(record, indent=2) + "\n")
