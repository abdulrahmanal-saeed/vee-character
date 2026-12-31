"""Build every Open Code deliverable from the Vee Rig 2.0 sources.

Usage (from anywhere):
    python "Open Code/tools/build_all.py"            # everything
    python "Open Code/tools/build_all.py" gifs       # only the 6 new gesture GIFs
    python "Open Code/tools/build_all.py" gifs Charging Greeting
    python "Open Code/tools/build_all.py" layers
    python "Open Code/tools/build_all.py" concepts
    python "Open Code/tools/build_all.py" sheets

Outputs stay inside the "Open Code" folder:
    assets/gestures/*.gif + gestures.json
    assets/layers/layer_*.png          (640x360 stage layers for the app / preview)
    assets/sheets/*.png
    concepts/*.png, concepts/anatomy.svg|png
"""
from __future__ import annotations

import base64
import io
import json
import math
import os
import sys
import time
from pathlib import Path

from PIL import Image, ImageDraw, ImageFont

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent                      # "Open Code"
sys.path.insert(0, str(HERE))

import vee_rig as vr                     # noqa: E402
import vee_gestures as vg                # noqa: E402

ASSETS = ROOT / "assets"
GEST_DIR = ASSETS / "gestures"
LAYER_DIR = ASSETS / "layers"
SHEET_DIR = ASSETS / "sheets"
CONCEPTS = ROOT / "concepts"
PREVIEW = ROOT / "preview"
for d in (GEST_DIR, LAYER_DIR, SHEET_DIR, CONCEPTS, PREVIEW):
    d.mkdir(parents=True, exist_ok=True)

# fixed "wardrobe stage": every layer PNG shares this 640x360 frame + anchor
STAGE_W, STAGE_H, STAGE_SS = 640, 360, 2
STAGE = dict(cx=320.0, cy=188.0, R=97.0)
THEME_ORDER = ["lavender", "mint", "pink", "blue", "copper"]
INK = (36, 30, 72)


# --------------------------------------------------------------------------
# fonts / text helpers
# --------------------------------------------------------------------------
def font(size, bold=False):
    candidates = [
        r"C:\Windows\Fonts\segoeuib.ttf" if bold else r"C:\Windows\Fonts\segoeui.ttf",
        r"C:\Windows\Fonts\arialbd.ttf" if bold else r"C:\Windows\Fonts\arial.ttf",
        "/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf" if bold else "/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf",
    ]
    for p in candidates:
        if os.path.exists(p):
            try:
                return ImageFont.truetype(p, size)
            except Exception:
                pass
    return ImageFont.load_default()


