"""Extra camera studies on the packed scene. Run from a fresh Blender process.
The light in North is identical to the original. The west-lit pass is a
relief test under a different light. Both keep the packed material unchanged.
"""
import json
import math
from pathlib import Path

import bpy
from mathutils import Matrix, Vector

if not bpy.app.background:
    raise RuntimeError("Use background mode")
root = Path(bpy.data.filepath).resolve().parents[1]
out = root / "review"
scene = bpy.context.scene
meta = json.loads(scene["station_metadata"])
scene.frame_set(1)
cam = scene.camera
star, = (o for o in scene.objects if o.type == "LIGHT")
R = meta["radius_km"]
scale = cam.location.length / 4.3 / R
rad = math.radians
report = {}
scene.cycles.samples = 16
scene.render.resolution_x = 2400
scene.render.resolution_y = 1600
scene.render.image_settings.color_depth = "16"

def basis(lon, lat):
    l, b = rad(lon), rad(lat)
    n = Vector((math.sin(l)*math.cos(b), -math.cos(l)*math.cos(b), math.sin(b)))
    e = Vector((math.cos(l), math.sin(l), 0.0))
    return n, e, n.cross(e)

def shoot(name, xyz, right, z, fov, **settings):
    path = out / (name + ".png")
    if path.exists():
        raise FileExistsError(path)
    cam.matrix_world = Matrix.Translation(xyz*scale) @ Matrix((right, z.cross(right), z)).transposed().to_4x4()
    cam.data.lens = .5*cam.data.sensor_width/math.tan(rad(.5*fov))
    scene.render.filepath = str(path)
    bpy.context.view_layer.update()
    report[name] = dict(settings, fov_x_deg=fov, width=2400, height=1600, height_gain=meta["relief"],
                        samples=scene.cycles.samples, matrix_world=[list(row) for row in cam.matrix_world],
                        sun_direction=list(star.location.normalized()), altitude_km=xyz.length-R)
    if "FINISHED" not in bpy.ops.render.render(write_still=True):
        raise RuntimeError("Render interrupted")
    (out/"perspective.json").write_text(json.dumps(report, indent=2)+"\n")

# From south of the crater, looking 38 degrees off the target normal.
up, east, north = basis(7.78, 35.74)
axis = up*math.cos(rad(38)) - north*math.sin(rad(38))
distance = 1140/(2*math.tan(rad(17)))
assert (star.location.normalized() - basis(44, 0)[0]).length < 1.e-5
shoot("bronze-oblique", up*R + axis*distance, east, axis, 34,
      target=[7.78,35.74], off_vertical_deg=38, star_meridian=44)

# Cross-light test from lower altitude, looking from the southwest.
up, east, north = basis(16.67, 5.32)
travel = north*math.cos(rad(24)) + east*math.sin(rad(24))
right = travel.cross(up).normalized()
angle = 678/R
radial = up*math.cos(angle) - travel*math.sin(angle)
forward = travel*math.cos(angle) + up*math.sin(angle)
h, fov = 148, 39
dip = math.acos(R/(R+h)) + math.atan(.89*math.tan(rad(.5*fov))/1.5)
axis = radial*math.sin(dip) - forward*math.cos(dip)
star.animation_data_clear()
star.location = basis(-31,0)[0]*(7*R*scale)
bpy.context.view_layer.update()
assert (star.location.normalized()-basis(-31,0)[0]).length < 1.e-5
shoot("western-light", radial*(R+h), right, axis, fov, target=[16.67,5.32],
      bearing_deg=24, setback_km=678, dip_deg=math.degrees(dip), star_meridian=-31)
