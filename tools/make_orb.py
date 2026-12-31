"""Generate the transparent floating-orb cutout from assets/base/vee.png.

The silhouette is the front pose's shell circle plus the two silver earpieces,
mapped from the 1600x1600 source onto a 512x512 canvas. Requires Pillow.
"""
from pathlib import Path
from PIL import Image, ImageDraw

ROOT = Path(__file__).resolve().parent.parent
SRC = ROOT / "assets" / "base" / "vee.png"
OUT = ROOT / "assets" / "derived" / "vee-orb.png"

SIZE = 512
SCALE = 4  # supersampling for a smooth edge
REGION_X, REGION_Y, REGION = 304, 304, 992
CIRCLE = (800, 800, 427)  # cx, cy, r on the 1600 canvas
EARS = [(338, 606, 492, 994), (1108, 606, 1262, 994)]  # left, top, right, bottom


def main() -> None:
    source = Image.open(SRC).convert("RGB")
    factor = SIZE / REGION
    big = SIZE * SCALE
    k = factor / SCALE

    mask = Image.new("L", (big, big), 0)
    draw = ImageDraw.Draw(mask)
    cx, cy, r = CIRCLE
    draw.ellipse(
        ((cx - r - REGION_X) * k, (cy - r - REGION_Y) * k,
         (cx + r - REGION_X) * k, (cy + r - REGION_Y) * k),
        fill=255,
    )
    for left, top, right, bottom in EARS:
        draw.ellipse(
            ((left - REGION_X) * k, (top - REGION_Y) * k,
             (right - REGION_X) * k, (bottom - REGION_Y) * k),
            fill=255,
        )
    mask = mask.resize((SIZE, SIZE), Image.Resampling.LANCZOS)

    crop = source.resize(
        (SIZE, SIZE),
        Image.Resampling.LANCZOS,
        box=(REGION_X, REGION_Y, REGION_X + REGION, REGION_Y + REGION),
    )
    out = crop.convert("RGBA")
    out.putalpha(mask)
    OUT.parent.mkdir(parents=True, exist_ok=True)
    out.save(OUT)
    print(f"Wrote {OUT} ({OUT.stat().st_size} bytes)")


if __name__ == "__main__":
    main()
