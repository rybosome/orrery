"""Independent registration, master encoding, physical profile and web sampling tests."""

import argparse
import hashlib
import json
import subprocess
from pathlib import Path

import numpy as np
from bake import W, settings
from fetch import digest
from packing import convert, err, sample, shade, tone
from PIL import Image

Y = np.array([0.2126, 0.7152, 0.0722])


def smooth(a, b, x):
    t = np.clip((x - a) / (b - a), 0.0, 1.0)
    return t * t * (3.0 - 2.0 * t)


def b2_profile(out, lats):
    # Independent vector implementation of the approval color law, evaluated
    # only at the zonal median. All departure from that level is reported below.
    a = np.fromfile(out / "work/2025-bands.f32", "<f4").reshape(-1, 4)
    x = 449.5 - 5 * lats
    t = np.stack([np.interp(x, np.arange(len(k)), k) for k in a.T], axis=-1)
    raw = t[:, :3]
    fine = t[:, 3]
    p = (raw + (0.94 * fine + 0.42 * (raw @ Y - 0.59))[:, None]) * [0.961, 1.052, 1.14]
    gray = (p @ Y)[:, None]
    a = abs(lats)
    u = np.clip(1.25 * smooth(0.22, -0.035, p[:, 0] - p[:, 2]) * smooth(24, 64, a), 0.0, 1.0)[
        :, None
    ]
    p = gray + 1.25 * ((1 - u) * p + u * gray * [0.877, 1.024, 1.156] - gray)
    d = np.zeros_like(p)

    def window(s, t, v, w):
        return smooth(s, t, a) * smooth(w, v, a)

    for strength, weight, r, b in [
        (1.18, window(11.5, 16.6, 20, 27), 0.102, -0.079),
        (1.10, window(18, 26, 32.5, 43), 0.088, -0.126),
        (0.54, window(31, 42, 47, 59), 0.057, -0.193),
    ]:
        d += np.array([r, -(r * Y[0] + b * Y[2]) / Y[1], b]) * (strength * weight)[:, None]
    return p + (p @ Y * np.where(lats > 0, 1.0, 0.88))[:, None] * d


def sha_stream(p):
    cmd = ["ffmpeg", "-loglevel", "error", "-i", p, "-f", "rawvideo", "-pix_fmt", "rgb48le", "-"]
    h = hashlib.sha256()
    with subprocess.Popen(cmd, stdout=subprocess.PIPE) as proc:
        while chunk := proc.stdout.read(65536):
            h.update(chunk)
        assert proc.wait() == 0
    return h.hexdigest()


def analyze(data, lat, phi, n):
    # East longitudes are centered on zero, pixel centers are half a pixel in.
    row = data[abs(lat - phi) < 0.86].astype("f") / 65535.0
    y = (convert(row) @ Y).mean(0)
    co = np.fft.rfft(y) / y.sum()
    peak = int(np.argmax(abs(co[1:25]))) + 1
    phase = np.angle(co[n] * np.exp(1j * n * np.pi * (1.0 - 1.0 / len(y))), deg=True)
    return {
        "peakOrder": peak,
        "normalizedAmplitude": float(2 * abs(co[n])),
        "phaseDeg": float(phase),
    }


