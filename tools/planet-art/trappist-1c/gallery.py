"""Make a self-contained offline contact book and comparison viewer for The Crossing.

Frames are opened on demand, relative to review.html. Thumbnail data, camera
information, controls, and styles are inline. Adapted from the b review UI.
"""

import argparse
import base64
import json
from io import BytesIO
from math import radians, tan
from pathlib import Path
from urllib.parse import quote

from PIL import Image

from atlas import coordinates
from sheets import (
    capture_info,
    companion,
    frames,
    matched_box,
    name,
    previews,
    read_json,
    startup_source,
    web_name,
)

CAPTIONS = {
    "matched": "Follow the broken ridge from the upper left to the basin. A gap between the two fault belts lets the pale plains run through.",
    "full": "With the light behind the viewer, the mineral boundaries and the rims of old impacts carry the composition.",
    "quarter": "Watch where raised ground casts a shadow into the broken rim.",
    "grazing": "Low light reveals small steps along the fault fronts and the floors of older impacts.",
    "reverse": "Look at the basin wall under light from the other side. The shadows move, while the rock colors stay in place.",
    "far": "Half a turn away, look for the change in the proportion of old crust to open plains.",
    "east": "Halfway from the Crossing to the far side, through the prime meridian.",
    "west": "The two edges of the global map meet on the center meridian.",
    "north": "The top edge of the global map converges here. Look for stretching at the center.",
    "south": "The bottom edge of the global map converges here. Look for changes in sharpness at the center.",
    "seam": "The 180° meridian runs through the center of this frame. Follow the slopes across it.",
    "seam-detail": "The 180° meridian runs through the center of this frame. Follow the slopes across it.",
    "detail": "Trace the arcs of the oldest walls through the lighter cover.",
    "junction": "The central thrust cuts across the rim of an older crater. Look for the young impact that breaks the front.",
    "notch": "A closer view of the broken slopes where the two features meet.",
    "crest": "On the western ridge, compare the irregular upper edge of the scarp with the quieter apron below.",
    "approach": "From a low angle, the silhouette separates broad uplifts from small, sharp breaks in the terrain.",
    "limb": "A low pass over the interrupted rim. Look along the ridge for changes in height.",
    "oblique": "An angled view of the western ridge and the plains beside it.",
    "raking": "The long shadows reveal how much of the old relief survives in the lowlands.",
    "distant": "From a distance, the course of the ridge and the balance of pale and darker ground do most of the work.",
    "clay": "A single matte material isolates the relief of the underlying displaced surface.",
    "albedo": "Unlit rock colors on the globe. This view isolates the geographic structure of the color map.",
    "unlit-normal": "The normal map is off. Compare the remaining mineral variation with the relief in the matched view.",
    "focus": "Orrery’s focus framing, captured through the real-time material preview.",
}

PLATES = {
    "reopened": (
        "Reopened scene",
        "Frame one rendered again in a new Blender process. Every 16-bit RGB sample matches the original.",
    ),
    "atlas": (
        "Surface atlas",
        "Use the numbered markers to locate the camera stations on the unlit map. The lower panels separate topography and material variation.",
    ),
    "masks": (
        "Geologic layers",
        "The individual fields record the overlapping effects of deposits, exposed rock and impacts.",
    ),
    "materials": (
        "Relief and color",
        "Compare the displaced surface, its unlit coloring and the final material under directional light.",
    ),
    "hemispheres": (
        "One rotation",
        "Four views a quarter turn apart reveal the continuity of the surface.",
    ),
    "lighting": (
        "Changing light",
        "Compare full illumination, quarter phase, grazing light and light from the opposite side.",
    ),
    "close": (
        "Closer to the rim",
        "From overhead to a low approach, the surface changes character as the horizon comes into view.",
    ),
    "terrain": ("Terrain studies", "Look for the relationship between broad landforms and small relief."),
    "poles": ("Polar views", "Compare filtering and relief around the poles."),
    "seam": ("Across 180°", "The center of each field straddles the longitude seam."),
    "distance": ("At a distance", "Check which landmarks survive the reduction in size."),
    "grayscale": ("Without color", "Compare the silhouettes and patterns of light and dark."),
    "siblings": (
        "b and c in Orrery",
        "The Drowned Ring and The Crossing, with the same direction of light.",
    ),
    "scene-pair": (
        "Both 4K surfaces",
        "Both planets use the same warm light and high-detail settings. These are new Three.js captures using the same maps as the released b.",
    ),
    "scale": (
        "Vertical relief",
        "The same surface at its modeled height, then with the 3.5× vertical display scale used in the portfolio.",
    ),
    "nested": (
        "Finer ground",
        "The close view of the rim before and after adding a survey at 73 metres per sample.",
    ),
    "siblings-cycles": ("b and c in Cycles", "The two Blender models at a common apparent size and phase."),
    "siblings-warm": ("Under the red star", "The two worlds in Orrery’s warm light."),
    "matched": (
        "The Crossing",
        "The original mixed palette and the Cycles production view, with the two disks fitted to a common diameter.",
    ),
    "junction": (
        "At the junction",
        "The regional illustration and the terrain model have independent scale and framing.",
    ),
    "runtime": ("In Orrery", "Three.js captures using the exported material."),
    "warm": ("Under warm light", "The preview with the scene lighting profile."),
    "warm-lighting": ("Warm phases", "Different lighting angles in the warm preview."),
    "renderers": (
        "Cycles and Three.js",
        "Compare the regional detail of the displaced surface with the real-time material.",
    ),
    "resolution": ("Runtime resolution", "Two material sizes under the same lighting."),
    "environment": ("Neutral and warm", "Compare the surface in two lighting profiles."),
    "startup": (
        "First frame",
        "The small textures used while Orrery loads and the same views with the final material.",
    ),
    "iterations": ("A changing globe", "Selected stages of the Blender model in chronological order."),
    "margin": ("A changing rim", "Revisions of the junction in the regional view."),
    "web-iterations": ("In the preview", "Selected Three.js checkpoints in chronological order."),
}


