"""Contact proofs, numeric comparisons and aligned crops for review."""

import json
from pathlib import Path

import numpy as np
from PIL import Image, ImageDraw

HERE = Path(__file__).resolve().parent


def rgb(p):
    return np.asarray(Image.open(p).convert("RGB")).astype("f")


def srgb(x):
    return np.uint8(
        np.round(
            255
            * np.where(
                x < 0.0031308, x * 12.92, 1.055 * np.maximum(x, 0) ** (1 / 2.4) - 0.055
            ).clip(0, 1)
        )
    )


def lin(x):
    t = x / 255
    return np.where(t <= 0.04045, t / 12.92, ((t + 0.055) / 1.055) ** 2.4)


def proof(run, kind):
    keys = [
        "matched",
        "phase0",
        "phase35",
        "phase95",
        "phase135",
        "phase154",
        "north",
        "south",
        "opposite",
        "between",
        "seam",
        "vortex",
        "oblique",
        "quiet",
        "track0",
        "track4",
    ]
    board = Image.new("RGB", (4 * 292, 4 * 308), "#0b0c12")
    pen = ImageDraw.Draw(board)
    for i, k in enumerate(keys):
        suffix = (
            "-shipped"
            if kind == "preview" and not k.startswith("track")
            else "-linear"
            if kind == "preview"
            else ""
        )
        p = run / kind / (k + suffix + ".png")
        if not p.exists():
            continue
        im = Image.open(p).convert("RGB")
        x, y = i % 4 * 292, i // 4 * 308
        board.paste(im.resize((288, 288), Image.Resampling.LANCZOS), (x, y))
        pen.text((x + 8, y + 289), k, fill="white")
    board.save(run / (kind + "-proof.png"))


def delta(a, b, mask=None):
    if mask is None:
        mask = np.ones(a.shape[:2], bool)
    x = (a - b)[mask]
    return {
        "mean": np.round(x.mean(0), 2).tolist(),
        "mae": round(float(np.abs(x).mean()), 3),
        "rms": round(float(np.sqrt((x * x).mean())), 3),
        "p95": float(np.percentile(abs(x), 95)),
    }


def scores(run, approved):
    rec = {}
    routes = json.loads((run / "routes.json").read_text())
    for key, r in routes.items():
        paths = {kind: run / kind / (key + ".png") for kind in ["app", "cycles"]}
        paths["preview"] = (
            run
            / "preview"
            / (
                key
                + ("-linear" if key.startswith(("track", "detail")) else "-shipped")
                + ".png"
            )
        )
        paths["B3"] = approved / (
            "B3-" + ("disk" if key == "matched" else key) + ".png"
        )
        data = {k: rgb(v) for k, v in paths.items() if v.exists()}
        if len(data) < 2:
            continue
        if not ("preview" in data or "cycles" in data):
            continue
        basis = data["preview"] if "preview" in data else data["cycles"]
        mask = (basis.mean(-1) > 20) & (data.get("cycles", basis).mean(-1) > 18)
        if not mask.any():
            continue
        rec[key] = {}
        for a, b in [
            ("app", "preview"),
            ("app", "cycles"),
            ("app", "B3"),
            ("cycles", "B3"),
            ("preview", "cycles"),
        ]:
            if a not in data or b not in data:
                continue
            rec[key][a + "-" + b] = delta(data[a], data[b], mask)
        if key == "wake":
            for name, x in data.items():
                rec[key][name] = {
                    "core": x[295:336, 773:838].mean((0, 1)).round(2).tolist(),
                    "quiet": x[320:400, 231:358].mean((0, 1)).round(2).tolist(),
                    "hookStd": float(
                        np.std(x[126:228, 335:459] @ [0.2126, 0.7152, 0.0722])
                    ),
                }
        if key == "matched":
            for name, x in data.items():
                for gray in (False, True):
                    pix = lin(x)
                    if gray:
                        pix = (pix @ [0.2126, 0.7152, 0.0722])[:, :, None]

                    def res(a):
                        return np.array(
                            Image.fromarray(a.astype("f")).resize(
                                (160, 160), Image.Resampling.BOX
                            )
                        )

                    thumb = np.stack([res(b) for b in pix.transpose(2, 0, 1)], axis=2)
                    Image.fromarray(srgb(thumb).squeeze()).save(
                        run / (name + ("-gray" if gray else "-thumb") + ".png")
                    )
    (run / "scores.json").write_text(json.dumps(rec, indent=2))

    for key, r in rec.items():
        print(
            key,
            " ".join(
                "{} {:.2f}".format(name, r[name]["mae"]) for name in r if "-" in name
            ),
        )


def verify_preview(run):
    import hashlib

    ref = json.loads((HERE / "preview.json").read_text())
    results = {}
    for name, digest in ref.items():
        path = run / "preview" / name
        if not path.exists():
            continue
        candidate = hashlib.sha256(
            Image.open(path).convert("RGB").tobytes()
        ).hexdigest()
        results[name] = {"rgbSha256": candidate, "exact": candidate == digest}
    (run / "preview-comparison.json").write_text(json.dumps(results, indent=2) + "\n")
    print(
        "Approved Metal preview matches",
        sum(row["exact"] for row in results.values()),
        "of",
        len(results),
        "captures",
    )
    return len(results) == len(ref) and all(r["exact"] for r in results.values())


if __name__ == "__main__":
    import argparse

    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("run", type=Path)
    cli.add_argument(
        "--approved",
        type=Path,
        default=HERE.parents[3] / "docs/planet-art/jupiter/approved",
    )
    cli.add_argument(
        "--strict", action="store_true", help="Require all approved preview hashes"
    )
    args = cli.parse_args()
    if (
        not (args.approved / "B3-disk.png").exists()
        or not (args.approved / "B3-wake.png").exists()
    ):
        cli.error("Supply the approved disk and wake folder")
    for kind in ["app", "cycles", "preview"]:
        if (args.run / kind).is_dir():
            proof(args.run, kind)
    scores(args.run, args.approved)
    if not verify_preview(args.run) and args.strict:
        raise SystemExit("See preview-comparison.json for capture differences")
