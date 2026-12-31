"""Size audit of every gesture: how big Vee's face is in each GIF.

Row 1: the 10 Main Character gestures cut with ONE fixed box (300 px) around each
       face centre -> shows the real size differences between them.
Row 2: the same gestures cut with their own anchor (1.5 x diameter) -> what the app shows.
Row 3: the 6 new Claude Duet gestures, fixed box -> all at diameter 200.

Reads (read-only) "Main Character/character.json" and its GIFs, and
"Claude Duet/claude-duet.json" for the new gestures.
Run from the repo root:  python "Claude Duet/tools/size_audit.py"   (needs Pillow)
"""
import json
from pathlib import Path
from PIL import Image, ImageDraw, ImageFont

ROOT = Path(__file__).resolve().parents[2]
MAIN = ROOT / "Main Character"
MINE = ROOT / "Claude Duet"
CELL = 200


def crop(gif, cx, cy, box, frame=10):
    im = Image.open(gif)
    im.seek(min(frame, im.n_frames - 1))
    im = im.convert("RGB")
    h = box / 2
    return im.crop((int(cx - h), int(cy - h), int(cx + h), int(cy + h))).resize((CELL, CELL), Image.LANCZOS)


def main():
    spec = json.loads((MAIN / "character.json").read_text(encoding="utf-8"))
    mine = json.loads((MINE / "claude-duet.json").read_text(encoding="utf-8"))
    old = [(k, v) for k, v in spec["poses"].items() if v.get("animated")]
    new = list(mine["poses"].items())
    cols = max(len(old), len(new))
    W, H = cols * CELL, 3 * (CELL + 28)
    sheet = Image.new("RGB", (W, H), "#ffffff")
    d = ImageDraw.Draw(sheet)
    try:
        font = ImageFont.load_default(size=15)
    except TypeError:
        font = ImageFont.load_default()

    def put(row, i, img, label):
        y = row * (CELL + 28)
        sheet.paste(img, (i * CELL, y))
        d.text((i * CELL + 8, y + CELL + 5), label, fill="#3b3366", font=font)

    for i, (name, p) in enumerate(old):
        gif = MAIN / "assets" / "gestures" / f"{name}.gif"
        put(0, i, crop(gif, p["cx"], p["cy"], 300), f"{name} d={p['diameter']}")
        put(1, i, crop(gif, p["cx"], p["cy"], p["diameter"] * 1.5), f"{name} normalised")
    for i, (name, p) in enumerate(new):
        gif = MINE / "assets" / "gestures" / f"{name}.gif"
        put(2, i, crop(gif, p["cx"], p["cy"], 300), f"{name} d={p['diameter']}")
    out = MINE / "concepts" / "07-size-audit.png"
    sheet.save(out, optimize=True)
    ds = [p["diameter"] for _, p in old]
    print(f"wrote {out.relative_to(ROOT)}  | main gestures diameter {min(ds)}..{max(ds)} "
          f"(spread {max(ds) / min(ds) - 1:.0%})")


if __name__ == "__main__":
    main()