def camera_note(meta):
    if not meta:
        return ""
    lon = meta["lon"] if "lon" in meta else meta.get("east", 0) - 90
    lat = meta.get("lat", 0)
    where = coordinates((lon + 180) % 360 - 180, lat)
    if abs(lat) == 90:
        where = where.split()[1]
    fields = [where]
    if meta.get("width_km"):
        fields.append(f"{meta['width_km']:g} km across")
    if meta.get("oblique"):
        fields.append(f"Tilt {meta['oblique']:g}°")
    if "phase" in meta:
        kind = "Solar zenith" if meta.get("width_km") else "Phase"
        fields.append(f"{kind} {abs(meta['phase']):g}°")
    return "   ·   ".join(fields)


def new_frame(root, path, source, key, title, note, meta=None):
    with Image.open(path) as image:
        w, h = image.size
        image.thumbnail((220, 172), Image.Resampling.LANCZOS)
        data = BytesIO()
        image.convert("RGB").save(data, format="JPEG", quality=88, subsampling=0)
    return dict(
        src=quote(path.relative_to(root).as_posix()),
        source=source,
        key=key,
        w=w,
        h=h,
        thumb="data:image/jpeg;base64," + base64.b64encode(data.getvalue()).decode("ascii"),
        title=title,
        note=note,
        meta=camera_note(meta),
    )


def assets(root):
    """Index only staged deliverables so the entire review can be moved."""
    groups = []

    def section(title, paths):
        files = []
        for path in paths:
            if not path.is_file():
                continue
            rel = path.relative_to(root).as_posix()
            size = path.stat().st_size
            amount = f"{size / 1e6:,.1f} MB" if size >= 1000000 else f"{max(1, round(size / 1000)):,} kB"
            files.append([quote(rel), rel, amount])
        if files:
            groups.append([title, files])

    section(
        "Project",
        [
            *sorted(root.glob("*.blend")),
            *sorted(root.glob("blender/*.blend")),
            *sorted(root.glob("*.md")),
            root / "blender/cameras.json",
            root / "checks.json",
            root / "review/pixels.json",
            root / "review/reopened.json",
            root / "review/regeneration.json",
        ],
    )
    for file in sorted(root.glob("web/*/material.json")):
        section(
            "Orrery   /   " + file.parent.name.upper(),
            [
                file,
                *sorted(file.parent.glob("*.jpg")),
                *sorted(file.parent.glob("*.png")),
            ],
        )
    for folder, title in [
        ("maps", "Global maps"),
        ("tile", "Rim survey"),
        ("crest", "Western survey"),
        ("notch", "Young impact"),
    ]:
        path = root / folder
        section(title, [path / "bake.json", path / "elevation-km.tif", *sorted(path.glob("*.png"))])
    section(
        "Production source",
        [
            p
            for p in sorted(root.glob("src/*"))
            if p.suffix in {".py", ".sh", ".mjs", ".md", ".hpp", ".cpp", ".txt"}
        ],
    )
    return groups


