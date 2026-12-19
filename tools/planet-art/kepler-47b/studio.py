"""Build a portable two-shell Cycles studio and/or render named stations."""

import json, math, sys
from pathlib import Path
import bpy
from mathutils import Vector, Matrix, Quaternion

root, *requests = sys.argv[sys.argv.index("--") + 1 :]
root = Path(root).resolve()
poses = json.loads(Path(__file__).with_name("poses.json").read_text())
R = 19453.205
s = bpy.context.scene


def configure():
    global s
    bpy.ops.wm.read_factory_settings(use_empty=True)
    s = bpy.context.scene
    s.render.engine = "CYCLES"
    s.cycles.use_denoising = False
    s.cycles.use_adaptive_sampling = False
    s.cycles.max_bounces = 1
    s.cycles.diffuse_bounces = 0
    s.cycles.transparent_max_bounces = 6
    s.cycles.seed = 47
    s.render.resolution_percentage = 100
    s.render.image_settings.file_format = "PNG"
    s.render.image_settings.color_mode = "RGBA"
    s.render.film_transparent = True
    s.view_settings.view_transform = "Standard"
    s.world = bpy.data.worlds.new("Ambient irradiance 0.12")
    s.world.use_nodes = True
    bg = s.world.node_tree.nodes.get("Background")
    bg.inputs[0].default_value = (1, 1, 1, 1)
    bg.inputs[1].default_value = 0.12 / math.pi
    bpy.ops.object.light_add(type="SUN")
    sun = bpy.context.object
    sun.name = "A"
    sun.location = (3, 4, 0)
    sun.data.energy = 2.5
    sun.data.angle = math.radians(poses["neutral"]["solarAngle"])


