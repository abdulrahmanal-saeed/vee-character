"""Build a transparent Vee cutout from Main Character's still.

Why this exists: Main Character/assets/derived/vee-orb.png is empty (the mask in
tools/make_orb.py is drawn at 1/SCALE of the region scale, so the silhouette
lands as a ~27 px blob in the top-left corner). This script rebuilds the cutout
from Main Character/assets/base/vee.png without modifying that folder.

Pipeline
  1. key the near-white studio background (distance from white)
  2. drop everything below the sphere (the studio floor shadow lives there)
  3. drop small isolated blobs (bokeh dust in the original render)
  4. union with the exact silhouette from character.json (circle + earpieces),
     which also fills the specular highlights that step 1 keys out
  5. soft edge + premultiply-safe RGBA export

Run:  python3 "Instinct/tools/make_alpha.py"
"""
from pathlib import Path
from PIL import Image, ImageDraw, ImageFilter
import numpy as np

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent.parent                      # repo root
SRC = ROOT / "Main Character" / "assets" / "base" / "vee.png"
OUT_DIR = HERE.parent / "assets" / "derived"

CANVAS = 1600
CIRCLE = (800, 800, 427)
EARS = [(338, 606, 492, 994), (1108, 606, 1262, 994)]
CROP = (304, 304, 992)                          # same region as character.json
FLOOR_Y = 1310                                  # below the sphere: studio shadow
MIN_BLOB = 900                                  # px area at full res; kills bokeh dust


def components(mask: np.ndarray, scale: int = 4):
    """Tiny 4-connected labeller on a downscaled mask. Returns (keep_mask_full)."""
    small = mask[::scale, ::scale]
    h, w = small.shape
    seen = np.zeros_like(small, dtype=bool)
    keep = np.zeros_like(small, dtype=bool)
    ys, xs = np.nonzero(small)
    for y0, x0 in zip(ys, xs):
        if seen[y0, x0]:
            continue
        stack = [(y0, x0)]
        seen[y0, x0] = True
        blob = []
        while stack:
            y, x = stack.pop()
            blob.append((y, x))
            for dy in (-1, 0, 1):
                for dx in (-1, 0, 1):
                    ny, nx = y + dy, x + dx
                    if 0 <= ny < h and 0 <= nx < w and small[ny, nx] and not seen[ny, nx]:
                        seen[ny, nx] = True
                        stack.append((ny, nx))
        if len(blob) * scale * scale >= MIN_BLOB:
            for y, x in blob:
                keep[y, x] = True
    full = np.repeat(np.repeat(keep, scale, axis=0), scale, axis=1)
    out = np.zeros_like(mask)
    out[: full.shape[0], : full.shape[1]] = full
    return out


def silhouette() -> Image.Image:
    m = Image.new("L", (CANVAS, CANVAS), 0)
    d = ImageDraw.Draw(m)
    cx, cy, r = CIRCLE
    d.ellipse((cx - r, cy - r, cx + r, cy + r), fill=255)
    for left, top, right, bottom in EARS:
        d.ellipse((left, top, right, bottom), fill=255)
    return m


def main() -> None:
    rgb = Image.open(SRC).convert("RGB")
    assert rgb.size == (CANVAS, CANVAS), rgb.size
    a = np.asarray(rgb).astype(np.int16)
    dist = (255 - a).max(axis=2)                # 0 on pure white

    keyed = (dist >= 6)
    keyed[FLOOR_Y:] = False
    keyed = components(keyed)

    soft = np.clip((dist - 4) / 10.0, 0, 1)     # gentle ramp keeps the rings
    soft = np.where(keyed, soft, 0)
    key_img = Image.fromarray((soft * 255).astype(np.uint8)).filter(
        ImageFilter.GaussianBlur(0.8))

    alpha = np.maximum(np.asarray(key_img), np.asarray(silhouette()))
    alpha_img = Image.fromarray(alpha)

    out = rgb.convert("RGBA")
    out.putalpha(alpha_img)
    OUT_DIR.mkdir(parents=True, exist_ok=True)
    full = OUT_DIR / "vee-orb-fixed-1600.png"
    out.save(full)

    # Crop wide enough for the orbital rings (character.json's 992 px region
    # clips them) and square around the sphere centre.
    bb = alpha_img.getbbox()
    half = int(max(bb[2] - 800, 800 - bb[0], bb[3] - 800, 800 - bb[1]) * 1.04)
    orb = out.crop((800 - half, 800 - half, 800 + half, 800 + half)).resize(
        (512, 512), Image.LANCZOS)
    orb.save(OUT_DIR / "vee-orb-fixed.png")
    print("orb region", half * 2, "px -> 512")
    orb_path = OUT_DIR / "vee-orb-fixed.png"
    print("wrote", full.name, full.stat().st_size, "and", orb_path.name,
          orb_path.stat().st_size)
    print("alpha coverage %.1f%%" % (100 * (alpha > 8).mean()))


if __name__ == "__main__":
    main()