def inventory(root):
    labels = dict(compare="Compare", blender="Blender", orrery="Three.js", atlas="Atlas", process="Process")
    tabs = {key: [] for key in labels}
    images = {}
    names = {
        "approved": "Approved concept",
        "study": "Regional study",
        "blender": "Blender Cycles",
        "b-blender": "b · Cycles",
        "plates": "Review plate",
    }

    def add(source, key, path, title, text, tab=None, label=None, meta=None):
        if not path.is_file():
            return
        uid = source + "/" + key
        images[uid] = new_frame(root, path, source, key, title, text, meta)
        if tab:
            tabs[tab].append(dict(left=uid, label=label or title))

    def pair(a, b, key, label, title, text="", other_key=None, group="compare"):
        left, right = a + "/" + key, b + "/" + (other_key or key)
        if left in images and right in images:
            tabs[group].append(
                dict(
                    left=left,
                    right=right,
                    label=label,
                    title=title,
                    note=text,
                    caption="b and c" if a.startswith("b-") else "Comparison",
                )
            )

    add(
        "approved",
        "matched",
        root / "approved/mixed.png",
        "The Crossing",
        "The approved mixed palette. An illustration of a possible surface, independent of the final terrain model.",
        "process",
        "Approved concept",
    )
    add(
        "study",
        "junction",
        root / "approved/crossing-study.png",
        "Interrupted rim",
        "The regional illustration explores the relative scale of the scarps, pale cover and impact debris.",
        "process",
        "Regional study",
    )

    # Keep all source files untouched. Only the comparison viewer adjusts the
    # framing of the approved disk, using the same measurement as the boards.
    if "approved/matched" in images:
        l, t, r, _ = matched_box(root / "approved/mixed.png")
        images["approved/matched"]["align"] = [-l / (r - l), -t / (r - l), 1 / (r - l)]

    neutral, warm = previews(root), previews(root, True)
    sources = [
        "blender",
        "b-blender",
        "b-orrery",
        "b-orrery-warm",
        *(p.name for p in neutral + warm),
        "startup",
    ]
    for source in sources:
        folder = root / source
        is_b = source.startswith("b-")
        if source.endswith("blender"):
            info = read_json(folder / ("comparison.json" if is_b else "cameras.json")).get("stations", {})
            tab = "blender"
        else:
            manifest = capture_info(folder)
            info = manifest["views"]
            for key, row in info.items():
                if key in ("detail", "junction", "notch", "crest", "seam-detail") and "distance" in row:
                    width = (
                        2
                        * (row["distance"] - 1)
                        * manifest.get("radiusKm", 6995)
                        * tan(radians(row.get("fov", 35) / 2))
                    )
                    row["width_km"] = round(width)
            names[source] = ("b · " if is_b else "") + web_name(folder)
            tab = "orrery"
        for key, path in frames(folder).items():
            title = "The Drowned Ring" if is_b and key == "matched" else name(key)
            label = title
            if tab == "orrery":
                suffix = names[source].removeprefix("Orrery").strip()
                if suffix:
                    label = f"{title}   ·   {suffix}"
            meta = dict(info.get(key, {}))
            if key == "albedo":
                meta.pop("phase", None)
            add(
                source,
                key,
                path,
                title,
                CAPTIONS.get(key, "Additional camera station."),
                None if is_b else tab,
                label,
                meta,
            )

    main = next((d for d in sources if d.startswith("orrery") and d + "/matched" in images), "orrery")

    mood = (
        "Compare the broken path of the ridge and the amount of pale, open ground. "
        "The two disks share a diameter. The model has its own topography."
    )
    pair("approved", "blender", "matched", "Concept × Cycles", "The Crossing", mood)
    pair(
        "blender",
        main,
        "matched",
        "Cycles × Three.js",
        "In Orrery",
        "Compare the actual displaced surface with the real-time material. Look at relief near the terminator and the brightness of the night side.",
    )
    pair("approved", main, "matched", "Concept × Three.js", "In Orrery", mood)
    pair(
        "study",
        "blender",
        "junction",
        "Study × Cycles",
        "At the junction",
        "The two views have independent framing. Compare the layering of the rim, the slopes and the quieter ground below.",
    )
    sibling = (
        "Compare the open plains and broken ridge of c with the dark flooded basins of b. "
        "Switch to grayscale to judge the landforms on their own."
    )
    for left, variants, label in [
        ("b-blender", [root / "blender"], "Cycles"),
        ("b-orrery", neutral, "Three.js"),
        ("b-orrery-warm", warm, "Warm"),
    ]:
        for key in ("matched", "quarter", "distant", "focus"):
            folder = companion(root / left, [p for p in variants if p.name + "/" + key in images])
            if not folder:
                continue
            right = folder.name
            if key == "matched":
                pair(left, right, "matched", "b × c   ·   " + label, "Two worlds", sibling)
            else:
                pair(left, right, key, f"b × c   ·   {label}   /   {key}", name(key), sibling)
    for source in warm:
        other = companion(source, neutral)
        if other:
            pair(
                other.name,
                source.name,
                "matched",
                "Neutral × " + names[source.name],
                "Under the red star",
                "Compare the pale mantle under neutral light with its appearance in the warm scene profile.",
            )
    for key, label in [("reverse", "Reversed light"), ("clay", "Relief alone"), ("albedo", "Color alone")]:
        pair("blender", "blender", "matched", label, name(key), CAPTIONS[key], other_key=key)
    for key in (
        "detail",
        "junction",
        "notch",
        "crest",
        "quarter",
        "grazing",
        "far",
        "north",
        "south",
        "seam",
    ):
        pair(
            "blender",
            main,
            key,
            name(key) + "   ·   Three.js",
            name(key),
            "Compare the displaced surface with the exported material. " + CAPTIONS[key],
            other_key="seam-detail" if key == "seam" else None,
        )
    pair(
        main,
        main,
        "matched",
        "Normals on × off",
        "Surface normals",
        CAPTIONS["unlit-normal"],
        other_key="unlit-normal",
    )
    for variant in neutral:
        if variant.name != main:
            for key in ("matched", "detail", "junction", "crest", "notch"):
                pair(
                    variant.name,
                    main,
                    key,
                    name(key) + "   ·   Resolution",
                    name(key),
                    "Use 1:1 to compare how much surface detail each material retains.",
                )
    loaded = startup_source(root)
    if loaded:
        for key in ("matched", "distant", "focus"):
            pair(
                "startup",
                loaded.name,
                key,
                "Startup   ·   " + name(key),
                "First frame",
                "The first frame uses small copies of the same textures. Compare the main landmarks after the full material loads.",
            )

    plates = frames(root / "review")
    for key in dict.fromkeys([*PLATES, *plates]):
        if key not in plates:
            continue
        title, caption = PLATES.get(key, (name(key), "Review plate."))
        tab = "process" if key in {"iterations", "margin", "web-iterations", "reopened"} else "atlas"
        add("plates", key, plates[key], title, caption, tab)
    for key, title, caption, tab in [
        (
            "study",
            "From concept to preview",
            "The illustration, Cycles render and Three.js preview at the same disk size.",
            "atlas",
        ),
        ("regions", "Across the disk", "Three crops from the matched views, at a common scale.", "atlas"),
        (
            "reference",
            "Regional comparisons",
            "Compare the shape and spacing of the crater walls. Each frame has its own field of view.",
            "process",
        ),
    ]:
        path = root / (key + ".png")
        add("plates", key, path, title, caption, tab)

    history = root / "review/checkpoints"
    selection = history / "selection.txt"
    if selection.is_file():
        for revision in selection.read_text().splitlines():
            for folder, kind, latest in (("blender", "Cycles", "blender"), ("orrery", "Three.js", main)):
                if not revision or Path(revision).name != revision:
                    continue
                identifier = revision + "-" + folder
                names[identifier] = revision + " · " + kind
                for key in ("matched", "junction"):
                    p = history / (identifier + "-" + key + ".png")
                    label = f"{revision}   ·   {kind}   /   " + ("globe" if key == "matched" else "rim")
                    caption = (
                        f"Compare checkpoint {revision} on the left with the current view on the right."
                    )
                    add(identifier, key, p, name(key), caption)
                    pair(identifier, latest, key, label, name(key), caption, group="process")
    return {
        "images": images,
        "labels": labels,
        "names": names,
        "assets": assets(root),
        "tabs": {k: v for k, v in tabs.items() if v},
    }