def verify(out):
    if not __debug__:
        raise RuntimeError("Verification requires assertions. Run Python without -O.")
    result = {}
    outputs = json.loads((out / "outputs.json").read_text())
    expected = {f"master/{key}.png" for key in ("color", "optics")}
    expected.update(
        f"web/{tier}/{key}.jpg" for tier in settings["pack"] for key in ("color", "optics")
    )
    assert outputs.keys() == expected
    for rel, item in outputs.items():
        f = out / rel
        assert digest(f) == item["sha256"] and f.stat().st_size == item["bytes"]
        if rel.startswith("master/"):
            with f.open("rb") as stream:
                header = stream.read(26)
            assert header[24:26] == bytes([16, 2])
            assert sha_stream(f) == item["decodedLE"] == digest(out / f"work/{f.stem}.raw")
        if rel.startswith("web/"):
            w = settings["pack"][f.parent.name][f.stem][0]
            with Image.open(f) as im:
                assert im.size == (w, w // 2) and im.mode == "RGB"
    lat = 90 - (np.arange(W // 2) + 0.5) * 360 / W

    def raw(k):
        return np.memmap(out / f"work/{k}.raw", dtype="<u2", mode="r", shape=(W // 2, W, 3))

    color, optics = raw("color"), raw("optics")
    for tag, u in [("color", color), ("optics", optics)]:
        crop = u[:, ::8].astype("f") / 65535.0
        minimum, maximum = int(u.min()), int(u.max())
        seam = (u[:, 0].astype("f") - u[:, -1]) / 65535.0
        dx = (u[:, 1::8].astype("f") - u[:, ::8]) / 65535.0
        ratio = float(np.sqrt((seam**2).mean() / (dx**2).mean()))
        poles = float((u[[0, -1]].astype("f") / 65535.0).std(axis=1, dtype="d").max())
        m = crop.mean(axis=(0, 1), dtype="d")
        result[tag] = {
            "min16": minimum,
            "max16": maximum,
            "mean": m.tolist(),
            "seamRmsRatio": ratio,
            "poleStdMax": poles,
        }
        assert 0 < minimum <= maximum < 65535 and ratio < 1.6 and poles < 0.0001
        if tag == "optics":
            assert np.max(abs(m - 0.5)) < 0.01
    result["north"] = analyze(color, lat, 78.5, 6)
    result["south"] = analyze(color, lat, -63.2, 10)
    assert result["north"]["peakOrder"] == 6 and result["south"]["peakOrder"] == 10
    assert (
        abs(result["north"]["phaseDeg"] - 149) < 20 and abs(result["south"]["phaseDeg"] + 155) < 12
    )
    target = b2_profile(out, lat)
    rendered = convert(color[:, ::4].astype("f") / 65535.0).mean(1, dtype="d")
    keep = (lat <= 68) & (lat >= -69)
    delta = tone(rendered) - tone(target)
    result["profileCodes"] = err(tone(target[keep]), tone(rendered[keep]))
    assert result["profileCodes"]["rms"] < 0.75
    result["beltDifferences"] = {
        str(p): delta[abs(lat - p) < 0.25].mean(0).tolist()
        for p in [62, 48, 32, 18, 12, 0, -12, -18, -35, -63]
    }
    # Register OPAL against the final nonzonal material pattern, including the 180° reindex.
    # An accidental west-positive axis, a half-turn slip or a pole swap fails.
    yy = np.rint((np.arange(900) + 0.5) / 900 * (W // 2) - 0.5).astype(int)
    xx = np.rint((np.arange(1800) + 0.5) / 1800 * W - 0.5).astype(int)
    xx = (xx + W // 2) % W
    tested = convert(color[yy[:, None], xx].astype("f") / 65535.0) @ Y
    tested -= tested.mean(1, keepdims=True)
    expected = np.fromfile(out / "work/2025-residual.f32", "<f4").reshape(900, 1800, 3) @ Y
    with np.load(out / "masks/quality.npz") as masks:
        confidence = masks["confidence"]
    valid = confidence > 0.66

    def pearson(x):
        return float(np.corrcoef(tested[valid], x[valid])[0, 1])

    result["registration"] = {
        "matches": pearson(expected),
        "flipped": pearson(expected[:, ::-1]),
        "halfTurn": pearson(np.roll(expected, 900, axis=1)),
        "poleSwap": pearson(expected[::-1]),
    }
    assert result["registration"]["matches"] > 0.48
    assert max(abs(result["registration"][k]) for k in ["flipped", "halfTurn", "poleSwap"]) < 0.2
    assert not np.any(valid[416:478])
    # Joint packing error. This upper bound samples many more high latitudes and
    # subpixel details than ordinary focus views, without mipmaps or postprocessing.
    rng = np.random.default_rng(6331)
    y = rng.integers(0, W // 2, size=250_000)
    x = rng.integers(0, W, size=len(y))
    p = convert(color[y, x].astype("f") / 65535.0)
    o = optics[y, x].astype("f") / 65535.0
    for tier in settings["pack"]:
        folder = out / "web" / tier
        rec = result[tier] = {}
        c, f = [
            sample(np.array(Image.open(folder / (name + ".jpg"))), y, x, name)
            for name in ["color", "optics"]
        ]
        rec["bytes"] = sum(z.stat().st_size for z in folder.glob("*.jpg"))
        rec["rgba8WithMipsBytes"] = sum(
            4 * max(1, w >> i) * max(1, (w // 2) >> i)
            for w, q in settings["pack"][tier].values()
            for i in range(w.bit_length())
        )
        for label, mu, s in [("near", 1, 0.9), ("limb", 0.23, 0.6), ("lowSun", 0.72, 0.12)]:
            rec[label] = err(shade(c, f, mu, s), shade(p, o, mu, s))
    assert result["full"]["near"]["rms"] < 0.9 and result["full"]["lowSun"]["rms"] < 0.4
    (out / "checks.json").write_text(json.dumps(result, indent=2) + "\n")
    return result


def approved(out):
    """Check the encoded maps, decoded masters, recovery records, masks and measurements."""
    records = {}
    for line in Path(__file__).with_name("approved.sha256").read_text().splitlines():
        expected, name = line.split(maxsplit=1)
        path = out / name
        actual = digest(path) if path.is_file() else None
        records[name] = {"expected": expected, "actual": actual, "exact": actual == expected}
    return records


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("output", type=Path)

    parser.add_argument("--report", type=Path, help="Optional file for detailed checksum results")
    args = parser.parse_args()
    print(json.dumps(verify(args.output), indent=2))
    report = approved(args.output)
    if args.report:
        args.report.write_text(json.dumps(report, indent=2) + "\n")
    failed = [name for name, row in report.items() if not row["exact"]]
    print(f"{len(report) - len(failed)} of {len(report)} files match the approved v03 weather")
    if failed:
        raise SystemExit("Missing or different files\n" + "\n".join(failed))
