"""Render observation-scale exposure and controlled indirect-light differences, memory-only."""

import json
import math
from pathlib import Path

import bpy as B

assert B.app.background
base = Path(B.data.filepath).parent
sc = B.context.scene
sc.cycles.samples = 16
cloud, ice = sorted(
    (g for g in B.data.node_groups if g.name.startswith(("01", "02"))),
    key=lambda g: g.name,
)


def node(g):
    return next(
        n
        for ma in B.data.materials
        if ma.node_tree
        for n in ma.node_tree.nodes
        if n.type == "GROUP" and n.node_tree == g
    )


groups = node(cloud), node(ice)
exposures = {"PIA07559": 4.8, "PIA12590": 6.0}
for key, stops in exposures.items():
    marker = sc.timeline_markers[key]
    sc.frame_set(marker.frame)
    sc.camera = marker.camera
    sc.render.resolution_x, sc.render.resolution_y = sc.camera["Output pixels"]
    sc.view_settings.exposure = math.log2(1.185) + stops
    for output, enable in [("exposed", 1.0), ("disabled", 0.0)]:
        groups[0].inputs["Ringshine"].default_value = enable
        groups[1].inputs["Saturnshine"].default_value = enable
        (base / output).mkdir(exist_ok=True)
        sc.render.filepath = str(base / output / (key + ".png"))
        B.ops.render.render(write_still=True)
(base / "exposure.json").write_text(json.dumps(exposures, indent=2))
