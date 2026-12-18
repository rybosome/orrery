"""Build The Cleft's portable photographic inspection desk, including partial passes.

    python -B src/gallery.py /absolute/build

Uses Pillow for image headers and thumbnails. Originals are read on demand by
the browser. No server, external fonts, CDN or network connection is required.
All material outside the build is copied under review/library, never linked.
The flat image index and pair keys remain readable by the TRAPPIST-1 c audit.
"""

import argparse
import base64
import filecmp
import json
import math
import re
import shutil
import sys
from io import BytesIO
from pathlib import Path
from urllib.parse import quote

from PIL import Image

Image.MAX_IMAGE_PIXELS = 16384 * 8192

STATIONS = {
    "matched": ("The Cleft", "Follow the blue-black plain south between the silver highlands. It pinches around a pale wedge, doubles back to the west and breaks into steps."),
    "wedge": ("The stranded wedge", "Look for an old, open crater and two scraps of crust left behind at the southwest tip."),
    "approach": ("Low pass", "Sight along the horizon past the two outcrops. The interrupted wall of the old crater should rise behind them."),
    "rim": ("The broken rim", "Trace the thinning arc of the crater wall down into the plain. Look for younger pits interrupting its edge."),
    "pass": ("Low pass in side light", "The same flight as Low pass. For this relief test the star moves 25° east and exposure rises by 0.24 stops."),
    "shelf": ("The buried ledges", "Side light and a slightly longer exposure reveal the interrupted shelves along the eastern margin. Trace the break in the old rim."),
    "excavation": ("Northern scarps", "A lower star and a slight increase in exposure bring out the terraced crater wall. Follow the warm fragments to its west."),
    "remnants": ("Just above the plain", "A 220 km window over the southwest remnants under side light. The nearer outcrop in Low pass lies southwest of the longer fragment."),
    "scarp": ("Above the breach", "A lower star and a longer exposure pick out the shadow of the high sector of the surviving rim. The floor rises toward the old wall."),
    "outcrop": ("Two remnants", "Follow the two small outcrops southwest of the wedge. Look for the last scarps emerging through the surrounding dark floor."),
    "bronze": ("A trace of bronze", "West of the upper crater, warm brown fragments thin out toward the southwest. Their color belongs to the rock."),
    "opposite": ("Return pass", "Look back across the wedge from the other direction. Compare the overlapping scarps with the first approach."),
    "detail": ("Inside the bend", "Trace the broad opening into the narrow elbow. Look for changes in height where the dark sheets reach the older crust."),
    "raking": ("Raking light", "Longer shadows reveal interruptions in the low scarps across the stranded wedge."),
    "full": ("Full light", "With the light behind the viewer, the turn in the plain has to hold its shape through the rock colors alone."),
    "quarter": ("Quarter phase", "The camera moves west around the globe. Look for the narrowing wedge near the bright limb."),
    "grazing": ("Past the quarter", "At grazing incidence the dark floor loses much of its light. Compare the silhouettes of the two highlands."),
    "reverse": ("Light from the left", "The camera stays put and the light changes sides. Look for fixed streaks that might be mistaken for shadows."),
    "east": ("Eastern hemisphere", "One quarter turn east of the reference camera. Trace the eastern highland around the limb."),
    "far": ("Far side", "Half a turn from the cleft, compare the balance of smoother plains and older broken ground."),
    "west": ("Western hemisphere", "One quarter turn west of the reference camera, the two ends of the atlas meet."),
    "north": ("North pole", "Look for radial streaks or a change of texture as the longitudes converge."),
    "south": ("South pole", "Follow the crater outlines near the pole. Check for pinching and an abrupt loss of detail."),
    "seam": ("Across 180°", "The edges of the atlas meet on the center line. Trace the slopes and colors straight across it."),
    "distant": ("At a distance", "Which part of the bend remains visible when the smaller impacts and the bronze flecks disappear?"),
    "clay": ("Clay relief", "A single matte material isolates the relief of the displaced surface."),
    "albedo": ("Unlit color", "The color map on the sphere, without direct illumination. Trace the turn through the surface material."),
    "focus": ("Focus framing", "The material preview at Orrery’s focus distance. Compare the relative size and position of the landmarks."),
    "unlit-normal": ("Normals off", "The same material with its normal map disabled. Compare it with the matched frame to isolate shading from local relief."),
}
STATIONS["seam-detail"] = STATIONS["seam"]
SUPPLEMENT = {
    "bronze-oblique": ("Above the northern crater", "Look north from the south, 38° off vertical at the crater. The star stays at the matched angle. See how the terraces overlap along the far rim."),
    "western-light": ("Low pass in western light", "A lower flight from the southwest at 148 km. The bearing shifts to 24° and the star moves from 44° east to 31° west of the matched meridian. Follow the relief of the two remnants."),
}

# Fitted centers and diameters are from the original 1254 px studies.
# The display adjusts the framing only when two or more views are compared.
STUDIES = {
    "matched": ("C4b", "Blue Slate with Bronze", "The globe sets the palette, placement and proportions of the turn. The camera for the model is 4.3 radii from the center, looking north up, with light from the right."),
    "wedge": ("R4", "The broken rim", "The overhead study guides the open western breach, lower overlapping scarps and two detached remnants. Small features differ between the drawing and the terrain."),
    "approach": ("O2", "Low pass", "A perspective study from the south-southwest. Follow the two outcrops toward the broken crater. R4 takes precedence where the outlines differ."),
    "bronze": ("N1", "The northern crater", "A study of the terraced wall and the scattered material beside it. C4b sets the amount of bronze visible from a distance."),
    "quarter": ("Q4b", "Quarter study", "An independent visibility check. At quarter phase the modeled wedge and upper crater should move closer to the limb than in this illustration."),
}
FITS = {"matched": [604.17, 625.57, 1185.49], "quarter": [590.15, 627.32, 1196.22]}
SURVEYS = {
    "maps": ("Global atlas", "The whole surface in an east-positive, north-up projection."),
    "tile": ("Wedge survey", "1,600 km around the stranded block at 16.92° east of center, 4.69° north."),
    "crest": ("Bronze survey", "1,600 km around the northern crater field at 8° east of center, 35.6° north."),
    "outcrop": ("Outcrop survey", "300 km around the two southern remnants at 14° east of center, 1.54° north."),
    "notch": ("Rim survey", "360 km inside the wedge survey, at 16.48° east of center, 5.32° north."),
}
PLATES = {
    "blender-review": ("Camera stations", "Review the surface from different longitudes, under changing light and at close range. The Cycles collection opens each render separately."),
    "comparison": ("The Cleft in context", "Compare the proportions of the opening and the width of the two shoulders at the bend. The mission photographs have different illumination and scale."),
    "study": ("Three regional studies", "Read each pair from the illustration to the model. R4 traces the broken rim, O2 follows the low pass and N1 picks out the warm fragments beside the northern crater."),
    "structures": ("Over the wedge", "The first two views use side light over the wedge. Below, compare the northern crater and the return pass in the original light."),
    "passes": ("The approach from above", "Locate the two detached remnants in the overhead view, then follow them toward the broken rim on the low pass."),
    "lighting": ("Light and latitude", "Compare the turn under full and reversed light. At quarter phase the camera moves west. The lower row shows the far side and both poles."),
    "hemispheres": ("Beyond the bend", "The upper row follows the two highlands around the far side. Compare the surface in grazing light, clay and unlit color below."),
    "oblique": ("Two oblique views", "Above, compare N1 with a view under matched light from 38° off vertical. Below, compare O2 with the 210 km pass under a lower star."),
    "channels": ("Three material maps", "Each row shows native crops of the color, tangent normal and roughness maps. Look for fine texture along the broken rim as map size increases."),
    "limbs": ("Poles, seam and limb", "Inspect the poles and the join at 180° above. Below, compare the terminator with the lit edge of the disk and the sliver beyond quarter phase."),
    "height": ("Surface height", "Compare the shapes of the high ground and lower plains at the transition into the wedge."),
    "sample": ("Four details", "Follow the bronze patch and the turn above. Below, compare relief near the terminator with the narrower southern end of the dark plain."),
    "arcs": ("Edges and terraces", "Inspect the broken crater walls, the top of a remnant and the thin line of high ground on the dark plain."),
    "focus": ("Focus in Orrery", "Compare 4K and 6K in the app above. The lower row shows the startup textures and a diagnostic with postprocessing off."),
    "family-warm": ("The inner three in warm light", "The warm Orrery previews of b, c and d. The d preview uses the 6K export with the cool scene tint."),
    "palette": ("Color and twilight", "Compare white and cool tints under the warm star with neutral illumination. The lower row shows the stock quarter and the twilight test at quarter and reversed light."),
    "shader": ("Twilight under warm light", "Compare the stock shader above with the isolated change below. Both rows show the matched, quarter and reverse views."),
    "scene-look": ("In the scene", "Check d’s framing and the effect of the TRAPPIST-1 light in the local scene."),
    "native": ("Native details", "Inspect the smaller landforms at the original sampling of each frame."),
    "web-check": ("Runtime views", "Look at the compressed material under different conditions in the Three.js preview."),
    "reopened": ("Reopened scene", "The first frame rendered in a fresh Blender process. Check the original and the reopened frame together."),
    "registration": ("Survey joins", "Inspect the transitions where local measurements meet the coarser grid."),
    "masks": ("Surface layers", "Compare the overlapping boundaries of the materials and terrain."),
    "atlas": ("Surface atlas", "Follow the province boundaries through a full turn in longitude."),
    "resolution": ("Web resolution", "Compare the compressed exports for fine relief and edge definition."),
    "joins": ("Survey transitions", "Inspect the outer edges where each finer survey fades into its parent terrain."),
    "tint": ("Balancing the warm light", "Look for a change in contrast between slate and bronze when the material tint changes."),
    "blind": ("Three worlds in gray", "Matched 150 pixel disks. The bronze is lost at this distance. The bend still marks d."),
    "siblings": ("The inner three", "The approved b and c scenes with d. Equal disk sizes at 44 degrees of phase."),
    "relative": ("In proportion", "Scale follows the scene radii of 7,119 km, 6,995 km and 5,026 km."),
    "benchmark": ("The C4b comparison", "The concept at left and a Cycles render at right. Compare the turn, the width of the eastern highland and the scale of the bronze patch."),
    "scale": ("Vertical relief", "Look for changes in the length of shadows and the shape of the horizon as the display height changes."),
}
MASKS = {
    "crust": ("Pale crust", "The bright highland material breaks into isolated blocks along the dark floor."),
    "lava": ("Volcanic cover", "Compare the extent of younger cover with the buried shapes of older terrain."),
    "scarp": ("Scarps", "Inspect the broken fronts and changes in the density of fault scarps."),
    "talus": ("Talus", "Loose rock accumulates beneath broken slopes."),
    "relic": ("Remnant blocks", "Trace the surviving blocks where younger material surrounds older ground."),
    "young": ("Young impacts", "The younger crater floors, rims and associated debris overlap the existing topography."),
    "ejecta": ("Impact ejecta", "Compare the reach of the brighter debris and rays with the impact rims."),
    "bronze": ("Bronze exposure", "The warm flecks thin to a broken tail west and southwest of the upper crater."),
}
SCENE = {
    "focus": ("Focus on d", "The view after selecting d in a local build of Orrery. Look for the pale wedge just to the right of center."),
    "startup": ("Initial textures", "The restored camera while the three large textures are held back. Look for the turn through the narrow strait."),
    "albedo": ("Color arrives", "The full color map has loaded. The maps that control relief and roughness are still at their initial resolution."),
    "restored": ("Restored view", "All three maps at full resolution after restoring the saved view. Compare the framing against the original focus."),
    "no-post": ("Postprocessing off", "The same saved camera with postprocessing disabled. This also changes antialiasing and the sky. Look for the effect at the limb."),
    "unthrottled": ("Normal loading", "The restored view with no artificial delays. Compare the result with the controlled loading sequence."),
    "boot": ("Opening view of b", "Orrery opens on TRAPPIST-1 b before switching to d. This frame records the starting point of the local scene test."),
}
IMAGE_TYPES = {".jpg", ".jpeg", ".png", ".webp"}
SOURCE_TYPES = {".hpp", ".cpp", ".py", ".js", ".mjs", ".sh", ".md", ".json", ".txt", ".toml", ".html", ".swift"}
PASS = re.compile(r"v(\d+)([\w.-]*)")


