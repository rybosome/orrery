"""Inspect all sixteen Cycles survey transitions without resaving the packed scene.

python3 -B src/edgeviews.py BUILD
Creates review/joins.png and review/edges/. Pass --out DIR for a separate
review folder. The render process runs once, then exits before Swift lays
out the four-by-four sheet. Use --layout-only to repeat just the layout.
"""

import argparse
import json
import math
import os
from pathlib import Path
import subprocess
import sys
import tempfile

REGIONS = {"tile": "Wedge", "crest": "Bronze", "notch": "Rim", "outcrop": "Outcrops"}
SIDES = {"North": (0, -1), "East": (1, 0), "South": (0, 1), "West": (-1, 0)}
FOV = 40.0
BLENDER = "/Applications/Blender.app/Contents/MacOS/Blender"


def offsets(span, radius, size):
    """Perspective positions of the central transects on the nominal sphere."""
    field = 1.5 * span
    altitude = field / (2 * math.tan(math.radians(FOV / 2)))

    def pixels(fraction):
        angle = math.atan(fraction * span / radius)
        depth = altitude + radius * (1 - math.cos(angle))
        return size / field * radius * math.sin(angle) * altitude / depth

    arc = {k: pixels(t) for k, t in (("inner", .385), ("middle", .44), ("outer", .495))}
    crops = {side: [round(size/2 + dx*arc["middle"]), round(size/2 + dy*arc["middle"])]
             for side, (dx, dy) in SIDES.items()}
    return dict(span_km=span, field_km=field, altitude_km=altitude, feather_offsets_px=arc, centers_px=crops)


def render(args, folder):
    import bpy
    from mathutils import Matrix, Vector

    if not bpy.app.background:
        raise RuntimeError("Use a separate Blender background process")
    scene = bpy.context.scene
    meta = json.loads(scene["station_metadata"])
    scene.frame_set(meta["stations"]["matched"]["frame"])
    body, = (o for o in scene.objects if o.type == "MESH")
    star, = (o for o in scene.objects if o.type == "LIGHT" and o.data.type == "SUN")
    radius = float(meta["radius_km"])
    if body["radius_km"] != radius or radius != 5026.0 or not meta["packed"]:
        raise ValueError("Expected the packed d production scene")
    textures = [im for im in bpy.data.images if im.source == "FILE"]
    if len(textures) != scene["packed_channels"] or not all(im.packed_file for im in textures):
        raise ValueError("Missing packed maps")
    if len(meta["surveys"]) != len(REGIONS):
        raise ValueError("Expected four survey layers")
    light = star.location.normalized()
    phase = math.radians(meta["phase"])
    if (light - Vector((math.sin(phase), -math.cos(phase), 0))).length > 1.e-5:
        raise ValueError("Original matched star direction changed")
    # blender.py --shot changes illumination into the local tangent frame.
    # Move only the active frame-1 camera so even the polarward view sees
    # the fixed equatorial star, with the original material and sun controls.
    camera = scene.camera
    scale = camera.location.length / 4.3
    camera.data.lens = 0.5 * camera.data.sensor_width / math.tan(math.radians(FOV / 2))
    scene.render.resolution_percentage = 100
    scene.render.resolution_x = scene.render.resolution_y = args.size
    scene.render.image_settings.file_format = "PNG"
    scene.render.image_settings.color_depth = "16"
    scene.cycles.device = "CPU"
    scene.cycles.samples = args.samples
    adaptive, = (m for m in body.modifiers if m.type == "SUBSURF" and m.use_adaptive_subdivision)
    adaptive.adaptive_pixel_size = args.dice
    report = dict(phase=meta["phase"], sun_angle=meta["sun_angle"], relief=meta["relief"],
                  blender=bpy.app.version_string, size=args.size, samples=args.samples, dice=args.dice,
                  horizontal_fov=FOV, source=Path(bpy.data.filepath).name, regions={})
    for key in REGIONS:
        data = json.loads((args.build / key / "bake.json").read_text())
        span = data["width"] * data["km_step"]
        lon, lat = data["tile_east"], data["tile_lat"]
        if data["width"] != data["height"] or data["radius_km"] != radius:
            raise ValueError(f"Invalid survey at {key}")
        if not any(all(math.isclose(s[k], v) for k, v in
                       [("east", lon), ("lat", lat), ("width_km", span)]) for s in meta["surveys"]):
            raise ValueError(f"Survey {key} does not match the packed scene")
        record = offsets(span, radius, args.size)
        lo, la = math.radians(lon), math.radians(lat)
        up = Vector((math.sin(lo)*math.cos(la), -math.cos(lo)*math.cos(la), math.sin(la)))
        east = Vector((math.cos(lo), math.sin(lo), 0))
        position = up * (scale * (1 + record["altitude_km"]/radius))
        axes = Matrix((east, up.cross(east), up)).transposed().to_4x4()
        camera.matrix_world = Matrix.Translation(position) @ axes
        bpy.context.view_layer.update()
        record.update(east=lon, latitude=lat, solar_incidence_deg=math.degrees(up.angle(light)),
                      survey_pixels=data["width"], image=key + ".png")
        scene.render.filepath = str(folder / record["image"])
        print(f"{key} at {lon} E, {lat} N. Field {record['field_km']:g} km.", flush=True)
        if "FINISHED" not in bpy.ops.render.render(write_still=True):
            raise RuntimeError(f"Interrupted at {key}")
        report["regions"][key] = record
    (folder / "edgeviews.json").write_text(json.dumps(report, indent=2) + "\n")


