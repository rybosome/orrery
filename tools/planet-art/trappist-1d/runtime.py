"""Export d's north-up terrain maps for Orrery, with repeat-aware longitude filtering.

Example: python runtime.py maps web/4k 4096 --jpeg-normal --quality 93
The input maps do not include lighting. All settings are external to the renderer.
"""

import argparse
import hashlib
import json
import math
from pathlib import Path

import numpy as np
from PIL import Image

Image.MAX_IMAGE_PIXELS = 1024**3


def load(path, width):
    """Use Lanczos over the seam as well as the interior. Clamp at the poles."""
    with Image.open(path) as im:
        w, h = im.size
        if w != 2 * h or width > w:
            raise ValueError(f"Need a 2:1 {path} at least {width} pixels across")
        if w == width:
            return im.copy()
        size = (width, width // 2)
        # The left and right bands correspond to exact integer source/destination
        # pixel boundaries for power-of-two and other integer scale factors. The
        # box also permits fractional scale factors without moving the meridian.
        pad = math.ceil(4 * w / width)
        wider = Image.new(im.mode, (w + 2 * pad, h))
        wider.paste(im, (pad, 0))
        wider.paste(im.crop((w - pad, 0, w, h)), (0, 0))
        wider.paste(im.crop((0, 0, pad, h)), (pad + w, 0))
    return wider.resize(size, Image.Resampling.LANCZOS, box=(pad, 0, pad + w, h))


def unit(data):
    xyz = data.astype(np.float32) - 127.5
    return xyz / np.linalg.norm(xyz, axis=-1, keepdims=True)


def fingerprint(path):
    with path.open("rb") as f:
        return hashlib.file_digest(f, "sha256").hexdigest()


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("src", type=Path)
    parser.add_argument("dst", type=Path)
    parser.add_argument("width", type=int)
    parser.add_argument("--jpeg-normal", action="store_true")
    parser.add_argument("--quality", type=int, default=94)
    parser.add_argument("--normal-quality", type=int, default=97)
    parser.add_argument("--normal-scale", type=float, default=1.6)
    parser.add_argument("--roughness", type=float, default=1.0)
    parser.add_argument("--phase", type=float, default=44)
    args = parser.parse_args()
    w = args.width
    dst = args.dst
    if w < 32 or w % 2 or not 1 <= args.quality <= 100 or not 1 <= args.normal_quality <= 100:
        parser.error("Choose an even width ≥32 and JPEG qualities from 1 to 100")
    if not (0 <= args.roughness <= 1 and 0 <= args.phase <= 180 and 0 <= args.normal_scale < math.inf):
        parser.error("Check roughness, phase and normal scale")
    dst.mkdir(parents=True, exist_ok=True)
    for name in ("albedo.jpg", "albedo.png", "normal.jpg", "normal.png", "roughness.png", "material.json"):
        if (dst / name).exists():
            parser.error(f"Use a new destination for each export. Found {dst / name}")

    record = {
        "width": w,
        "height": w // 2,
        "normal_scale": args.normal_scale,
        "roughness": args.roughness,
        "phase": args.phase,
        "radius_km": 5026,
        "km_equator": 2 * math.pi * 5026 / w,
        "albedo_srgb": True,
        "tangent_frame": "OpenGL +east +north +out",
        "tint": "#ffffff",
        "scene_tint": "#c6e2ff",
        "scene_atlas_rotation_deg": 43.876,
        "scene_focus_longitude_deg": -46.124,
        "highDetail": True,
        "nightAlbedo": 0.04,
        "terminatorTwilight": 0.12,
        "quality": args.quality,
        "subsampling": "4:4:4",
    }
    albedo = load(args.src / "albedo.png", w)
    albedo.save(dst / "albedo.jpg", quality=args.quality, subsampling=0, optimize=True, progressive=True)
    with Image.open(dst / "albedo.jpg") as decoded:
        residual = np.asarray(albedo)[::3, ::3].astype(np.float32) - np.asarray(decoded)[::3, ::3].astype(
            np.float32
        )
    mse = float(np.mean(residual**2))
    record["albedo_error_abs_median_p95_p99"] = np.percentile(abs(residual), [50, 95, 99]).tolist()
    record["albedo_psnr_db"] = -10 * math.log10(mse / 255**2) if mse else None
    del albedo, residual

    # Linear roughness. Four code values per step keep the full dry rock range.
    rough = np.asarray(load(args.src / "roughness.png", w))
    if rough.ndim != 2:
        raise ValueError("Expected single-channel roughness")
    quantized = ((rough.astype("u2") + 2) // 4 * 4).clip(0, 255).astype("u1")
    Image.fromarray(quantized).save(dst / "roughness.png", compress_level=7)
    record["roughness_max_error"] = int(np.max(np.abs(quantized.astype("i2") - rough))) / 255
    del rough, quantized

    # Decode in the local tangent frame and renormalize each small row group.
    normal = np.array(load(args.src / "normal.png", w))
    for r in range(0, w // 2, 128):
        section = normal[r : r + 128]
        direction = unit(section)
        if direction[:, :, 2].min() < 0:
            direction[:, :, 2] = np.maximum(direction[:, :, 2], 1 / 255)
            direction /= np.linalg.norm(direction, axis=-1, keepdims=True)
        section[:] = np.clip(128 + 127.5 * direction, 0, 255).astype("u1")
    name = "normal.jpg" if args.jpeg_normal else "normal.png"
    if args.jpeg_normal:
        Image.fromarray(normal).save(dst / name, quality=args.normal_quality, subsampling=0, optimize=True)
        record["normal_quality"] = args.normal_quality
    else:
        Image.fromarray(normal).save(dst / name, compress_level=6)
    with Image.open(dst / name) as decoded:
        x = unit(normal[::3, ::3])
        y = unit(np.asarray(decoded)[::3, ::3])
    angle = np.rad2deg(np.arccos((x * y).sum(axis=2).clip(-1, 1)))
    files = [dst / "albedo.jpg", dst / name, dst / "roughness.png"]
    record.update(
        normal=name,
        normal_error_degrees_median_p95_p99=np.percentile(angle, [50, 95, 99]).tolist(),
        error_stride=3,
        bytes={p.name: p.stat().st_size for p in files},
        sha256={p.name: fingerprint(p) for p in files},
        source_sha256={k: fingerprint(args.src / k) for k in ("normal.png", "roughness.png", "albedo.png")},
        # TextureLoader uses RGBA8/sRGB8A8 and ordinary generated mipmaps for
        # these three HTML images, even the single-channel roughness file.
        gpu_estimate_mib_rgba8_with_mips=round(3 * 4 * w * (w // 2) * 4 / 3 / 2**20, 3),
    )
    (dst / "material.json").write_text(json.dumps(record, indent=2) + "\n")
    print(
        f"{w} px  {sum(record['bytes'].values()) / 1e6:.2f} MB  "
        f"albedo PSNR {record['albedo_psnr_db']} dB  "
        f"normal error median/p95/p99 {record['normal_error_degrees_median_p95_p99']}°"
    )


if __name__ == "__main__":
    main()