def shell(name, upper):
    bpy.ops.mesh.primitive_uv_sphere_add(segments=512, ring_count=256, radius=1)
    obj = bpy.context.object
    obj.name = name
    bpy.ops.object.shade_smooth()
    mesh = obj.data
    # Explicitly align u=0.5 with +X. Unwrap each face relative to its centre.
    uv = mesh.uv_layers.active.data
    coords = []
    for face in mesh.polygons:
        mid = math.atan2(face.center.y, face.center.x) / math.tau + 0.5
        for i in face.loop_indices:
            p = mesh.vertices[mesh.loops[i].vertex_index].co
            u = math.atan2(p.y, p.x) / math.tau + 0.5 if abs(p.z) < 0.99999 else mid
            coords.extend(
                (u + round(mid - u), 0.5 + math.asin(max(-1, min(1, p.z))) / math.pi)
            )
    uv.foreach_set("uv", coords)
    mat = bpy.data.materials.new(name)
    obj.data.materials.append(mat)
    mat.use_nodes = True
    nt = mat.node_tree
    nt.nodes.clear()

    def node(kind, x, y, label):
        n = nt.nodes.new("ShaderNode" + kind)
        n.location = (x, y)
        n.label = label
        return n

    link = nt.links.new
    img = node(
        "TexImage",
        -1470,
        200,
        "R coverage • G brightness • B warmth" if upper else "Cloud streets • sRGB",
    )
    img.image = bpy.data.images.load(
        str(root / ("optics.png" if upper else "color.png"))
    )
    img.image.colorspace_settings.name = "Non-Color" if upper else "sRGB"
    img.image.pack()
    # Affine local UV, then fade into the global fields on all four sides.
    uv0 = node("TexCoord", -2450, -280, "Global UV")

    def vector(op, inp, val, x, y):
        n = node("VectorMath", x, y, op)
        n.operation = op
        link(inp, n.inputs[0])
        n.inputs[1].default_value = val
        return n.outputs[0]

    local = vector(
        "MULTIPLY",
        vector("SUBTRACT", uv0.outputs["UV"], (190 / 360, 0.5, 0), -2250, -280),
        (360 / 32, 180 / 16, 0),
        -2050,
        -280,
    )
    uv1 = vector("ADD", local, (0.5, 0.5, 0), -1840, -280)
    survey = node("TexImage", -1470, -230, "H1 survey • 2.65 km")
    survey.image = bpy.data.images.load(
        str(root / ("inset-optics.png" if upper else "inset-color.png"))
    )
    survey.image.colorspace_settings.name = img.image.colorspace_settings.name
    survey.image.pack()
    survey.extension = "EXTEND"
    link(uv1, survey.inputs[0])
    sep = node("SeparateXYZ", -1600, -570, "Distance to boundary")
    link(vector("ABSOLUTE", local, (0, 0, 0), -1840, -570), sep.inputs[0])
    edge = node("Math", -1380, -570, "Nearest edge")
    edge.operation = "MAXIMUM"
    for i in range(2):
        link(sep.outputs[i], edge.inputs[i])
    fade = node("MapRange", -1130, -520, "Survey falloff")
    fade.interpolation_type = "SMOOTHSTEP"
    fade.inputs[1].default_value = 0.39
    fade.inputs[2].default_value = 0.49
    link(edge.outputs[0], fade.inputs[0])
    field = node("MixRGB", -1030, 100, "Registered decks")
    link(fade.outputs[0], field.inputs[0])
    link(survey.outputs[0], field.inputs[1])
    link(img.outputs[0], field.inputs[2])
    out = node("OutputMaterial", 460, 120, "Surface")
    diffuse = node("BsdfDiffuse", 0, 90, "Cloud")
    if not upper:
        link(field.outputs[0], diffuse.inputs[0])
        link(diffuse.outputs[0], out.inputs[0])
        return
    split = node("SeparateColor", -730, 180, "Linear data")
    link(field.outputs[0], split.inputs[0])
    tint = node("MixRGB", -490, 5, "Ivory to apricot")
    tint.inputs[1].default_value = (1, 0.995, 0.989, 1)
    tint.inputs[2].default_value = (1, 0.625, 0.36, 1)
    link(split.outputs[2], tint.inputs[0])
    level = node("MixRGB", -250, 10, "Billows")
    level.blend_type = "MULTIPLY"
    level.inputs[0].default_value = 1
    link(tint.outputs[0], level.inputs[1])
    link(split.outputs[1], level.inputs[2])
    link(level.outputs[0], diffuse.inputs[0])
    clear = node("BsdfTransparent", 0, 300, "Window")
    mix = node("MixShader", 220, 220, "Cloud cover")
    link(split.outputs[0], mix.inputs[0])
    link(clear.outputs[0], mix.inputs[1])
    link(diffuse.outputs[0], mix.inputs[2])
    link(mix.outputs[0], out.inputs[0])


def xyz(lon, lat):
    a, b = map(math.radians, (lon, lat))
    return Vector((math.cos(a) * math.cos(b), math.sin(a) * math.cos(b), math.sin(b)))


def cameras():
    def station(name, eye, q, sun, fov, width=800, height=800):
        bpy.ops.object.camera_add(location=eye)
        cam = bpy.context.object
        cam.name = name
        cam.rotation_mode = "QUATERNION"
        cam.rotation_quaternion = q
        cam.data.sensor_fit = "VERTICAL"
        cam.data.sensor_height = 24
        cam.data.lens = 12 / math.tan(math.radians(fov * 0.5))
        cam.data.clip_start = 0.001
        cam["light"] = list(sun)
        cam["pixels"] = [width, height]
        cam.hide_set(True)

    z = Vector((0, -0.99997721, 0.00675069)).normalized()
    y = z.cross(Vector(poses["neutral"]["eye"])).normalized()
    world = Matrix([y.cross(z), y, z])
    for name, p in poses.items():
        x, y, z, w = p["q"]
        station(
            name,
            world @ Vector(p["eye"]),
            world.to_quaternion() @ Quaternion((w, x, y, z)),
            world @ Vector(p["sun"]),
            p["fov"],
            p["width"],
            p["height"],
        )
    for name, lon, lat, az in [
        ("quarter", 0, 0, 90),
        ("reverse", 0, 0, -48),
        ("far", 172, 0, 220),
        ("seam", 180, 0, 180),
        ("north", 0, 89.99, 45),
        ("south", 0, -89.99, 45),
    ]:
        v = xyz(lon, lat)
        station(
            name,
            v * 4.3,
            (-v).to_track_quat("-Z", "Y"),
            xyz(az, lat * 0.56),
            poses["neutral"]["fov"],
        )
    for name, lon, lat, h, fov, w in [
        ("approach", 0, 0, 0.89, 50, 1120),
        ("window", 10, 2, 0.99, 39, 1400),
        ("crossing", 9, -1, 0.24, 40, 1152),
    ]:
        v = xyz(lon, lat)
        station(
            name,
            v * (1 + h),
            (-v).to_track_quat("-Z", "Y"),
            xyz(48, 0),
            fov,
            w,
            round(w * 0.56),
        )
    v = xyz(9, 0)
    eye = xyz(9, -10) * 1.085
    station(
        "raking", eye, (v - eye).to_track_quat("-Z", "Y"), xyz(-53, 53), 35, 1152, 648
    )


