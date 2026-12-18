"""Design survey, sampled as sparse directions. No image inputs."""

import json
import math as m
import sys
from pathlib import Path


def ray(x, y):
    u = (x - 596.345) / 599.2
    v = (626.958 - y) / 599.2
    r = u * u + v * v
    d = 4.3
    k = m.sqrt(d * d - 1)
    z = (d - m.sqrt(1 - r)) / (1 + r / k**2)
    return m.degrees(m.atan2(u * z / k, d - z)) - 51.51690792, m.degrees(m.asin(v * z / k))


def regional(x, y):
    return ray(554 + x * 258 / 1536, 655 + y * 172 / 1024)


def inner(x, y):
    return regional(338 + x * 291 / 1536, 225 + y * 194 / 1024)


def knots(fn, s):
    return [fn(*map(float, a.split(","))) for a in s.split()]


def g(s):
    return knots(ray, s)


def r(s):
    return knots(regional, s)


def p(s):
    return knots(inner, s)


def b(s):
    return knots(lambda x, y: (x, y), s)


guides = []


def add(k, name, pts, h=1):
    guides.append(dict(kind=k, name=name, points=[[round(x, 7), round(y, 7)] for x, y in pts], strength=h))


# The northern tongue forms one shore of the great ocean. Grounded and floating
# margins share a seaward boundary. The skerries pin its innermost blade.
add(
    "sea",
    "Noon",
    g("""
755,73 721,91 688,97 702,109 638,126 654,140 589,137 551,148 537,170
495,157 468,187 451,210 407,237 406,280 451,298 423,325 395,361 412,375
444,366 456,392 455,408 472,420 485,446 510,446 478,465 500,479 523,473
544,508 568,523 587,548 550,560 555,578 599,600 618,628 600,644 636,655
""")
    + r("""
726,12 748,83 727,121 770,146 728,203 767,241 839,266 897,328 929,352
1028,404 900,420 819,404 738,398 695,406 684,427 666,395 633,373
""")
    + p("""
1536,772 1488,722 1447,659 1396,616 1361,581 1293,549 1220,529 1157,546 1086,540
1043,543 1002,512 969,508 939,530 911,522 848,501 789,477 742,464 704,467 674,454
610,437 554,446 490,436 447,417 370,386 317,363 278,350 209,343 174,352 100,362 38,381 0,377
""")
    + r("""
319,292 296,285 289,261 325,232 274,226 232,228 202,216 182,230 167,240 120,235 0,223
""")
    + g("""
527,681 494,663 450,653 404,642 370,630 348,642 302,625 280,614 246,624 211,639
178,625 151,651 139,693 182,740 186,796 211,843 250,880 257,930 308,941 342,975
355,963 375,999 375,1028 408,1042 444,1049 461,1067 498,1071 514,1084 556,1096
578,1119 609,1122 622,1144 674,1145 697,1132 731,1145 793,1141 835,1121
""")
    + b("""
-11,-52 2,-55 6,-57 20,-55 29,-54 32,-57 43,-53 46,-48 54,-47 62,-39
65,-31 61,-25 66,-18 70,-21 74,-13 78,-6 75,3 71,9 73,14 64,17 58,14
53,18 58,24 62,30 57,37 43,41 37,47 23,50 16,56 8,59 -2,56 -12,61
"""),
)
add(
    "ice",
    "Lobe",
    g("513,685 530,696 552,699")
    + r("""
38,274 45,299 119,259 151,271 173,274 210,268 245,277 300,291
""")
    + p("""
0,413 51,403 97,380 195,375 252,376 318,386 379,403 417,430 467,451 497,471
545,460 617,467 678,476 721,491 796,504 821,540 870,540 933,570 1010,588 1072,581
1144,562 1210,598 1288,617 1353,650 1382,674 1413,731 1484,800 1536,833
""")
    + r("""
651,406 666,449 693,474 648,455 637,474 654,498 596,516 547,499
537,465 512,457 492,473 452,435 388,471 404,510 374,539 325,525
279,485 282,463 239,448 207,469 174,462 147,440 105,407 58,436 0,432
""")
    + g("532,722 554,713 534,701"),
)
for name, s in [
    (
        "Tern",
        "370,658 409,649 455,667 475,669 505,681 511,701 495,713 469,705 464,691 440,690 459,682 440,672 393,671",
    ),
    ("Skate", "318,636 337,630 356,637 353,644 327,642"),
    ("Step", "337,952 361,955 377,967 357,973 342,966"),
    ("Calf", "379,976 397,982 405,993 383,990"),
    ("Pale", "416,1013 437,1016 421,1024"),
    ("Shard", "459,1041 486,1049 475,1058 459,1049"),
    ("Sliver", "521,1070 553,1075 567,1083 536,1081"),
    ("Bar", "678,1139 725,1126 711,1137"),
]:
    add("ice", name, g(s))
