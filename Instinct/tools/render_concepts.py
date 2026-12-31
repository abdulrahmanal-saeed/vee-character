"""Concept stills for the Instinct sheets: the five ring states and the orb
before/after. Uses vee_rig for the states and Main Character's own orb file
(read-only, quoted here for the comparison) for the before/after.

    python3 "Instinct/tools/render_concepts.py"
"""
import math
import sys
from pathlib import Path

from PIL import Image, ImageDraw

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import vee_rig as V  # noqa: E402

ROOT = HERE.parent.parent
OUT = HERE.parent / "assets" / "concepts"

STATES = {
    "idle":      dict(lid=(0.0, 0.0), mouth="smile", ring_alpha=(0.85, 0.70)),
    "listening": dict(lid=(0.0, 0.0), mouth="flat", ring_alpha=(1.0, 0.45), ring_scale=1.02,
                      progress=200.0, tilt=-1.0),
    "thinking":  dict(lid=(0.12, 0.12), mouth="flat", ring_alpha=(0.75, 0.55),
                      ring_scale=0.90, progress=20.0, tilt=1.2),
    "speaking":  dict(lid=(0.0, 0.0), mouth="open", mouth_t=0.35, ring_alpha=(0.95, 0.80),
                      ring_scale=1.06),
    "executing": dict(lid=(0.24, 0.24), mouth="flat", ring_alpha=(0.90, 0.55),
                      progress=140.0, tilt=1.2),
}


def build_mark() -> None:
    """The small-size mark: Vee's screen and eyes only, drawn — not a photo."""
    from PIL import ImageFilter
    SS = 8
    px = 512
    canvas = Image.new("RGBA", (px * SS, px * SS), (0, 0, 0, 0))
    d = ImageDraw.Draw(canvas)
    inset = int(px * SS * 0.06)
    d.rounded_rectangle((inset, inset, px * SS - inset, px * SS - inset),
                        radius=int(px * SS * 0.27), fill=(32, 30, 54, 255))
    r = int(px * SS * 0.085)
    cy = px * SS // 2
    for cx in (px * SS // 2 - int(px * SS * 0.145), px * SS // 2 + int(px * SS * 0.145)):
        glow = Image.new("RGBA", canvas.size, (0, 0, 0, 0))
        ImageDraw.Draw(glow).ellipse((cx - r, cy - r * 1.25, cx + r, cy + r * 1.25),
                                     fill=(230, 228, 255, 255))
        canvas.alpha_composite(glow.filter(ImageFilter.GaussianBlur(r * 0.9)))
        ImageDraw.Draw(canvas).ellipse((cx - r, cy - r * 1.25, cx + r, cy + r * 1.25),
                                       fill=(236, 234, 255, 255))
    mark = canvas.resize((px, px), Image.LANCZOS)
    mark.save(OUT.parent / "derived" / "vee-mark.png")

    # monochrome status-bar mark: single ink, outline + eye dots, nothing filled
    mono = Image.new("RGBA", (px * 2, px * 2), (0, 0, 0, 0))
    d2 = ImageDraw.Draw(mono)
    inset = int(px * 2 * 0.08)
    d2.rounded_rectangle((inset, inset, px * 2 - inset, px * 2 - inset),
                         radius=int(px * 2 * 0.26), outline=(255, 255, 255, 255),
                         width=int(px * 2 * 0.055))
    r2 = int(px * 2 * 0.075)
    cy2 = px
    for cx2 in (px - int(px * 0.16), px + int(px * 0.16)):
        d2.ellipse((cx2 - r2, cy2 - r2 * 1.2, cx2 + r2, cy2 + r2 * 1.2),
                   fill=(255, 255, 255, 255))
    mono.resize((px, px), Image.LANCZOS).save(OUT.parent / "derived" / "vee-mark-mono.png")
    print("wrote vee-mark.png + vee-mark-mono.png")


def main() -> None:
    OUT.mkdir(parents=True, exist_ok=True)
    for name, kw in STATES.items():
        frame = V.compose(**kw).resize((V.W, V.H), Image.LANCZOS)
        frame.save(OUT / f"state-{name}.png")
        print("state", name)

    # before/after: Main Character's orb (quoted, source noted) vs the rebuilt one
    broken = Image.open(ROOT / "Main Character" / "assets" / "derived" / "vee-orb.png").convert("RGBA")
    fixed = Image.open(HERE.parent / "assets" / "derived" / "vee-orb-fixed.png").convert("RGBA")
    cell = 420
    pad = 26
    canvas = Image.new("RGBA", (cell * 2 + pad * 3, cell + pad * 2), (22, 20, 38, 255))
    for i, im in enumerate((broken, fixed)):
        thumb = im.resize((cell - 40, cell - 40), Image.LANCZOS)
        canvas.alpha_composite(thumb, (pad + i * (cell + pad) + 20, pad + 20))
    canvas.convert("RGB").save(OUT / "orb-before-after.png")
    print("wrote orb-before-after.png")
    build_mark()


if __name__ == "__main__":
    main()