def set_view(name):
    cam = s.camera = bpy.data.objects[name]
    s.render.resolution_x, s.render.resolution_y = cam["pixels"]
    sun = bpy.data.objects["A"]
    sun.rotation_euler = (-Vector(cam["light"])).to_track_quat("-Z", "Y").to_euler()
    sun.data.color = (1, 1, 1) if name == "neutral" else (1, 0.879622, 0.708376)
    s.view_settings.exposure = 1.1 if name == "raking" else 0
    s.cycles.samples = 32 if name in ("raking", "crossing") else 12
    s.render.filepath = "//" + name + ".png"


def display(label):
    station = label.split("-")[0] if label.startswith(("raking", "crossing")) else label
    set_view(station)
    upper, lower = bpy.data.objects["Ivory veil"], bpy.data.objects["Teal streets"]
    upper.hide_render = "lower" in label
    lower.hide_render = "upper" in label
    gap = 150 if "triple" in label else 50
    s["deck_gap_km"] = gap
    s.update_tag()
    s.render.filepath = str(root / (label + ".png"))


if not bpy.data.filepath:
    configure()
    shell("Teal streets", False)
    shell("Ivory veil", True)
    cameras()
    s["km_per_unit"] = R
    s["deck_gap_km"] = 50.0
    s.id_properties_ui("deck_gap_km").update(
        min=1.0, max=250.0, description="Illustrative deck separation, km"
    )
    for axis in range(3):
        driver = bpy.data.objects["Teal streets"].driver_add("scale", axis).driver
        var = driver.variables.new()
        var.name = "gap"
        var.targets[0].id_type = "SCENE"
        var.targets[0].id = s
        var.targets[0].data_path = '["deck_gap_km"]'
        driver.expression = f"1-gap/{R}"
    for name in ["weather.h", "weather.cpp", "pack.py", "studio.py", "poses.json"]:
        bpy.data.texts.new(name).write(Path(__file__).with_name(name).read_text())
    bpy.data.texts.new("Start here").write(
        "The Window • Kepler-47 b. One unit = 19,453.205 km. F12 for daylight.\n"
        "Scene > Custom Properties > deck_gap_km moves the lower deck.\n"
        "Ivory veil > Shader Editor > Ivory to apricot changes the palette.\n"
        "Each camera stores its key direction and image dimensions in Custom Properties.\n"
        "For the scripted lighting stations and rebaking the embedded controls, see tools/planet-art/kepler-47b."
    )
    display("desktop-daylight")
    s.render.filepath = "//desktop-daylight.png"
    for area in bpy.context.screen.areas:
        if area.type == "VIEW_3D":
            area.spaces.active.region_3d.view_perspective = "CAMERA"
            area.spaces.active.overlay.show_overlays = False
    bpy.ops.wm.save_as_mainfile(filepath=str(root / "The Window.blend"), compress=True)
else:
    assert len([i for i in bpy.data.images if i.packed_file]) == 4
for label in requests:
    display(label)
    bpy.context.view_layer.update()
    assert (
        abs(bpy.data.objects["Teal streets"].scale.x - (1 - s["deck_gap_km"] / R))
        < 1e-6
    )
    bpy.ops.render.render(write_still=True)