def layout(args, dest):
    folder = dest / "edges"
    meta = json.loads((folder / "edgeviews.json").read_text())
    cell = min(512, 2*(meta["size"]//6))
    shots = []
    for key, name in REGIONS.items():
        r = meta["regions"][key]
        path = folder / r["image"]
        if "|" in str(path) or "=" in str(path):
            raise ValueError("Choose a path without the plates.swift separators | and =")
        for side in SIDES:
            x, y = r["centers_px"][side]
            label = f"{name} · {side} · {r['span_km']:,.0f} km"
            shots.append(f"{path}={label}|{x},{y}")
    target = dest / "joins.png"
    if target.exists():
        raise FileExistsError(target)
    with tempfile.TemporaryDirectory(dir=folder) as cache:
        cmd = [args.plates] if args.plates else [
            "/usr/bin/swift", "-module-cache-path", cache, Path(__file__).with_name("plates.swift")]
        subprocess.run([*cmd, target, "4", str(cell), str(cell), *shots], check=True,
                       env=dict(os.environ, GRAY="0"))
    print(target)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("build", type=Path)
    parser.add_argument("--out", type=Path)
    parser.add_argument("--size", type=int, default=2048)
    parser.add_argument("--samples", type=int, default=8)
    parser.add_argument("--dice", type=float, default=1.4)
    parser.add_argument("--threads", type=int, default=8)
    parser.add_argument("--blender", default=os.environ.get("BLENDER", BLENDER))
    parser.add_argument("--plates", type=Path, help="Optional compiled copy of src/plates.swift")
    parser.add_argument("--layout-only", action="store_true")
    parser.add_argument("--render-in-blender", action="store_true", help=argparse.SUPPRESS)
    argv = sys.argv[sys.argv.index("--")+1:] if "bpy" in sys.modules and "--" in sys.argv else sys.argv[1:]
    args = parser.parse_args(argv)
    if args.size < 512 or args.size % 2 or min(args.samples, args.threads, args.dice) <= 0:
        parser.error("Use an even size of at least 512 pixels and positive sampling settings")
    root = args.build.resolve()
    dest = (args.out or root / "review").resolve()
    folder = dest / "edges"
    if args.render_in_blender:
        render(args, folder)
        return
    if not args.layout_only:
        if (dest / "joins.png").exists():
            raise FileExistsError(dest / "joins.png")
        folder.mkdir(parents=True, exist_ok=False)
        subprocess.run([args.blender, "-b", "--factory-startup", "--disable-autoexec",
                        root / "blender/TRAPPIST-1d.blend", "-t", str(args.threads),
                        "--python-exit-code", "1", "-P", Path(__file__).resolve(), "--",
                        root, "--out", dest, "--size", str(args.size), "--samples", str(args.samples),
                        "--dice", str(args.dice), "--render-in-blender"], check=True)
    layout(args, dest)


if __name__ == "__main__":
    main()
