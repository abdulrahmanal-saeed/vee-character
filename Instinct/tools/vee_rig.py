"""Vector concept rig for Vee — renders the three new gestures in Instinct/.

A concept rig, not a replacement for the 3D source: it rebuilds Vee from the
numbers in Main Character/character.json (sphere, dark screen, two glowing
eyes, smile, silver earpieces, two thin orbital rings) so new gestures can be
animated and reviewed without new 3D renders.

Static parts are rendered once and cached; only eyes, brows, mouth and rings
change per frame. Exported with real alpha (APNG) plus a transparent GIF for
parity with the current loader.

    python3 "Instinct/tools/vee_rig.py"
"""
from __future__ import annotations

import math
from pathlib import Path

import numpy as np
from PIL import Image, ImageDraw, ImageFilter

SS = 3                      # supersample factor
W, H = 640, 360             # frame size, same as the existing gestures
FRAMES = 30
FRAME_MS = 100

# ---- geometry (frame units, 1x) -------------------------------------------
CX, CY, R = 320, 178, 120                       # sphere: 240 px across
SCREEN = dict(cx=320, cy=186, w=178, h=134, r=60)
EYE = dict(dx=42, y=178, w=31, h=47)
MOUTH = dict(cx=320, cy=226)
EARS = [dict(cx=198, cy=178, w=44, h=106), dict(cx=442, cy=178, w=44, h=106)]
RINGS = [dict(rx=212, ry=62, rot=-14.0), dict(rx=188, ry=52, rot=24.0)]
SHADOW = dict(cx=320, cy=306, w=240, h=24)
FACE_BOX = (222, 112, 418, 258)                 # local canvas for eyes/brows/mouth

EYE_GLOW = (230, 228, 255)
RING_INK = (226, 216, 250)

_CACHE: dict = {}


def S(v: float) -> int:
    return int(round(v * SS))


def blank(box=(0, 0, W, H)) -> Image.Image:
    return Image.new("RGBA", (S(box[2] - box[0]), S(box[3] - box[1])), (0, 0, 0, 0))


def T(box, x, y):
    return (S(x - box[0]), S(y - box[1]))


def radial_local(box, centre, radius, stops) -> Image.Image:
    """Radial gradient inside a sub-box; centre/radius in frame units."""
    w, h = S(box[2] - box[0]), S(box[3] - box[1])
    yy, xx = np.mgrid[0:h, 0:w]
    cx = (centre[0] - box[0]) * SS
    cy = (centre[1] - box[1]) * SS
    d = np.clip(np.sqrt((xx - cx) ** 2 + (yy - cy) ** 2) / (radius * SS), 0, 1)
    pos = [s[0] for s in stops]
    cols = np.array([s[1] for s in stops], dtype=float)
    out = np.zeros((h, w, 4), dtype=float)
    out[..., :] = cols[-1]
    for i in range(len(pos) - 1):
        m = (d >= pos[i]) & (d <= pos[i + 1])
        if not m.any():
            continue
        t = (d[m] - pos[i]) / max(pos[i + 1] - pos[i], 1e-6)
        for c in range(4):
            out[..., c][m] = cols[i][c] + t * (cols[i + 1][c] - cols[i][c])
    return Image.fromarray(out.astype(np.uint8), "RGBA")


def ellipse_mask(box, cx, cy, w, h) -> Image.Image:
    m = Image.new("L", (S(box[2] - box[0]), S(box[3] - box[1])), 0)
    x, y = T(box, cx, cy)
    ImageDraw.Draw(m).ellipse((x - S(w / 2), y - S(h / 2), x + S(w / 2), y + S(h / 2)), fill=255)
    return m


