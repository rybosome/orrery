"""Editable Blender primitives adapted from this project's Saturn v06 native node and
oblate figure helpers. All artwork, atmospheric transfer, ring equations and poses
are defined in uranus.py. Requires only Blender Python to run.
"""
import bpy as B
import math
from math import pi
import numpy as np

RE, RP, UNIT = 25559.0, 24973.0, 10.0

def object_in(col, name, data):
    ob = B.data.objects.new(name, data)
    col.objects.link(ob)
    return ob


Y = (0.2126, 0.7152, 0.0722)
BLUE = (0.08, 0.17, 0.29)
HONEY = (0.27, 0.15, 0.06)
TEAL = (0.08, 0.23, 0.23)
WINE = (0.24, 0.12, 0.18)


class Graph:
    def __init__(self, body, sun, title):
        self.ma = B.data.materials.new(title)
        body.data.materials.append(self.ma)
        self.ma.cycles.emission_sampling = "NONE"
        canvas = self.ma.node_tree
        canvas.nodes.clear()
        self.tree = B.data.node_groups.new(title, "ShaderNodeTree")
        self.tree.interface.new_socket(
            name="Surface", in_out="OUTPUT", socket_type="NodeSocketShader"
        )
        self.group = canvas.nodes.new("ShaderNodeGroup")
        self.group.node_tree = self.tree
        self.group.label = title
        self.group.width = 315
        self.group.use_custom_color = True
        self.group.color = HONEY if title.startswith("01") else BLUE
        self.group.location = -340, 300
        output = canvas.nodes.new("ShaderNodeOutputMaterial")
        output.location = 80, 300
        canvas.links.new(self.group.outputs[0], output.inputs[0])
        canvas.nodes.active = self.group
        self.knobs = []
        self.frames = []
        self.depth = {}
        self.block("01    Incident geometry    /    IAU_URANUS", BLUE)
        lamp = self.node("CombineXYZ", "Sun   •   follows object")
        for i, inp in enumerate(lamp.inputs):
            d = inp.driver_add("default_value").driver
            d.type = "AVERAGE"
            var = d.variables.new()
            var.type = "TRANSFORMS"
            targ = var.targets[0]
            targ.id = sun
            targ.transform_type = ("LOC_X", "LOC_Y", "LOC_Z")[i]
            targ.transform_space = "WORLD_SPACE"
        self.L = self.vec("NORMALIZE", lamp.outputs[0], name="Toward Sun")
        geom = self.node("NewGeometry", "Hit in body frame")
        self.P = self.vec(
            "SCALE", geom.outputs["Position"], 1.0 / UNIT, "Equatorial units"
        )
        self.V = geom.outputs["Incoming"]
        self.N = geom.outputs["Normal"]
        self.cos = self.vec("DOT_PRODUCT", self.L, self.V, "Cosine of phase")

    def block(self, title, hue):
        fr = self.tree.nodes.new("NodeFrame")
        fr.name = fr.label = title
        fr.label_size = 28
        fr.use_custom_color = True
        fr.color = hue
        self.frames.append((fr, []))

    def node(self, what, title):
        x = self.tree.nodes.new(
            what if what.startswith("NodeGroup") else "ShaderNode" + what
        )
        x.name = x.label = title
        x.width = 225
        x.parent = self.frames[-1][0]
        self.frames[-1][1].append(x)
        self.depth[x] = 0
        return x

    def wire(self, x, i, v):
        s = x.inputs[i]
        if isinstance(v, B.types.NodeSocket):
            self.tree.links.new(v, s)
            if x.parent == v.node.parent:
                self.depth[x] = max(self.depth[x], 1 + self.depth[v.node])
        elif s.type == "VECTOR" and isinstance(v, (float, int)):
            s.default_value = (v, v, v)
        else:
            s.default_value = v

    def m(self, op, a, b=None, name=""):
        n = self.node("Math", name or op.replace("_", " ").title())
        n.operation = op
        self.wire(n, 0, a)
        if b is not None:
            self.wire(n, 1, b)
        return n.outputs[0]

    def vec(self, op, a, b=None, name=""):
        n = self.node("VectorMath", name or op.replace("_", " ").title())
        n.operation = op
        self.wire(n, 0, a)
        if b is not None:
            self.wire(n, 3 if op == "SCALE" else 1, b)
        return n.outputs["Value" if op in ("DOT_PRODUCT", "LENGTH") else "Vector"]

    def val(self, title, value, high=2):
        socket = self.tree.interface.new_socket(
            name=title, in_out="INPUT", socket_type="NodeSocketFloat"
        )
        socket.min_value, socket.max_value = 0.0, float(high)
        socket.default_value = value
        self.group.inputs[title].default_value = value
        x = self.node("NodeGroupInput", title)
        x.use_custom_color = True
        x.color = (0.39, 0.24, 0.08)
        self.knobs.append(x)
        return x.outputs[title]

    def angular_size(self, sun):
        x = self.node("Value", "Sun diameter   •   follows lamp")
        drv = x.outputs[0].driver_add("default_value").driver
        drv.type = "AVERAGE"
        v = drv.variables.new()
        v.type = "SINGLE_PROP"
        v.targets[0].id_type = "LIGHT"
        v.targets[0].id = sun.data
        v.targets[0].data_path = "angle"
        return self.mul(0.5, x.outputs[0], "Angular radius")

    def split(self, v, title="Components"):
        x = self.node("SeparateXYZ", title)
        self.wire(x, 0, v)
        return x.outputs

    def xyz(self, seq, title="Assemble"):
        x = self.node("CombineXYZ", title)
        for i, c in enumerate(seq):
            self.wire(x, i, c)
        return x.outputs[0]

    def image(self, im, coord, nearest=False):
        x = self.node("TexImage", im.name)
        x.image = im
        x.interpolation = "Closest" if nearest else "Linear"
        x.extension = "EXTEND" if nearest else "REPEAT"
        self.wire(x, 0, coord)
        return x.outputs

    def smooth(self, a, b, x, title):
        n = self.node("MapRange", title)
        n.interpolation_type = "SMOOTHSTEP"
        for k, v in enumerate((x, a, b, 0, 1)):
            self.wire(n, k, v)
        return n.outputs[0]

    def shader(self, kind, color, title):
        n = self.node(kind, title)
        self.wire(n, 0, color)
        return n.outputs[0]

    def sum(self, a, b, title):
        n = self.node("AddShader", title)
        self.wire(n, 0, a)
        self.wire(n, 1, b)
        return n.outputs[0]

    def finish(self, result):
        self.wire(self.node("NodeGroupOutput", "Standard sRGB"), 0, result)
        for x in self.knobs:
            for sock in x.outputs:
                if not sock.is_linked:
                    sock.hide = True
        x = 0
        for fr, items in self.frames:
            fr.location = x, 0
            row = {}
            for n in items:
                k = self.depth[n]
                n.location = k * 285, -row.get(k, 0)
                row[k] = row.get(k, 0) + (
                    585 if n.type in ("TEX_IMAGE", "NEW_GEOMETRY", "MAP_RANGE") else 320
                )
                n.select = False
            x += max(row) * 285 + 500
            fr.select = False

    def mul(self, x, y, name=""):
        return self.m("MULTIPLY", x, y, name)

    def add(self, x, y, name=""):
        return self.m("ADD", x, y, name)

    def sub(self, x, y, name=""):
        return self.m("SUBTRACT", x, y, name)

    def div(self, x, y, name=""):
        return self.m("DIVIDE", x, y, name)

    def power(self, x, y, name=""):
        return self.m("POWER", x, y, name)

    def pos(self, x, name=""):
        return self.m("MAXIMUM", 0, x, name)

    def dot(self, x, y, name=""):
        return self.vec("DOT_PRODUCT", x, y, name)

    def scale(self, x, y, name=""):
        return self.vec("SCALE", x, y, name)

    def plus(self, x, y, name=""):
        return self.vec("ADD", x, y, name)

    def ext(self, t, name=""):
        return self.m("EXPONENT", self.mul(-1, t), name=name)

    def mix(self, x, y, a, name=""):
        return self.add(x, self.mul(a, self.sub(y, x)), name)

    def blend(self, x, y, a, name=""):
        return self.plus(x, self.scale(self.vec("SUBTRACT", y, x), a), name)