def title(key):
    return key.replace("_", " ").replace("-", " ").capitalize()


def read(path):
    return json.loads(path.read_text(encoding="utf-8")) if path.is_file() else {}


def local(root, path):
    return path.is_file() and path.resolve().is_relative_to(root)


def uri(root, path):
    return quote(path.relative_to(root).as_posix())


def stage(root, source, dest):
    """Keep an independent, byte-for-byte local copy. Also works after relocation."""
    to = root / "review" / "library" / dest
    if not to.resolve().is_relative_to(root / "review") or to.is_symlink():
        raise ValueError(f"Unsafe library path {dest}")
    if source.is_file() and (not to.is_file() or not filecmp.cmp(source, to, shallow=False)):
        to.parent.mkdir(parents=True, exist_ok=True)
        shutil.copyfile(source, to)
    return to


def photos(root, work):
    folder = work / "00-research/analogues"
    data = read(stage(root, folder / "sources.json", "photos/sources.json"))
    for item in data.get("notes", []):
        name = item["file"]
        if Path(name).name != name:
            raise ValueError(f"Expected a photograph filename, got {name}")
        yield item, stage(root, folder / name, "photos/" + name)


def checkpoint_paths(root, work, requested):
    def order(path):
        match = PASS.fullmatch(path.name)
        return int(match[1]), match[2]

    base = work / "iterations"
    if not base.is_dir():
        base = root / "review/library/history"
    for item in sorted((p for p in base.glob("v*") if PASS.fullmatch(p.name)), key=order):
        if root == item.resolve() or (PASS.fullmatch(root.name) and order(root) <= order(item)):
            break
        if (not requested or item.name in requested) and (item / "blender/matched.png").is_file():
            yield item


def metadata(key, row, info):
    if not row:
        return ""
    parts = []
    distance = row.get("distance")
    km = row.get("width_km")
    if not km and distance and key in {"wedge", "rim", "detail", "bronze", "outcrop", "seam-detail"}:
        km = 2 * (distance - 1) * info.get("radiusKm", 5026) * math.tan(math.radians(row.get("fov", 35)) / 2)
    if km:
        parts.append(f"{km:,.0f} km field")
    if "phase" in row and key != "albedo":
        parts.append(f"{abs(row['phase']):.4g}° " + ("incidence" if km or row.get("altitude_km") else "phase"))
    if key == "matched" and "sun_angle" in info:
        parts.append(f"{info['sun_angle']:g}° star")
    if row.get("altitude_km"):
        parts.append(f"{row['altitude_km']:.1f} km altitude")
    if "bearing_deg" in row:
        parts.append(f"{row['bearing_deg']:g}° bearing")
    if "fov_x_deg" in row:
        parts.append(f"{row['fov_x_deg']:g}° field of view")
    if info.get("relief") and key != "albedo":
        parts.append(f"{info['relief']:g}× relief")
    if row.get("gain", 1) != 1:
        parts.append(f"{row['gain']:g}× exposure")
    if info.get("mapWidth"):
        parts.append(f"{info['mapWidth']} px maps")
    if info.get("subsampling"):
        parts.append("JPEG " + info["subsampling"])
    if info.get("tint"):
        parts.append(f"tint {info['tint']}")
    if info.get("normalScale") and key != "unlit-normal":
        parts.append(f"normals ×{info['normalScale']:g}")
    return " · ".join(parts)


def listing(folder):
    return sorted(p for p in folder.glob("*") if not p.name.startswith(".") and p.is_file())


def assets(root, failed_8k=False):
    groups = []

    def section(label, paths):
        entries = []
        for p in paths:
            if local(root, p):
                n = p.stat().st_size
                size = f"{n / 1e6:,.2f} MB" if n >= 1e6 else f"{max(1, round(n / 1000)):,} kB"
                entries.append([uri(root, p), p.relative_to(root).as_posix(), size])
        if entries:
            groups.append([label, entries])

    section("Project", [
        *sorted(root.glob("*.blend")), *sorted(root.glob("blender/*.blend")),
        *sorted(root.glob("*.md")), root / "blender/cameras.json", root / "SHA256SUMS",
    ])
    for d in sorted((root / "web").glob("*")):
        files = [p for p in listing(d) if p.suffix in IMAGE_TYPES]
        if not files:
            continue
        with Image.open(next((p for p in files if p.stem == "albedo"), files[0])) as im:
            w, h = im.size
        total = sum(p.stat().st_size for p in files)
        record = read(d / "material.json")
        memory = record.get("gpu_estimate_mib_rgba8_with_mips")
        cost = f"   ·   ~{memory:g} MiB with mipmaps" if memory else ""
        sampling = "   ·   JPEG " + record["subsampling"] if record.get("subsampling") else ""
        status = "   ·   Direct preview only   ·   Startup failed" if failed_8k and d.name == "8k" else ""
        section(f"Orrery {d.name.upper()}{status}   ·   {w} × {h}{sampling}   ·   {total / 1e6:.2f} MB{cost}", listing(d))
    for folder, (name, _) in SURVEYS.items():
        section(name, listing(root / folder))
    section("Survey transitions", listing(root / "review/edges"))
    section("Production source", [
        p for p in listing(root / "src") if p.suffix in SOURCE_TYPES or p.name == "settings.env"
    ])
    for folder in sorted(root.glob("scene*")):
        records = [p for p in listing(folder) if p.suffix in {".json", ".log", ".txt"}]
        section(title(folder.name) + " records", records)
    section("Checks and camera records", [
        p for d in (root, root / "review", root / "scale-1", root / "experiment", *sorted(root.glob("orrery*")), *sorted(root.glob("startup*")))
        for p in listing(d) if p.suffix in {".json", ".log", ".txt", ".csv", ".hpp"}
    ])
    section("Image credits and references", [
        root / "review/library/photos/sources.json",
        *listing(root / "approved"), *listing(root / "review/library/approved"),
    ])
    return groups


