"""The Comb. Authoring handles in body angles or through a calibrated sketch plane.
No image inputs. Parameter distances are in km. Points are [east, north] degrees.
"""

import json
import sys
from math import asin, atan2, cos, degrees, sin, sqrt
from pathlib import Path


def ray(x, y):
    q = 4.3
    m = sqrt(q * q - 1)
    a = (x - 626.738) / (568.403 * m)
    b = (631.062 - y) / (568.403 * m)
    t = (q - sqrt(1 - (q * q - 1) * (a * a + b * b))) / (1 + a * a + b * b)
    return [round(-50.910320 + degrees(atan2(a * t, q - t)), 7), round(degrees(asin(b * t)), 7)]


def plan():
    paths = []

    def add(name, kind, width, strength, points, closed=False):
        paths.append(dict(id=name, kind=kind, width=width, strength=strength, points=points, closed=closed))

    def sketch(name, kind, width, strength, points, closed=False):
        add(name, kind, width, strength, [ray(x, y) for x, y in points], closed)

    # Surveyed exposure contacts. Even-odd rings retain the snowy inliers.
    for i, line in enumerate(json.loads(Path(__file__).with_name("shorelines.json").read_text())):
        sketch(("Main contact" if not i else "Contact %03d" % i), "outcrop", 4, 1, line["points"], True)
    # Complete the dusk-side boundary behind the illuminated frame. Interpolate
    # long sightings before extending the submerged portion in latitude.
    for ring in paths:
        q = ring["points"]
        amended = []
        for (x0, y0), (x1, y1) in zip(q, q[1:] + q[:1]):
            count = 1 if min(x0, x1) > -86 else max(1, round(abs(y1 - y0) * 2))
            for i in range(count):
                f = i / count
                x, y = x0 * (1 - f) + x1 * f, y0 * (1 - f) + y1 * f
                if x < -85.8:
                    a = min(1.0, (-x - 85.8) / 2.35)
                    x -= a * a * (5.3 + 2.05 * sin(0.56 * y) + 1.6 * cos(y * 1.7) + 0.42 * sin(7 * y))
                amended.append([round(x, 7), round(y, 7)])
        ring["points"] = amended
    # Fold axes and drowned steps. These persist below the moving ice cover.
    sketch(
        "Comb crest",
        "spine",
        375,
        1,
        [
            (366, 174),
            (451, 203),
            (512, 260),
            (573, 329),
            (693, 396),
            (768, 464),
            (875, 554),
            (967, 613),
            (1076, 697),
            (1142, 787),
        ],
    )
    sketch("North shoulder", "spine", 180, 0.62, [(488, 243), (433, 252), (359, 264), (313, 260)])
    sketch(
        "Western shoulder",
        "spine",
        238,
        0.89,
        [(545, 320), (459, 379), (366, 391), (321, 427), (258, 468), (225, 484)],
    )
    sketch("Saddle", "spine", 166, 0.78, [(688, 407), (633, 415), (563, 453), (500, 465)])
    sketch(
        "Middle spur",
        "spine",
        237,
        0.97,
        [
            (811, 534),
            (731, 519),
            (625, 552),
            (519, 599),
            (429, 651),
            (350, 684),
            (294, 734),
            (302, 782),
            (322, 795),
        ],
    )
    sketch("Inner rib", "spine", 138, 0.67, [(620, 559), (561, 617), (525, 660), (464, 686)])
    sketch("East gate", "spine", 186, 0.78, [(953, 636), (898, 634), (819, 681), (741, 706)])
    sketch("Last spur", "spine", 237, 0.8, [(1100, 789), (994, 704), (920, 731), (864, 787), (818, 799)])
    sketch(
        "Drowned keel",
        "buried",
        186,
        0.91,
        [
            (943, 711),
            (864, 784),
            (789, 814),
            (707, 811),
            (620, 839),
            (548, 847),
            (483, 873),
            (430, 878),
            (372, 915),
        ],
    )
    sketch("Snow ridge", "buried", 245, 0.38, [(587, 224), (698, 296), (801, 366), (888, 456), (1030, 515)])
    # Across the limbs, folds grow less coherent before dying into the sheet.
    add(
        "Sunward plunging nose",
        "shelf",
        665,
        1.07,
        [[7, -13], [15, -16], [22, -18], [29, -22], [32, -29], [43, -34], [50, -33]],
    )
    add("Eastern split", "shelf", 245, 0.88, [[22, -17], [32, -13], [39, -15], [44, -14]])
    add("Subglacial turn", "shelf", 477, 0.97, [[-85, 39], [-91, 41], [-97, 43], [-103, 42], [-109, 39]])
    add(
        "Polar roots",
        "shelf",
        354,
        0.95,
        [[-80, 46], [-91, 49], [-105, 49], [-113, 54], [-123, 61], [-141, 65]],
    )
    add("Dusk fold", "shelf", 262, 0.92, [[-85, 14], [-93, 11], [-102, 9], [-115, 13], [-123, 10]])
    add("Blind spur", "shelf", 280, 0.95, [[-83, 33], [-90, 34], [-100, 36], [-108, 31]])
    # Far-side amphitheatre. A forked headwall and isolated transverse sill.
    add(
        "Crown of winter",
        "shelf",
        805,
        1.16,
        [
            [63, 10],
            [72, 22],
            [83, 36],
            [104, 42],
            [120, 39],
            [137, 27],
            [145, 10],
            [153, 2],
            [168, -9],
            [-179, -10],
            [-162, -4],
        ],
    )
    add("West horn", "shelf", 379, 0.97, [[68, 16], [73, 10], [86, 1], [90, -8], [86, -18], [94, -26]])
    add("High terrace", "shelf", 386, 1, [[79, 31], [90, 24], [99, 21], [107, 14], [109, 6]])
    add("Stranded spur", "shelf", 274, 0.75, [[122, 36], [118, 26], [121, 18], [119, 12]])
    add("Outer arc", "shelf", 422, 0.92, [[97, 44], [122, 50], [143, 42], [153, 32], [157, 23], [174, 21]])
    add("Ice stairs", "shelf", 371, 0.95, [[149, 5], [141, -2], [129, -9], [124, -17]])
    add(
        "Old sill",
        "shelf",
        505,
        0.83,
        [[89, -39], [114, -47], [138, -44], [153, -35], [174, -31], [-170, -35], [-147, -28]],
    )
    add("South wall", "shelf", 290, 0.86, [[137, -45], [147, -54], [162, -58], [178, -55]])
    add(
        "Snowed under",
        "buried",
        540,
        1,
        [[68, -14], [91, -26], [105, -30], [129, -32], [148, -28], [160, -14]],
    )
    add(
        "Polar knot",
        "shelf",
        258,
        0.64,
        [[-110, -52], [-98, -61], [-90, -69], [-75, -73], [-47, -71], [-22, -69]],
    )
    # Ordered ice centre lines. Heights correspond to their first and last stations.
    drops = {}

    def ice(name, w, a, b, points, power=1, angles=False):
        (add if angles else sketch)(name, "stream", w, power, points)
        drops[name] = [a, b]

    ice("North ravine", 184, 3370, 2130, [(439, 342), (409, 352), (367, 341), (309, 347), (241, 368)])
    ice(
        "Western pass",
        288,
        3080,
        1390,
        [(536, 381), (489, 410), (425, 471), (379, 532), (304, 573), (241, 629), (217, 691)],
    )
    ice(
        "High arm",
        265,
        3160,
        1390,
        [(565, 518), (540, 522), (511, 531), (460, 555), (390, 597), (338, 619), (276, 647), (217, 691)],
    )
    ice("Outer turn", 235, 1390, 1000, [(217, 691), (222, 739), (245, 777), (278, 803), (310, 817)])
    ice("Ice from the crest", 154, 2960, 2080, [(673, 573), (662, 597), (649, 642), (625, 677)])
    ice("Inner gate", 250, 2950, 2080, [(781, 575), (752, 599), (691, 638), (625, 677)])
    ice(
        "Inside the hook",
        380,
        2080,
        1000,
        [(625, 677), (574, 709), (520, 729), (443, 743), (382, 775), (348, 809), (310, 817)],
    )
    ice(
        "Eastern tongue",
        292,
        2880,
        870,
        [
            (868, 698),
            (822, 730),
            (737, 739),
            (667, 768),
            (593, 795),
            (540, 820),
            (497, 833),
            (445, 843),
            (394, 836),
        ],
        0.88,
    )
    ice(
        "Piedmont",
        371,
        1000,
        380,
        [(310, 817), (346, 826), (394, 849), (436, 887), (482, 942), (542, 997)],
        0.72,
    )
    ice(
        "Winter bowl",
        682,
        3240,
        670,
        [[112, 31], [111, 18], [114, 7], [111, -6], [116, -19], [121, -32]],
        0.96,
        True,
    )
    ice("West cirque", 391, 2910, 1751, [[87, 18], [95, 10], [99, 1], [111, -6]], 0.9, True)
    ice(
        "Far outlet",
        478,
        3010,
        570,
        [[156, -5], [154, -13], [160, -20], [171, -23], [-178, -21], [-161, -18]],
        0.8,
        True,
    )
    sketch(
        "Smoke-blue fan",
        "fan",
        506,
        0.94,
        [(302, 811), (335, 837), (369, 860), (410, 874), (453, 887), (485, 899)],
    )
    sketch(
        "Medial debris",
        "debris",
        7.9,
        0.49,
        [(268, 787), (286, 806), (316, 818), (358, 832), (397, 851), (433, 877), (449, 892)],
    )
    add("Winter piedmont", "fan", 630, 0.71, [[111, -6], [114, -17], [116, -22], [124, -29], [131, -34]])
    return dict(radiusKm=7204, version=1, paths=paths), drops


