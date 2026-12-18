"""Export the numeric radial master as a compact offline plotting resource."""

import base64
from pathlib import Path
from shutil import copyfile

import numpy as np


def export(source):
    here = Path(__file__).resolve().parent
    copyfile(here / "probe.html", source / "index.html")
    copyfile(here / "probe.js", source / "probe.js")

    with np.load(source / "master/fields.npz") as a:
        tau = np.rint(np.sqrt(a["tau"] / 10) * 65535).astype("<u2")
        rgb = np.rint(a["scatter"] * 255).astype("uint8")
    archive = tau.tobytes() + rgb.tobytes()
    s = base64.b64encode(archive).decode("ascii")
    (source / "profile.js").write_text('window.ringSamples="' + s + '";\n')
