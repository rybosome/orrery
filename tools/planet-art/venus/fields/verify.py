"""Check master fields, storage, seam continuity and alignment without the runtime shader."""

import argparse
import hashlib
import json
import subprocess
from pathlib import Path

import numpy as np
from PIL import Image
from scipy.ndimage import map_coordinates

from observed import observed

HERE = Path(__file__).resolve().parent
REFERENCE = json.loads((HERE / "reference.json").read_text())


def rms(values):
    return float(np.sqrt(np.mean(np.square(values), dtype=np.float64)))


def seam_test(data):
    delta = rms(data[:, 0] - data[:, -1])
    nearby = rms(np.diff(data, axis=1))
    return delta / nearby


def coverage(weights):
    latitude = 90 - (np.arange(weights.shape[1]) + 0.5) * (180 / weights.shape[1])

    def fraction(mask):
        return float(
            np.average(mask.mean(axis=1), weights=np.cos(np.deg2rad(latitude)))
        )

    confidence, support, activity = weights
    assert confidence.min() > -0.0001 and confidence.max() < 1.0001
    assert (
        support.min() == 0
        and support.max() == 1
        and activity.min() == 0
        and activity.max() == 1
    )
    return {
        "confidenceAbove066": fraction(confidence > 0.66),
        "fullyReconstructed": fraction(support == 0),
        "mixed": fraction((support > 0) & (support < 1)),
        "fullyObservedSupport": fraction(support == 1),
    }


def grid_test(grid, texture):
    """Resample the packed map at a regular subset of the high-confidence input points."""
    _, green, _, _, _, _, confidence = observed(grid)
    row, col = np.where(confidence > 0.815)
    row, col = row[::11], col[::11]
    ref = green[row, col]
    y = (row + 0.5) * texture.shape[0] / 1440 - 0.5
    x = (col + 0.5) * texture.shape[1] / 2880 - 0.5

    def compare(r, c):
        b = map_coordinates(texture[:, :, 1], (r, c), order=1, mode="grid-wrap")
        return float(np.corrcoef(ref, b)[0, 1])

    matched = compare(y, x)
    controls = {
        "eastReversed": compare(y, -x - 1),
        "northReversed": compare(-y - 1, x),
        "halfTurn": compare(y, x + texture.shape[1] / 2),
    }
    assert matched > 0.99 and max(controls.values()) < matched - 0.1
    return {"samples": len(row), "correct": matched, **controls}


def check(root, grid, shipped=None):
    fields = np.load(root / "fields.npy", mmap_mode="r")
    weights = np.load(root / "weights.npy", mmap_mode="r")
    assert fields.shape == (2048, 4096, 6) and weights.shape == (3, 2048, 4096)
    assert np.isfinite(fields).all() and np.isfinite(weights).all()
    report = {"areaFractions": coverage(weights), "outputs": {}}
    exact = True
    for label, field, scale, bias in [
        ("weather", fields[:, :, :3], 1.6, 0.0),
        ("optics", fields[:, :, 3:], 1.25, 0.5),
    ]:
        assert (field.min() / scale + bias) >= 0 and (field.max() / scale + bias) <= 1
        for size, record in REFERENCE[label]["tiers"].items():
            name = record["file"]
            path = root / "web" / name
            with Image.open(path) as img:
                assert img.mode == "RGB" and img.size == (int(size), int(size) // 2)
                assert not set(img.info).intersection({"gamma", "srgb", "icc_profile"})
                image = np.asarray(img)
            decoded = subprocess.check_output(
                [
                    "ffmpeg",
                    "-v",
                    "error",
                    "-xerror",
                    "-i",
                    str(path),
                    "-pix_fmt",
                    "rgb24",
                    "-f",
                    "rawvideo",
                    "-",
                ]
            )
            assert decoded == image.tobytes()
            assert np.max(np.ptp(image[[0, -1]], axis=1)) == 0
            pixels = (image.astype(np.float32) / 255 - bias) * scale
            seam = seam_test(pixels)
            assert 0.1 < seam < 1.75
            controls = field
            if size == "512":
                controls = field.reshape(256, 8, 512, 8, 3).mean(
                    (1, 3), dtype=np.float64
                )
                controls[[0, -1]] = controls[[0, -1]].mean(axis=1, keepdims=True)
            elif label == "weather":
                report["registration"] = grid_test(grid, pixels)
            delta = pixels - controls
            error = float(abs(delta).max())
            assert error < scale / 510 + 0.00001
            byte_match = (
                hashlib.sha256(path.read_bytes()).hexdigest() == record["sha256"]
            )
            pixel_match = hashlib.sha256(decoded).hexdigest() == record["pixelSHA256"]
            if shipped:
                assert (shipped / name).read_bytes() == path.read_bytes()
            exact = exact and byte_match and pixel_match
            report["outputs"][name] = {
                "bytes": path.stat().st_size,
                "referenceBytes": byte_match,
                "referencePixels": pixel_match,
                "seamRmsRatio": seam,
                "rmsDecodedError": rms(delta),
                "maxDecodedError": error,
            }
    report["allExact"] = exact
    report["comparedToShipped"] = bool(shipped)
    return report


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("root", type=Path)
    parser.add_argument("grid", type=Path)
    parser.add_argument("--shipped", type=Path)
    args = parser.parse_args()
    report = check(args.root, args.grid, args.shipped)
    print(json.dumps(report, indent=2))
    if not report["allExact"]:
        raise SystemExit(
            "Reference hashes differ. Inspect the numerical checks and decoded pixels."
        )