def draw_pill(draw: ImageDraw.ImageDraw, xy, text, fnt, fg=(36, 30, 72), bg=(255, 255, 255, 225), pad=(14, 8)):
    x, y = xy
    box = draw.textbbox((0, 0), text, font=fnt)
    tw, th = box[2] - box[0], box[3] - box[1]
    w, h = tw + pad[0] * 2, th + pad[1] * 2 + 2
    draw.rounded_rectangle([x, y, x + w, y + h], radius=h // 2, fill=bg)
    draw.text((x + pad[0], y + pad[1] - box[1] + 1), text, font=fnt, fill=fg)
    return w, h


def header_bar(width, height, title, subtitle=None, bg=(255, 255, 255), fg=INK):
    im = Image.new("RGB", (width, height), bg)
    d = ImageDraw.Draw(im)
    d.text((36, 20), title, font=font(30, True), fill=fg)
    if subtitle:
        d.text((36, 58), subtitle, font=font(15), fill=(110, 102, 140))
    d.line([(36, height - 12), (width - 36, height - 12)], fill=(226, 221, 240), width=2)
    return im


# --------------------------------------------------------------------------
# 1) gesture GIFs
# --------------------------------------------------------------------------
def export_gif(gid: str, S: int = 2, out_dir: Path = GEST_DIR):
    g = vg.GESTURE_BY_ID[gid]
    t0 = time.time()
    frames = []
    for k in range(vg.FRAMES):
        look = vg.frame_look(gid, k)
        frames.append(vr.render_frame(look, vg.W, vg.H, S=S).to_image())
    # one shared adaptive palette for all 30 frames (stable colours, small files)
    picks = [frames[i] for i in (0, 5, 10, 15, 20, 25)]
    mont = Image.new("RGB", (vg.W * 3, vg.H * 2))
    for i, im in enumerate(picks):
        mont.paste(im, ((i % 3) * vg.W, (i // 3) * vg.H))
    pal = mont.quantize(colors=256, method=Image.Quantize.MEDIANCUT, dither=Image.Dither.FLOYDSTEINBERG)
    qframes = [f.quantize(palette=pal, dither=Image.Dither.FLOYDSTEINBERG) for f in frames]
    out = out_dir / g["file"]
    qframes[0].save(out, save_all=True, append_images=qframes[1:], duration=vg.DURATION_MS,
                    loop=0, disposal=1, optimize=True)
    print(f"  GIF {out.name}: {vg.FRAMES} frames, {out.stat().st_size / 1024:.0f} KB, {time.time() - t0:.1f}s")
    return frames


def build_gestures(ids=None):
    ids = ids or [g["id"] for g in vg.GESTURES]
    print("Building gestures:", ", ".join(ids))
    all_frames = {}
    for gid in ids:
        all_frames[gid] = export_gif(gid)
    write_gestures_json()
    return all_frames


def write_gestures_json():
    data = {
        "pack": "Vee Everyday",
        "author_folder": "Open Code",
        "version": "1.0",
        "format": {"width": 640, "height": 360, "frames": 30, "frame_duration_ms": 100,
                   "duration_ms": 3000, "loop": True},
        "face_anchor_note": "cx, cy and diameter are in 640x360 frame pixels; the app crops around this circle so Vee keeps one on-screen size.",
        "gestures": [
            {
                "id": g["id"], "title_ar": g["title_ar"], "file": g["file"], "role_ar": g["role"],
                "description_ar": g["desc_ar"], "trigger_suggestion": g["trigger"], "mood": g["mood"],
                "pose": {"cx": g["anchor"]["cx"], "cy": g["anchor"]["cy"], "diameter": g["anchor"]["diameter"],
                         "source_height": 360, "animated": True},
            }
            for g in vg.GESTURES
        ],
    }
    (GEST_DIR / "gestures.json").write_text(json.dumps(data, ensure_ascii=False, indent=2), encoding="utf-8")


# --------------------------------------------------------------------------
# 2) stage layers (wardrobe studio)
# --------------------------------------------------------------------------
def stage_look(**kw):
    base = dict(cx=STAGE["cx"], cy=STAGE["cy"], R=STAGE["R"])
    base.update(kw)
    return vr.Look(**base)


def export_layer(name, look, transparent=False, only=None):
    im = vr.render_frame(look, STAGE_W, STAGE_H, S=STAGE_SS, transparent=transparent, only=only).to_image()
    out = LAYER_DIR / name
    im.save(out, optimize=True)
    print(f"  layer {name} ({im.mode}, {im.size[0]}x{im.size[1]}, {out.stat().st_size / 1024:.0f} KB)")


def build_layers():
    print("Building stage layers...")
    for theme in THEME_ORDER:
        export_layer(f"layer_base_{theme}.png", stage_look(theme=theme))
        export_layer(f"layer_party_{theme}.png",
                     stage_look(theme=theme, face=vr.Face(eyes="happy", mouth="grin", blush=0.6)))
    # accessories (transparent overlays, aligned to the same stage)
    export_layer("layer_cap.png", stage_look(accessories=["cap"]), transparent=True, only="overlay")
    export_layer("layer_shades.png", stage_look(accessories=["shades"]), transparent=True, only="overlay")
    export_layer("layer_scarf.png", stage_look(accessories=["scarf"], fx={"scarf_wave": 0.0}), transparent=True, only="overlay")
    export_layer("layer_sleepmask.png", stage_look(accessories=["sleepmask"], face=vr.Face(mouth="smile")), transparent=True, only="overlay")
    export_layer("layer_partyhat.png", stage_look(accessories=["partyhat"], face=vr.Face(eyes="happy", mouth="grin", blush=0.6)), transparent=True, only="overlay")
    export_layer("layer_pins.png", stage_look(accessories=["pins"], fx={"pins": ["star", "heart"]}), transparent=True, only="overlay")
    export_layer("layer_confetti.png", stage_look(fx={"confetti": True, "phase": 0.35}), transparent=True, only="overlay")
    # transparent Vee for the anatomy diagram
    export_layer("vee_stage_clear.png", stage_look(cx=320.0, cy=180.0, R=96.0), transparent=True)


# --------------------------------------------------------------------------
# 3) concepts
# --------------------------------------------------------------------------
def build_concept_hero():
    print("  concept 1: refined hero still (1600x1600)")
    look = vr.Look(cx=400.0, cy=398.0, R=213.5, bg_white=True, face=vr.Face(), rings=vr.Rings(spin=0.35))
    # 800 logical px at S=2 = the full 1600x1600 canvas (kept super-sampled, not downscaled)
    im = vr.render_frame(look, 800, 800, S=2).to_image(supersample=False)
    im.save(CONCEPTS / "concept-01-vee-refined.png", optimize=True)
    print("     ->", im.size, im.mode)


def build_concept_orb():
    print("  concept 2: fixed transparent orb (512x512 RGBA)")
    look = vr.Look(cx=256.0, cy=256.0, R=220.4, shadow=0.0, background=False, rings=vr.Rings(spin=0.35))
    im = vr.render_frame(look, 512, 512, S=2, transparent=True).to_image()
    im.save(CONCEPTS / "concept-02-vee-orb-fixed.png", optimize=True)


FACE_CELLS = [
    ("Neutral", vr.Face()),
    ("Happy", vr.Face(eyes="happy", mouth="smile", mouth_w=1.2, blush=0.3)),
    ("Laugh", vr.Face(eyes="happy", mouth="grin", mouth_open=0.92, blush=0.5)),
    ("Calm / charging", vr.Face(eyes="calm", mouth="smile", mouth_w=0.94, blush=0.22)),
    ("Wink", vr.Face(eyes="wink", mouth="smile", mouth_w=1.16, blush=0.3)),
    ("Grateful", vr.Face(eyes="heart", mouth="smile", mouth_w=0.9, blush=0.78)),
    ("Curious", vr.Face(eyes="oval", brow_l="raised", brow_r="raised", mouth="open", mouth_w=0.9, mouth_open=0.9)),
    ("Thinking", vr.Face(eyes="oval", eye_open=0.88, look_x=-0.45, look_y=-0.55, brow_l="raised", brow_r="low", mouth="flat", mouth_w=0.72, mouth_dy=-0.03)),
    ("Confused", vr.Face(eyes="oval", look_x=0.3, brow_l="worry", brow_r="worry", mouth="wave", mouth_w=0.9)),
    ("Surprised", vr.Face(eyes="oval", eye_open=1.18, look_y=-0.05, brow_l="raised", brow_r="raised", brow_dy=-0.03, mouth="open", mouth_open=1.05)),
    ("Scanning", vr.Face(eyes="oval", eye_open=0.86, look_y=0.3, mouth="smile", mouth_w=0.76, scan_y=0.35)),
    ("Muted", vr.Face(eyes="oval", eye_open=0.54, look_x=0.25, brow_l="low", brow_r="low", mouth="flat", mouth_w=0.92)),
]


def build_concept_face():
    print("  concept 3: face grammar sheet (12 expressions)")
    cols, rows = 4, 3
    cw, ch = 400, 250
    bar = 86
    sheet = header_bar(cols * cw, bar, "Vee 2.0 — Face Grammar",
                       "12 expressions from one rig: eyes x brows x mouth x blush x scan-line  (Open Code)")
    sheet = sheet.convert("RGB")
    sheet_full = Image.new("RGB", (cols * cw, bar + rows * ch), (255, 255, 255))
    sheet_full.paste(sheet, (0, 0))
    d = ImageDraw.Draw(sheet_full)
    fnt = font(16, True)
    for i, (label, face) in enumerate(FACE_CELLS):
        cx = (i % cols) * cw + cw / 2
        cy = bar + (i // cols) * ch + 112
        look = vr.Look(cx=cx, cy=cy, R=74.0, face=face, rings=vr.Rings(scale=0.96))
        im = vr.render_frame(look, cols * cw, bar + rows * ch, S=2).to_image()
        # paste only the cell region
        x0, y0 = (i % cols) * cw, bar + (i // cols) * ch
        sheet_full.paste(im.crop((x0, y0, x0 + cw, y0 + ch)), (x0, y0))
        draw_pill(d, (x0 + 12, y0 + 10), label, fnt)
    d.rectangle([0, 0, cols * cw - 1, bar + rows * ch - 1], outline=(232, 227, 244), width=2)
    for c in range(1, cols):
        d.line([(c * cw, bar), (c * cw, bar + rows * ch)], fill=(236, 232, 246), width=1)
    for r in range(1, rows):
        d.line([(0, bar + r * ch), (cols * cw, bar + r * ch)], fill=(236, 232, 246), width=1)
    sheet_full.save(CONCEPTS / "concept-03-face-grammar.png", optimize=True)


WARDROBE_CELLS = [
    ("01  Vee Cap", "theme-aware cap perched between the ears", dict(accessories=["cap"])),
    ("02  Vee Shades", "round sunglasses pushed up on the forehead", dict(accessories=["shades"])),
    ("03  Vee Scarf", "cream knit scarf + fluttering tail + knot", dict(accessories=["scarf"])),
    ("04  Vee Sleep Mask", "silk night mask over the eyes, smile peeking", dict(accessories=["sleepmask"], face=vr.Face(mouth="smile"))),
    ("05  Vee Party Hat", "striped cone + pompom + confetti burst", dict(accessories=["partyhat"], face=vr.Face(eyes="happy", mouth="grin", blush=0.6), fx={"confetti": True, "phase": 0.35})),
    ("06  Vee Pins", "collectible enamel pins on the chin shell", dict(accessories=["pins"], fx={"pins": ["star", "heart"]})),
]


def build_concept_wardrobe():
    print("  concept 4: wardrobe sheet (6 accessories)")
    cols, rows = 3, 2
    cw, ch = 640, 360
    bar = 86
    full = Image.new("RGB", (cols * cw, bar + rows * ch), (255, 255, 255))
    full.paste(header_bar(cols * cw, bar, "Vee 2.0 — Wardrobe",
                          "Six optional layers on one fixed stage (640x360, ball centre 320/188, R = 97)  -  Open Code"), (0, 0))
    d = ImageDraw.Draw(full)
    fnt = font(18, True)
    for i, (title, sub, kw) in enumerate(WARDROBE_CELLS):
        x0, y0 = (i % cols) * cw, bar + (i // cols) * ch
        look = vr.Look(cx=320.0, cy=188.0, R=97.0, **kw)
        im = vr.render_frame(look, cw, ch, S=2).to_image()
        full.paste(im, (x0, y0))
        draw_pill(d, (x0 + 14, y0 + 12), title, fnt)
        box = d.textbbox((0, 0), sub, font=font(14))
        d.rounded_rectangle([x0 + 14, y0 + ch - 42, x0 + 14 + (box[2] - box[0]) + 26, y0 + ch - 12], radius=15, fill=(255, 255, 255, 220))
        d.text((x0 + 27, y0 + ch - 37), sub, font=font(14), fill=(96, 88, 128))
    for c in range(1, cols):
        d.line([(c * cw, bar), (c * cw, bar + rows * ch)], fill=(236, 232, 246), width=2)
    d.line([(0, bar + ch), (cols * cw, bar + ch)], fill=(236, 232, 246), width=2)
    full.save(CONCEPTS / "concept-04-wardrobe.png", optimize=True)


PIN_CELLS = [
    ("star", "Star", "First launch / first hello"),
    ("bolt", "Bolt", "Charging streak (3 nights in a row)"),
    ("flame", "Flame", "7-day streak"),
    ("shield", "Shield", "Privacy check used"),
    ("moon", "Moon", "Night-owl session after midnight"),
    ("heart", "Heart", "10 thank-you moments"),
    ("leaf", "Leaf", "A week of mindful breaks"),
    ("mic", "Mic", "First voice command"),
]


def build_concept_pins():
    print("  concept 5: pins collection sheet (8 enamel pins)")
    cols, rows = 4, 2
    cw, ch = 400, 286
    bar = 86
    full = Image.new("RGB", (cols * cw, bar + rows * ch), (247, 245, 251))
    full.paste(header_bar(cols * cw, bar, "Vee Pins — collectible enamel badges",
                          "Unlockable moments, worn on two fixed chin-shell slots  -  Open Code"), (0, 0))
    d = ImageDraw.Draw(full)
    for i, (kind, name, hint) in enumerate(PIN_CELLS):
        x0, y0 = (i % cols) * cw, bar + (i // cols) * ch
        # cell background: soft card
        d.rounded_rectangle([x0 + 12, y0 + 12, x0 + cw - 12, y0 + ch - 12], radius=22, fill=(255, 255, 255), outline=(233, 228, 246), width=2)
        c = vr.Canvas(cw, ch, 2, bg=(1.0, 1.0, 1.0))
        # make the cell transparent-friendly: fill with card white
        g = vr.Geom(cx=cw / 2, cy=y0 * 0 + 118, R=100.0, S=2)
        vr._draw_pin(c, g, 0.0, 0.0, 0.80, kind)
        im = c.to_image()
        # paste RGBA card content (crop margins) onto full at cell origin
        full.paste(im, (x0, y0))
        f = font(19, True)
        b = d.textbbox((0, 0), name, font=f)
        d.text((x0 + cw / 2 - (b[2] - b[0]) / 2, y0 + 205), name, font=f, fill=INK)
        f2 = font(13)
        b2 = d.textbbox((0, 0), hint, font=f2)
        d.text((x0 + cw / 2 - (b2[2] - b2[0]) / 2, y0 + 236), hint, font=f2, fill=(112, 104, 142))
    full.save(CONCEPTS / "concept-05-pins.png", optimize=True)


# --------------------------------------------------------------------------
# 4) anatomy diagram (SVG + PNG via Edge headless when available)
# --------------------------------------------------------------------------
def build_anatomy():
    print("  concept 6: anatomy + anchor diagram (SVG)")
    # transparent Vee still (720x720 logical) embedded as base64
    look = vr.Look(cx=360.0, cy=384.0, R=150.0, shadow=0.0, rings=vr.Rings(spin=0.35))
    look.background = False
    im = vr.render_frame(look, 720, 720, S=2, transparent=True).to_image()
    buf = io.BytesIO()
    im.save(buf, format="PNG", optimize=True)
    b64 = base64.b64encode(buf.getvalue()).decode("ascii")

    # diagram space: image occupies x 40..760, y 60..780 (720x720); Vee centre = (40+360, 60+384) = (400, 444), R = 150
    CX, CY, R = 400.0, 444.0, 150.0
    P = lambda u, v: (CX + u * R, CY + v * R)

    def marker(n, u, v, color="#5B49A8", ox=0.0, oy=0.0):
        x, y = P(u, v)
        return (f'<g><circle cx="{x + ox:.1f}" cy="{y + oy:.1f}" r="13" fill="{color}" stroke="#fff" stroke-width="2.5"/>'
                f'<text x="{x + ox:.1f}" y="{y + oy + 5:.1f}" text-anchor="middle" font-size="14" font-weight="700" fill="#fff">{n}</text></g>')

    # dimension helpers
    def hdim(u0, u1, v, label, color="#5B49A8"):
        (x0, y0), (x1, y1) = P(u0, v), P(u1, v)
        return (f'<line x1="{x0:.1f}" y1="{y0:.1f}" x2="{x1:.1f}" y2="{y1:.1f}" stroke="{color}" stroke-width="2" marker-start="url(#arr)" marker-end="url(#arr)"/>'
                f'<text x="{(x0 + x1) / 2:.1f}" y="{y0 - 8:.1f}" text-anchor="middle" font-size="15" font-weight="700" fill="{color}" direction="rtl">{label}</text>')

    # screen superellipse path (a=0.81, b=0.596 → bezel outer), drawn as polyline
    def super_path(a, b, n=3.05, steps=120):
        pts = []
        for i in range(steps + 1):
            t = 2 * math.pi * i / steps
            ct, st = math.cos(t), math.sin(t)
            u = a * (abs(ct) ** (2 / n)) * (1 if ct >= 0 else -1)
            v = b * (abs(st) ** (2 / n)) * (1 if st >= 0 else -1)
            x, y = P(u, v + 0.005)
            pts.append(f"{x:.1f},{y:.1f}")
        return " ".join(pts)

    svg = f'''<svg xmlns="http://www.w3.org/2000/svg" width="1160" height="860" viewBox="0 0 1160 860" font-family="Segoe UI, Tahoma, Arial, sans-serif">
  <defs>
    <marker id="arr" markerWidth="8" markerHeight="8" refX="4" refY="4" orient="auto">
      <path d="M0,0 L8,4 L0,8 z" fill="#5B49A8"/>
    </marker>
    <linearGradient id="bg" x1="0" y1="0" x2="0" y2="1">
      <stop offset="0" stop-color="#fbfaff"/><stop offset="1" stop-color="#f1eefb"/>
    </linearGradient>
  </defs>
  <rect width="1160" height="860" fill="url(#bg)"/>
  <text x="1120" y="46" text-anchor="start" font-size="26" font-weight="800" fill="#241a4d" direction="rtl">تشريح Vee 2.0 — الشبكة والمراسي</text>
  <text x="1120" y="72" text-anchor="start" font-size="14.5" fill="#6b6390" direction="rtl">كل الأرقام بوحدة R (نصف قطر الكرة). مركز الكرة = (0, 0). على إطار 640×360: R ≈ 98 بكسل.</text>

  <image href="data:image/png;base64,{b64}" x="40" y="60" width="720" height="720"/>

  <!-- ball circle -->
  <circle cx="{CX}" cy="{CY}" r="{R}" fill="none" stroke="#5B49A8" stroke-width="2.5" stroke-dasharray="8 6"/>
  <line x1="{CX}" y1="{CY}" x2="{CX + R * 0.71:.1f}" y2="{CY - R * 0.71:.1f}" stroke="#5B49A8" stroke-width="2.5"/>
  <circle cx="{CX}" cy="{CY}" r="4" fill="#5B49A8"/>
  <text x="{CX + R * 0.36 + 8:.1f}" y="{CY - R * 0.36 - 8:.1f}" font-size="16" font-weight="800" fill="#5B49A8">R = 1.00</text>

  <!-- screen superellipse (bezel outer) -->
  <polygon points="{super_path(0.806, 0.587)}" fill="none" stroke="#E0559A" stroke-width="2.5" stroke-dasharray="7 5"/>

  <!-- eyes -->
  <ellipse cx="{P(-0.385, -0.07)[0]:.1f}" cy="{P(-0.385, -0.07)[1]:.1f}" rx="{0.137 * R:.1f}" ry="{0.152 * R:.1f}" fill="none" stroke="#19A98A" stroke-width="2.5"/>
  <ellipse cx="{P(0.385, -0.07)[0]:.1f}" cy="{P(0.385, -0.07)[1]:.1f}" rx="{0.137 * R:.1f}" ry="{0.152 * R:.1f}" fill="none" stroke="#19A98A" stroke-width="2.5"/>
  <line x1="{P(-0.385, -0.07)[0]:.1f}" y1="{CY}" x2="{P(0.385, -0.07)[0]:.1f}" y2="{CY}" stroke="#19A98A" stroke-width="1.6" stroke-dasharray="4 4"/>

  <!-- mouth -->
  <ellipse cx="{P(0, 0.205)[0]:.1f}" cy="{P(0, 0.205)[1]:.1f}" rx="{0.152 * R:.1f}" ry="{0.060 * R:.1f}" fill="none" stroke="#E58A1F" stroke-width="2.2" stroke-dasharray="4 3"/>

  <!-- ears -->
  <ellipse cx="{P(-0.895, 0)[0]:.1f}" cy="{CY}" rx="{0.195 * R:.1f}" ry="{0.455 * R:.1f}" fill="none" stroke="#3F7BD8" stroke-width="2.5" stroke-dasharray="6 4"/>
  <ellipse cx="{P(0.895, 0)[0]:.1f}" cy="{CY}" rx="{0.195 * R:.1f}" ry="{0.455 * R:.1f}" fill="none" stroke="#3F7BD8" stroke-width="2.5" stroke-dasharray="6 4"/>

  <!-- rings -->
  <ellipse cx="{CX}" cy="{P(0, 0.170)[1]:.1f}" rx="{1.255 * R:.1f}" ry="{0.300 * R:.1f}" fill="none" stroke="#8A7BE0" stroke-width="2" transform="rotate(-17 {CX} {P(0, 0.170)[1]:.1f})"/>
  <ellipse cx="{CX}" cy="{P(0, 0.235)[1]:.1f}" rx="{1.140 * R:.1f}" ry="{0.360 * R:.1f}" fill="none" stroke="#8A7BE0" stroke-width="2" transform="rotate(24 {CX} {P(0, 0.235)[1]:.1f})"/>

  <!-- accessory zones -->
  <rect x="{P(-0.56, -1.24)[0]:.1f}" y="{P(0, -1.24)[1]:.1f}" width="{1.12 * R:.1f}" height="{0.64 * R:.1f}" rx="18" fill="rgba(255,184,77,.16)" stroke="#E0962B" stroke-width="2" stroke-dasharray="5 5"/>
  <rect x="{P(-0.72, 0.60)[0]:.1f}" y="{P(0, 0.60)[1]:.1f}" width="{1.44 * R:.1f}" height="{0.36 * R:.1f}" rx="16" fill="rgba(47,176,140,.14)" stroke="#1E9C7A" stroke-width="2" stroke-dasharray="5 5"/>
  <rect x="{P(-0.70, -0.47)[0]:.1f}" y="{P(0, -0.47)[1]:.1f}" width="{1.40 * R:.1f}" height="{0.57 * R:.1f}" rx="26" fill="rgba(76,111,223,.13)" stroke="#4C6FDF" stroke-width="2" stroke-dasharray="5 5"/>
  <circle cx="{P(0.405, 0.690)[0]:.1f}" cy="{P(0.405, 0.690)[1]:.1f}" r="{0.082 * R:.1f}" fill="rgba(240,80,140,.18)" stroke="#E0559A" stroke-width="2"/>
  <circle cx="{P(0.225, 0.800)[0]:.1f}" cy="{P(0.225, 0.800)[1]:.1f}" r="{0.072 * R:.1f}" fill="rgba(240,80,140,.18)" stroke="#E0559A" stroke-width="2"/>

  <!-- numbered markers -->
  {marker(1, 0.30, -0.46, "#E0559A", 0, 0)}
  {marker(2, -0.385, -0.07 - 0.0, "#19A98A", -0.56 * R, -0.62 * R)}
  {marker(3, 0.0, 0.205, "#E58A1F", 0.42 * R, 0.50 * R)}
  {marker(4, 0.895, -0.30, "#3F7BD8", 0.30 * R, -0.22 * R)}
  {marker(5, 1.25, -0.30, "#8A7BE0", 0.32 * R, -0.30 * R)}
  {marker(6, -0.45, -1.02, "#E0962B", 0, -0.30 * R)}
  {marker(7, -0.46, 0.80, "#1E9C7A", -0.33 * R, 0.26 * R)}
  {marker(8, 0.58, -0.20, "#4C6FDF", 0.22 * R, -0.20 * R)}
  {marker(9, 0.405, 0.690, "#E0559A", 0.30 * R, 0.26 * R)}

  <!-- legend -->
  <g font-size="15.5" fill="#2b2350" direction="rtl">
    <rect x="782" y="104" width="346" height="718" rx="24" fill="#ffffff" stroke="#e6e1f4" stroke-width="2"/>
    <text x="1104" y="142" text-anchor="start" font-size="19" font-weight="800" fill="#241a4d">طبقات الريج والمراسي</text>
    <g font-size="14.5">
      <text x="1104" y="186" text-anchor="start"><tspan fill="#E0559A" font-weight="800">1</tspan>  شاشة الوجه: 1.55R × 1.12R (a=0.775، b=0.560، n=3.05)</text>
      <text x="1104" y="220" text-anchor="start"><tspan fill="#19A98A" font-weight="800">2</tspan>  العينان: المركز (±0.385، −0.07)، الحجم 0.280R × 0.310R</text>
      <text x="1104" y="254" text-anchor="start"><tspan fill="#E58A1F" font-weight="800">3</tspan>  الفم: المركز (0، +0.205)، العرض 0.30R، الارتفاع 0.115R</text>
      <text x="1104" y="288" text-anchor="start"><tspan fill="#3F7BD8" font-weight="800">4</tspan>  الأذنان: المركز (±0.895، 0)، 0.39R × 0.91R (خلف القشرة)</text>
      <text x="1104" y="322" text-anchor="start"><tspan fill="#8A7BE0" font-weight="800">5</tspan>  المدار A: rx 1.255R، ry 0.300R، ميل −17°، إزاحة +0.17R</text>
      <text x="1104" y="352" text-anchor="start">     المدار B: rx 1.140R، ry 0.360R، ميل +24°، إزاحة +0.235R</text>
      <text x="1104" y="386" text-anchor="start"><tspan fill="#E0962B" font-weight="800">6</tspan>  منطقة الكاب/النظارة/قبعة الحفلة: v من −0.60 إلى −1.25</text>
      <text x="1104" y="420" text-anchor="start"><tspan fill="#1E9C7A" font-weight="800">7</tspan>  السكارف: حزام على v ≈ +0.60…+0.94 وذيل بينزل لـ +1.50</text>
      <text x="1104" y="454" text-anchor="start"><tspan fill="#4C6FDF" font-weight="800">8</tspan>  قناع النوم: يغطي العينين v ≈ −0.47…+0.10 والفم ظاهر</text>
      <text x="1104" y="488" text-anchor="start"><tspan fill="#E0559A" font-weight="800">9</tspan>  فتحات البِنّات: (0.405، 0.690) و (0.225، 0.800)</text>
    </g>
    <line x1="806" y1="514" x2="1104" y2="514" stroke="#e6e1f4" stroke-width="2"/>
    <text x="1104" y="548" text-anchor="start" font-size="17" font-weight="800" fill="#241a4d">ترتيب الرسم (من تحت لفوق)</text>
    <g font-size="14.5">
      <text x="1104" y="580" text-anchor="start">خلفية → ظل الأرض → نصف المدار الخلفي → الأذنان</text>
      <text x="1104" y="610" text-anchor="start">→ القشرة → الشاشة + الوجه + التوهج → الإكسسوارات</text>
      <text x="1104" y="640" text-anchor="start">→ نصف المدار الأمامي → المؤثرات (شرارات/قلوب/كونفيتي)</text>
    </g>
    <line x1="806" y1="664" x2="1104" y2="664" stroke="#e6e1f4" stroke-width="2"/>
    <text x="1104" y="698" text-anchor="start" font-size="14.5">الشاشة، العينان، الفم، الأذنان، والحلقة = هوية ثابتة.</text>
    <text x="1104" y="724" text-anchor="start" font-size="14.5">أي إكسسوار لازم يسيب الشاشة والأذنين والحلقة ظاهرين</text>
    <text x="1104" y="750" text-anchor="start" font-size="14.5">(ما عدا قناع النوم في وضع النوم فقط).</text>
    <text x="1104" y="794" text-anchor="start" font-size="13" fill="#7a729c">Open Code  ·  Vee Modular 1.0</text>
  </g>
</svg>'''
    (CONCEPTS / "anatomy.svg").write_text(svg, encoding="utf-8")
    print("  wrote concepts/anatomy.svg")


def render_svg_with_edge():
    """Rasterise anatomy.svg -> anatomy.png using Edge headless (if installed)."""
    import subprocess
    edge = None
    for p in (r"C:\Program Files (x86)\Microsoft\Edge\Application\msedge.exe",
              r"C:\Program Files\Microsoft\Edge\Application\msedge.exe",
              r"C:\Program Files\Google\Chrome\Application\chrome.exe"):
        if os.path.exists(p):
            edge = p
            break
    if edge is None:
        print("  (no Edge/Chrome found; skipping anatomy.png)")
        return
    svg_path = CONCEPTS / "anatomy.svg"
    png_path = CONCEPTS / "anatomy.png"
    html = PREVIEW / "_tmp_anatomy.html"
    html.write_text(
        '<!doctype html><html><head><meta charset="utf-8"><style>html,body{margin:0;background:#fbfaff;overflow:hidden}'
        'img{display:block;width:100vw;height:100vh}</style></head><body>'
        '<img src="../concepts/anatomy.svg"></body></html>', encoding="utf-8")
    profile = Path(os.environ.get("TEMP", r"C:\Users\Bebo\AppData\Local\Temp")) / "opencode" / "edge_profile_vee"
    profile.mkdir(parents=True, exist_ok=True)
    try:
        subprocess.run([edge, "--headless=new", "--disable-gpu", "--hide-scrollbars", "--no-first-run",
                        f"--user-data-dir={profile}", "--window-size=1160,860",
                        "--force-device-scale-factor=2", f"--screenshot={png_path}", html.as_uri()],
                       check=True, timeout=90, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        if png_path.exists():
            im = Image.open(png_path).convert("RGB")
            print("  wrote concepts/anatomy.png", im.size)
    except Exception as e:  # pragma: no cover
        print("  anatomy.png render failed:", e)
    finally:
        if html.exists():
            html.unlink()


# --------------------------------------------------------------------------
# 5) gesture contact sheet
# --------------------------------------------------------------------------
def build_sheets(frame_cache=None):
    print("Building gesture overview sheet...")
    if frame_cache is None:
        print("  (no frame cache; render 4 key frames per gesture at S=2)")
    picks = [0, 7, 15, 22]
    cw, ch = 320, 180
    bar = 86
    ids = [g["id"] for g in vg.GESTURES]
    full = Image.new("RGB", (cw * 4, bar + ch * len(ids)), (255, 255, 255))
    full.paste(header_bar(cw * 4, bar, "Vee Everyday — 6 new gestures",
                          "640x360  |  30 frames  |  100 ms/frame  |  loops seamlessly  -  frame 0 / 7 / 15 / 22"), (0, 0))
    d = ImageDraw.Draw(full)
    for r, g in enumerate(vg.GESTURES):
        gid = g["id"]
        cached = (frame_cache or {}).get(gid)
        for c, k in enumerate(picks):
            if cached is not None:
                im = cached[k]
            else:
                im = vr.render_frame(vg.frame_look(gid, k), 640, 360, S=2).to_image()
            im = im.resize((cw, ch), Image.Resampling.LANCZOS)
            full.paste(im, (c * cw, bar + r * ch))
        labels = {"Charging": "calm eyes, emerald orbit + bolts", "Greeting": "tilt, happy-eye smile, two hops",
                  "Laughing": "ha-ha-ha bounces, big open smile", "Grateful": "heart eyes, blush, floating hearts",
                  "Scanning": "scan bar sweeps, eyes follow", "Muted": "half-lidded, flat mouth, mic-off badge"}
        draw_pill(d, (10, bar + r * ch + 10), f"{gid}  -  {labels.get(gid, '')}", font(13, True))
        d.line([(0, bar + r * ch), (cw * 4, bar + r * ch)], fill=(236, 232, 246), width=2)
    for c in range(1, 4):
        d.line([(c * cw, bar), (c * cw, bar + ch * len(ids))], fill=(236, 232, 246), width=1)
    out = SHEET_DIR / "gestures-overview.png"
    full.save(out, optimize=True)
    print("  wrote", out.relative_to(ROOT))


# --------------------------------------------------------------------------
# main
# --------------------------------------------------------------------------
def main():
    args = sys.argv[1:]
    steps = args[0] if args else "all"
    t0 = time.time()
    cache = None
    if steps in ("all", "gifs"):
        cache = build_gestures(args[1:] if steps == "gifs" and len(args) > 1 else None)
    if steps in ("all", "layers"):
        build_layers()
    if steps in ("all", "concepts"):
        print("Building concepts...")
        build_concept_hero()
        build_concept_orb()
        build_concept_face()
        build_concept_wardrobe()
        build_concept_pins()
        build_anatomy()
        render_svg_with_edge()
    if steps in ("all", "sheets"):
        build_sheets(cache)
    print(f"Done in {time.time() - t0:.1f}s")


if __name__ == "__main__":
    main()