def bodies(sc, resolution=512):
    col = B.data.collections.new(
        "I    Visible system   /   one bar and equatorial plane"
    )
    sc.collection.children.link(col)
    # Parametric oblate figure. Analytic planetographic sampling in the shader.
    mesh = B.data.meshes.new("One bar   /   25,559 × 24,973 km")
    ob = object_in(col, "Uranus   /   OPAL 10 November 2022 B", mesh)
    n, m = resolution, resolution // 2
    angle = np.arange(n) * 2 * pi / n
    elev = np.arange(1, m)[:, None] * pi / m
    r = np.sin(elev) * UNIT
    points = np.empty((n * (m - 1) + 2, 3), np.float32)
    rows = points[:-2].reshape(m - 1, n, 3)
    rows[:, :, 0] = r * np.cos(angle)
    rows[:, :, 1] = r * np.sin(angle)
    rows[:, :, 2] = -(RP * UNIT / RE) * np.cos(elev)
    points[-2:] = [[0, 0, -RP * UNIT / RE], [0, 0, RP * UNIT / RE]]
    mesh.vertices.add(len(points))
    mesh.vertices.foreach_set("co", points.ravel())
    i = np.arange(n * (m - 2), dtype=np.int32)
    j = np.roll(i.reshape(-1, n), -1, axis=1).ravel()
    t = np.arange(n, dtype=np.int32)
    next_t = (t + 1) % n
    pole = np.full(n, n * (m - 1), dtype=np.int32)
    corners = np.concatenate(
        (
            np.column_stack((i, j, j + n, i + n)).ravel(),
            np.column_stack((pole, next_t, t)).ravel(),
            np.column_stack((pole + 1, t + len(i), next_t + len(i))).ravel(),
        )
    )
    starts = np.concatenate((4 * i, 4 * len(i) + np.arange(2 * n, dtype=np.int32) * 3))
    mesh.loops.add(len(corners))
    mesh.loops.foreach_set("vertex_index", corners)
    mesh.polygons.add(len(starts))
    mesh.polygons.foreach_set("loop_start", starts)
    mesh.polygons.foreach_set("use_smooth", np.ones(len(mesh.polygons), bool))
    mesh.update(calc_edges=True)
    assert not mesh.validate()
    # The circular sheet follows Sol’s zero-margin bounds.
    n = 1024
    pts = [
        (
            km * UNIT / RE * math.cos(2 * pi * k / n),
            km * UNIT / RE * math.sin(2 * pi * k / n),
            0,
        )
        for km in (41500.0, 51500.0)
        for k in range(n)
    ]
    quads = [(k, k + n, (k + 1) % n + n, (k + 1) % n) for k in range(n)]
    sheet = B.data.meshes.new("Equatorial sheet  •  true radius from ray hit")
    sheet.from_pydata(pts, [], quads)
    sheet.update()
    ring = object_in(col, "Rings   /   Six to Epsilon", sheet)
    ob.select_set(True)
    B.context.view_layer.objects.active = ob
    return ob, ring