# ---- static layers --------------------------------------------------------
def sphere_layer() -> Image.Image:
    if "sphere" in _CACHE:
        return _CACHE["sphere"]
    box = (CX - R - 6, CY - R - 6, CX + R + 6, CY + R + 6)
    grad = radial_local(box, (CX - R * 0.38, CY - R * 0.42), R * 1.55,
                        [(0.00, (216, 205, 246, 255)),
                         (0.30, (168, 152, 228, 255)),
                         (0.62, (118, 99, 197, 255)),
                         (0.86, (87, 70, 161, 255)),
                         (1.00, (66, 52, 128, 255))])
    body = blank(box)
    body.paste(grad, (0, 0), ellipse_mask(box, CX, CY, R * 2, R * 2))

    rim = blank(box)
    x0, y0 = T(box, CX - R + 2, CY - R + 2)
    x1, y1 = T(box, CX + R - 2, CY + R - 2)
    ImageDraw.Draw(rim).arc((x0, y0, x1, y1), start=25, end=155,
                            fill=(255, 255, 255, 96), width=S(2.4))
    body.alpha_composite(rim.filter(ImageFilter.GaussianBlur(S(1.2))))

    spec = radial_local(box, (CX - R * 0.42, CY - R * 0.52), R * 0.62,
                        [(0.0, (255, 255, 255, 120)), (1.0, (255, 255, 255, 0))])
    spec.putalpha(Image.fromarray(
        (np.asarray(spec.getchannel("A")) *
         (np.asarray(ellipse_mask(box, CX, CY, R * 2, R * 2)) / 255)).astype(np.uint8)))
    body.alpha_composite(spec)
    _CACHE["sphere"], _CACHE["sphere_box"] = body, box
    return body


