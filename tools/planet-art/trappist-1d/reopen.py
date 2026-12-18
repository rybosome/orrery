"""Verify The Cleft packed source and re-render the saved matched station."""

import json
from pathlib import Path

import bpy

if not bpy.app.background:
    raise RuntimeError("Run this test in a separate background process")

root = Path(bpy.data.filepath).resolve().parents[1]
out = root / "review"
out.mkdir(exist_ok=True)
scene = bpy.context.scene
meta = json.loads(scene["station_metadata"])
files = [im for im in bpy.data.images if im.source == "FILE"]
assert meta["packed"] and len(files) == scene["packed_channels"]
assert len(files) == (1 + len(meta["surveys"])) * 6
assert all(im.packed_file and im.packed_file.size for im in files)
assert all(im.size[0] > 0 and im.size[1] > 0 for im in files)
assert scene.frame_current == 1 and scene.camera.name.endswith("Matched")
assert scene.render.resolution_x == scene.render.resolution_y == meta["width"]
assert scene.render.resolution_percentage == 100 and scene.cycles.samples == meta["samples"]
assert scene.render.engine == "CYCLES"
assert not bpy.data.libraries
assert all(im.colorspace_settings.name == ("sRGB" if im.name.endswith("Albedo") else "Non-Color")
           for im in files)
assert abs(meta["stations"]["quarter"]["east"] - (meta["phase"] - 90)) < 1e-6
for name in ("matched", "quarter", "grazing", "detail", "wedge", "rim", "bronze", "approach", "opposite"):
    assert meta["stations"][name]["star_east"] == meta["phase"]
assert [o["radius_km"] for o in scene.objects if o.type == "MESH"] == [5026.0]
assert all(
    m in bpy.data.materials for m in ("Review   /   Clay and true relief", "Review   /   Unlit albedo")
)

# Round-trip the actual saved knots through the embedded exporter, without loading any external maps.
module = bpy.data.texts["controls.py"].as_module()
controls_file = out / "roundtrip.hpp"
if controls_file.exists():
    n = 1
    while (out / f"roundtrip-{n:02d}.hpp").exists():
        n += 1
    controls_file = out / f"roundtrip-{n:02d}.hpp"
module.export(controls_file)
source = bpy.data.texts[module.SOURCE].as_string()
assert controls_file.read_text() == source
data = {
    "blender": bpy.app.version_string,
    "source": bpy.path.basename(bpy.data.filepath),
    "maps": {im.name: im.packed_file.size for im in files},
    "curves": sum(o.type == "CURVE" for o in scene.objects),
    "control_roundtrip": controls_file.name,
    "cameras": sum(o.type == "CAMERA" for o in scene.objects),
    "active_camera": scene.camera.name,
    "frame": scene.frame_current,
    "samples": scene.cycles.samples,
    "width": scene.render.resolution_x,
    "height": scene.render.resolution_y,
    "radius_km": meta["radius_km"],
    "relief_gain": meta["relief"],
    "phase_degrees": meta["phase"],
    "star_size_degrees": meta["sun_angle"],
}
print(data, flush=True)
assert data["curves"] == scene["control_count"] == len(module.strokes(source))
assert data["cameras"] == len(meta["stations"]) - 2 == len(scene.timeline_markers)
scene.render.filepath = str(out / "reopened.png")
result = bpy.ops.render.render(write_still=True)
if "FINISHED" not in result:
    raise RuntimeError(f"Frame 1 did not render after reopening the packed scene: {result}")
(out / "reopened.json").write_text(json.dumps(data, indent=2) + "\n")
