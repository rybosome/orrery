"""Independent screen measurements. No brightness fit to display-referred pixels."""

import json
import sys
from pathlib import Path

import numpy as np
from PIL import Image
from scipy.ndimage import map_coordinates

from phase import reference
from proof import lin, rgb

run = Path(sys.argv[1])
sources = run / "preview"
routes = json.loads((run / "routes.json").read_text())


def disk(k):
    img = lin(rgb(sources / (k + "-linear.png")))
    return img.mean((0, 1)), (img >= 0.999).mean((0, 1))


zero = disk("phot0")[0]
phase = []
for k in routes:
    if not k.startswith("phot"):
        continue
    a = int(k[4:])
    flux, clip = disk(k)
    observed = flux / zero
    target = reference(a) if a <= 140 else None
    phase.append(
        {
            "angle": a,
            "flux": flux.tolist(),
            "relative": observed.tolist(),
            "clip": clip.tolist(),
            "cassini": target.tolist() if a <= 140 else None,
        }
    )
    print(
        a,
        observed.round(4),
        (observed - target).round(4) if a <= 140 else "unconstrained",
        clip.round(5) if clip.max() > 0.0001 else "",
    )


def project(e, b, view, n):
    e, b = np.radians(e - view["longitude"]), np.radians(b)
    a = view["distance"]
    q = 66854 / 71492
    r = 1 / np.sqrt(1 + q * q * np.tan(b) ** 2)
    X = r * np.cos(e)
    Y = r * np.sin(e)
    Z = q * q * r * np.tan(b)
    f = n * 0.5 / np.tan(np.radians(view["fov"]) * 0.5)
    mu = (
        np.cos(b) * np.cos(e) * (a - X) - np.cos(b) * np.sin(e) * Y - np.sin(b) * Z
    ) / np.sqrt((a - X) ** 2 + Y**2 + Z**2)
    return n * 0.5 - 0.5 + f * Y / (a - X), n * 0.5 - 0.5 - f * Z / (a - X), mu


track = []
# A fixed small segment of the dark recurving hook and the adjacent white return,
# remapped to common planetographic coordinates to avoid using a fixed screen box.
b, e = np.mgrid[-14.4:-19.9:110j, 49.6:56.6:140j]
for i in range(5):
    k = "track" + str(i)
    v = routes[k]["view"]
    n = routes[k]["w"]
    x, y, mu = project(e, b, v, n)
    xx, yy, mm = project(53.7, -17.4, v, n)
    print(k, round(xx, 1), round(yy, 1), "mu", round(mm, 3), "min", mu.min().round(4))
    info = {
        "key": k,
        "x": float(xx),
        "y": float(yy),
        "mu": float(mm),
        "minmu": float(mu.min()),
    }
    for layer in ["linear", "clear"]:
        arr = rgb(sources / (k + "-" + layer + ".png"))
        small = np.stack(
            [map_coordinates(q, [y, x], order=1) for q in arr.transpose(2, 0, 1)],
            axis=-1,
        )
        linear = lin(small)
        yfield = linear @ [0.2126, 0.7152, 0.0722]
        a, c = np.percentile(yfield, [5, 95])
        info[layer] = {
            "contrast": float((c - a) / (c + a)),
            "rms": float(yfield.std() / yfield.mean()),
            "rgb": small.mean((0, 1)).tolist(),
            "green": float(linear[:, :, 1].mean()),
        }
        Image.fromarray(np.uint8(small.round())).save(
            run / (k + "-" + layer + "-registered.png")
        )
        # Native crop centred as far toward the limb as the canvas allows.
        l = min(n - 254, max(0, round(xx - 127)))
        t = round(yy - 74)
        Image.fromarray(np.uint8(arr[t : t + 148, l : l + 254])).save(
            run / (k + "-" + layer + "-native.png")
        )
    info["contrast_retained"] = info["linear"]["contrast"] / info["clear"]["contrast"]
    print(" ", info["linear"], round(info["contrast_retained"], 3))
    track.append(info)
(run / "photometry.json").write_text(
    json.dumps({"phase": phase, "track": track}, indent=2)
)