def inventory(root, work, passes=()):
    labels = dict(compare="Compare", blender="Cycles", orrery="Orrery", scene="Scene",
                  atlas="Atlas", process="History", sources="References")
    tabs = {tab: [] for tab in labels}
    names, images = {}, {}
    failed_8k = read(root / "scene-8k/mips.json").get("ok") is False

    def add(source, key, path, label, heading, note, meta="", **extra):
        if not local(root, path):
            return None
        try:
            with Image.open(path) as im:
                w, h = im.size
                im.thumbnail((232, 156), Image.Resampling.LANCZOS, reducing_gap=2)
                preview = BytesIO()
                im.convert("RGB").save(preview, format="JPEG", quality=88, subsampling=0)
        except (OSError, Image.DecompressionBombError) as exc:
            print(f"Skipping unreadable image {path}: {exc}", file=sys.stderr)
            return None
        names[source] = label
        uid = source + "/" + key
        thumb = "data:image/jpeg;base64," + base64.b64encode(preview.getvalue()).decode("ascii")
        images[uid] = dict(src=uri(root, path), source=source, key=key, title=heading,
                           note=note, w=w, h=h, thumb=thumb, meta=meta, **extra)
        return uid

    def single(tab, uid, label=None):
        if uid in images:
            tabs[tab].append(dict(left=uid, label=label or images[uid]["title"]))

    def compare(a, b, label, heading, note, tab="compare", *, others=(), **extra):
        ids = [a, b, *others]
        if all(uid in images for uid in ids):
            tabs[tab].append(dict(left=a, right=b, others=list(others), label=label,
                                  title=heading, note=note, **extra))

    for key, (code, heading, note) in STUDIES.items():
        for folder in (root / "approved", work / "approved", root / "review/library/approved"):
            path = next(iter(sorted(folder.glob(code + "*.png"))), None)
            if path:
                if not local(root, path):
                    path = stage(root, path, "approved/" + path.name)
                fit = FITS.get(key)
                single("sources", add("approved", key, path, "Concept studies", heading, note,
                                      "Independent illustration", code=code, fit=fit), f"{code} · {heading}")
                break

    # Always discover actual stills, even if a longer render is still underway.
    previews = ["orrery-4k", "orrery-6k", "orrery-8k", "orrery-warm", "orrery-warm-6k",
                "orrery-warm-8k", "startup", "startup-6k", "orrery-white", "experiment"]
    profiles = {}
    more = sorted(p.name for pattern in ("orrery*", "startup*") for p in root.glob(pattern) if p.is_dir())
    for source in dict.fromkeys(["blender", "scale-1", *previews, *more]):
        folder = root / source
        tab = "blender" if source in ("blender", "scale-1") else "orrery"
        info = read(folder / "cameras.json")
        rows = dict(info.get("stations", {}))
        label = "Cycles · 1×" if source == "scale-1" else "Blender Cycles"
        if tab == "orrery":
            for manifest in sorted(folder.glob("capture*.json")):
                info = read(manifest)
                rows.update(info.get("views", {}))
            width = info.get("mapWidth")
            if width and width % 1024 == 0:
                material = read(root / "web" / f"{width // 1024}k/material.json")
                if material.get("sha256") == info.get("textureSha256"):
                    info["subsampling"] = material.get("subsampling")
            warm = info.get("warm", "warm" in source)
            kind = "Warm" if warm else "Neutral"
            if width:
                quality = f"{width // 1024}K" if not width % 1024 else f"{width} px"
            else:
                size = re.search(r"\d+k", source)
                quality = size[0].upper() if size else "Preview"
            if source.startswith("startup"):
                size = source.removeprefix("startup").lstrip("-").upper() or "4K"
                label = f"Startup · {size}"
            elif source == "orrery-white":
                label = f"Warm · {quality} · White"
            elif source == "experiment":
                label = "Twilight test"
            else:
                label = f"{kind} · {quality}"
                if failed_8k and quality == "8K":
                    label += " test"
        profiles[source] = info
        files = {p.stem: p for p in listing(folder) if p.suffix.lower() in IMAGE_TYPES}
        for key in dict.fromkeys([*STATIONS, *files]):
            if key not in files:
                continue
            fallback = "Additional camera station. The original file opens at its full resolution."
            heading, note = STATIONS.get(key, (title(key), fallback))
            if key == "opposite" and tab == "orrery":
                heading, note = STATIONS["far"]
            if source == "experiment":
                note = "Isolated shader experiment. The twilight mask runs before Three.js copies the surface color. The normal previews and app retain the original order."
            if source == "orrery-white":
                note = "Warm TRAPPIST-1 light with a white material tint. Compare the blue floor and bronze flecks with the cool tint applied."
            meta = metadata(key, rows.get(key), info)
            uid = add(source, key, files[key], label, heading, note, meta,
                      previewOnly=failed_8k and source.endswith("-8k"))
            single(tab, uid, "1× · " + heading if source == "scale-1" else None)
    perspectives = read(root / "review/perspective.json")
    for key, (heading, note) in SUPPLEMENT.items():
        row = perspectives.get(key, {})
        meta = metadata(key, row, {"relief": row.get("height_gain")})
        uid = add("supplement", key, root / "review" / (key + ".png"), "Cycles · Perspective",
                  heading, note, meta)
        single("blender", uid)
    for folder in sorted(root.glob("scene*")):
        frames = {p.stem: p for p in listing(folder) if p.suffix.lower() in IMAGE_TYPES}
        if not frames:
            continue
        record = read(folder / "scene.json")
        pose = record.get("tests", {}).get("first", {}).get("pose", {})
        mip = read(folder / "mips.json")
        label = "Orrery scene"
        if mip.get("width"):
            label += f" · {mip['width'] // 1024}K"
        for key in dict.fromkeys([*SCENE, *frames]):
            if key not in frames:
                continue
            heading, note = SCENE.get(key, (title(key), "An additional capture from the isolated scene test."))
            stats = []
            if key in SCENE and key != "boot":
                if "phaseDeg" in pose:
                    stats.append(f"{pose['phaseDeg']:.1f}° phase")
                if "cameraKm" in pose:
                    stats.append(f"{pose['cameraKm']:,.0f} km from center")
                if record.get("tint"):
                    stats.append("tint " + record["tint"])
                if key == "startup" and mip.get("startupBytes"):
                    stats.append(f"{mip['startupBytes'] / 1e3:.1f} kB initial textures")
                if key == "restored" and mip.get("transferBytes"):
                    stats.append(f"{mip['transferBytes'] / 1e6:.2f} MB textures")
            uid = add(folder.name, key, frames[key], label, heading, note, " · ".join(stats))
            single("scene", uid, label.split(" · ")[-1] + " · " + heading)
    for note, file in photos(root, work):
        credit = {k: note[k] for k in ("credit", "style", "scale", "photo", "ref", "title", "bound")}
        if not credit["ref"].startswith("https://"):
            credit["ref"] = ""
        single("sources", add("photo", file.stem, file, "Reference", note["label"], note["lesson"],
                              f"{note['scale']} · {note['style']}", credit=credit))

    for key, (code, heading, note) in STUDIES.items():
        if key == "matched":
            heading = "The Cleft"
            note = "Follow the dark floor between two highlands. At the stranded wedge it turns west, then doubles back into a flight of narrow steps."
        compare("approved/" + key, "blender/" + key, code + "  /  Cycles", heading, note)

    compare("approved/bronze", "supplement/bronze-oblique", "N1  /  Oblique", "The northern crater",
            "Compare N1 with the view from the south. The angled view foreshortens the crater and brings its far wall into view.")
    compare("blender/bronze", "supplement/bronze-oblique", "Overhead  /  Oblique", "Across the terraces",
            "With the star fixed, the camera moves south and looks back at the crater from 38° off vertical. Trace the bronze fragments along the western rim.")
    compare("blender/approach", "supplement/western-light", "Low pass  /  Western light", "A lower approach",
            "The camera drops from 210 to 148 km and turns from 23° to 24°. The star moves from 44° east to 31° west. Compare the two remnants against the distant rim.")
    for key, alternative, place, feature in [
        ("approach", "pass", "Low pass", "Compare the overlapping silhouettes of the two remnants."),
        ("wedge", "shelf", "Wedge", "Trace the ledges that disappear beneath the plain."),
        ("bronze", "excavation", "Northern crater", "Follow the westward trail of warm material as the shadow lengthens."),
        ("rim", "scarp", "Rim", "Look at the dark line below the highest part of the wall."),
    ]:
        change = "9° east and exposure rises by 9%" if key == "bronze" else "25° east and exposure rises by 18%"
        compare("blender/" + key, "blender/" + alternative, "Side light · " + place, place,
                f"The camera stays fixed. In B the star moves {change}. {feature}")

    # Do not compare an initial mip against the wrong tint or a different export.
    for initial in (s for s in more if s.startswith("startup")):
        startup = profiles[initial]
        for source in more:
            if not source.startswith("orrery"):
                continue
            loaded = profiles[source]
            if startup.get("warm") != loaded.get("warm") or not loaded.get("textureSha256"):
                continue
            if startup.get("tint", "#ffffff") != loaded.get("tint", "#ffffff"):
                continue
            if startup.get("startup", {}).get("sourceSha256") != loaded["textureSha256"]:
                continue
            for key in ("matched", "focus", "distant"):
                target = "Globe" if key == "matched" else STATIONS[key][0]
                compare(initial + "/" + key, source + "/" + key, names.get(initial, initial) + "  /  " + target,
                        "The first frame", "Compare the small initial maps with the fully loaded material. The scene collection shows the same transition in the app.")
    experiment = profiles.get("experiment", {})
    stock = "orrery-4k"
    if experiment.get("warm"):
        stock = "orrery-white" if experiment.get("tint") == "#ffffff" else "orrery-warm"
    for key in ("quarter", "matched", "reverse", "grazing", "focus", "full"):
        compare(stock + "/" + key, "experiment/" + key, "Twilight · " + STATIONS[key][0],
                "The dark hemisphere", "The released shader copies the color before applying the twilight mask. The isolated experiment moves the mask earlier. Look for the change on the unlit side.")
    for key in ("matched", "focus", "bronze", "wedge", "quarter"):
        compare("orrery-white/" + key, "orrery-warm/" + key, "Tint · " + STATIONS[key][0],
                "A cooler material", "Both frames use warm starlight. The first keeps the white tint. The second multiplies the same albedo by the cool scene tint.")
    amplitude = profiles["blender"].get("relief")
    scale = f"{amplitude:g}×" if amplitude else "display"
    for key in STATIONS:
        compare("scale-1/" + key, "blender/" + key, f"1×  /  {scale} · " + STATIONS[key][0],
                "Vertical relief", "Physical height first, then the Cycles display scale. Compare the length of cast shadows and the profile of the horizon.", tab="atlas")
    for a, b, label, heading, note, keys in [
        ("blender", "orrery-4k", "Cycles  /  Orrery", "In Orrery", "Compare the displaced terrain with the compressed web material. The real-time sphere has no local survey meshes.", ("matched", "wedge", "rim", "bronze", "quarter", "grazing", "seam")),
        ("blender", "orrery-warm", "Cycles  /  Warm", "Under the red star", "The warm lighting profile changes the color balance and lifts the dark side. Look for the bend and the small bronze deposit.", ("matched",)),
        ("approved", "orrery-4k", "C4b  /  Orrery", "From sketch to screen", "Look for the proportions of the two highlands and the narrow dark return below the wedge.", ("matched",)),
        ("orrery-4k", "orrery-white", "Neutral  /  Warm light", "Lighting alone", "Both use white tint. Look for the change in color under the warm star.", ("matched", "focus", "bronze")),
        ("orrery-4k", "orrery-warm", "Neutral  /  Scene profile", "The scene palette", "The warm profile can change both illumination and texture tint. Compare the relative brightness of slate and bronze.", ("matched", "focus", "bronze")),
        ("blender", "orrery-6k", "Cycles  /  6K", "In Orrery", "Compare the displaced surface with the compressed 6K global material. The real-time view omits the finer local surveys.", ("matched", "wedge", "rim", "bronze")),
        ("orrery-4k", "orrery-6k", "4K  /  6K", "Texture resolution", "Check the outline of the wedge. At close range, examine crater rims and the brown fragments on the northern plain.", ("matched", "focus", "wedge", "rim", "bronze", "distant")),
        ("orrery-warm", "orrery-warm-6k", "Warm 4K  /  6K", "Warm light at two sizes", "Compare smaller craters under the warm star at the two map resolutions.", ("matched", "focus", "wedge")),
        ("orrery-6k", "orrery-8k", "6K  /  8K", "Larger textures", "Compare the compressed maps at native size. Look for fine changes at the boundaries of bright and dark ground.", ("matched", "focus", "rim", "wedge", "bronze")),
        ("orrery-warm-6k", "orrery-warm-8k", "Warm 6K  /  8K", "Warm light at two sizes", "Compare the two largest exports under warm light. Check the edges of the highlands.", ("matched", "focus", "wedge")),
        ("orrery-4k", "orrery-8k", "4K  /  8K", "Texture resolution", "Use 1:1 to check the edges of the old crater, fine debris and the texture filtering on the plains.", ("matched", "focus", "detail", "wedge", "rim", "bronze", "distant")),
        ("orrery-warm", "orrery-warm-8k", "Warm 4K  /  8K", "Warm light at two sizes", "Check the color and shadow detail of the two exports under the same warm light.", ("matched", "focus", "wedge")),
    ]:
        for key in keys:
            suffix = "" if key == "matched" else " · " + STATIONS[key][0]
            compare(a + "/" + key, b + "/" + ("seam-detail" if key == "seam" else key),
                    label + suffix, heading if not suffix else STATIONS[key][0], note)

    for key in ("clay", "albedo", "reverse", "unlit-normal"):
        source = "orrery-4k" if key == "unlit-normal" else "blender"
        heading, note = STATIONS[key]
        compare(source + "/matched", source + "/" + key, heading, heading, note)

    for source, parent, cap, variant in [
        ("companions", "blender", "Cycles", "Neutral Cycles"),
        ("companions-warm", "orrery-warm", "Warm", "Warm Orrery"),
    ]:
        members = []
        for planet, planet_name in (("b", "The Drowned Ring"), ("c", "The Crossing")):
            rel = (planet + "-44.png") if parent == "blender" else (planet + "-44-web/matched.png")
            path = stage(root, work / "environment" / rel, "neighbors/" + rel)
            members.append(add(source, planet, path, cap + " companions", planet_name,
                               "A matching 44° comparison from the approved project.", "44° phase", code=planet))
        members.append(parent + "/matched")
        for tag, label, note in [
            ("equal", "Three worlds", "The Drowned Ring, The Crossing and The Cleft at equal apparent diameter and 44° phase. The first two frames use the original b and c projects."),
            ("true", "Relative sizes", "At the same distance, d is just over seven tenths as wide as b. The radii in order are 7,119, 6,995 and 5,026 km."),
            ("blind", "At 150 pixels", "The three worlds at equal size in gray, without labels. On a narrow screen they shrink together. Look for the turn and the tiny island of high ground."),
        ]:
            compare(*members[:2], label + " · " + cap, label, note, others=members[2:],
                    tag=tag, caption=variant)
    # Bring one equal-size system comparison close to the opening study.
    first = next((row for row in tabs["compare"] if row.get("tag") == "equal"), None)
    if first:
        tabs["compare"].remove(first)
        tabs["compare"].insert(5, first)

    for key, photo in (("matched", "PIA00113"), ("wedge", "PIA16428"), ("rim", "PIA12939"),
                       ("approach", "20221128_091915_0"), ("bronze", "PIA14829"), ("detail", "PIA25921")):
        picture = "photo/" + photo
        if picture in images:
            heading = images[picture]["title"]
            compare(picture, "blender/" + key, heading, heading, images[picture]["note"], tab="compare")

    # Store earlier renders locally. No flags on the timeline imply that the
    # newest predecessor was the best one. All previous matches are selectable.
    earlier = list(checkpoint_paths(root, work, passes))
    for i, prior in enumerate(reversed(earlier)):
        for view, source in (("matched", "blender"), ("wedge", "blender"), ("bronze", "blender"),
                             ("approach", "blender"), ("matched", "orrery-4k")):
            current = source + "/" + view
            if current not in images:
                continue
            rel = f"{prior.name}/{source}/{view}.png"
            path = stage(root, prior / source / (view + ".png"), "history/" + rel)
            label = prior.name + (" · 4K" if source == "orrery-4k" else " · Cycles")
            item = add("past-" + prior.name + "-" + source, view, path, label, STATIONS[view][0],
                       "An earlier checkpoint from this planet’s production history.")
            if item:
                caption = STATIONS[view][0] if source == "blender" else "Orrery"
                compare(item, current, prior.name + " · " + caption, caption,
                        "An earlier pass alongside the current frame. Check the outline, the scale of relief and the amount of open ground.", tab="process")
                if i == 0 and source == "blender":
                    picture = dict(matched="PIA00113", wedge="PIA16428", bronze="PIA14829", approach="20221128_091915_0")[view]
                    compare("approved/" + view, item, "Four frames · " + caption, "Comparison sheet",
                            "Read across each row. The illustration and the earlier pass sit above the current frame and its photographic reference. The photograph has its own scale and lighting.",
                            tab="process", others=[current, "photo/" + picture], tag="grid")
    for path in listing(root / "review") + listing(root):
        if path.suffix.lower() in IMAGE_TYPES:
            key = path.stem
            if key in SUPPLEMENT and path.parent != root:
                continue
            heading, note = PLATES.get(key, (title(key), "A review plate from this build. Open the original file to inspect it at full size."))
            if key.startswith("orrery-") and key.endswith("-review"):
                profile = key.removesuffix("-review")
                heading = names.get(profile, title(profile))
                note = "The Orrery tab opens these material previews individually. Choose the same lighting and resolution there for a full-size view."
            uid = add("plates" if path.parent != root else "sheets", key, path, "Review plate", heading, note,
                      previewOnly=failed_8k and (key in {"resolution", "channels"} or key.endswith("-8k-review")))
            single("atlas", uid)
            if key == "reopened":
                compare("blender/matched", uid, "Reopened scene", heading, note, tab="process")
    edges = root / "review/edges"
    edge_info = read(edges / "edgeviews.json")
    for folder in ("tile", "crest", "notch", "outcrop"):
        heading, note = SURVEYS[folder]
        row = edge_info.get("regions", {}).get(folder, {})
        field = row.get("field_km")
        meta = f"{field:,.0f} km field · north up" if field else "North up"
        offset = row.get("feather_offsets_px", {}).get("middle")
        tip = f" At 1:1, inspect about {offset:,.0f} pixels from center along each axis." if offset else ""
        edge = add("edges", folder, edges / (folder + ".png"), "Cycles · Survey transitions",
                   heading + " edges", "Follow the slopes and crater outlines where the finer terrain meets the surrounding surface." + tip, meta)
        single("atlas", edge)
        step = read(root / folder / "bake.json").get("km_step")
        pitch = f"{1000 * step:.1f} m per sample at center" if step else ""
        color = add("survey", folder, root / folder / "albedo.png", "Unlit survey", heading, note, pitch)
        single("atlas", color)
        chosen = {"tile": ("crust", "lava", "relic"), "crest": ("bronze", "ejecta", "young"),
                  "notch": ("scarp", "talus"), "outcrop": ("relic", "scarp")}
        for mask in chosen[folder]:
            name, meaning = MASKS[mask]
            field = add("mask-" + folder, mask, root / folder / (mask + ".png"), heading, name, meaning, pitch)
            compare(color, field, heading.split()[0] + " · " + name, name, meaning + " Use W to slide between color and mask.", tab="atlas")
    # Keep each channel together so readers can step through its resolutions.
    # This also lets Chromium retire a large decoded map between 8K views.
    channels = {}
    for folder in sorted((root / "web").glob("*")):
        material = read(folder / "material.json")
        for file in listing(folder):
            if file.suffix.lower() not in IMAGE_TYPES:
                continue
            heading = title(file.stem)
            meaning = {
                "albedo": "Unlit sRGB color. Check the outlines of the two highlands and the distribution of darker cover.",
                "roughness": "Linear surface roughness controls the spread of reflected highlights.",
                "normal": "Linear tangent normals encode surface orientation. The OpenGL axes point east, north and outward.",
            }.get(file.stem, "One of the exported material maps for Orrery.")
            code = folder.name.upper()
            encoding = file.suffix[1:].upper()
            if encoding in ("JPG", "JPEG"):
                encoding = "JPEG " + material.get("subsampling", "")
            uid = add("web-" + code, file.stem, file, "Texture · " + code, heading, meaning,
                      f"{encoding} · {file.stat().st_size / 1e6:.2f} MB", previewOnly=failed_8k and code == "8K")
            channels.setdefault(file.stem, []).append((uid, code + " · " + heading))
    for variants in channels.values():
        for uid, label in variants:
            single("atlas", uid, label)
    for source in ("scene", "scene-6k"):
        if source not in names:
            continue
        for a, b, heading, note in [
            ("startup", "restored", "Loading the textures", "The small starter maps and full material in the local scene."),
            ("albedo", "restored", "Color arrives first", "The color texture is fully loaded in both frames. The first still uses the coarse normal and roughness maps."),
            ("no-post", "restored", "Postprocessing", "The test on the left also changes the sky and antialiasing. Look at the brightness of the two highlands and the edges of the dark plain."),
            ("focus", "restored", "Restoring the view", "Check the original framing against the restored shared view."),
        ]:
            compare(source + "/" + a, source + "/" + b, names[source].split(" · ")[-1] + " · " + heading,
                    heading, note, tab="scene")
    for key in ("focus", "restored", "startup", "albedo"):
        compare("scene/" + key, "scene-6k/" + key, "4K / 6K · " + SCENE[key][0],
                "In the app", "The two exports in the local Orrery scene. Check the same stage of loading at the saved camera.", tab="scene")
    return dict(
        images=images, names=names, assets=assets(root, failed_8k), labels=labels,
        tabs={key: rows for key, rows in tabs.items() if rows}, build=root.name,
    )