def screen_layer() -> Image.Image:
    if "screen" in _CACHE:
        return _CACHE["screen"]
    box = (SCREEN["cx"] - SCREEN["w"] // 2 - 8, SCREEN["cy"] - SCREEN["h"] // 2 - 8,
           SCREEN["cx"] + SCREEN["w"] // 2 + 8, SCREEN["cy"] + SCREEN["h"] // 2 + 8)
    x0, y0 = T(box, SCREEN["cx"] - SCREEN["w"] / 2, SCREEN["cy"] - SCREEN["h"] / 2)
    x1, y1 = T(box, SCREEN["cx"] + SCREEN["w"] / 2, SCREEN["cy"] + SCREEN["h"] / 2)
    shape = Image.new("L", (S(box[2] - box[0]), S(box[3] - box[1])), 0)
    ImageDraw.Draw(shape).rounded_rectangle((x0, y0, x1, y1), radius=S(SCREEN["r"]), fill=255)

    grad = radial_local(box, (SCREEN["cx"], SCREEN["cy"] - SCREEN["h"] * 0.55), SCREEN["h"] * 1.5,
                        [(0.0, (58, 53, 88, 255)), (0.55, (40, 36, 66, 255)), (1.0, (26, 24, 44, 255))])
    face = blank(box)
    face.paste(grad, (0, 0), shape)
    edge = blank(box)
    ImageDraw.Draw(edge).rounded_rectangle((x0, y0, x1, y1), radius=S(SCREEN["r"]),
                                           outline=(176, 160, 236, 110), width=S(1.6))
    face.alpha_composite(edge.filter(ImageFilter.GaussianBlur(S(0.6))))
    streak = blank(box)
    ImageDraw.Draw(streak).arc(
        (x0 + S(14), y0 + S(6), x1 - S(40), y1 - S(10)), start=196, end=262,
        fill=(198, 188, 240, 70), width=S(3.0))
    face.alpha_composite(streak.filter(ImageFilter.GaussianBlur(S(2.2))))
    _CACHE["screen"], _CACHE["screen_box"] = face, box
    return face


def ear_layer() -> Image.Image:
    if "ears" in _CACHE:
        return _CACHE["ears"]
    box = (EARS[0]["cx"] - 40, CY - 70, EARS[1]["cx"] + 40, CY + 70)
    layer = blank(box)
    for e in EARS:
        grad = radial_local(box, (e["cx"] - 8, e["cy"] - 18), e["h"] * 0.85,
                            [(0.0, (236, 236, 244, 255)), (0.45, (186, 184, 202, 255)),
                             (1.0, (108, 104, 128, 255))])
        piece = blank(box)
        piece.paste(grad, (0, 0), ellipse_mask(box, e["cx"], e["cy"], e["w"], e["h"]))
        inner = blank(box)
        ix, iy = T(box, e["cx"] - 4, e["cy"] - 15)
        ImageDraw.Draw(inner).ellipse((ix, iy, ix + S(18), iy + S(34)), fill=(96, 80, 160, 190))
        piece.alpha_composite(inner.filter(ImageFilter.GaussianBlur(S(3))))
        layer.alpha_composite(piece)
    _CACHE["ears"], _CACHE["ears_box"] = layer, box
    return layer


def shadow_layer(alpha: float = 1.0) -> Image.Image:
    box = (SHADOW["cx"] - SHADOW["w"] // 2 - 40, SHADOW["cy"] - SHADOW["h"] // 2 - 40,
           SHADOW["cx"] + SHADOW["w"] // 2 + 40, SHADOW["cy"] + SHADOW["h"] // 2 + 40)
    m = ellipse_mask(box, SHADOW["cx"], SHADOW["cy"], SHADOW["w"], SHADOW["h"])
    layer = Image.new("RGBA", m.size, (18, 14, 40, 255))
    layer.putalpha(Image.fromarray((np.asarray(m) * 0.17 * alpha).astype(np.uint8)))
    layer = layer.filter(ImageFilter.GaussianBlur(S(9)))
    _CACHE.setdefault("shadow_box", box)
    return layer


# ---- per-frame face -------------------------------------------------------
def face_layer(lid_l, lid_r, dy_l, dy_r, brow_l, brow_r, brow_tilt, mouth, t,
               glow=1.0, dim=1.0, shift=(0.0, 0.0)) -> Image.Image:
    box = FACE_BOX
    layer = blank(box)
    for side, lid, dy in (("l", lid_l, dy_l), ("r", lid_r, dy_r)):
        cx = (SCREEN["cx"] - EYE["dx"] if side == "l" else SCREEN["cx"] + EYE["dx"]) + shift[0]
        cy = EYE["y"] + dy + shift[1]
        shape = Image.new("L", layer.size, 0)
        x, y = T(box, cx, cy)
        ImageDraw.Draw(shape).ellipse((x - S(EYE["w"] / 2), y - S(EYE["h"] / 2),
                                       x + S(EYE["w"] / 2), y + S(EYE["h"] / 2)), fill=255)
        if lid > 0:
            cut = Image.new("L", layer.size, 255)
            top = S(cy - EYE["h"] / 2 + EYE["h"] * lid) - S(box[1])
            ImageDraw.Draw(cut).ellipse(
                (x - S(EYE["w"] * 1.4), top - S(EYE["h"] * 1.1),
                 x + S(EYE["w"] * 1.4), top + S(EYE["h"] * 0.5)), fill=0)
            shape = Image.fromarray((np.asarray(shape) * (np.asarray(cut) / 255)).astype(np.uint8))
        halo = blank(box)
        halo.paste(Image.new("RGBA", layer.size, EYE_GLOW + (int(255 * glow),)), (0, 0), shape)
        layer.alpha_composite(halo.filter(ImageFilter.GaussianBlur(S(9))))
        tight = blank(box)
        tight.paste(Image.new("RGBA", layer.size, EYE_GLOW + (int(255 * glow),)), (0, 0), shape)
        layer.alpha_composite(tight.filter(ImageFilter.GaussianBlur(S(3.5))))
        core = blank(box)
        core.paste(Image.new("RGBA", layer.size, EYE_GLOW + (int(255 * glow),)), (0, 0), shape)
        layer.alpha_composite(core)

    brows = blank(box)
    d = ImageDraw.Draw(brows)
    for side, a in (("l", brow_l), ("r", brow_r)):
        if a <= 0:
            continue
        cx = SCREEN["cx"] - EYE["dx"] if side == "l" else SCREEN["cx"] + EYE["dx"]
        cy = EYE["y"] - EYE["h"] / 2 - 9 - brow_tilt * (1 if side == "r" else -1)
        pts = [T(box, cx - 11, cy + 2), T(box, cx, cy - 1.5), T(box, cx + 11, cy + 1)]
        d.line(pts, fill=(214, 206, 246, int(215 * a)), width=S(2.6), joint="curve")
    layer.alpha_composite(brows.filter(ImageFilter.GaussianBlur(S(0.4))))

    m = blank(box)
    dm = ImageDraw.Draw(m)
    col = (int(226 * dim), int(222 * dim), int(252 * dim), 255)
    cx, cy = MOUTH["cx"], MOUTH["cy"]
    if mouth == "smile":
        x0, y0 = T(box, cx - 22, cy - 16)
        x1, y1 = T(box, cx + 22, cy + 16)
        dm.arc((x0, y0, x1, y1), start=18, end=162, fill=col, width=S(4.2))
    elif mouth == "flat":
        x0, y0 = T(box, cx - 15, cy - 2.2)
        x1, y1 = T(box, cx + 15, cy + 2.2)
        dm.rounded_rectangle((x0, y0, x1, y1), radius=S(2.2), fill=col)
    elif mouth == "frown":
        x0, y0 = T(box, cx - 19, cy - 2)
        x1, y1 = T(box, cx + 19, cy + 30)
        dm.arc((x0, y0, x1, y1), start=198, end=342, fill=col, width=S(4.0))
    elif mouth == "open":
        hgt = 9 * (0.55 + 0.45 * math.sin(t * 2 * math.pi))
        x0, y0 = T(box, cx - 10, cy - hgt / 2)
        x1, y1 = T(box, cx + 10, cy + hgt / 2)
        dm.ellipse((x0, y0, x1, y1), fill=col)
    layer.alpha_composite(m.filter(ImageFilter.GaussianBlur(S(5))))
    layer.alpha_composite(m)
    return layer


def rings_layer(ring_alpha=(0.85, 0.7), scale=1.0, progress=None, dim=1.0) -> Image.Image:
    layer = blank()
    d = ImageDraw.Draw(layer)
    for ring, a in zip(RINGS, ring_alpha):
        if a <= 0:
            continue
        col = tuple(int(c * dim) for c in RING_INK) + (int(255 * a),)
        d.line(ring_points(ring, scale), fill=col, width=S(1.7), joint="curve")
    if progress is not None:
        for i in range(5):
            fade = 1 - i * 0.19
            col = tuple(int(c * dim) for c in RING_INK) + (int(255 * fade),)
            d.line(arc_points(RINGS[0], progress - i * 10 - 16, 16, scale),
                   fill=col, width=S(4.2 if i == 0 else 2.6), joint="curve")
    out = blank()
    out.alpha_composite(layer.filter(ImageFilter.GaussianBlur(S(2.6))))
    out.alpha_composite(layer)
    return out


def ring_points(ring, scale: float = 1.0, n: int = 360):
    r = math.radians(ring["rot"])
    return [(S(CX + ring["rx"] * scale * math.cos(2 * math.pi * i / n) * math.cos(r)
               - ring["ry"] * scale * math.sin(2 * math.pi * i / n) * math.sin(r)),
             S(CY + ring["rx"] * scale * math.cos(2 * math.pi * i / n) * math.sin(r)
               + ring["ry"] * scale * math.sin(2 * math.pi * i / n) * math.cos(r)))
            for i in range(n + 1)]


def arc_points(ring, start_deg: float, sweep_deg: float, scale: float = 1.0, n: int = 40):
    r = math.radians(ring["rot"])
    out = []
    for i in range(n + 1):
        a = math.radians(start_deg + sweep_deg * i / n)
        x, y = ring["rx"] * scale * math.cos(a), ring["ry"] * scale * math.sin(a)
        out.append((S(CX + x * math.cos(r) - y * math.sin(r)),
                    S(CY + x * math.sin(r) + y * math.cos(r))))
    return out


# ---- frame assembly -------------------------------------------------------
def compose(*, tilt=0.0, bob=0.0, lid=(0.0, 0.0), eye_dy=(0.0, 0.0),
            brow=(0.0, 0.0), brow_tilt=0.0, mouth="smile", mouth_t=0.0, shift=(0.0, 0.0),
            ring_alpha=(0.85, 0.7), ring_scale=1.0, progress=None,
            desat=0.0, dim=1.0, shadow=1.0, glow=1.0) -> Image.Image:
    frame = blank()
    sh = shadow_layer(shadow)
    sb = _CACHE["shadow_box"]
    frame.alpha_composite(sh, (S(sb[0]), S(sb[1])))
    frame.alpha_composite(rings_layer(ring_alpha, ring_scale, progress, dim))

    body = blank()
    for key in ("sphere", "ears", "screen"):
        img = {"sphere": sphere_layer, "ears": ear_layer, "screen": screen_layer}[key]()
        b = _CACHE[key + "_box"]
        body.alpha_composite(img, (S(b[0]), S(b[1])))
    body.alpha_composite(face_layer(lid[0], lid[1], eye_dy[0], eye_dy[1],
                                    brow[0], brow[1], brow_tilt, mouth, mouth_t, glow, dim,
                                    shift),
                         (S(FACE_BOX[0]), S(FACE_BOX[1])))
    if tilt:
        body = body.rotate(tilt, resample=Image.BICUBIC, center=(S(CX), S(CY + bob)))
    if bob:
        shifted = blank()
        shifted.alpha_composite(body, (0, S(bob)))
        body = shifted
    frame.alpha_composite(body)
    if desat:
        px = np.asarray(frame).astype(float)
        grey = px[..., :3].mean(axis=2, keepdims=True)
        px[..., :3] = px[..., :3] * (1 - desat) + grey * desat
        frame = Image.fromarray(px.astype(np.uint8), "RGBA")
    return frame


def frames_executing():
    out = []
    for i in range(FRAMES):
        t = i / FRAMES
        out.append(compose(tilt=1.4 * math.sin(t * 2 * math.pi),
                           bob=1.2 * math.sin(t * 2 * math.pi + 1.0),
                           lid=(0.24, 0.24), mouth="flat",
                           ring_alpha=(0.9, 0.55), progress=t * 360.0,
                           shadow=1.0 - 0.08 * math.sin(t * 2 * math.pi)))
    return out


def frames_asking():
    out = []
    for i in range(FRAMES):
        t = i / FRAMES
        pulse = 0.5 - 0.5 * math.cos(t * 2 * math.pi)
        out.append(compose(tilt=-3.0 * (0.35 + 0.65 * pulse), bob=-2.0 * pulse,
                           lid=(0.0, 0.0), eye_dy=(-1.0 * pulse, -1.0 * pulse),
                           shift=(-2.5, -2.0 * pulse),
                           brow=(0.9, 0.9), brow_tilt=2.6 * pulse,
                           mouth="open", mouth_t=t,
                           ring_alpha=(0.9, 0.3), ring_scale=0.95, shadow=0.9))
    return out


def frames_failed():
    out = []
    for i in range(FRAMES):
        t = i / FRAMES
        sag = min(1.0, t * 6)
        breathe = 0.5 + 0.5 * math.sin(t * 2 * math.pi)
        out.append(compose(bob=3.0 * sag,
                           lid=(0.40, 0.40), eye_dy=(2.0 * sag, 2.0 * sag),
                           mouth="frown",
                           ring_alpha=(0.30, 0.0), ring_scale=1.0 - 0.03 * sag,
                           desat=0.30, dim=0.82 + 0.08 * breathe, shadow=1.15))
    return out


GESTURES = {"Executing": frames_executing, "Asking": frames_asking, "Failed": frames_failed}


def save(name: str, frames, out_dir: Path) -> None:
    out_dir.mkdir(parents=True, exist_ok=True)
    small = [f.resize((W, H), Image.LANCZOS) for f in frames]
    small[0].save(out_dir / f"{name}.png", save_all=True, append_images=small[1:],
                  duration=FRAME_MS, loop=0, disposal=1, blend=0)
    alpha = small[0].getchannel("A").point(lambda v: 255 if v >= 110 else 0)
    gif = [f.copy() for f in small]
    for f in gif:
        f.putalpha(alpha)
    gif[0].save(out_dir / f"{name}.gif", save_all=True, append_images=gif[1:],
                duration=FRAME_MS, loop=0, disposal=2, transparency=0)
    small[0].save(out_dir / f"{name}-poster.png")
    print(f"{name}: apng {(out_dir / (name + '.png')).stat().st_size//1024} KB, "
          f"gif {(out_dir / (name + '.gif')).stat().st_size//1024} KB")


def main() -> None:
    out = Path(__file__).resolve().parent.parent / "assets" / "gestures"
    for name, fn in GESTURES.items():
        save(name, fn(), out)


if __name__ == "__main__":
    main()