add("ice", "Pool", r("166,258 186,232 212,241 205,262 185,263"))
# Three ice fragments and crumbs in the eddy.
for name, s in [
    ("Keel", "956,538 970,521 1002,531 995,545 980,551 962,547"),
    ("Chip", "947,562 968,556 978,565 964,571"),
    ("Heel", "982,566 993,555 1011,564 1003,578 987,575"),
]:
    add("floe", name, p(s))
for j in range(54):
    a = j * 2.39996
    x = 980 + (45 + j * 0.62) * m.cos(a)
    y = 552 + (26 + j * 0.25) * m.sin(a)
    if 540 < y < 577 and (x > 1014 or x < 945 or y > 569):
        s = 1.1 + 0.96 * m.sin(j * 5.19)
        add(
            "floe",
            "Crumb%02d" % j,
            [inner(x + s * m.cos(i * 1.257), y + s * m.sin(i * 1.257)) for i in range(5)],
        )


def rock(name, xy, h):
    add("rock", name, xy, h)


rock(
    "North",
    g(
        "399,253 429,228 449,201 468,202 494,180 527,199 513,213 529,227 497,234 486,252 508,266 461,262 428,274"
    ),
    3.8,
)
rock("Foreland", g("493,161 522,155 543,170 571,176 544,183 523,201 484,187"), 2.3)
rock("North_spur", g("539,145 579,143 586,155 559,160"), 1.6)
rock("Saddle", g("411,349 440,299 462,304 476,319 450,324 431,348"), 2.9)
rock("Bell", g("443,353 453,336 475,342 465,365 447,364"), 2.0)
rock("Middle", g("455,402 458,381 493,398 536,407 514,419 529,433 487,423 463,411"), 3.75)
rock("Heel", g("478,455 501,440 526,448 544,470 509,462 495,476"), 1.6)
rock("Reef", g("520,473 549,468 571,503 549,502"), 1.45)
rock("Gates", g("551,503 566,495 585,512 611,530 588,527 562,518"), 1.65)
rock("First", g("559,574 591,563 620,581 614,593 602,600 587,578"), 2.2)
rock("Last", g("593,598 605,589 646,605 667,633 654,651 630,646 602,636 621,625"), 2.65)
rock("Ridge", g("655,635 694,646 687,656 668,658"), 1.42)
rock("Outer", r("734,4 810,-22 903,94 866,115 827,104 807,74 781,78"), 2.28)
rock(
    "Point",
    r(
        "739,202 804,179 856,153 910,191 951,251 985,261 1026,315 1094,376 1031,365 971,345 946,322 925,325 898,271 857,256 801,253 756,234"
    ),
    3.25,
)
rock(
    "West",
    r(
        "620,820 685,789 744,780 788,759 836,778 802,796 846,804 887,820 945,808 1067,862 1034,884 989,870 870,922 897,886 838,876 775,884 797,842 772,827 722,833 705,826 655,836"
    ),
    3.32,
)
rock("South_remnant", r("744,902 779,890 808,898 768,910"), 0.54)
rock(
    "East",
    r(
        "970,778 1003,744 1046,724 1112,733 1158,719 1238,743 1293,750 1334,766 1236,795 1173,763 1123,789 1121,829 1078,803 1022,784"
    ),
    3.64,
)
for i, s in enumerate(
    [
        "469,326 573,340 624,374 686,448 648,448 570,429 513,432",
        "695,413 721,377 759,399 789,422 783,468 737,464",
        "805,465 831,415 877,423 878,449 932,523 868,503",
        "499,462 577,470 618,487 703,483 681,546 627,538 554,500",
        "704,489 778,512 831,560 779,588 712,548",
        "836,546 938,575 976,616 882,597",
        "1226,608 1307,643 1364,701 1328,704",
    ]
):
    rock("Pillar" + str(i), p(s), 0.64 if i < 5 else 0.31)