def build(folder, work=None, passes=()):
    root = folder.resolve()
    if not root.is_dir():
        raise ValueError(f"Expected an existing build directory, got {root}")
    if (root / "review").is_symlink() or (root / "review.html").is_symlink():
        raise ValueError("Use a local output directory for review files.")
    if work is None:
        work = root
    data = inventory(root, work.resolve(), passes)
    if not data["tabs"]:
        raise ValueError(f"No local images to inspect under {root}")
    encoded = json.dumps(data, ensure_ascii=False, separators=(",", ":")).replace("<", "\\u003c")
    output = root / "review.html"
    page = PAGE.replace("'__PASS__'", json.dumps(root.name).replace("<", "\\u003c"))
    output.write_text(page.replace("__LIBRARY__", encoded), encoding="utf-8")
    print(output, {k: len(v) for k, v in data["tabs"].items()})
    return output


PAGE = r"""<!doctype html>
<html lang="en">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1,viewport-fit=cover">
<title>The Cleft · TRAPPIST-1 d · Orrery</title>
<style>
:root{color-scheme:dark;--paper:#f3f3ef;--mist:#a3afb9;--line:#2a3137;--ink:#0c1014;--slate:#181f25;--bronze:#e3b68e;--blue:#bfd4e3;--mono:ui-monospace,'SFMono-Regular',Consolas,monospace}
*{box-sizing:border-box}
html{background:#000;color:var(--paper);font:14px/1.5 -apple-system,BlinkMacSystemFont,"Segoe UI",system-ui,sans-serif}
body{margin:0;height:100vh;height:100dvh;display:flex;flex-direction:column}
::selection{background:#415366;color:#fff}
a{color:var(--blue);text-decoration-color:#607586;text-underline-offset:4px}
a:hover{color:white}input,select,button{font:inherit}
button,select{cursor:pointer;color:inherit;background:none;border:none}
button,.link{display:inline-flex;align-items:center;justify-content:center;gap:7px;font-weight:500;font-size:13px;line-height:1.25;padding:0 11px;height:36px;border-radius:6px;white-space:nowrap}
button:hover,.link:hover{background:#1e262e;color:#fff}button:disabled{opacity:.4;cursor:default}
button[aria-pressed=true],button[aria-checked=true]{color:#eaf4fb;background:#303f4c}
:focus-visible{outline:2px solid var(--bronze);outline-offset:-2px}
[hidden]{display:none!important}svg{width:18px;height:18px;fill:none;stroke:currentColor;stroke-width:1.65;stroke-linecap:round;stroke-linejoin:round;flex:none}
main,header,.brand,nav,.end,.bar,.toolbar,.switch,.row,.pager,.file-head,.info,.entry,.frame,.triggers,.railhead,.dotline{display:flex;align-items:center}
header{justify-content:space-between;padding:0 clamp(12px,2vw,35px);gap:18px;background:var(--ink);border-bottom:1px solid var(--line);min-height:68px}
.brand{white-space:nowrap;gap:13px}.brand b{font-size:15px;letter-spacing:.055em;font-weight:580}.brand span{font-family:Georgia,serif;font-size:22px;line-height:1}
.brand svg{width:34px;height:34px;stroke-width:1.25}.brand .slash{height:21px;width:1px;background:#44505b;transform:rotate(18deg)}
nav{height:100%;gap:2px}nav button{color:var(--mist);height:100%;border-radius:0;padding:0 clamp(9px,1.15vw,24px);font-size:14px}
nav button[aria-current=true]{box-shadow:inset 0 -2px var(--bronze);color:var(--paper)}
nav button:hover{background:#151b21}
.end{gap:9px}.end button{height:35px;color:#dce3e7}#files{border:1px solid #36434c}#help{width:34px}
main{flex:1;min-height:0;align-items:stretch}
.viewer{flex:1;min-width:0;display:flex;flex-direction:column;background:black}
.bar,.toolbar,.railhead,.file-head,.dotline{justify-content:space-between}
.bar{gap:10px;padding:14px 22px 0}
.row{gap:10px;flex:1;min-width:0}.row:last-child{justify-content:flex-end}
.slot-link{color:#d7dee5;display:inline-flex;min-width:0;align-items:center;gap:8px;text-decoration:none;font-size:13px}
.slot-link svg{width:14px;height:14px;color:#97a5b0}
.letter{font:600 11px/1 var(--mono);border:1px solid #41505c;border-radius:4px;width:20px;height:20px;display:inline-grid;place-items:center;flex:none;color:#c1d6e4}
.row:first-child .letter{color:var(--bronze);border-color:#654f3b}
.small,.dims,.counter,.tag,.foot,small{font:11px/1.45 var(--mono);font-variant-numeric:tabular-nums}
.dims{color:#92a0ab;white-space:nowrap}.truncate{min-width:0;overflow:hidden;text-overflow:ellipsis;white-space:nowrap}
.picker{display:flex;align-items:center;gap:7px;min-width:0;position:relative;padding:6px 8px;border-radius:5px}
.picker:hover,.picker:focus-within{background:var(--slate)}
.picker select{position:absolute;inset:0;width:100%;opacity:0}.picker svg{width:13px;height:13px;color:#91a3b1}
.picker:focus-within{outline:1px solid var(--bronze)}
#stage{position:relative;min-height:0;flex:1;isolation:isolate;overflow:hidden;user-select:none;-webkit-user-select:none;touch-action:pan-y}
#stage.magnified,#stage.wipe{touch-action:none}
#stage.magnified{cursor:grab}#stage.panning{cursor:grabbing}#stage.wipe:not(.magnified){cursor:col-resize}
.pane{position:absolute;overflow:hidden;background:#000}
.pane img{display:block;position:absolute;max-width:none;pointer-events:none}
.gray .pane img,.gray-list .thumb img{filter:grayscale(1)}
.pane a{position:absolute;bottom:6px;left:50%;transform:translateX(-50%);color:#c0cbd4;background:#000d;font:12px/1.4 var(--mono);padding:3px 6px;max-width:95%;text-decoration:none}
.pane a:hover{text-decoration:underline;color:white}
.brief{display:none}
#divider{position:absolute;z-index:4;top:3%;height:94%;width:44px;transform:translateX(-50%);cursor:col-resize;display:grid;place-items:center;touch-action:none}
#divider:before{content:"";position:absolute;width:1px;height:100%;background:#f7f7f7b5;box-shadow:0 0 3px #000}
#divider svg{margin-top:0;z-index:1;width:35px;height:35px;color:#fff;padding:7px;border-radius:50%;background:#1e2730ed;border:1px solid #cfdde9}
#notice{position:absolute;inset:45% 10% auto;pointer-events:none;text-align:center;color:var(--bronze)}
.toolbar{gap:10px;min-height:64px;padding:0 18px;color:#c6d0d8}
.switch{gap:2px;border:1px solid var(--line);border-radius:8px;padding:3px;background:#0d1115}
.switch button{height:31px;padding:0 10px}
.switch .glyph{padding:0;width:34px}
.toolbar button{font-size:12px}
#native{font:13px var(--mono)}.toolbar .end{gap:3px}
#hint{font-size:12px;color:var(--mist);text-align:center;max-width:38ch;text-wrap:balance}
#expand{margin-left:6px}
aside{background:var(--ink);border-left:1px solid var(--line);width:clamp(320px,24vw,395px);display:flex;flex-direction:column;min-height:0}
.intro{padding:25px 25px 18px;max-height:52%;overflow:auto}
.dotline{gap:8px;flex-wrap:wrap}.tag{text-transform:uppercase;letter-spacing:.11em;color:var(--bronze)}
h1,h2{font-family:Georgia,"Times New Roman",serif;font-weight:400;letter-spacing:-.032em;text-wrap:balance}
h1{margin:11px 0 12px;font-size:clamp(32px,2.9vw,48px);line-height:1.06}
p{margin:0;max-width:72ch;text-wrap:pretty}
#note{font-size:14px;color:#c2cbd1;line-height:1.58}
#control-note{margin-top:10px;font-size:13px;color:var(--bronze)}
#meta{margin-top:13px;color:var(--blue);font-size:12px;font-variant-numeric:tabular-nums;white-space:pre-line}
.triggers{margin-top:18px;gap:6px;flex-wrap:wrap}
.triggers button{padding:0 10px;height:30px;font-size:12px;border:1px solid #32414b;color:#d1dce3}
.triggers button[aria-pressed=true]{border-color:#6d8798}
#credit{margin-top:12px;color:var(--mist);font-size:12px}
#credit>*{display:block;margin-top:6px}
#credit summary{cursor:pointer;color:var(--blue);margin-bottom:5px}
.railhead{border-top:1px solid var(--line);padding:9px 17px 9px 24px;gap:10px}
.railhead .counter{letter-spacing:.08em;color:var(--mist)}.counter b{color:var(--paper)}
.pager{gap:3px}.pager button{width:34px;height:31px}
.rail{padding:0 11px 15px;display:flex;flex-direction:column;gap:4px;overflow:auto;flex:1;min-height:0;overscroll-behavior:contain}
.rail button{height:auto;gap:13px;justify-content:flex-start;text-align:left;flex:none;padding:8px 12px;width:100%;border:1px solid transparent;white-space:normal}
.rail button[aria-current=true]{background:#1d262e;border-color:#3d4c59}
.rail button[aria-current=true] small{color:var(--bronze)}
.rail .thumb{display:block;width:68px;height:54px;flex:none;background:black;border-radius:4px;overflow:hidden}
.thumb img{width:100%;height:100%;display:block;object-fit:contain}
.rail b{display:block;font-size:13px;font-weight:500;line-height:1.32}
.rail small{display:block;color:var(--mist);font-family:inherit;line-height:1.3;font-size:12px;margin-top:4px}
.foot{padding:15px 23px;border-top:1px solid var(--line);font:12px/1.4 -apple-system,BlinkMacSystemFont,system-ui,sans-serif;color:var(--mist);display:flex;gap:7px;align-items:center}
kbd{font:11px/17px var(--mono);padding:1px 5px;border-radius:4px;background:var(--slate);color:#c2d3dd;min-width:22px;display:inline-block;text-align:center}
#variant{padding:6px;background:#1c242c;border:1px solid #36444e;border-radius:5px;font-size:13px}
body.focus{overflow:hidden}.focus header,.focus aside{display:none}.focus main{position:fixed;inset:0}.focus .viewer{height:100%}
dialog{background:#10161b;border:1px solid #3b464f;color:var(--paper);padding:0;width:min(680px,95vw);border-radius:14px;max-height:86dvh;overscroll-behavior:contain}
dialog::backdrop{background:#000b}
.file-head{padding:16px 22px;border-bottom:1px solid #323e48;position:sticky;top:0;background:#10161b;z-index:2;gap:12px}
.file-head strong{font-size:17px;font-weight:500}
.file-head button{width:32px}
#links{padding:8px 24px 20px}
#links details{border-bottom:1px solid #2b3741}
#links summary{cursor:pointer;font-size:15px;padding:12px 0;color:#dfcbb9}
.entry{gap:20px;justify-content:space-between;text-decoration:none;padding:6px 0;word-break:break-word;font-size:13px}
.entry small{white-space:nowrap;color:var(--mist);flex:none}
.notes{padding:8px 24px 28px;color:#c3ced7}
h2{font-size:25px;color:var(--paper);line-height:1.12;margin:21px 0 10px}
.notes dl{display:grid;grid-template-columns:95px 1fr;gap:10px;margin:18px 0}
.notes dd{margin:0}
@media(max-width:1200px){.brand span,.brand .slash{display:none}nav button{padding:0 10px}#hint{display:none}.bar{padding-inline:13px}.dims{font-size:10px}.row{gap:4px}.intro{padding:21px}}
@media(max-height:680px){.foot{display:none}.intro{padding:15px 19px}.railhead{padding-block:4px}header{min-height:54px}.toolbar{min-height:54px}h1{font-size:29px}.triggers{margin-top:10px}.bar{padding-top:6px}}
@media(max-width:1040px){header{gap:8px;padding-inline:12px}nav button{font-size:13px;padding:0 8px}.end{gap:2px}.toolbar{padding-inline:9px;gap:4px}.switch button{padding:0 7px}.small-label{display:none}.toolbar .end button{padding:0 7px}.brand{gap:8px}.brand b{font-size:13px}.dims{display:none}.rail .thumb{width:60px;height:49px}}
@media(max-width:870px) and (orientation:portrait),(max-width:765px){
 body{height:auto;min-height:100dvh}
 header{flex-wrap:wrap;gap:0;padding:0 13px}.brand{height:48px}.brand svg{height:28px;width:28px}.brand span,.brand .slash{display:block}.brand span{font-size:19px}
 nav{order:3;width:100%;overflow-x:auto;height:41px;scrollbar-width:none}nav button{padding-inline:11px}
 main{display:block}.viewer{height:clamp(346px,57dvh,780px)}
 .bar{padding:5px 9px 0}.slot-link{gap:3px}.picker{padding:7px 3px;gap:4px;font-size:12px}
 .toolbar{padding-inline:9px;min-height:52px;overflow-x:auto;scrollbar-width:none}.toolbar .switch button{font-size:11px;padding:0 6px;gap:4px}.toolbar .end{gap:0}.toolbar .end button{padding-inline:6px}.toolbar svg{height:16px;width:16px}
 .switch .glyph{width:28px}#expand{margin-left:1px}.toolbar .switch{padding:2px}
 aside{width:100%;border:0;border-top:1px solid var(--line);display:grid;grid-template-columns:1fr auto}
 .intro{grid-column:1/-1;max-height:none;padding:20px}
 .railhead{grid-column:1/-1;padding:8px 14px 8px 20px}.foot{display:none}h1{font-size:31px;margin:8px 0}
 .rail{grid-column:1/-1;flex-direction:row;padding:0 10px 14px;overflow:auto}
 .rail button{flex-direction:column;width:134px;align-items:flex-start;padding:7px;gap:9px}
 .rail .thumb{width:100%;height:78px}.rail b,.rail small{font-size:12px}
 .focus main{display:flex}.focus .viewer{height:100%}
}
@media(max-width:470px){.toolbar .switch svg{display:none}.toolbar .switch .glyph svg{display:block}.dims,.extended{display:none}.brief{display:block}.toolbar #expand{margin-left:0}.brand span,.brand .slash{display:none}#links{padding-inline:16px}.pane a{font-size:10px}}
@media(max-height:430px){body.focus .bar{padding:0 10px}body.focus .toolbar{min-height:45px}}
</style>
</head>
<body>
<header>
  <div class="brand">
    <svg viewBox="0 0 36 36" aria-hidden="true"><circle cx="18" cy="18" r="15.8" stroke="#9baeba"/><path d="M7.6 6.4C12 4.7 16 8 17.7 11.8L20.4 15.8 18.3 18.1 20.5 20.9 18 24.3 15.1 25.3 12.2 31.7M21.5 3 25 7.4 25.3 12.2 28.3 15.7 25.7 17.8 22.5 19.9 24.2 23.5 21.1 26 17.4 27.5 16.1 33.5" stroke="#c1d3df"/><path d="m22.4 15.1-.6 3.1 2.7-1.7Z" stroke="none" fill="#cedce5"/><circle cx="19" cy="7" r="1.55" stroke="none" fill="#e3b68e"/></svg>
    <b>TRAPPIST-1 d</b><i class="slash"></i><span>The Cleft</span>
  </div>
  <nav aria-label="Collections"></nav>
  <div class="end">
    <button id="help" title="Field notes and shortcuts (?)" aria-label="Field notes and shortcuts"><svg viewBox="0 0 24 24"><circle cx="12" cy="12" r="9.5"/><path d="M9.4 9a2.7 2.7 0 1 1 4.3 2.2c-1.5 1-1.7 1.4-1.7 2.6M12 17h.01"/></svg></button>
    <button id="files" title="Browse project files (D)"><svg viewBox="0 0 24 24"><path d="M3 19.5V5a1 1 0 0 1 1-1h5l2.5 3H20a1 1 0 0 1 1 1v11.5Z M3 10h18"/></svg>Files</button>
  </div>
</header>
<main>
<section class="viewer" aria-label="Image inspector">
  <div class="bar" id="bar"></div>
  <div id="stage" tabindex="0" aria-label="Image area. Arrow keys browse frames. Press Z to enlarge, then drag or use Shift and the arrow keys to pan.">
    <div id="divider" role="slider" tabindex="0" aria-label="Comparison divider" aria-valuemin="0" aria-valuemax="100" aria-valuenow="50" hidden>
      <svg viewBox="0 0 22 22"><path d="m7 6-5 5 5 5m8-10 5 5-5 5"/></svg>
    </div>
    <div id="notice" role="status" hidden></div>
  </div>
  <div class="toolbar">
    <div id="modes" class="switch" role="group" aria-label="Comparison layout">
      <button id="pair" title="Side by side (P)"><svg viewBox="0 0 24 24"><rect x="2" y="4" width="8" height="16" rx="1"/><rect x="14" y="4" width="8" height="16" rx="1"/></svg>Pair</button>
      <button id="split" title="Drag the divider (W)"><svg viewBox="0 0 24 24"><path d="M8 4H3v16h5M16 4h5v16h-5M12 2v20"/></svg>Wipe</button>
      <button id="showA" class="glyph" title="Show first image (A)" aria-label="Show first image">A</button>
      <button id="showB" class="glyph" title="Show second image (B)" aria-label="Show second image">B</button>
    </div>
    <div id="hint"></div>
    <div class="end">
      <button id="native" title="Native pixels (Z)" aria-label="View at native resolution">1:1</button>
      <button id="gray" title="Grayscale (G)" aria-label="Grayscale"><svg viewBox="0 0 24 24"><circle cx="12" cy="12" r="9"/><path d="M12 3a9 9 0 0 0 0 18Z" fill="currentColor"/></svg><span class="small-label">Gray</span></button>
      <button id="expand" title="Expand (F)" aria-label="Expand viewer"><svg viewBox="0 0 24 24"><path d="M3 9V3h6m6 0h6v6M3 15v6h6m6 0h6v-6"/></svg></button>
    </div>
  </div>
</section>
<aside>
  <div class="intro" aria-live="polite" aria-atomic="true">
    <div class="dotline"><div class="tag" id="caption"></div><select id="variant" aria-label="Orrery lighting and resolution" hidden></select></div>
    <h1></h1>
    <p id="note"></p>
    <p id="control-note" hidden>8K is a direct preview only. Orrery’s startup generator could not decode the albedo and normal JPEGs.</p>
    <div id="meta"></div>
    <div id="credit" hidden></div>
    <div class="triggers" id="locations" aria-label="Magnify a landmark" hidden>
      <button data-place="wedge" title="Magnify the stranded wedge">Wedge</button>
      <button data-place="bronze" title="Magnify the northern crater">Bronze</button>
      <button data-place="steps" title="Magnify the southern steps">Steps</button>
    </div>
  </div>
  <div class="railhead">
    <span class="counter"></span>
    <div class="pager">
      <button id="prev" title="Previous (←)" aria-label="Previous view"><svg viewBox="0 0 24 24"><path d="M20 12H4l7-7M4 12l7 7"/></svg></button>
      <button id="next" title="Next (→)" aria-label="Next view"><svg viewBox="0 0 24 24"><path d="M4 12h16l-7-7m7 7-7 7"/></svg></button>
    </div>
  </div>
  <div class="rail" aria-label="Views"></div>
  <div class="foot"><kbd>←</kbd><kbd>→</kbd> Browse &nbsp; <kbd>Z</kbd> 1:1 &nbsp; <kbd>F</kbd> Expand</div>
</aside>
</main>
<dialog aria-labelledby="file-heading" id="project">
  <div class="file-head"><strong id="file-heading">Project files</strong><button aria-label="Close files">✕</button></div>
  <div id="links"></div>
</dialog>
<dialog aria-labelledby="guide-heading" id="guide">
  <div class="file-head"><strong id="guide-heading">Field notes</strong><button aria-label="Close notes">✕</button></div>
  <div class="notes">
    <h2>TRAPPIST-1 d &nbsp;·&nbsp; The Cleft</h2>
    <p>A hypothetical dry, airless world with a 5,026 km radius. The model’s reference view is north up, at 44° phase in neutral light. A star 2.853° across lights the ground from the right in Cycles. Orbital observations leave the colors, landforms and atmospheric state open.</p>
    <h2>Reading the studies</h2>
    <p>C4b sets the globe’s shape and color. R4 guides the wedge, O2 the approach and N1 the bronze beside the northern crater. The quarter view checks visibility. These separately generated illustrations disagree on some small details and perspective. In comparisons, the two illustrated globes are centered on their measured limbs and fitted to the same 91% frame diameter as the model. Original files keep their margins. Photographs have their own scales and processing.</p>
    <h2>Inspection</h2>
    <p>Choose either source above the image to change it. The small diagonal arrow opens the full file. Paired frames keep their own aspect ratios. With matching proportions, 1:1 uses one CSS pixel per source pixel on the larger frame and matches the other to it. Open a single frame for its own native size.</p>
    <dl>
      <dt><kbd>←</kbd> <kbd>→</kbd></dt><dd>Previous or next view</dd>
      <dt><kbd>P</kbd> <kbd>W</kbd></dt><dd>Pair side by side or drag a wipe across matched frames</dd>
      <dt><kbd>A</kbd> <kbd>B</kbd></dt><dd>Isolate a side. Press Space in the image area to alternate.</dd>
      <dt><kbd>Z</kbd></dt><dd>Native scale or fit. Drag to pan, or use Shift with the arrow keys.</dd>
      <dt><kbd>G</kbd> <kbd>F</kbd></dt><dd>Grayscale and expanded view</dd>
      <dt><kbd>D</kbd> <kbd>?</kbd></dt><dd>Project files and these notes</dd>
      <dt><kbd>Esc</kbd></dt><dd>Close a panel or return to the previous viewing mode</dd>
    </dl>
    <p id="edition"></p>
  </div>
</dialog>
<noscript>Enable JavaScript to browse the local frames.</noscript>
<script>
'use strict'
const {images,names,labels:sections,tabs:collections,assets}=__LIBRARY__
const $=s=>document.querySelector(s)
const nav=$('nav'),stage=$('#stage'),divider=$('#divider'),rail=$('.rail'),bar=$('#bar')
const variant=$('#variant'),info=$('.intro'),files=$('#project'),guide=$('#guide')
const clamp=(v,a,b)=>Math.max(a,Math.min(b,v))
const make=(name,cls,text)=>{
  const el=document.createElement(name)
  if(cls) el.className=cls
  if(text!==undefined) el.textContent=text
  return el
}
const pressed=(button,on)=>button.setAttribute('aria-pressed',String(!!on))
const dims=im=>im.w+' × '+im.h
const count=n=>String(n).padStart(2,'0')
const ratio=im=>im.w/im.h
const named=im=>im.code ? im.code+' · '+im.title : names[im.source]+' · '+im.title
const compact=im=>im.source==='photo'||im.code?named(im).replace(/^Reference · /,''):names[im.source]
const arrows='<svg viewBox="0 0 20 20"><path d="M5 15 15 5M5 5h10v10"/></svg>'
const chev='<svg viewBox="0 0 16 16"><path d="m3 6 5 5 5-5"/></svg>'
const landmarks={wedge:[819,565],bronze:[688,218],steps:[803,741]}
const dialog=el=>{el.showModal();el.scrollTop=0}
let group,index=0,rows=[],panes=[],view=[],style='pair',preferred='',wipe=50,gray=false,expanded=false
let magnify='',cx=.5,cy=.5,drag=null,scaleX=1,scaleY=1,custom=false
const entry=()=>collections[group][index]
const paired=()=>view.length===2
const sameAspect=()=>paired()&&Math.abs(ratio(view[0])/ratio(view[1])-1)<.002
const wipeOK=()=>sameAspect()&&!view.some(im=>im.credit)
const currentSource=()=>images[entry().left].source
const activeGray=()=>gray||entry().tag==='blind'
const pan=(x,y)=>{cx=x;cy=y;layout()}
function reset(){magnify='';cx=cy=.5}
function position(value){
  wipe=clamp(value,0,100)
  divider.style.left=wipe+'%'
  divider.setAttribute('aria-valuenow',Math.round(wipe))
  divider.setAttribute('aria-valuetext',Math.round(wipe)+'% of the first frame')
  if(style==='split'&&paired()) panes[1].style.clipPath='inset(0 0 0 '+wipe+'%)'
}
function layout(){
  if(!view.length)return
  const W=stage.clientWidth,H=stage.clientHeight
  const grid=view.length===4, tag=entry().tag
  const cols=grid?2:view.length===3?3:style==='pair'&&paired()?2:1
  const sw=W/cols,sh=grid?H/2:H
  const solo=style==='showA'||style==='showB'
  const common=sameAspect()
  const free=!!magnify
  const margin=grid||view.length===3&&tag!=='blind'?30:0
  let boundX=.5,boundY=.5
  const layoutData=panes.map((pane,i)=>{
    pane.hidden=solo&&i!==(style==='showB'?1:0)
    if(pane.hidden)return null
    const im=view[i], aspect=ratio(im)
    const x=(i%cols)*sw,y=grid?Math.floor(i/2)*sh:0
    let fw=Math.min(sw,(sh-margin)*aspect)
    const fitted=view.length>1&&im.fit
    const factor=fitted ? .91*im.w/im.fit[2]:1
    const base=fitted?im.w/factor:im.w
    if(magnify==='native'){
      fw=common?Math.max(...view.map(f=>f.fit?f.fit[2]/.91:f.w)):base
    }else if(magnify){fw*=3.8}
    else if(tag==='blind'){fw=Math.min(fw,150/.91)}
    if(tag==='true'&&!free)fw*=[1,6995/7119,5026/7119][i]
    const fh=fw/aspect
    if(free){
      boundX=Math.min(boundX,sw/(2*fw))
      boundY=Math.min(boundY,sh/(2*fh))
    }
    return {pane,x,y,im,fw,fh,factor,fitted}
  })
  cx=clamp(cx,boundX,1-boundX)
  cy=clamp(cy,boundY,1-boundY)
  const visible=layoutData.filter(Boolean)
  scaleX=Math.max(...visible.map(f=>f.fw));scaleY=Math.max(...visible.map(f=>f.fh))
  for(const {pane,x,y,im,fw,fh,factor,fitted} of visible){
    Object.assign(pane.style,{left:x+'px',top:y+'px',width:sw+'px',height:sh+'px',clipPath:'none'})
    const ox=fitted?(.5-factor*im.fit[0]/im.w):0
    const oy=fitted?(.5-factor*im.fit[1]/im.h):0
    const dx=sw/2-fw*cx+ox*fw,dy=(sh-margin)/2-fh*cy+oy*fh
    const native=magnify==='native'&&Math.abs(fw*factor-im.w)<.01
    Object.assign(pane.querySelector('img').style,{
      width:fw*factor+'px',height:fh*factor+'px',
      left:(native?Math.round(dx):dx)+'px',top:(native?Math.round(dy):dy)+'px',
    })
  }
  if(style==='split')position(wipe)
}
function refresh(){
  const blind=entry().tag==='blind',pair=paired()
  if(!pair)style='pair'
  if(style==='split'&&!wipeOK())style='pair'
  $('#modes').hidden=!pair
  $('#split').disabled=!wipeOK()
  $('#split').title=wipeOK()?'Drag the divider (W)':'Wipe is available on matching frame shapes'
  for(const key of ['pair','split','showA','showB'])pressed($('#'+key),style===key)
  pressed($('#native'),magnify==='native')
  $('#native').disabled=view.length>2
  $('#native').textContent=magnify==='native'?'Fit':'1:1'
  $('#native').title=magnify==='native'?'Fit frame (Z)':'Native pixels (Z)'
  $('#gray').disabled=blind
  pressed($('#gray'),activeGray())
  pressed($('#expand'),expanded)
  $('#expand').title=expanded?'Exit expanded view (Esc)':'Expand (F)'
  $('#expand').setAttribute('aria-label',$('#expand').title)
  document.body.classList.toggle('focus',expanded)
  stage.classList.toggle('gray',activeGray())
  rail.classList.toggle('gray-list',gray&&!blind)
  stage.classList.toggle('wipe',style==='split')
  stage.classList.toggle('magnified',!!magnify)
  divider.hidden=style!=='split'
  $('#hint').textContent=blind?'Equal apparent size · grayscale':view.length>2?'Select a caption to open the original':magnify?'Drag to pan':style==='split'?'Drag the divider':pair?'A or B isolates one frame':'Select a source to change the view'
  $('#locations').hidden=view.length>2||!view.every(im=>im.key==='matched'&&Math.abs(ratio(im)-1)<.002)
  for(const button of $('#locations').children)pressed(button,magnify===button.dataset.place)
  layout()
}
function setMode(next){
  if(!paired()||(next==='split'&&!wipeOK()))return
  if(next==='pair'||next==='split')preferred=next
  style=next;wipe=50
  refresh()
}
for(const button of $('#modes').children)button.onclick=()=>setMode(button.id)
for(const button of $('#locations').children)button.onclick=()=>{
  const place=button.dataset.place
  if(magnify===place)reset()
  else{
    magnify=place
    const [x,y]=landmarks[place],fit=view[0].fit
    if(view.length===1&&fit){cx=x/1254;cy=y/1254}
    else{cx=.5+.91*(x-604.17)/1185.49;cy=.5+.91*(y-625.57)/1185.49}
  }
  refresh()
}
const sourceGroups=new Map()
for(const [id,im] of Object.entries(images)){
  if(!sourceGroups.has(im.source))sourceGroups.set(im.source,[])
  sourceGroups.get(im.source).push([id,im])
}
function sourceMenu(im,i){
  const select=make('select'),picker=make('label','picker')
  select.setAttribute('aria-label',i?'Second source':'First source')
  const empty=make('option','',im?'Single frame':'Compare with…')
  empty.value=''
  if(i)select.append(empty)
  const addGroup=(label,values)=>{
    if(!values.length)return
    const list=make('optgroup')
    list.label=label
    for(const [id,image] of values){
      const option=make('option','',named(image))
      option.value=id
      option.selected=image===im
      list.append(option)
    }
    select.append(list)
  }
  const selected=im||view[0]
  const related=Object.entries(images).filter(([id,item])=>item.key===selected.key)
  if(related.length>1)addGroup('This view',related)
  for(const [key,items] of sourceGroups){
    addGroup(names[key],items.filter(([id,item])=>related.length<2||item.key!==selected.key))
  }
  if(!im)select.value=''
  select.onchange=()=>{
    if(select.value)view[i]=images[select.value]
    else view.pop()
    custom=true
    reset();render()
    bar.querySelectorAll('select')[i]?.focus({preventScroll:true})
  }
  const both=paired()&&view[0].source===view[1].source
  const caption=!im?'Compare with…':(both||im.source==='supplement')&&!im.code?im.title:compact(im)
  const code=im?.source==='approved'?im.code+' · Study':caption==='Blender Cycles'?'Cycles':''
  picker.append(make('span',code?'truncate extended':'truncate',caption))
  if(code)picker.append(make('span','truncate brief',code))
  picker.insertAdjacentHTML('beforeend',chev)
  picker.append(select)
  picker.title=im?named(im):'Choose a second frame'
  return picker
}
function sourceLink(im,i){
  const row=make('div','row')
  if(paired())row.append(make('span','letter',i?'B':'A'))
  row.append(sourceMenu(im,i))
  if(im){
    const link=make('a','slot-link')
    link.href=im.src;link.target='_blank';link.rel='noopener'
    link.title='Open original · '+named(im)+' · '+dims(im)
    link.setAttribute('aria-label',link.title)
    link.append(make('span','dims',dims(im)))
    link.insertAdjacentHTML('beforeend',arrows)
    row.append(link)
  }
  return row
}
function caption(){
  const first=view[0],c=entry()
  let heading=c.title||first.title,note=c.note||first.note
  if(custom){
    heading=first.title
    note=view.length===1?first.note:view.map(named).join('   /   ')
  }
  const photos=view.filter(im=>im.credit)
  const study=first.code==='Q4b'?'Visibility study':first.code==='C4b'?'Visual benchmark':'Regional study'
  const subject=first.source==='approved'?study:group==='orrery'?'Material preview':view.length>1?sections[group]:names[first.source]
  $('#caption').textContent=custom?'Custom view':c.caption||subject
  $('h1').textContent=heading
  $('#note').textContent=note
  $('#control-note').hidden=!view.some(im=>im.previewOnly)
  const sample=view.find(im=>im.source==='blender'||im.source==='supplement')||first
  const compareMeta=paired()&&view[0].meta!==view[1].meta&&
      !view.some(im=>im.source==='approved')&&view.every(im=>im.meta)
  $('#meta').textContent=photos.length?photos.map(im=>im.meta).join('   /   '):c.tag?'':compareMeta?
      'A · '+view[0].meta+'\nB · '+view[1].meta:sample.meta||''
  const credit=$('#credit')
  credit.replaceChildren()
  credit.hidden=!photos.length
  for(const photo of photos){
    const d=photo.credit
    const info=make('details')
    info.append(make('summary','','Scale and interpretation'),make('p','',d.bound.replace(/\[([^\]]+)\]\([^)]+\)/g,'$1')))
    credit.append(make('span','',d.photo),make('span','',d.credit),info)
    if(d.ref){
      const ref=make('a','',d.title+' ↗')
      ref.href=d.ref;ref.target='_blank';ref.rel='noopener'
      credit.append(ref)
    }
  }
  info.scrollTop=0
}
function render(){
  const c=entry()
  bar.replaceChildren()
  bar.hidden=view.length>2
  const notice=$('#notice')
  notice.hidden=true
  for(const pane of panes)pane.remove()
  panes=view.map((im,i)=>{
    const pane=make('div','pane')
    const img=make('img')
    img.alt=c.tag==='blind'?'Unlabeled gray disk '+(i+1):named(im)
    img.draggable=false
    img.onerror=()=>{if(img.isConnected){notice.textContent='Cannot read '+decodeURIComponent(im.src);notice.hidden=false}}
    img.src=im.src
    if(i<2)img.id=i?'right':'left'
    pane.append(img)
    if(view.length>2&&c.tag!=='blind'){
      const text=c.tag==='grid'?compact(im):im.code?im.code+' · '+im.title:'d · The Cleft'
      const link=make('a','truncate',text+' ↗')
      link.href=im.src;link.target='_blank';link.rel='noopener'
      link.title='Open original · '+named(im)+' · '+dims(im)
      pane.append(link)
    }
    stage.insertBefore(pane,divider)
    if(!bar.hidden)bar.append(sourceLink(im,i))
    return pane
  })
  if(view.length===1)bar.append(sourceLink(null,1))
  caption()
  refresh()
}
function rebuildRail(){
  const items=collections[group]
  rows=items.map((c,i)=>i).filter(i=>group!=='orrery'||images[items[i].left].source===currentSource())
  rail.replaceChildren()
  for(const i of rows){
    const c=items[i],a=images[c.left],b=images[c.right]
    const button=make('button')
    const thumb=make('span','thumb'),img=make('img')
    const preview=c.others?.length?images[c.others[0]]:(b||a)
    img.src=preview.thumb;img.alt=''
    thumb.append(img)
    const label=make('span')
    let detail=b?c.title:a.meta||names[a.source]
    if(c.label===detail||detail.length>55)detail=b&&a.source!==b.source?names[a.source]+'   /   '+names[b.source]:dims(a)
    if(a.source===b?.source)detail=names[a.source]
    label.append(make('b','',c.label),make('small','',detail))
    button.append(thumb,label)
    button.onclick=()=>show(i)
    rail.append(button)
  }
}
function bringIntoView(el,container){
  const a=el.getBoundingClientRect(),b=container.getBoundingClientRect()
  if(a.left<b.left||a.right>b.right)container.scrollLeft+=a.left-b.left-(b.width-a.width)/2
  if(a.top<b.top||a.bottom>b.bottom)container.scrollTop+=a.top-b.top-(b.height-a.height)/2
}
function show(i,nextGroup=group){
  const changed=group!==nextGroup,prev=group?currentSource():''
  const focused=rail.contains(document.activeElement)
  group=nextGroup
  const items=collections[group]
  index=(i+items.length)%items.length
  const c=entry()
  view=[c.left,c.right,...(c.others||[])].filter(Boolean).map(k=>images[k])
  if(changed||group==='orrery'&&prev!==currentSource())rebuildRail()
  for(const btn of nav.children){
    btn.setAttribute('aria-current',String(btn.dataset.group===group))
    if(btn.dataset.group===group)bringIntoView(btn,nav)
  }
  const pos=rows.indexOf(index)
  const box=$('.counter')
  box.replaceChildren(make('b','',count(pos+1)),document.createTextNode('  /  '+count(rows.length)+'   '+sections[group].toUpperCase()))
  variant.hidden=group!=='orrery'||variant.length<2
  if(!variant.hidden)variant.value=currentSource()
  $('#prev').disabled=$('#next').disabled=rows.length<2
  Array.from(rail.children).forEach((el,n)=>el.setAttribute('aria-current',String(n===pos)))
  custom=false;wipe=50
  reset()
  style=wipeOK()?(preferred||(window.innerWidth<850?'split':'pair')):'pair'
  render()
  stage.dataset.frame=group+'/'+(index+1)
  const chosen=rail.children[pos]
  bringIntoView(chosen,rail)
  if(focused)chosen.focus({preventScroll:true})
  const hash='#'+group+'/'+(index+1)
  if(location.hash!==hash){
    try{history.replaceState(null,'',hash)}catch{}
  }
}
function step(dir){
  show(rows[(rows.indexOf(index)+dir+rows.length)%rows.length])
}
for(const key of Object.keys(collections)){
  const button=make('button','',sections[key])
  button.dataset.group=key
  button.onclick=()=>show(0,key)
  nav.append(button)
}
for(const key of new Set((collections.orrery||[]).map(c=>images[c.left].source))){
  const option=make('option','',names[key])
  option.value=key
  variant.append(option)
}
variant.onchange=()=>{
  const keys=collections.orrery.map(c=>images[c.left])
  const found=keys.findIndex(f=>f.source===variant.value&&f.key===images[entry().left].key)
  show(found>=0?found:keys.findIndex(f=>f.source===variant.value))
}
$('#next').onclick=()=>step(1)
$('#prev').onclick=()=>step(-1)
$('#gray').onclick=()=>{gray=!gray;refresh()}
$('#native').onclick=()=>{
  if(magnify==='native')reset()
  else magnify='native'
  refresh()
}
$('#expand').onclick=()=>{
  expanded=!expanded;refresh()
  if(expanded){window.scrollTo(0,0);stage.focus({preventScroll:true})}
  else bringIntoView(rail.children[rows.indexOf(index)],rail)
}
$('#edition').textContent='Orrery · TRAPPIST-1 d · '+'__PASS__'+' · '+Object.keys(images).length+' local images'
$('#files').onclick=()=>{
  const links=$('#links')
  links.replaceChildren()
  const inView=view.map(im=>[im.src,named(im),dims(im)])
  for(const [heading,entries] of [['In view',inView],...assets]){
    const d=make('details')
    d.open=heading==='In view'||heading==='Project'
    d.append(make('summary','',heading))
    for(const [src,label,size] of entries){
      const a=make('a','entry',label)
      a.href=src;a.target='_blank';a.rel='noopener'
      a.append(make('small','',size+' ↗'))
      d.append(a)
    }
    links.append(d)
  }
  dialog(files)
}
$('#help').onclick=()=>dialog(guide)
for(const d of [guide,files]){
  d.querySelector('button').onclick=()=>d.close()
  d.onclick=e=>{
    if(e.target!==d)return
    const r=d.getBoundingClientRect()
    if(e.clientX<r.left||e.clientX>r.right||e.clientY<r.top||e.clientY>r.bottom)d.close()
  }
}
document.addEventListener('keydown',e=>{
  if(files.open||guide.open||e.target.tagName==='SELECT'||e.altKey||e.metaKey||e.ctrlKey)return
  const k=e.key.toLowerCase(),dir=k==='arrowleft'?-1:k==='arrowright'?1:0
  if(e.target===divider&&(dir||k==='home'||k==='end')){
    e.preventDefault()
    position(dir?wipe+dir*(e.shiftKey?10:1):k==='home'?0:100)
  }else if(k==='escape'){
    if(expanded)$('#expand').click()
    else if(magnify){reset();refresh()}
    else if(style!=='pair'){setMode('pair')}
    else if(custom)show(index)
  }else if(e.shiftKey&&magnify&&k.startsWith('arrow')){
    e.preventDefault()
    pan(cx+dir*70/scaleX,cy+(k==='arrowup'?-1:k==='arrowdown'?1:0)*70/scaleY)
  }else if(dir){
    e.preventDefault()
    if(nav.contains(e.target)&&!expanded){
      const list=Array.from(nav.children),target=list[(list.indexOf(e.target)+dir+list.length)%list.length]
      target.focus();target.click()
    }else step(dir)
  }else if(k===' '&&e.target===stage&&paired()){
    e.preventDefault();setMode(style==='showB'?'showA':'showB')
  }else if(['a','b','p','w'].includes(k)){
    setMode(({a:'showA',b:'showB',p:'pair',w:'split'})[k])
  }else if(k==='?')dialog(guide)
  else if(k==='z')$('#native').click()
  else if(k==='g')$('#gray').click()
  else if(k==='f')$('#expand').click()
  else if(k==='d')$('#files').click()
})
function move(e){
  if(!drag||drag.id!==e.pointerId)return
  if(drag.cut){
    const rect=stage.getBoundingClientRect()
    position((e.clientX-rect.left)*100/rect.width)
  }else if(magnify){
    pan(drag.cx-(e.clientX-drag.x)/scaleX,drag.cy-(e.clientY-drag.y)/scaleY)
  }
}
stage.onpointerdown=e=>{
  if(e.button!==0||!e.isPrimary||e.target.closest('a'))return
  const cut=!divider.hidden&&(!magnify||divider.contains(e.target))
  drag={id:e.pointerId,x:e.clientX,y:e.clientY,cx,cy,cut}
  if(magnify&&!cut)stage.classList.add('panning')
  stage.setPointerCapture(e.pointerId)
  move(e)
}
stage.onpointermove=move
stage.onpointerup=e=>{
  if(!drag||drag.id!==e.pointerId)return
  const dx=e.clientX-drag.x,dy=e.clientY-drag.y
  if(!magnify&&!drag.cut&&Math.abs(dx)>50&&Math.abs(dx)>Math.abs(dy))step(dx<0?1:-1)
  drag=null
  stage.classList.remove('panning')
}
stage.onpointercancel=()=>{drag=null;stage.classList.remove('panning')}
stage.ondblclick=e=>{
  if(view.length>2||divider.contains(e.target))return
  if(!magnify){
    const img=e.target.closest('.pane')?.querySelector('img')
    if(img){
      const rect=img.getBoundingClientRect()
      cx=(e.clientX-rect.left)/rect.width;cy=(e.clientY-rect.top)/rect.height
      const fit=view[panes.indexOf(img.parentNode)].fit
      if(fit&&paired()){cx=.5+.91*(cx*1254-fit[0])/fit[2];cy=.5+.91*(cy*1254-fit[1])/fit[2]}
    }
  }
  $('#native').click()
}
function openHash(){
  const [key,...path]=location.hash.slice(1).split('/')
  const n=path.join('/')
  const next=Object.hasOwn(collections,key)?key:Object.keys(collections)[0]
  const at=Number(n)||collections[next].findIndex(row=>row.left===n||images[row.left].key===n)+1
  show(Number.isSafeInteger(at)&&at>0&&at<=collections[next].length?at-1:0,next)
}
window.addEventListener('hashchange',openHash)
new ResizeObserver(layout).observe(stage)
openHash()
</script>
</body>
</html>
"""


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("folder", type=Path)
    parser.add_argument("--work", type=Path, help="Optional reference collection with additional photographs, sibling frames or earlier passes")
    parser.add_argument("--passes", default="", help="Only include these earlier builds (comma separated)")
    args = parser.parse_args()
    build(args.folder, args.work, tuple(filter(None, args.passes.split(","))))