PAGE = r"""<!doctype html>
<html lang="en">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1, viewport-fit=cover">
<meta name="color-scheme" content="dark">
<title>TRAPPIST-1 c · The Crossing</title>
<style>
*{box-sizing:border-box}
:root{--ink:#f5f0ea;--muted:#a39e99;--line:#292625;--amber:#ebc588;--black:#000;--gutter:clamp(24px,3vw,60px);
 font:15px/1.5 -apple-system,BlinkMacSystemFont,"Helvetica Neue",Arial,sans-serif;color:var(--ink);background:var(--black)}
body{margin:0;height:100vh;height:100dvh;display:grid;grid-template-rows:auto minmax(0,1fr)}
button,a,select{font:inherit;color:inherit;cursor:pointer;-webkit-tap-highlight-color:transparent}
button{border:0;background:none;padding:0}
a{text-decoration:none}
button:focus-visible,a:focus-visible,select:focus-visible,[tabindex]:focus-visible{outline:2px solid var(--amber);outline-offset:-2px}
[hidden]{display:none!important}
svg{fill:none;stroke:currentColor;stroke-width:1.5;stroke-linecap:round;stroke-linejoin:round;vertical-align:middle;flex:none}
header,.brand,nav,.sources,.toolbar,.row,.sequence,.tools,.credits{display:flex;align-items:center}
header{padding:0 var(--gutter);justify-content:space-between;border-bottom:1px solid var(--line)}
.brand{gap:14px;font-size:13px;white-space:nowrap;letter-spacing:.07em}
.brand strong{letter-spacing:.22em;font-size:12px;font-weight:600}
.brand svg{color:var(--amber)}
.brand span{color:#c8c3bd;border-left:1px solid #45413d;padding-left:17px}
nav{gap:clamp(25px,3vw,60px)}
nav button{font-size:14px;font-weight:450;height:74px;color:var(--muted);letter-spacing:.005em;position:relative}
nav button[aria-selected=true]{color:var(--ink)}
nav button[aria-selected=true]:after{content:"";position:absolute;inset:auto 0 -1px;height:2px;background:var(--amber)}
main{display:grid;grid-template-columns:minmax(0,1fr) clamp(324px,27vw,430px);min-height:0}
#viewer{position:relative;min-width:0;min-height:0;display:grid;grid-template-rows:auto minmax(0,1fr) auto}
.sources,.toolbar{justify-content:space-between;gap:8px;min-height:57px;padding:0 var(--gutter)}
.sources a{display:flex;align-items:center;gap:8px;font-size:13px;color:#c6c1bb}
.sources small{font:11px ui-monospace,"SF Mono",Menlo,monospace;color:var(--muted)}
.sources svg{width:14px;height:14px}
#stage{position:relative;overflow:hidden;touch-action:pan-y;user-select:none;-webkit-user-select:none;min-height:0}
#field{position:absolute;isolation:isolate}
#field .frame{position:absolute;inset:0;overflow:hidden}
#field .plate,#field img{display:block;position:absolute;inset:0;width:100%;height:100%;pointer-events:none;object-fit:contain;transform-origin:0 0}
#field .plate{background:#000;overflow:hidden}
#field.gray img,.gray .tile img{filter:grayscale(1)}
#meta{color:#afaaa4;font:11px/1.6 ui-monospace,"SF Mono",Menlo,monospace;white-space:pre-wrap;margin-top:13px}
#meta:empty{display:none}
#gray svg{width:17px;height:17px}
dialog{border:1px solid #4e4741;border-radius:12px;color:var(--ink);background:#121212;max-width:min(94vw,620px);
 width:100%;padding:0;overflow:auto;max-height:84dvh;scrollbar-width:thin}
dialog::backdrop{background:#000a}
.fileHead{padding:16px 24px;display:flex;align-items:center;justify-content:space-between;position:sticky;
 top:0;background:#191919;border-bottom:1px solid var(--line)}
.fileHead strong{font-weight:500}
.fileHead button{width:36px;height:30px;color:var(--muted)}
#links{padding:3px 24px 25px}
#links h2{font:12px/1.55 ui-monospace,"SF Mono",Menlo,monospace;color:var(--amber);letter-spacing:.08em;
 text-transform:uppercase;margin:18px 0 8px}
#links a{display:flex;align-items:center;justify-content:space-between;gap:16px;font-size:14px;
 min-height:39px;border-top:1px solid var(--line);overflow-wrap:anywhere}
#links small{color:var(--muted);flex:none;font-variant-numeric:tabular-nums}
#field.pair .frame{width:calc(50% - 4px)}
#field.pair .frame:first-child{left:auto}
#field.pair .plate{left:var(--px);top:var(--py);width:var(--pw);height:var(--ph)}
#field.split #front{clip-path:inset(0 calc(100% - var(--cut)) 0 0)}
#stage.swipe{cursor:ew-resize;touch-action:none}
#stage.zoom{cursor:grab;touch-action:none}
#stage.moving{cursor:grabbing}
#divider{position:absolute;inset:0 auto 0 var(--cut);width:38px;transform:translateX(-50%);cursor:ew-resize;touch-action:none}
#divider:before{content:"";position:absolute;left:50%;width:1px;inset-block:0;background:#fffaf2a8;box-shadow:0 0 2px #0006}
#grip{position:absolute;top:var(--grip,85%);left:50%;transform:translate(-50%,-50%);width:34px;height:34px;
 border-radius:50%;display:grid;place-items:center;background:#161514eb;color:#fcf6ef;border:1px solid #e8d4bd;box-shadow:0 2px 15px #0007}
#divider:focus-visible{outline:none}
#divider:is(:hover,:focus-visible) #grip{color:#1b1008;background:var(--amber);border-color:var(--amber)}
.toolbar{color:var(--muted);min-height:67px;font-size:13px}
.tools{gap:14px;flex-shrink:0}
.tools button{height:42px;min-width:32px;display:inline-flex;align-items:center;gap:8px}
.tools svg{width:18px;height:18px}
.tools button[aria-pressed=true]{color:var(--amber)}
.tools .rule{height:15px;width:1px;background:#383838}
#hint{font-size:12px;color:#9a9691}
@media(max-width:1050px){#hint{display:none}.toolbar{justify-content:flex-end}.sources small{display:none}}
aside{border-left:1px solid var(--line);display:flex;flex-direction:column;min-height:0;min-width:0;background:#090A0B}
.intro{padding:clamp(20px,4vh,56px) var(--gutter) clamp(14px,3vh,32px)}
.caption,.count{font:11px/1.5 ui-monospace,"SF Mono",Menlo,monospace;letter-spacing:.1em;text-transform:uppercase}
.caption{color:var(--amber)}
#variant{color:var(--amber);font:12px/1.4 ui-monospace,"SF Mono",Menlo,monospace;
 background:#17171a;border:1px solid #3d3a35;border-radius:5px;padding:4px 8px;max-width:100%}
h1{font-family:"Iowan Old Style","Palatino Linotype",Georgia,serif;font-weight:400;line-height:1.04;font-size:clamp(32px,3.05vw,50px);letter-spacing:-.035em;margin:16px 0;text-wrap:balance}
p{margin:0;color:#b6b2ae;font-size:14px;line-height:1.55;text-wrap:pretty}
.sequence{padding:0 var(--gutter) 8px;justify-content:space-between;color:#b0a9a3}
.sequence .count{letter-spacing:.07em}
.sequence button{width:36px;height:36px;color:var(--ink);border:1px solid #363433;border-radius:50%;margin-left:6px}
.sequence button svg{width:20px;height:20px}
.rail{position:relative;min-height:0;overflow:auto;padding:0 var(--gutter) 16px;scrollbar-width:thin;scrollbar-color:#52473e transparent}
.row{width:100%;text-align:left;border-top:1px solid var(--line);min-height:70px;position:relative;gap:14px;color:#c3bfb9}
.row:last-child{border-bottom:1px solid var(--line)}
.row[aria-current=true]{color:var(--amber)}
.row[aria-current=true]:after{content:"";position:absolute;right:0;top:calc(50% - 3px);width:6px;height:6px;border-radius:50%;background:var(--amber)}
.tile{position:relative;width:58px;height:52px;flex:none;display:flex;align-items:center;background:black;overflow:hidden}
.tile img{display:block;width:100%;height:100%;object-fit:contain}
.tile img+img{position:absolute;inset:0;clip-path:inset(0 0 0 50%)}
.tile:has(img+img):after{content:"";position:absolute;left:50%;inset-block:4px;width:1px;background:#f6e1cd77}
.row span:last-child{font-size:14px;font-weight:450;line-height:1.35;padding-right:9px}
.credits{margin-top:auto;padding:16px var(--gutter);min-height:66px;font-size:12px;line-height:1.4;color:#948f89;border-top:1px solid var(--line);gap:12px}
.credits .arrows{display:flex;align-items:center;gap:4px}
kbd{padding:2px 6px;background:#141414;border:1px solid #393635;border-radius:4px;font:12px system-ui}
body.focus{grid-template-rows:1fr}
body.focus header,body.focus aside,body.focus #hint{display:none}
body.focus main{display:grid;grid-template-columns:1fr}
body.focus #viewer{display:block;height:100dvh}
body.focus #stage{height:100%}
body.focus .toolbar,body.focus .sources{z-index:2;position:absolute;left:0;right:0;padding:0 20px;pointer-events:none}
body.focus .toolbar{bottom:0;justify-content:flex-end}
body.focus .sources{top:0}
body.focus .tools,body.focus .sources a{pointer-events:auto;padding:2px 10px;background:#000b}
@media(hover:hover){button:hover,a:hover,.row:hover,.sources a:hover{color:var(--amber)}
 .sequence button:hover{border-color:var(--amber)}}
@media(max-height:710px) and (min-width:821px){
 nav button{height:51px}.intro{padding-block:16px}h1{font-size:32px;margin:10px 0}
 .sources,.toolbar{min-height:46px}p{font-size:13px}.credits{display:none}
 #meta{font-size:10px;margin-top:6px}.row{min-height:60px}.tile{width:51px;height:46px}
}
@media(max-width:820px),(max-height:480px){
 :root{--gutter:20px}
 body{height:auto;display:block}header{padding-top:14px;flex-wrap:wrap;justify-content:center;gap:2px 38px}
 nav{gap:clamp(9px,3vw,30px);flex-wrap:wrap;justify-content:center}nav button{height:48px;font-size:13px}
 .brand{font-size:12px}.brand svg{width:27px;height:27px}
 main{display:block}#viewer{grid-template-rows:44px min(99vw,55dvh) 46px}
 .sources,.toolbar{min-height:0}.sources a{font-size:12px;gap:6px}.sources small{display:none}
 .tools{gap:clamp(6px,2vw,14px)}.tools button{gap:6px}.toolbar{justify-content:center}#hint,.credits{display:none}
 aside{border:0;border-top:1px solid var(--line);position:relative;padding-bottom:max(10px,env(safe-area-inset-bottom))}
 .intro{padding-block:21px 14px}.intro h1{font-size:31px;margin:11px 0 8px}.intro p{font-size:13px}
 .sequence{padding-bottom:7px;gap:8px}
 .sequence .count{font-size:10px}.sequence button{width:34px;height:34px}
 .rail{display:flex;gap:12px;scroll-snap-type:x proximity;scroll-padding:var(--gutter);padding-bottom:12px}
 .row{width:118px;flex:none;display:block;height:auto;border-top:0;scroll-snap-align:start}
 .row[aria-current=true]:after{bottom:auto;top:0;width:100%;height:2px;border-radius:0}
 .row:last-child{border:0}.tile{width:100%;height:86px}.row span:last-child{font-size:12px;display:block;margin-top:7px;padding:0}
 body.focus .toolbar{justify-content:center}body.focus .sources,body.focus .toolbar{min-height:48px;padding:0 8px}
}
@media(max-width:380px){:root{--gutter:12px}.caption{font-size:10px;letter-spacing:.045em}.sequence .count{display:none}.tools{gap:6px}nav button{font-size:12px}.tools button{min-width:26px}}
@media(max-height:480px){#viewer{grid-template-rows:40px 74dvh 44px}header{padding-top:0}}
</style>
</head>
<body>
<header>
 <div class="brand">
  <svg width="34" height="34" viewBox="0 0 36 36" aria-hidden="true">
   <circle cx="18" cy="18" r="11.7" stroke-width="1.25"/><ellipse cx="18" cy="18" rx="18" ry="5" stroke-width="1.25" transform="rotate(-35 18 18)"/>
   <circle cx="29" cy="7" r="2.5" fill="currentColor" stroke="black"/>
  </svg>
  <strong>ORRERY</strong><span>TRAPPIST-1 c</span>
 </div>
 <nav role="tablist" aria-label="Image source"></nav>
</header>
<main id="panel" role="tabpanel">
 <section id="viewer" aria-label="Image viewer">
  <div class="sources"></div>
  <div id="stage">
   <div id="field">
    <div class="frame"><div class="plate"><img id="right" alt=""></div></div>
    <div class="frame"><div class="plate" id="front"><img id="left" alt=""></div></div>
    <div id="divider" tabindex="0" role="slider" aria-valuemin="0" aria-valuemax="100" aria-label="Comparison divider">
     <div id="grip"><svg width="22" height="22" viewBox="0 0 24 24" aria-hidden="true"><path d="m8 8-4 4 4 4m8-8 4 4-4 4"/></svg></div>
    </div>
   </div>
  </div>
  <div class="toolbar">
   <div id="hint"></div>
   <div class="tools">
    <button id="split" title="Drag across the image"><svg viewBox="0 0 24 24"><path d="M12 2v20M8 5H3v14h5m8 0h5V5h-5"/></svg>Split</button>
    <button id="pair" title="Show images side by side"><svg viewBox="0 0 24 24"><path d="M2 5h8v14H2zM14 5h8v14h-8z"/></svg>Pair</button>
    <span class="rule"></span>
    <button id="zoom" aria-pressed="false">1:1</button>
    <button id="gray" aria-label="Grayscale" aria-pressed="false" title="View in grayscale (G)"><svg viewBox="0 0 24 24"><circle cx="12" cy="12" r="9"/><path d="M12 3a9 9 0 0 0 0 18Z" fill="currentColor"/></svg></button>
    <button id="files" aria-label="Project files" title="Project files (D)" aria-haspopup="dialog"><svg viewBox="0 0 24 24"><path d="M12 3v12m-5-5 5 5 5-5M4 16v4h16v-4"/></svg></button>
    <button id="focus" aria-label="Expand viewer" title="Expand viewer (F)" aria-pressed="false"><svg viewBox="0 0 24 24"><path d="M4 10V4h6m4 0h6v6m0 4v6h-6m-4 0H4v-6"/></svg></button>
   </div>
  </div>
 </section>
 <aside aria-label="Image index">
  <div class="intro" aria-live="polite" aria-atomic="true">
   <div class="caption"></div>
   <select hidden id="variant" title="Jump to this view in another preview" aria-label="Three.js material and illumination"></select>
   <h1></h1><p></p><div id="meta"></div>
  </div>
  <div class="sequence">
   <div class="count"></div>
   <div><button id="prev" aria-label="Previous image" title="Previous (←)"><svg viewBox="0 0 24 24"><path d="m14 6-6 6 6 6"/></svg></button>
   <button id="next" aria-label="Next image" title="Next (→)"><svg viewBox="0 0 24 24"><path d="m10 6 6 6-6 6"/></svg></button></div>
  </div>
  <div class="rail"></div>
  <div class="credits"><span class="arrows"><kbd>←</kbd><kbd>→</kbd></span><span>Browse views</span><kbd>F</kbd><span>Expand</span></div>
 </aside>
</main>
<dialog aria-labelledby="fileTitle">
 <div class="fileHead"><strong id="fileTitle">Project files</strong>
  <button id="close" title="Close (Esc)" aria-label="Close files"><svg width="22" height="22" viewBox="0 0 24 24"><path d="M6 6l12 12m0-12L6 18"/></svg></button>
 </div>
 <div id="links"></div>
</dialog>
<noscript>Enable JavaScript to use the image viewer.</noscript>
<script>
'use strict'
const {images,names,labels:sections,tabs:collections,assets}=__LIBRARY__
const $=q=>document.querySelector(q)
const tabs=$('nav'),rail=$('.rail'),stage=$('#stage'),field=$('#field'),divider=$('#divider')
const left=$('#left'),right=$('#right'),zoom=$('#zoom'),focusButton=$('#focus')
const variant=$('#variant')
const selected=(el,value)=>el.setAttribute('aria-pressed',String(value))
for(const items of Object.values(collections)){
 for(const c of items){
  c.left=images[c.left];c.a=c.left.source
  if(c.right){c.right=images[c.right];c.b=c.right.source}
 }
}
const variants=[...new Set((collections.orrery||[]).map(c=>c.a))]
for(const key of variants){
 const choice=document.createElement('option')
 choice.value=key
 choice.textContent=names[key].replace(/^Orrery/,'Neutral')
 variant.append(choice)
}
variant.onchange=()=>{
 const matches=c=>c.a===variant.value
 const i=collections.orrery.findIndex(c=>matches(c)&&c.left.key===active().left.key)
 show(i<0?collections.orrery.findIndex(matches):i)
}
let mode,index=0,split=window.innerWidth<1050,cut=50,native=false,gray=false,expanded=false,panX=0,panY=0,drag=null
const active=()=>collections[mode][index]
const clamp=(n,min,max)=>Math.max(min,Math.min(max,n))
function position(value){
 cut=clamp(value,0,100)
 field.style.setProperty('--cut',cut+'%')
 divider.setAttribute('aria-valuenow',Math.round(cut))
 divider.setAttribute('aria-valuetext',Math.round(cut)+'% of '+description(active().left))
}
function layout(){
 if(!mode)return
 const {left:a,right:b}=active(),paired=b&&!split
 const vw=stage.clientWidth,vh=stage.clientHeight
 const ratio=a.w/a.h,slot=paired?(vw-8)/2:vw
 const h=native?Math.max(a.h,b?.h||0):Math.min(vh,slot/ratio),w=h*ratio
 const maxX=Math.max(0,(w-slot)/2),maxY=Math.max(0,(h-vh)/2)
 panX=clamp(panX,-maxX,maxX)
 panY=clamp(panY,-maxY,maxY)
 const x=(slot-w)/2+panX,y=(vh-h)/2+panY
 if(paired){
  // Keep pans synchronized at native scale, with both centers visible.
  Object.assign(field.style,{width:vw+'px',height:vh+'px',left:'0',top:'0'})
  for(const [key,val] of Object.entries({px:x,py:y,pw:w,ph:h}))field.style.setProperty('--'+key,val+'px')
  return
 }
 Object.assign(field.style,{width:w+'px',height:h+'px',left:x+'px',top:y+'px'})
 field.style.setProperty('--grip',Math.min(.90*h,vh-y-(expanded?76:25))+'px')
 if(native&&b&&split)position(clamp(cut,-x/w*100,(vw-x)/w*100))
}
function tools(){
 const c=active(),comparison=!!c.right
 for(const btn of [$('#split'),$('#pair'),$('.rule')]) btn.hidden=!comparison
 selected($('#split'),split)
 selected($('#pair'),!split)
 selected(zoom,native)
 selected($('#gray'),gray)
 $('#gray').title=gray?'View in color (G)':'View in grayscale (G)'
 rail.classList.toggle('gray',gray)
 selected(focusButton,expanded)
 zoom.title=native?'Fit image (Z)':comparison?'Show larger source at native size (Z)':'Show native size (Z)'
 focusButton.title=expanded?'Return to gallery (Esc)':'Expand viewer (F)'
 focusButton.setAttribute('aria-label',focusButton.title)
 $('#hint').textContent=native?'Drag to pan':comparison&&split?'Drag the divider to compare':'Select a source name to open the original'
 divider.hidden=!comparison||!split
 field.className=!comparison?'single':split?'split':'pair'
 field.classList.toggle('gray',gray)
 stage.classList.toggle('swipe',comparison&&split)
 stage.classList.toggle('zoom',native)
 document.body.classList.toggle('focus',expanded)
 layout()
}
function description(image){
 const row=active()
 if(row.a===row.b)return image.title
 if(row.a.startsWith('b-')&&image===row.right)return 'c · '+names[row.b].replace('Blender ','')
 return names[image.source]
}
function sourceLink(image){
 const link=document.createElement('a')
 link.href=image.src;link.target='_blank';link.rel='noopener'
 link.title='Open original · '+image.w+' × '+image.h+' pixels'
 link.innerHTML='<small>'+image.w+' × '+image.h+'</small><svg viewBox="0 0 20 20"><path d="M4 16 16 4M6 4h10v10"/></svg>'
 link.prepend(document.createTextNode(description(image)))
 return link
}
function show(next){
 const items=collections[mode]
 index=(next+items.length)%items.length
 const c=active()
 panX=panY=0
 left.src=c.left.src;left.alt=names[c.a]+' · '+c.left.title
 const align=c.right&&c.left.align
 left.style.transform=align?'translate('+100*align[0]+'%, '+100*align[1]+'%) scale('+align[2]+')':'none'
 right.hidden=!c.right
 if(c.right){right.src=c.right.src;right.alt=names[c.b]+' · '+c.right.title}
 else{right.removeAttribute('src');right.alt=''}
 $('.sources').replaceChildren(sourceLink(c.left))
 if(c.right)$('.sources').append(sourceLink(c.right))
 $('.caption').textContent=c.caption||names[c.a]
 variant.hidden=mode!=='orrery'||variants.length<2
 $('.caption').hidden=!variant.hidden
 if(!variant.hidden)variant.value=c.a
 $('h1').textContent=c.title||c.left.title
 $('#meta').textContent=c.right&&c.left.key!==c.right.key?'':c.left.meta||c.right?.meta||''
 // Keep each view addressable as a local bookmark without relying on a server.
 const hash='#'+mode+'/'+(index+1)
 if(location.hash!==hash){
  try{history.replaceState(null,'',hash)}catch{} // File URLs on some browsers restrict this.
 }
 $('.intro p').textContent=c.note||c.left.note
 $('.count').textContent=String(index+1).padStart(2,'0')+' / '+String(items.length).padStart(2,'0')
 $('#prev').disabled=$('#next').disabled=items.length<2
 Array.from(rail.children).forEach((el,i)=>el.setAttribute('aria-current',String(i===index)))
 const btn=rail.children[index]
 if(btn.offsetTop<rail.scrollTop||btn.offsetTop+btn.offsetHeight>rail.scrollTop+rail.clientHeight)rail.scrollTop=btn.offsetTop
 if(btn.offsetLeft<rail.scrollLeft||btn.offsetLeft+btn.offsetWidth>rail.scrollLeft+rail.clientWidth)rail.scrollLeft=btn.offsetLeft-20
 position(cut)
 tools()
}
function choose(source,target=null){
 const key=mode?active().left.key:'matched'
 const station=k=>k==='seam-detail'?'seam':k
 const was=mode?active():null
 const previous=mode
 mode=source
 const items=collections[mode]
 const exact=was?items.findIndex(c=>c.left===was.left||c.left===was.right||c.right===was.left):-1
 const to=exact>=0?exact:items.findIndex(c=>station(c.left.key)===station(key)&&(mode!=='compare'||c.a===previous||c.b===previous))
 for(const el of tabs.children){
  const on=el.dataset.mode===mode
  el.setAttribute('aria-selected',String(on));el.tabIndex=on?0:-1
  if(on)$('#panel').setAttribute('aria-labelledby',el.id)
 }
 rail.replaceChildren()
 for(const [idx,c] of items.entries()){
  const btn=document.createElement('button')
  btn.className='row'
  const tile=document.createElement('span'),label=document.createElement('span')
  tile.className='tile';label.textContent=c.label
  for(const sample of [c.left,c.right].filter(Boolean)){
   const thumb=new Image();thumb.alt='';thumb.loading='lazy';thumb.src=sample.thumb
   tile.append(thumb)
  }
  btn.append(tile,label)
  btn.onclick=()=>show(idx)
  rail.append(btn)
 }
 rail.scrollLeft=rail.scrollTop=0
 native=false
 if(source==='compare')cut=50
 show(target!==null&&target>=0&&target<items.length?target:Math.max(0,to))
}
for(const key of Object.keys(collections)){
 const btn=document.createElement('button')
 btn.dataset.mode=key;btn.id='tab-'+key;btn.textContent=sections[key]
 btn.setAttribute('role','tab');btn.setAttribute('aria-controls','panel')
 btn.onclick=()=>choose(key)
 tabs.append(btn)
}
$('#prev').onclick=()=>show(index-1)
$('#next').onclick=()=>show(index+1)
$('#split').onclick=()=>{split=true;cut=50;native=false;tools()}
$('#pair').onclick=()=>{split=false;native=false;tools()}
$('#gray').onclick=()=>{gray=!gray;tools()}
const files=$('dialog')
$('#close').onclick=()=>files.close()
$('#files').onclick=()=>{
 const links=$('#links'),c=active()
 const current=[c.left,c.right].filter(Boolean).map(f=>[f.src,decodeURIComponent(f.src),f.w+' × '+f.h])
 links.replaceChildren()
 for(const [section,entries] of [['In view',current],...assets]){
  const header=document.createElement('h2')
  header.textContent=section
  links.append(header)
  for(const [src,name,size] of entries){
   const a=document.createElement('a'),small=document.createElement('small')
   a.href=src;a.download=name.replaceAll('/','-');a.target='_blank';a.rel='noopener'
   a.textContent=name;small.textContent=size;a.append(small)
   links.append(a)
  }
 }
 files.showModal()
 files.scrollTop=0
}
zoom.onclick=()=>{native=!native;panX=panY=0;tools()}
focusButton.onclick=()=>{
 expanded=!expanded;tools()
 if(expanded)window.scrollTo(0,0)
}
document.addEventListener('keydown',e=>{
 if(files.open||e.target===variant||e.metaKey||e.ctrlKey||e.altKey)return
 const dir=e.key==='ArrowRight'?1:e.key==='ArrowLeft'?-1:0
 if(e.key==='Escape'){
  if(expanded)focusButton.click()
  else if(native)zoom.click()
 }else if(e.key.toLowerCase()==='f')focusButton.click()
 else if(e.key.toLowerCase()==='z')zoom.click()
 else if(e.key.toLowerCase()==='g')$('#gray').click()
 else if(e.key.toLowerCase()==='d')$('#files').click()
 else if(dir){
  e.preventDefault()
  if(e.target===divider){position(cut+dir*(e.shiftKey?10:1));layout()}
  else if(!expanded&&tabs.contains(e.target)){
   const all=Array.from(tabs.children)
   const tab=all[(all.indexOf(e.target)+all.length+dir)%all.length]
   tab.focus();tab.click()
  }else{
   show(index+dir)
   if(rail.contains(e.target))rail.children[index].focus({preventScroll:true})
  }
 }
})
function move(e){
 if(!drag||e.pointerId!==drag.id)return
 if(drag.swipe){
  const rect=field.getBoundingClientRect()
  position((e.clientX-rect.left)/rect.width*100)
 }else if(native){
  const rect=field.getBoundingClientRect()
  panX=drag.panX+e.clientX-drag.x;panY=drag.panY+e.clientY-drag.y
  if(!divider.hidden)position(drag.cut-(panX-drag.panX)/rect.width*100)
 }
 layout()
}
stage.onpointerdown=e=>{
 if(e.button!==0||!e.isPrimary)return
 const swipe=!divider.hidden&&(!native||divider.contains(e.target))
 drag={id:e.pointerId,x:e.clientX,y:e.clientY,panX,panY,cut,swipe}
 if(native&&!swipe) stage.classList.add('moving')
 stage.setPointerCapture(e.pointerId)
 move(e)
}
stage.onpointermove=move
stage.onpointerup=e=>{
 if(!drag||drag.id!==e.pointerId)return
 const dx=e.clientX-drag.x,dy=e.clientY-drag.y
 if(!native&&!drag.swipe&&Math.abs(dx)>50&&Math.abs(dx)>Math.abs(dy))show(index+(dx<0?1:-1))
 drag=null;stage.classList.remove('moving')
}
stage.onpointercancel=()=>{drag=null;stage.classList.remove('moving')}
new ResizeObserver(layout).observe(stage)
function openBookmark(){
 const [section,n]=location.hash.slice(1).split('/')
 if(Object.hasOwn(collections,section))choose(section,parseInt(n,10)-1)
 else choose(Object.keys(collections)[0],0)
}
window.addEventListener('hashchange',openBookmark)
openBookmark()
</script>
</body>
</html>"""


def build(root):
    data = inventory(root)
    if not data["tabs"]:
        raise SystemExit(f"No reference or review images in {root}")
    encoded = json.dumps(data, ensure_ascii=False, separators=(",", ":")).replace("<", "\\u003c")
    output = root / "review.html"
    output.write_text(PAGE.replace("__LIBRARY__", encoded), encoding="utf-8")
    print(output, {k: len(v) for k, v in data["tabs"].items()})


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("folder", type=Path)
    build(parser.parse_args().folder.resolve())
