"""Unretouched layouts for pixel inspection. Sources keep their color and orientation."""

from pathlib import Path

from PIL import Image, ImageDraw, ImageFont

Image.MAX_IMAGE_PIXELS = 1024**3


def face(size):
    for path in ["/System/Library/Fonts/HelveticaNeue.ttc", "DejaVuSans.ttf"]:
        try:
            return ImageFont.truetype(path, size)
        except OSError:
            pass
    return ImageFont.load_default(size=size)


def panel(out, items, cols=2, side=900, aspect=1, boxes=None):
    height = round(side / aspect)
    font = face(max(16, round(side * 0.037)))
    space = max(46, round(side * 0.087))
    margin = round(side * 0.032)
    w = cols * (side + margin) + margin
    rows = (len(items) + cols - 1) // cols
    h = (height + space) * rows + margin
    canvas = Image.new("RGB", (w, h), "black")
    draw = ImageDraw.Draw(canvas)
    for i, (f, caption) in enumerate(items):
        with Image.open(f) as im:
            picture = im.convert("RGB")
        if boxes:
            x0, y0, x1, y1 = boxes[i]
            picture = picture.crop(
                (x0 * picture.width, y0 * picture.height, x1 * picture.width, y1 * picture.height)
            )
        picture = picture.resize((side, height), Image.Resampling.LANCZOS)
        x = margin + (i % cols) * (side + margin)
        y = margin + (i // cols) * (height + space)
        canvas.paste(picture, (x, y))
        draw.text(
            (x + side / 2, y + height + space * 0.44), caption, font=font, fill="#d9d0c3", anchor="mm"
        )
    canvas.save(out)


if __name__ == "__main__":
    import sys

    v = Path(sys.argv[1])
    src = [v / "approved/A3-flooded-basin.png", v / "blender/matched.png"]
    boxes = [(0.368, 0.11, 0.844, 0.586), (0.445, 0.47, 0.92, 0.945), (0.194, 0.135, 0.504, 0.445)]
    panel(
        v / "regions.png",
        [(f, l) for b in boxes for f, l in zip(src, ["A3", "Cycles"])],
        2,
        525,
        boxes=[b for b in boxes for f in src],
    )
    panel(
        v / "study.png",
        [(src[0], "A3"), (src[1], "Blender"), (v / "orrery/matched.png", "Orrery")],
        3,
        760,
    )
