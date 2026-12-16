"""Check that the saved scene can render station 1 without any external maps."""

import json
from pathlib import Path

import bpy

root = Path(bpy.data.filepath).resolve().parents[1]
out = root / "review"
out.mkdir(exist_ok=True)
scene = bpy.context.scene
files = [im for im in bpy.data.images if im.source == "FILE"]
assert len(files) == 18, [(im.name, im.source) for im in files]
assert all(im.packed_file and im.packed_file.size for im in files)
assert scene.frame_current == 1
assert scene.render.resolution_x == scene.render.resolution_y == 2880
assert scene.render.resolution_percentage == 100 and scene.cycles.samples == 24
data = {
    "blender": bpy.app.version_string,
    "source": bpy.path.basename(bpy.data.filepath),
    "maps": {im.name: im.packed_file.size for im in files},
    "curves": sum(o.type == "CURVE" for o in scene.objects),
    "cameras": sum(o.type == "CAMERA" for o in scene.objects),
    "active_camera": scene.camera.name,
    "frame": scene.frame_current,
    "samples": scene.cycles.samples,
    "width": scene.render.resolution_x,
    "height": scene.render.resolution_y,
}
print(data, flush=True)
assert data["curves"] == 92
scene.render.filepath = str(out / "reopened.png")
result = bpy.ops.render.render(write_still=True)
if "FINISHED" not in result:
    raise RuntimeError(f"Frame 1 did not render after reopening the packed scene: {result}")
(out / "reopened.json").write_text(json.dumps(data, indent=2) + "\n")