# peaks with a controlled scale and elevation
for name, fn, x, y, km, h in [
    ("North", ray, 482, 219, 234, 4.15),
    ("Shoulder", ray, 460, 231, 123, 3.3),
    ("Gate", ray, 460, 314, 102, 3.32),
    ("Middle", ray, 484, 401, 172, 4.36),
    ("South", ray, 640, 609, 127, 3.46),
    ("Last", regional, 865, 178, 166, 4.18),
    ("Outer", regional, 838, 58, 121, 2.95),
    ("West", regional, 773, 792, 147, 3.95),
    ("Fork", regional, 964, 836, 161, 4.02),
    ("East", regional, 1116, 745, 193, 4.29),
]:
    add("peak", name, [fn(x, y)], h)
    guides[-1]["radius"] = km
add("rock", "Outer_chain", b("55,15 55,12 57,8 60,11 60,15"), 2.6)
add("rock", "Drowned", b("58,5 62,4 64,2 61,2"), 1.2)
add("rock", "Arc", b("59,9 64,8 65,6 62,6"), 1.36)
# Broader units can cross either pole and the atlas seam.
for name, h, width, s in [
    ("Old_south", 3.2, 890, "-102,-44 -81,-47 -67,-43 -56,-51 -38,-60 -16,-61 17,-65 48,-60 61,-58"),
    ("Interior", 1.95, 1370, "-157,-54 -115,-63 -58,-71 12,-74 91,-63"),
    ("Opposite", 4.1, 1110, "112,-45 126,-18 143,-6 147,16 131,34 133,54"),
    ("West_wall", 3.84, 1050, "-142,-38 -157,-12 -164,15 -150,42 -173,54"),
    ("Divide", 3.25, 830, "-127,52 -99,56 -80,67 -38,71"),
    ("Buried_rift", -2.8, 625, "154,47 169,24 166,-6 -179,-26 169,-51"),
    ("Rainward", 2.32, 670, "69,38 73,29 84,21 98,5 85,-18"),
    ("Strand", 1.24, 472, "-78,21 -73,8 -61,3 -56,0 -49,-5"),
    ("Bight", -1.2, 325, "-115,-18 -92,-27 -74,-31 -62,-38 -58,-40"),
]:
    add("rise", name, b(s), h)
    guides[-1]["radius"] = width


def read_controls(path):
    """Validate a complete Blender export before passing it to the C++ evaluator."""
    rows = json.loads(path.read_text())

    def key(item):
        return item["kind"], item["name"]

    if list(map(key, rows)) != list(map(key, guides)):
        raise ValueError("Keep the original guide order, names and kinds")
    for row, ref in zip(rows, guides):
        pts = row["points"]
        kind = row["kind"]
        least = {"peak": 1, "rise": 2}.get(kind, 3)
        if len(pts) < least or (kind == "peak" and len(pts) != 1):
            raise ValueError(f"Invalid point count at {key(row)}")
        if any(not -180 <= lon <= 180 or not -90 <= lat <= 90 for lon, lat in pts):
            raise ValueError(f"Invalid position at {key(row)}")
        if not m.isfinite(row["strength"]):
            raise ValueError(f"Invalid strength at {key(row)}")
        if "radius" in ref and not 0 < row["radius"] < m.inf:
            raise ValueError(f"Invalid width at {key(row)}")
    return rows


def save(out, items):
    out = Path(out)
    out.mkdir(parents=True, exist_ok=True)
    (out / "controls.json").write_text(json.dumps(items, indent=2) + "\n")
    with (out / "guides.txt").open("w") as f:
        for a in items:
            print(
                a["kind"],
                a["name"],
                a["strength"],
                a.get("radius", 1),
                len(a["points"]),
                *(q for pt in a["points"] for q in pt),
                file=f,
            )


if __name__ == "__main__":
    save(sys.argv[1], read_controls(Path(sys.argv[2])) if len(sys.argv) > 2 else guides)
