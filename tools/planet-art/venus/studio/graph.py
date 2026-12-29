"""Small arithmetic vocabulary for editable, named, native Cycles socket graphs."""

from collections import defaultdict
from numbers import Real

import bpy as B


class Signal:
    def __init__(self, g, socket, vector=False):
        self.g = g
        self.socket = socket
        self.vector = vector

    def named(self, text):
        self.socket.node.name = self.socket.node.label = text
        return self

    def __neg__(self):
        return self * -1

    def __add__(self, b):
        return self.g.op("ADD", self, b)

    __radd__ = __add__

    def __sub__(self, b):
        return self.g.op("SUBTRACT", self, b)

    def __rsub__(self, a):
        return self.g.op("SUBTRACT", a, self)

    def __mul__(self, b):
        return self.g.op("MULTIPLY", self, b)

    __rmul__ = __mul__

    def __truediv__(self, b):
        return self.g.op("DIVIDE", self, b)

    def __rtruediv__(self, a):
        return self.g.op("DIVIDE", a, self)

    def __pow__(self, b):
        return self.g.op("POWER", self, b)

    def lo(self, x=0):
        return self.g.op("MAXIMUM", self, x)

    def hi(self, x=1):
        return self.g.op("MINIMUM", self, x)

    def exp(self):
        return self.g.op("EXPONENT", self)

    def sqrt(self):
        return self.g.op("SQRT", self)

    def unit(self):
        return self.g.op("NORMALIZE", self)

    def dot(self, b):
        return self.g.op("DOT_PRODUCT", self, b)

    def split(self):
        node = self.g.node("SeparateXYZ", "Components", self)
        return [Signal(self.g, socket) for socket in node.outputs]

    def smooth(self, a, b):
        return Signal(
            self.g,
            self.g.node(
                "MapRange",
                "Smooth transition",
                self,
                a,
                b,
                interpolation_type="SMOOTHSTEP",
            ).outputs[0],
        )


def is_vector(value):
    return isinstance(value, tuple) or isinstance(value, Signal) and value.vector


class Graph:
    """Place nodes by dependency depth. Each generated group has named ports."""

    def __init__(self, title, inputs=(), material=None):
        if material:
            self.tree = material.node_tree
            self.tree.nodes.clear()
        else:
            self.tree = B.data.node_groups.new(title, "ShaderNodeTree")
        self.depth = {}
        self.ordered = []
        self.ports = []
        if inputs:
            for name, vector in inputs:
                self.port(name, "INPUT", vector)
            node = self.node("NodeGroupInput", "Inputs")
            self.ports = [Signal(self, node.outputs[n], v) for n, v in inputs]

    def port(self, name, direction, vector=False):
        self.tree.interface.new_socket(
            name=name,
            in_out=direction,
            socket_type="NodeSocketVector" if vector else "NodeSocketFloat",
        )

    def node(self, what, name, *args, **settings):
        kind = what if what.startswith("NodeGroup") else "ShaderNode" + what
        obj = self.tree.nodes.new(kind)
        obj.width = 220
        obj.label = obj.name = name
        for attr, value in settings.items():
            setattr(obj, attr, value)
        self.ordered.append(obj)
        self.depth[obj] = 0
        for idx, value in enumerate(args):
            self.wire(obj, idx, value)
        return obj

    def wire(self, obj, idx, value):
        inp = obj.inputs[idx]
        if isinstance(value, Signal):
            value = value.socket
        if isinstance(value, B.types.NodeSocket):
            self.tree.links.new(value, inp)
            self.depth[obj] = max(self.depth[obj], self.depth[value.node] + 1)
        elif isinstance(value, Real) and inp.type == "VECTOR":
            inp.default_value = (value,) * 3
        else:
            inp.default_value = value

    def op(self, name, *args):
        vector = any(map(is_vector, args))
        obj = self.node(
            "VectorMath" if vector else "Math",
            name.title().replace("_", " "),
            *args,
            operation=name,
        )
        scalar = name in ("DOT_PRODUCT", "LENGTH")
        return Signal(self, obj.outputs[1 if scalar else 0], vector and not scalar)

    def source(self, owner, prop, title):
        node = self.node("Value", title)
        self.driver(node.outputs[0], owner, prop)
        return Signal(self, node.outputs[0])

    @staticmethod
    def driver(socket, owner, prop):
        d = socket.driver_add("default_value").driver
        d.type = "AVERAGE"
        var = d.variables.new()
        var.type = "SINGLE_PROP"
        target = var.targets[0]
        target.id_type = owner.id_type
        target.id = owner
        target.data_path = prop

    def xyz(self, name, *args):
        return Signal(self, self.node("CombineXYZ", name, *args).outputs[0], True)

    def texture(self, image, uv, name):
        obj = self.node(
            "TexImage",
            name,
            uv,
            image=image,
            extension="REPEAT",
            interpolation="Linear",
            projection="FLAT",
        )
        return Signal(self, obj.outputs["Color"], True)

    def call(self, group, *args, label=None):
        node = self.node("Group", label or group.name, *args, node_tree=group)
        node.width = 255
        node.use_custom_color = True
        node.color = (0.12, 0.26, 0.35)
        return [Signal(self, s, s.type == "VECTOR") for s in node.outputs]

    def finish(self, **outputs):
        for name, value in outputs.items():
            self.port(name, "OUTPUT", value.vector)
        self.node("NodeGroupOutput", "Outputs", *outputs.values())
        self.layout()
        return self.tree

    def layout(self):
        # Keep sinks aligned, so the many cross-group links end from the left.
        maxima = max(self.depth.values())
        columns = defaultdict(list)
        for obj in self.ordered:
            col = maxima if obj.bl_idname == "NodeGroupOutput" else self.depth[obj]
            columns[col].append(obj)
        for col, members in columns.items():
            y = 0
            for obj in members:
                obj.location = (310 * col, y)
                obj.select = False
                sockets = [i for i in obj.inputs if i.enabled] + [
                    o for o in obj.outputs if o.enabled
                ]
                vecs = [
                    i
                    for i in obj.inputs
                    if i.enabled and not i.is_linked and i.type == "VECTOR"
                ]
                y -= max(
                    405 if obj.type in ("TEX_IMAGE", "CURVE_FLOAT") else 215,
                    168 + 26 * len(sockets) + 72 * len(vecs),
                )
