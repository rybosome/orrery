"""Make a local review from an external studio run, without a web server."""
import sys
from html import escape
from pathlib import Path
from shutil import copyfile

out = Path(sys.argv[1]).resolve()
approved = Path(__file__).resolve().parents[3] / "docs/planet-art/jupiter/approved"
if not (out / "routes.json").is_file():
    raise SystemExit("Supply the studio output directory")

rows = []


def plate(title, images):
    panels = []
    for caption, src in images:
        if (out / src).is_file():
            panels.append(
                f'<figure><a href="{src}"><img loading="lazy" src="{src}" alt="{escape(caption)}"></a>'
                f"<figcaption>{escape(caption)}</figcaption></figure>"
            )
    if panels:
        rows.append(f"<h2>{escape(title)}</h2><section>{''.join(panels)}</section>")


for key, title in [
    ("matched", "Approved camera"),
    ("wake", "Spot and wake"),
    ("hook", "Dark return"),
    ("vortex", "Inside the vortex"),
    ("oval", "Southern white oval"),
    ("phase0", "Full light"),
    ("phase35", "35 degrees"),
    ("phase95", "Side light"),
    ("phase135", "Crescent"),
    ("phase154", "Beyond the phase fit"),
    ("north", "North"),
    ("south", "South"),
    ("opposite", "Opposite longitude"),
    ("between", "Intermediate longitude"),
    ("seam", "Longitude wrap"),
    ("oblique", "Oblique"),
    ("quiet", "Quiet zone"),
]:
    items = []
    if key in ("matched", "wake"):
        ref = "B3-disk.png" if key == "matched" else "B3-wake.png"
        copyfile(approved / ref, out / ref)
        items.append(("B3 study", ref))
    plate(
        title,
        items
        + [
            ("Cycles", f"cycles/{key}.png"),
            ("Material preview", f"preview/{key}-shipped.png"),
            ("Sol", f"app/{key}.png"),
        ],
    )
for i, angle in enumerate((0, 36, 56, 68, 73)):
    plate(
        f"Hook at {angle} degrees from the central meridian",
        [
            ("Sol", f"app/track{i}.png"),
            ("Haze", f"preview/detail{i}-linear.png"),
            ("Haze off", f"preview/detail{i}-clear.png"),
        ],
    )
plate("Initial epoch", [("Desktop", "viewer/desktop.png"), ("Portrait", "viewer/phone.png")])
if not (out / "app/matched.png").exists():
    print("Partial review. Run the captures to include Sol.")
(out / "review.html").write_text(
    """<!doctype html><html lang="en"><meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1">
<title>Jupiter · June 2019</title><style>
body{margin:4vw;background:#0a0c12;color:#eee;font:16px/1.5 system-ui}
h1,h2{font:normal 2em Georgia}h2{font-size:1.5em;margin-top:2em}
section{display:grid;grid-template-columns:repeat(auto-fit,minmax(min(100%,260px),1fr));gap:1em}
figure{margin:0}img{width:100%;max-height:65vh;object-fit:contain;background:black}a{color:#eda}
</style><h1>Jupiter · 26 June 2019</h1>
<p>Click for native resolution. The tracking sequence holds the Sun fixed.
The simulation carries this one cloud state at every date.</p>
<p>Enhanced and reconstructed from HST WFC3/UVIS data. NASA, ESA, A. A. Simon, M. H. Wong,
the OPAL team and STScI/MAST. <a href="https://doi.org/10.17909/T9G593">Source</a> ·
<a href="https://creativecommons.org/licenses/by/4.0/">CC BY 4.0</a></p>"""
    + "\n".join(rows)
    + "</html>\n",
    encoding="utf-8",
)