def save(path, source=None):
    model, drops = plan()
    data = model if source is None else json.loads(Path(source).read_text())
    if data["radiusKm"] != 7204 or data["version"] != 1 or len(data["paths"]) != len(model["paths"]):
        raise ValueError("wrong model")
    with path.with_suffix(".txt").open("w") as fp:
        for p, orig in zip(data["paths"], model["paths"]):
            if any(p[k] != orig[k] for k in ("id", "kind", "closed")):
                raise ValueError("guide order")
            if not (
                0 < p["width"] < 1400 and 0 <= p["strength"] < 2 and len(p["points"]) >= 2 + int(p["closed"])
            ):
                raise ValueError(p["id"])
            print(p["kind"], int(p["closed"]), p["width"], p["strength"], len(p["points"]), file=fp)
            for lon, lat in p["points"]:
                if not (-180 <= lon <= 180 and -90 <= lat <= 90):
                    raise ValueError(p["id"])
                if p["closed"] and not (-99 < lon < 31 and -31 < lat < 64):
                    raise ValueError("contact chart")
                print(lon, lat, file=fp)
    path.write_text(json.dumps(data, indent=2) + "\n")
    path.with_name("drainage.json").write_text(json.dumps(drops, indent=2) + "\n")
    return data, drops


if __name__ == "__main__":
    save(Path(sys.argv[1]), *sys.argv[2:])
