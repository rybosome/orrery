"""The Offset. Authoring handles in body angles or through a calibrated sketch plane.
No image inputs. Parameter distances are in km. Points are [east, north] degrees.
"""

import json
from math import asin, atan2, degrees, sqrt
from pathlib import Path


def ray(x, y):
    q = 4.3
    m = sqrt(q * q - 1)
    a = (x - 588.142) / (602.872 * m)
    b = (631.651 - y) / (602.872 * m)
    t = (q - sqrt(1 - (q * q - 1) * (a * a + b * b))) / (1 + a * a + b * b)
    return [round(-52.145916 + degrees(atan2(a * t, q - t)), 7), round(degrees(asin(b * t)), 7)]


def plan():
    paths = []

    def add(name, kind, width, strength, points, closed=False):
        paths.append(
            {
                "id": name,
                "kind": kind,
                "width": width,
                "strength": strength,
                "points": points,
                "closed": closed,
            }
        )

    def sketch(name, kind, width, strength, points, closed=False):
        add(name, kind, width, strength, [ray(x, y) for x, y in points], closed)

    def plate(name, kind, points, factor=1):
        sketch(name, kind, 13, factor, [(x + 395, y + 380) for x, y in points], True)

    # Ghosts on the old lid. Two independent pieces of one displaced pair.
    sketch(
        "Ghost west",
        "twin",
        66,
        0.84,
        [(185, 417), (330, 413), (426, 442), (521, 478), (569, 486), (645, 493)],
    )
    sketch("Ghost east", "twin", 66, 0.84, [(691, 610), (746, 601), (807, 583), (885, 546), (1030, 504)])
    sketch(
        "North traverse",
        "rib",
        39,
        0.55,
        [(293, 178), (374, 144), (482, 167), (576, 224), (708, 367), (763, 453)],
    )
    sketch("Eastern shelf", "rib", 61, 0.4, [(792, 1002), (874, 970), (980, 866), (1042, 739), (1155, 620)])
    sketch("Polar fillet", "rib", 29, 0.31, [(398, 212), (512, 281), (644, 318), (807, 303), (990, 306)])
    sketch("Quiet south", "rib", 35, 0.22, [(179, 892), (370, 919), (522, 875), (623, 814), (688, 796)])
    add("Dusk", "twin", 55, 0.48, [[-158, -38], [-135, -22], [-123, -21], [-102, -15], [-95, -7]])
    add(
        "High arch",
        "rib",
        71,
        0.62,
        [[64, 22], [51, 34], [48, 53], [10, 61], [-26, 64], [-81, 72], [-139, 71]],
    )
    add("South braid", "twin", 77, 0.46, [[94, -40], [72, -55], [32, -59], [3, -64], [-37, -71], [-106, -74]])
    add("Hinge", "rib", 48, 0.39, [[39, -53], [42, -35], [44, -12], [49, 7], [54, 31]])
    add("Sleeper", "rib", 59, 0.45, [[99, 49], [123, 39], [149, 33], [171, 37], [-158, 48], [-120, 47]])
    # A separate closure on the far side. Irregular open arcs, drawn across the map seam.
    add(
        "Back arc",
        "suture",
        258,
        0.72,
        [
            [81, 3],
            [91, 13],
            [100, 26],
            [119, 36],
            [137, 36],
            [153, 28],
            [166, 13],
            [172, 4],
            [-175, -6],
            [-159, -10],
        ],
    )
    add(
        "Windward crescent",
        "suture",
        145,
        0.39,
        [[94, 6], [107, 5], [117, 3], [125, -2], [142, -5], [151, -4], [164, 3], [169, 7]],
    )
    add(
        "Interrupted splinter",
        "lead",
        67,
        0.75,
        [[107, 30], [119, 31], [125, 30.2], [137, 23], [144, 21], [150, 16], [151, 10]],
    )
    add(
        "Hook",
        "lead",
        128,
        0.87,
        [
            [136, 35],
            [145, 33],
            [154, 25],
            [161, 17],
            [166, 9],
            [171, -3],
            [177, -13],
            [-176, -19],
            [-152, -24],
            [-139, -31],
        ],
    )
    for i in range(4):
        add(
            "Compression " + str(i + 1),
            "rib",
            41 + i * 7,
            0.65,
            [[136 - i, 4 - i * 4], [153 - i, 5 - i * 3], [162, 6 - i * 2], [168 + i * 0.5, 5 - i * 2]],
        )
    add(
        "Shattered tongue",
        "sliver",
        12,
        0.88,
        [[141.95, 34.36], [143.79, 33.73], [145.23, 32.41], [145.07, 32.06], [143.64, 32.51], [142.3, 33.5]],
        True,
    )
    add(
        "Burnished margin",
        "twin",
        58,
        0.57,
        [[90, 18], [103, 31], [109, 34], [122, 42], [132, 42], [155, 37]],
    )
    add("Spur", "lead", 88, 0.56, [[155, 25], [167, 23], [176, 16], [-175, 11], [-162, 8]])
    add(
        "Dark pin",
        "rock",
        9,
        0.74,
        [[162, 15.2], [161.4, 14.8], [161.7, 14.2], [162.9, 14.4], [162.6, 15]],
        True,
    )
    add(
        "South shelf",
        "suture",
        142,
        0.42,
        [[63, -37], [84, -35], [104, -38], [124, -48], [149, -54], [-157, -59], [-116, -49]],
    )
    add("Fall line", "cut", 13, 0.64, [[135, 57], [132, 38], [131, 28], [127, 12], [127, -4], [123, -21]])
    add("Chisel", "cut", 20, 0.59, [[-158, 22], [-176, 16], [170, 10], [160, 5], [140, -6], [136, -10]])
    # Center of the active zone. Width specifies the nominal dark half-band.
    west = [[-166, 10], [-148, -1], [-133, -5], [-121, -10]]
    middle = [
        ray(x, y)
        for x, y in [
            (69, 772),
            (143, 781),
            (228, 771),
            (321, 751),
            (394, 731),
            (474, 727),
            (552, 711),
            (604, 695),
            (641, 674),
            (676, 637),
            (691, 584),
            (712, 532),
            (734, 495),
            (761, 474),
            (808, 459),
            (883, 447),
            (961, 430),
            (1025, 422),
            (1083, 405),
            (1120, 374),
        ]
    ]
    east = [[22, 24], [36, 26], [47, 24], [61, 27], [72, 30]]
    add("Offset", "band", 211, 1, west + middle + east)
    sketch(
        "West splinter",
        "sliver",
        16,
        0.94,
        [
            (257, 779),
            (280, 763),
            (325, 749),
            (361, 740),
            (391, 737),
            (396, 741),
            (379, 750),
            (369, 756),
            (348, 762),
            (313, 773),
            (279, 782),
        ],
        True,
    )
    sketch(
        "Upper sliver", "sliver", 10, 0.69, [(903, 452), (922, 438), (967, 432), (950, 441), (935, 448)], True
    )
    # Closed shore masks. No assumption of a single uniform block in each.
    plate(
        "Crush",
        "crush",
        [
            (126, 316),
            (194, 272),
            (214, 236),
            (187, 182),
            (200, 147),
            (231, 116),
            (250, 82),
            (282, 62),
            (316, 53),
            (380, 49),
            (327, 80),
            (301, 112),
            (283, 162),
            (267, 240),
            (241, 273),
            (214, 289),
            (174, 305),
        ],
    )
    plate(
        "Crown",
        "plate",
        [
            (237, 143),
            (249, 128),
            (257, 118),
            (274, 106),
            (288, 103),
            (294, 106),
            (292, 118),
            (294, 128),
            (289, 144),
            (275, 151),
            (264, 156),
            (256, 163),
            (247, 163),
            (245, 155),
        ],
    )
    plate(
        "Keel",
        "plate",
        [
            (211, 188),
            (215, 182),
            (232, 175),
            (246, 169),
            (255, 174),
            (256, 183),
            (252, 197),
            (243, 203),
            (229, 213),
            (218, 215),
            (213, 206),
        ],
    )
    islands = [
        [(333, 260), (339, 255), (341, 242), (346, 249), (350, 248), (357, 252), (352, 259), (343, 265)],
        [(331, 261), (341, 266), (332, 277), (325, 275), (314, 288), (310, 287), (321, 271)],
        [(357, 252), (366, 250), (373, 257), (366, 261), (360, 258)],
        [(377, 263), (388, 261), (385, 266), (380, 268)],
        [(396, 262), (400, 265), (394, 266)],
        [(341, 226), (348, 221), (346, 230)],
        [(347, 235), (354, 230), (349, 239)],
        [(337, 272), (345, 272), (341, 277), (335, 276)],
        [(297, 293), (307, 287), (309, 290), (303, 294)],
        [(367, 272), (373, 275), (370, 279)],
    ]
    for i, p in enumerate(islands):
        plate(f"Skerry {i + 1:02d}", "rock", p, 1 if i < 3 else 0.72)
    # Thin refrozen cuts above both generations of ribs. One crosses the smaller plate.
    sketch(
        "Crosscut",
        "cut",
        7.4,
        0.85,
        [
            (514, 544),
            (576, 552),
            (606, 556),
            (632, 556),
            (650, 559),
            (681, 570),
            (697, 572),
            (722, 577),
            (772, 605),
            (808, 617),
            (848, 633),
        ],
    )
    sketch("Lower stitch", "cut", 9, 0.72, [(437, 802), (509, 735), (552, 683), (584, 654), (604, 621)])
    sketch("Foot", "cut", 5, 0.53, [(706, 669), (751, 705), (785, 733), (832, 749), (855, 762)])
    return {"radiusKm": 6664, "version": 1, "paths": paths}


def save(path, source=None):
    data = plan() if source is None else json.loads(Path(source).read_text())
    expected = plan()["paths"]
    if data["radiusKm"] != 6664 or data["version"] != 1:
        raise ValueError("Unsupported control set or radius")
    if len(data["paths"]) != len(expected):
        raise ValueError("missing guide")
    with path.with_suffix(".txt").open("w") as fp:
        for p, orig in zip(data["paths"], expected):
            if any(p[k] != orig[k] for k in ("id", "kind", "closed")):
                raise ValueError("guide order")
            if not (
                0 < p["width"] < 550 and 0 <= p["strength"] < 2 and len(p["points"]) >= 2 + int(p["closed"])
            ):
                raise ValueError("Invalid width, strength or point count for " + p["id"])
            print(p["kind"], int(p["closed"]), p["width"], p["strength"], len(p["points"]), file=fp)
            for lon, lat in p["points"]:
                if not (-180 <= lon <= 180 and -90 <= lat <= 90):
                    raise ValueError(p["id"])
                print(lon, lat, file=fp)
    path.write_text(json.dumps(data, indent=2) + "\n")
