"""Vee Rig 2.0 — a layered, procedural renderer for Vee (Open Code concept).

Everything is drawn from parameters (no external art): shell, glass screen,
face (eyes / brows / mouth), silver ear discs, orbital rings, accessories and
FX.  Coordinates are expressed in "R units" (R = ball radius) around the ball
centre, so the same rig exports:

  * 640x360 gesture frames (super-sampled, then down-sampled),
  * 1600x1600 hero stills,
  * transparent layer PNGs (orb / wardrobe layers) on a fixed stage.

Requires only Pillow + numpy.
"""
from __future__ import annotations

import math
from dataclasses import dataclass, field, replace
from typing import Optional, Sequence

import numpy as np
from PIL import Image, ImageDraw, ImageFilter

# --------------------------------------------------------------------------
# palette
# --------------------------------------------------------------------------
THEMES = {
    "lavender": "#614FAF",
    "mint": "#08786F",
    "pink": "#A53D66",
    "blue": "#315BB0",
    "copper": "#9B531B",
}
SCREEN_DARK = "#201E36"
EYE_GLOW = "#E6E4FF"
CHARGE_GREEN = "#166D55"
WHITE = np.array([1.0, 1.0, 1.0], dtype=np.float32)
INK = np.array([0.10, 0.09, 0.20], dtype=np.float32)


def hx(h: str) -> np.ndarray:
    h = h.lstrip("#")
    return np.array([int(h[i:i + 2], 16) for i in (0, 2, 4)], dtype=np.float32) / 255.0


def mixc(a, b, t):
    a = np.asarray(a, dtype=np.float32)
    b = np.asarray(b, dtype=np.float32)
    return a * (1 - t) + b * t


def mixp(a, b, t):
    """Per-pixel linear blend of two colours; t is an array in [0,1]."""
    a = np.asarray(a, dtype=np.float32)
    b = np.asarray(b, dtype=np.float32)
    t = np.asarray(t, dtype=np.float32)[..., None]
    return a + (b - a) * t


def mix3(col, target, t):
    """Per-pixel blend: col (...,3), target (3,) or (...,3), t (...,) or scalar."""
    target = np.asarray(target, dtype=np.float32)
    t = np.asarray(t, dtype=np.float32)
    if t.ndim > 0:
        t = t[..., None]
    return col * (1 - t) + target * t


def clip01(x):
    return np.clip(x, 0.0, 1.0)


def smoothstep(e0, e1, x):
    t = clip01((x - e0) / (e1 - e0))
    return t * t * (3 - 2 * t)


def blur(mask: np.ndarray, sigma: float) -> np.ndarray:
    """Gaussian blur of a float mask in [0,1] (8-bit round trip is plenty)."""
    if sigma <= 0.35:
        return mask
    im = Image.fromarray(np.uint8(clip01(mask) * 255.0 + 0.5))
    im = im.filter(ImageFilter.GaussianBlur(float(sigma)))
    return np.asarray(im, dtype=np.float32) / 255.0


# --------------------------------------------------------------------------
# canvas
# --------------------------------------------------------------------------
class Canvas:
    """Float RGB(A) canvas in super-sampled pixel space, premultiplied compositing."""

    def __init__(self, W: int, H: int, S: int = 3, bg=None):
        self.W, self.H, self.S = W, H, S
        self.w, self.h = W * S, H * S
        self.rgb = np.zeros((self.h, self.w, 3), dtype=np.float32)
        self.a = np.zeros((self.h, self.w), dtype=np.float32)
        if bg is not None:
            if np.ndim(bg) == 1:
                self.rgb[:] = bg
            else:
                self.rgb[:] = bg
            self.a[:] = 1.0

    # -- pixel-space regions ------------------------------------------------
    def region(self, x0, y0, x1, y1):
        x0 = max(0, int(math.floor(x0)))
        y0 = max(0, int(math.floor(y0)))
        x1 = min(self.w, int(math.ceil(x1)))
        y1 = min(self.h, int(math.ceil(y1)))
        if x1 <= x0 or y1 <= y0:
            return None
        xs = np.arange(x0, x1, dtype=np.float32) + 0.5
        ys = np.arange(y0, y1, dtype=np.float32) + 0.5
        X, Y = np.meshgrid(xs, ys)
        return x0, y0, x1, y1, X, Y

    def over(self, box, rgb, alpha, mode="normal"):
        """Composite a region. rgb is straight colour (h,w,3); alpha (h,w)."""
        x0, y0, x1, y1 = box
        alpha = clip01(alpha)
        pre = rgb * alpha[..., None]
        self.over_pre(x0, y0, pre, alpha, mode=mode)

    def over_pre(self, x0, y0, pre, alpha, mode="normal"):
        h, w = alpha.shape
        x1, y1 = x0 + w, y0 + h
        # clip
        cx0, cy0 = max(0, x0), max(0, y0)
        cx1, cy1 = min(self.w, x1), min(self.h, y1)
        if cx1 <= cx0 or cy1 <= cy0:
            return
        pre = pre[cy0 - y0:cy1 - y0, cx0 - x0:cx1 - x0]
        alpha = alpha[cy0 - y0:cy1 - y0, cx0 - x0:cx1 - x0]
        dst = self.rgb[cy0:cy1, cx0:cx1]
        dst_a = self.a[cy0:cy1, cx0:cx1]
        if mode == "screen":
            dst[:] = dst + (1.0 - dst) * pre
            # keep alpha (glow over transparent background contributes as light)
            dst_a[:] = np.maximum(dst_a, alpha)
        elif mode == "add":
            dst[:] = dst + pre
        else:
            dst[:] = pre + dst * (1.0 - alpha[..., None])
            dst_a[:] = alpha + dst_a * (1.0 - alpha)

    def over_rgba(self, other: "Canvas"):
        x0, y0 = 0, 0
        self.over_pre(x0, y0, other.rgb, other.a)

    # -- output -------------------------------------------------------------
    def to_image(self, supersample: bool = True) -> Image.Image:
        """Return PIL image; opaque if canvas is fully opaque else RGBA."""
        rgb = clip01(self.rgb)
        a = clip01(self.a)
        opaque = bool(np.all(a > 0.999))
        if opaque:
            im = Image.fromarray(np.uint8(rgb * 255.0 + 0.5), "RGB")
        else:
            straight = rgb / np.maximum(a[..., None], 1e-5)
            straight = np.where(a[..., None] < 1e-4, 0.0, straight)
            arr = np.dstack([clip01(straight), a])
            im = Image.fromarray(np.uint8(arr * 255.0 + 0.5), "RGBA")
        if supersample and self.S > 1:
            if im.mode == "RGBA":
                # resize premultiplied rgb + alpha separately to avoid dark fringes
                pre = rgb
                r_ch = [np.asarray(Image.fromarray(pre[..., i], "F").resize((self.W, self.H), Image.Resampling.LANCZOS), dtype=np.float32) for i in range(3)]
                a_ch = np.asarray(Image.fromarray(a, "F").resize((self.W, self.H), Image.Resampling.LANCZOS), dtype=np.float32)
                sm = np.dstack([np.clip(c, 0, 1) for c in r_ch])
                sa = np.clip(a_ch, 0, 1)
                straight = sm / np.maximum(sa[..., None], 1e-5)
                straight = np.where(sa[..., None] < 1e-4, 0.0, straight)
                arr = np.dstack([clip01(straight), sa])
                im = Image.fromarray(np.uint8(arr * 255.0 + 0.5), "RGBA")
            else:
                im = im.resize((self.W, self.H), Image.Resampling.LANCZOS)
        return im


# --------------------------------------------------------------------------
# geometry helper
# --------------------------------------------------------------------------
@dataclass
class Geom:
    cx: float          # logical px
    cy: float
    R: float           # logical px
    S: int
    tilt: float = 0.0     # roll in degrees
    squash: float = 1.0   # vertical squash (1 = none)
    yaw: float = 0.0      # -1..1, positive = looks to viewer's right

    @property
    def Rp(self) -> float:
        return self.R * self.S

    @property
    def cxp(self) -> float:
        return self.cx * self.S

    @property
    def cyp(self) -> float:
        return self.cy * self.S

    def loc(self, X, Y):
        """Canvas super-pixels -> local (u, v) in R units (un-tilted, un-squashed)."""
        dx = (X - self.cxp) / self.Rp
        dy = (Y - self.cyp) / self.Rp
        t = math.radians(-self.tilt)
        c, s = math.cos(t), math.sin(t)
        u = c * dx - s * dy
        v = s * dx + c * dy
        sq = max(self.squash, 0.3)
        v = v / sq
        u = u * math.sqrt(sq)
        return u, v

    def to_px(self, u, v):
        """Local (u, v) R-units -> super-sampled canvas pixel coordinates."""
        sq = max(self.squash, 0.3)
        uu = u / math.sqrt(sq)
        vv = v * sq
        t = math.radians(self.tilt)
        c, s = math.cos(t), math.sin(t)
        dx = c * uu - s * vv
        dy = s * uu + c * vv
        return self.cxp + dx * self.Rp, self.cyp + dy * self.Rp

    def bbox(self, c: Canvas, half: float, xmin=None, xmax=None, ymin=None, ymax=None):
        """Region around centre spanning ±half*R (px, super-sampled)."""
        if xmin is None:
            xmin, xmax, ymin, ymax = -half, half, -half, half
        return c.region(self.cxp + xmin * self.Rp, self.cyp + ymin * self.Rp,
                        self.cxp + xmax * self.Rp, self.cyp + ymax * self.Rp)


def aapx(sdf_px: float, soft: float = 1.2):
    """Signed distance in pixels (positive inside) -> alpha."""
    return clip01(sdf_px / soft + 0.5)


# --------------------------------------------------------------------------
# face / pose description
# --------------------------------------------------------------------------
@dataclass
class Face:
    eyes: str = "oval"          # oval | happy | calm | wink | heart | squint
    eye_open: float = 1.0       # 0..1 (oval / squint)
    look_x: float = 0.0         # -1..1
    look_y: float = 0.0         # -1..1
    brow_l: str = "none"        # none | flat | raised | furrow | worry | low
    brow_r: str = "none"
    brow_dy: float = 0.0        # extra vertical offset (R units, negative = up)
    mouth: str = "smile"        # smile | grin | open | flat | wave | none
    mouth_w: float = 1.0
    mouth_open: float = 1.0     # for open/grin
    mouth_dy: float = 0.0
    blush: float = 0.0
    glow: float = 1.0
    scan_y: Optional[float] = None   # -1..1 scan-line position (for Scanning)
    tear: float = 0.0           # 0..1 little joy drop on one eye
    heart_scale: float = 1.0    # size multiplier for heart eyes


@dataclass
class Rings:
    alpha: float = 1.0
    spin: float = 0.0           # runner phase (radians)
    rot_a: float = -17.0        # extra rotation of ring A (deg)
    rot_b: float = 24.0
    scale: float = 1.0
    style: str = "solid"        # solid | dash
    glow: float = 1.0
    color_boost: float = 0.0    # 0..1 mixes ring toward charge green / warm accent


@dataclass
class Look:
    theme: str = "lavender"
    accent: Optional[str] = None
    finish: str = "gloss"       # gloss | frost
    face: Face = field(default_factory=Face)
    rings: Rings = field(default_factory=Rings)
    tilt: float = 0.0
    squash: float = 1.0
    yaw: float = 0.0
    lift: float = 0.0           # logical px the ball floats above its rest height
    R: float = 98.0             # logical px
    cx: float = 320.0
    cy: float = 176.0
    accessories: Sequence[str] = ()
    fx: dict = field(default_factory=dict)   # free-form per-frame FX params
    shadow: float = 1.0
    background: bool = True
    bg_seed: int = 0
    floor_y: Optional[float] = None
    bg_white: bool = False      # pure-white backdrop (hero still, matches vee.png)


# --------------------------------------------------------------------------
# background & shadow
# --------------------------------------------------------------------------
def draw_background(c: Canvas, g: Geom, look: Look):
    """Soft neutral studio backdrop similar to the existing 640x360 frames."""
    W, H = c.w, c.h
    xs = (np.arange(W, dtype=np.float32) + 0.5) / c.S
    ys = (np.arange(H, dtype=np.float32) + 0.5) / c.S
    X, Y = np.meshgrid(xs, ys)
    t = clip01(Y / 360.0)
    top = hx("#ECECEF")
    mid = hx("#F3F3F6")
    bot = hx("#F9F9FB")
    k = t[..., None]
    col = np.where(k < 0.55, top + (mid - top) * (k / 0.55), mid + (bot - mid) * ((k - 0.55) / 0.45))
    # soft light pool behind Vee
    d = np.sqrt(((X - look.cx) / 300.0) ** 2 + ((Y - (look.cy + 10)) / 190.0) ** 2)
    pool = clip01(1.0 - d) ** 2
    col = col + (1 - col) * (pool[..., None] * 0.32)
    # floor horizon: gentle step to a brighter table top
    horizon = look.floor_y if look.floor_y is not None else (look.cy + look.R * 1.42)
    step = smoothstep(horizon - 26, horizon + 30, Y)
    col = col + (hx("#FCFCFD") - col) * (step[..., None] * 0.55)
    # subtle vignette
    vx = (X - 320) / 380.0
    vy = (Y - 180) / 240.0
    vig = clip01((vx * vx + vy * vy) - 0.55) * 0.055
    col = col * (1 - vig[..., None] * np.array([0.9, 0.92, 0.75], dtype=np.float32))
    c.rgb[:] = clip01(col)
    c.a[:] = 1.0


def draw_shadow(c: Canvas, g: Geom, look: Look, accent):
    if look.shadow <= 0.001:
        return
    R = g.Rp
    lift = look.lift
    k = max(0.0, 1.0 - lift / (3.2 * look.R))
    cy_s = look.cy * c.S + (1.60 * look.R + 0.24 * lift) * c.S
    rx = 0.93 * R * (0.72 + 0.28 * k)
    ry = 0.155 * R * (0.72 + 0.28 * k)
    reg = c.region(g.cxp - rx * 1.9, cy_s - ry * 5.0, g.cxp + rx * 1.9, cy_s + ry * 5.0)
    if reg is None:
        return
    x0, y0, x1, y1, X, Y = reg
    # slight tilt with the ball
    dx = (X - g.cxp) / rx
    dy = (Y - cy_s) / ry
    m = np.exp(-(dx * dx + dy * dy) * 1.55)
    m = blur(m, 0.10 * R) * 0.42 * k * look.shadow
    col = mixc(mixc(accent, hx("#3D3752"), 0.62), hx("#6E6680"), 0.35)
    c.over((x0, y0, x1, y1), np.broadcast_to(col, m.shape + (3,)), m)


# --------------------------------------------------------------------------
# small shape helpers (all in R units, return alpha masks)
# --------------------------------------------------------------------------
def blob(u, v, u0, v0, rx, ry, ang_deg):
    """Normalised squared distance to a rotated ellipse (0 at centre)."""
    ca, sa = math.cos(math.radians(ang_deg)), math.sin(math.radians(ang_deg))
    du, dv = u - u0, v - v0
    a1 = ca * du + sa * dv
    b1 = -sa * du + ca * dv
    return (a1 / rx) ** 2 + (b1 / ry) ** 2


def superell(u, v, a, b, n):
    return (np.abs(u / a) ** n + np.abs(v / b) ** n) ** (1.0 / n)


def shell_palette(accent):
    # normalise the accent to a common "shell lightness" so all 5 themes read equally rich
    import colorsys
    h, l, s = colorsys.rgb_to_hls(float(accent[0]), float(accent[1]), float(accent[2]))
    l2 = 0.44 if l > 0.34 else 0.43
    s2 = min(max(s, 0.58), 0.80)
    base = np.array(colorsys.hls_to_rgb(h, l2, s2), dtype=np.float32)
    hi = mixc(base, hx("#F4F1F5"), 0.74)
    mid = mixc(base, hx("#DCD6E0"), 0.50)
    dark = mixc(base, hx("#ADA7B8"), 0.34)
    rim = mixc(base, WHITE, 0.70)
    return hi, mid, dark, rim


# --------------------------------------------------------------------------
# shell
# --------------------------------------------------------------------------
def draw_shell(c: Canvas, g: Geom, accent, look: Look):
    reg = g.bbox(c, 1.035)
    if reg is None:
        return
    x0, y0, x1, y1, X, Y = reg
    u, v = g.loc(X, Y)
    R = g.Rp
    d = np.sqrt(u * u + v * v)
    alpha = aapx((1.0 - d) * R)
    z = np.sqrt(clip01(1.0 - np.minimum(d, 1.0) ** 2))
    hi, mid, dark, rimc = shell_palette(accent)
    gloss_amt = 1.0 if look.finish == "gloss" else 0.42

    # key light from upper-left-front
    lightv = -0.42 * u - 0.60 * v + 0.50 * z
    t = smoothstep(-1.00, 0.92, lightv)
    if look.finish == "frost":
        t = 0.5 + (t - 0.5) * 0.6
    t3 = t[..., None]
    col = np.where(t3 < 0.5, dark + (mid - dark) * (t3 / 0.5), mid + (hi - mid) * ((t3 - 0.5) / 0.5))
    # slightly desaturate the darkest tones for a pearl/glass feel
    lum = col @ np.array([0.30, 0.59, 0.11], dtype=np.float32)
    col = col + (lum[..., None] - col) * ((1.0 - t) ** 2)[..., None] * 0.28

    # translucent glass wall: a lighter band just inside the silhouette + fresnel rim
    band = smoothstep(0.84, 0.935, d) * (1.0 - smoothstep(0.94, 1.0, d))
    col = mix3(col, hi, band * 0.22)
    fr = (1.0 - z) ** 2.8
    col = mix3(col, rimc, fr * (0.66 if look.finish == "gloss" else 0.45))
    # bounce light from the floor on the lower half
    bounce = smoothstep(0.10, 0.80, v) * smoothstep(0.05, 0.80, d) * (1.0 - fr)
    col = mix3(col, rimc, bounce * 0.10)

    # soft ambient shadow where the face glass sits on the shell
    uf = g.yaw * 0.085
    vf = 0.005
    fx = 1.0 - 0.10 * abs(g.yaw)
    uu = (u - uf) / fx
    vv = v - vf
    se_out = superell(uu, vv, 0.775 + 0.031, 0.560 + 0.027, 3.05)
    ao = np.exp(-(((se_out - 1.0) * 0.30) / 0.060) ** 2) * 0.16
    col = mix3(col, mixc(accent, hx("#4A3F7A"), 0.45), ao)
    # faint top panel seam
    seam_top = np.exp(-(((v + 0.690 - 0.07 * u * u)) / 0.010) ** 2) * smoothstep(0.46, 0.26, np.abs(u)) * smoothstep(0.74, 0.62, d)
    col = mix3(col, hi, seam_top * 0.18 * gloss_amt)

    # gloss highlights
    g1 = np.exp(-1.35 * blob(u, v, -0.08, -0.705, 0.62, 0.195, -8)) * 0.68
    g2 = np.exp(-2.6 * blob(u, v, -0.54, -0.455, 0.10, 0.045, -42)) * 0.55
    g3 = np.exp(-2.2 * blob(u, v, 0.34, -0.845, 0.11, 0.030, 22)) * 0.30
    gloss = clip01(g1 + g2 + g3) * gloss_amt
    col = col + (WHITE - col) * gloss[..., None]
    c.over((x0, y0, x1, y1), clip01(col), alpha)


# --------------------------------------------------------------------------
# ear discs (silver, behind the shell)
# --------------------------------------------------------------------------
def draw_ears(c: Canvas, g: Geom, look: Look):
    R = g.Rp
    yaw = g.yaw
    for side in (-1, 1):
        near = 1.0 if side * yaw > 0 else -1.0
        comp = 1.0 - 0.16 * abs(yaw)
        gain = 1.0 + 0.05 * near * abs(yaw)
        ucen = side * (0.895 + 0.02 * abs(yaw)) + yaw * 0.045
        rx = 0.195 * comp * gain
        ry = 0.455 * gain
        # region around ear (generous)
        reg = g.bbox(c, 0.75, xmin=side * 0.55 - 0.68, xmax=side * 0.55 + 0.68, ymin=-0.66, ymax=0.66)
        if reg is None:
            continue
        x0, y0, x1, y1, X, Y = reg
        u, v = g.loc(X, Y)
        du = (u - ucen)
        dv = v
        e = np.sqrt((du / rx) ** 2 + (dv / ry) ** 2)
        alpha = aapx((1.0 - e) * min(rx, ry) * R)

        # vertical metal gradient
        tv = clip01((dv / ry + 1.0) * 0.5)[..., None]
        top = hx("#FBFBFD")
        midc = hx("#E4E5EA")
        bot = hx("#B7B9C6")
        col = np.where(tv < 0.5, top + (midc - top) * (tv / 0.5), midc + (bot - midc) * ((tv - 0.5) / 0.5))

        # cylindrical cross shading: bright band in the middle, darker outer edge
        xr = np.clip(du / rx, -1.0, 1.0)
        cyl = 0.88 + 0.18 * np.exp(-((xr - 0.10 * side) / 0.65) ** 2) - 0.10 * smoothstep(0.35, 1.0, side * xr)
        col = col * cyl[..., None]

        # inner groove ring + outer bevel line
        gr = np.sqrt((du / (rx * 0.56)) ** 2 + (dv / (ry * 0.82)) ** 2)
        groove = np.exp(-(((gr - 1.0) * rx * 0.56) / 0.014) ** 2)
        col = mix3(col, hx("#808294"), groove * 0.62)
        groove_hi = np.exp(-(((gr - 1.0 - 0.085) * rx * 0.56) / 0.012) ** 2)
        col = mix3(col, WHITE, groove_hi * 0.42)
        bevel = np.exp(-(((e - 0.915) * rx) / 0.014) ** 2)
        col = mix3(col, hx("#8B8DA0"), bevel * 0.35)
        # rim light on the outer edge
        rim = np.exp(-(((e - 0.975) * rx) / 0.014) ** 2)
        col = mix3(col, WHITE, rim * 0.45)
        # tiny accent LED dot on the ear (state light, off by default)
        c.over((x0, y0, x1, y1), clip01(col), alpha)


# --------------------------------------------------------------------------
# face (eyes, brows, mouth, blush, scanline)
# --------------------------------------------------------------------------
EX, EY = 0.385, -0.070     # default eye centres (u, v)
A_EYE, B_EYE = 0.140, 0.155   # default eye half-size


def _oval_eye(u, v, cx, cy, a, b, R, p=2.3):
    du = u - cx
    dv = v - cy
    taper = np.where(dv > 0, 1.0 - 0.10 * np.minimum(dv / b, 1.0), 1.0)
    f = (np.abs(du / (a * taper)) ** p + np.abs(dv / b) ** p) ** (1.0 / p)
    return aapx((1.0 - f) * min(a, b) * R * 1.05)


def _arc_eye(u, v, cx, cy, rho, th, delta_deg, up, R):
    """Thick arc with round caps: up=True -> '∩', up=False -> '∪'."""
    dv = v - cy
    dist = np.sqrt((u - cx) ** 2 + dv * dv)
    ring = aapx((th * 0.5 - np.abs(dist - rho)) * R)
    de = math.radians(delta_deg)
    sy, cyy = rho * math.sin(de), rho * math.cos(de)
    if up:
        arc = dv < -cyy
        cap1 = aapx((th * 0.5 - np.sqrt((u - cx + sy) ** 2 + (dv + cyy) ** 2)) * R)
        cap2 = aapx((th * 0.5 - np.sqrt((u - cx - sy) ** 2 + (dv + cyy) ** 2)) * R)
    else:
        arc = dv > cyy
        cap1 = aapx((th * 0.5 - np.sqrt((u - cx + sy) ** 2 + (dv - cyy) ** 2)) * R)
        cap2 = aapx((th * 0.5 - np.sqrt((u - cx - sy) ** 2 + (dv - cyy) ** 2)) * R)
    return clip01(ring * arc + np.maximum(cap1, cap2))


def _heart_eye(u, v, cx, cy, R, s=0.138):
    x = (u - cx) / s
    y = -(v - cy) / s + 0.12
    f = (x * x + y * y - 1.0) ** 3 - x * x * y ** 3
    return clip01(-f * 9.0 + 0.5)


def _brow_mask(u, v, cx, cy, R, state, side):
    if state in ("none", None):
        return None
    L, th = 0.165, 0.052
    ang = 0.0
    dy = 0.0
    if state == "flat":
        ang, dy = 0.0, 0.0
    elif state == "raised":
        ang, dy = 0.0, -0.060
    elif state == "low":
        ang, dy = 0.0, 0.038
    elif state == "furrow":
        ang, dy = (13.0 if side < 0 else -13.0), 0.012
    elif state == "worry":
        ang, dy = (-15.0 if side < 0 else 15.0), -0.020
    du = u - cx
    dv = v - (cy + dy)
    ca, sa = math.cos(math.radians(ang)), math.sin(math.radians(ang))
    dxr = ca * du + sa * dv
    dyr = -sa * du + ca * dv
    half = L * 0.5 - th * 0.5
    qx = np.maximum(np.abs(dxr) - half, 0.0)
    dist = np.sqrt(qx * qx + dyr * dyr)
    return aapx((th * 0.5 - dist) * R)


def face_masks(uu, vv, face: Face, R, g: Geom):
    """Return (core_mask, glow_color_mask, blush_mask, extras) in local R units."""
    lx = face.look_x * 0.055 * 1.0
    ly = face.look_y * 0.045
    eyes = np.zeros_like(uu, dtype=np.float32)
    brows = np.zeros_like(uu, dtype=np.float32)
    for side in (-1, 1):
        ex = side * EX + lx
        ey = EY + ly
        mode = face.eyes
        if mode == "wink" and side > 0:
            mode = "happy"
        if mode == "oval":
            eo = face.eye_open
            b = B_EYE * (0.16 + 0.84 * eo)
            a = A_EYE * (1.0 - 0.04 * (1.0 - eo))
            m = _oval_eye(uu, vv, ex, ey, a, b, R)
        elif mode == "squint":
            eo = face.eye_open
            b = B_EYE * (0.10 + 0.62 * eo)
            m = _oval_eye(uu, vv, ex, ey, A_EYE * 1.02, b, R)
        elif mode == "happy":
            m = _arc_eye(uu, vv, ex, ey + 0.010, 0.150, 0.078, 58.0, True, R)
        elif mode == "calm":
            m = _arc_eye(uu, vv, ex, ey - 0.085, 0.205, 0.072, 40.0, False, R)
        elif mode == "heart":
            m = _heart_eye(uu, vv, ex, ey, R, s=0.138 * face.heart_scale)
        else:
            m = _oval_eye(uu, vv, ex, ey, A_EYE, B_EYE, R)
        eyes = np.maximum(eyes, m)

        bstate = face.brow_l if side < 0 else face.brow_r
        bm = _brow_mask(uu, vv, side * EX + lx, -0.365 + ly + face.brow_dy, R, bstate, side)
        if bm is not None:
            brows = np.maximum(brows, bm)

    # ---- mouth ----
    mx = lx * 0.55
    mouth = np.zeros_like(uu, dtype=np.float32)
    mm = face.mouth
    mo = face.mouth_open
    my0 = 0.175 + face.mouth_dy
    if mm == "smile":
        w, h = 0.152 * face.mouth_w, 0.116
        du = uu - mx
        dv = vv - my0
        e1 = (du / w) ** 2 + (dv / h) ** 2
        e2 = (du / (w * 0.99)) ** 2 + ((dv + 0.455 * h) / (h * 0.985)) ** 2
        mouth = aapx((1.0 - e1) * h * R * 0.95) * aapx((e2 - 1.0) * h * R * 0.95)
    elif mm == "grin":
        a = 0.190 * face.mouth_w
        b = 0.185 * mo
        cyy = 0.205 + face.mouth_dy - 0.065 * mo
        du = uu - mx
        dv = vv - cyy
        e = (du / a) ** 2 + (dv / b) ** 2
        cut = cyy - 0.095 * mo
        mouth = aapx((1.0 - e) * min(a, b) * R) * aapx((vv - cut) * R)
    elif mm == "open":
        a = 0.078 * face.mouth_w
        b = 0.088 * mo
        du = uu - mx
        dv = vv - (0.205 + face.mouth_dy)
        e = (du / a) ** 2 + (dv / b) ** 2
        mouth = aapx((1.0 - e) * min(a, b) * R)
    elif mm == "flat":
        a = 0.108 * face.mouth_w
        b = 0.030
        du = uu - mx
        dv = vv - (0.215 + face.mouth_dy)
        f = superell(du, dv, a, b, 3.0)
        mouth = aapx((1.0 - f) * b * R)
    elif mm == "wave":
        w = 0.170 * face.mouth_w
        th = 0.026
        myy = 0.205 + face.mouth_dy
        du = uu - mx
        dv = vv - myy
        s_ = np.sin(clip01((du + w) / (2 * w)) * math.pi * 2.0)
        curve = 0.040 * s_
        m = aapx((th - np.abs(dv - curve)) * R) * aapx((w - np.abs(du)) * R * 6.0)
        mouth = clip01(m)
    mouth = mouth * clip01(face.mouth_open + 0.0)

    # ---- blush ----
    blush = np.zeros_like(uu, dtype=np.float32)
    if face.blush > 0.001:
        bm = np.exp(-2.0 * blob(uu, vv, -0.575 + lx, 0.165 + ly, 0.105, 0.060, 0))
        bm2 = np.exp(-2.0 * blob(uu, vv, 0.575 + lx, 0.165 + ly, 0.105, 0.060, 0))
        blush = clip01(bm + bm2) * face.blush
    return eyes, brows, mouth, blush


def draw_screen(c: Canvas, g: Geom, accent, look: Look):
    face = look.face
    R = g.Rp
    a, b, n = 0.775, 0.560, 3.05
    uf = g.yaw * 0.085
    vf = 0.005
    reg = g.bbox(c, 0.95, xmin=-0.93, xmax=0.93, ymin=-0.72, ymax=0.72)
    if reg is None:
        return
    x0, y0, x1, y1, X, Y = reg
    u, v = g.loc(X, Y)
    fx = 1.0 - 0.10 * abs(g.yaw)
    uu = (u - uf) / fx
    vv = (v - vf)

    # bezel (slightly larger superellipse)
    se_out = superell(uu, vv, a + 0.031, b + 0.027, n)
    a_bez = aapx((1.0 - se_out) * (b + 0.027) * R * 1.25)
    bez_col = mixc(mixc(accent, hx("#F1EDF8"), 0.52), WHITE, 0.08)
    bez_col = np.broadcast_to(bez_col, uu.shape + (3,)) * (1.0 + 0.07 * (-vv))[..., None]
    # thin outer edge line on the bezel for crispness
    bez_hi = np.exp(-(((se_out - 0.955) * b * 1.0) / 0.013) ** 2)
    bez_col = bez_col + (WHITE - bez_col) * (bez_hi * 0.42)[..., None]

    # screen
    sc = superell(uu, vv, a, b, n)
    a_scr = aapx((1.0 - sc) * b * R * 1.25)

    tv = clip01((vv + b) / (2 * b))
    top = hx("#37344F")
    midc = hx("#1C1B30")
    low = hx("#18172B")
    tv3 = tv[..., None]
    scr = np.where(tv3 < 0.30, top + (midc - top) * (tv3 / 0.30), midc + (low - midc) * ((tv3 - 0.30) / 0.70))
    # violet bounce near the left/right edges
    ed = smoothstep(0.60, 1.0, sc) * (0.30 + 0.70 * clip01(np.abs(uu) / a))
    scr = mix3(scr, hx("#47447E"), ed * 0.50)
    # inner shadow at the top
    ish = smoothstep(0.82, 1.0, sc) * smoothstep(0.05, -0.50, vv)
    scr = scr * (1.0 - 0.30 * ish)[..., None]
    # glass gloss
    gl1 = np.exp(-1.8 * blob(uu, vv, -0.05, -0.455, 0.50, 0.070, -3)) * 0.30
    gl2 = np.exp(-2.6 * blob(uu, vv, -0.56, -0.33, 0.13, 0.085, -32)) * 0.15
    gl3 = np.exp(-2.2 * blob(uu, vv, -0.22, -0.32, 0.46, 0.150, -14)) * 0.055
    gl = clip01(gl1 + gl2 + gl3) * (1.0 if look.finish == "gloss" else 0.5)
    scr = scr + (WHITE - scr) * gl[..., None]

    # combine bezel + screen
    alpha = a_scr + np.maximum(a_bez - a_scr * a_bez, 0) * 1.0
    alpha = clip01(a_scr + a_bez * (1.0 - a_scr))
    rgb_comb = np.where((a_scr > 1e-4)[..., None], scr * a_scr[..., None] + bez_col * (a_bez * (1 - a_scr))[..., None], bez_col * a_bez[..., None])
    # rgb_comb is premultiplied; composite manually
    c.over_pre(x0, y0, rgb_comb, alpha)

    # ---------------- face elements ----------------
    eyes, brows, mouth, blush = face_masks(uu, vv, face, R, g)
    fmask = clip01(np.maximum(np.maximum(eyes, brows), mouth))
    # clip to the screen (with a small safety margin)
    sc_in = aapx((1.0 - superell(uu, vv, a - 0.035, b - 0.035, n)) * b * R * 1.2)
    fmask = fmask * sc_in

    # scan line (for Scanning state)
    if face.scan_y is not None:
        sy = face.scan_y * (b - 0.080)
        edge_fade = smoothstep(a * 0.99, a * 0.78, np.abs(uu))
        core = aapx((0.018 - np.abs(vv - sy)) * R)
        halo = np.exp(-((vv - sy) / 0.080) ** 2) * 0.95
        trail = np.exp(-((vv - sy - 0.125) / 0.115) ** 2) * 0.42
        sline = clip01(core * 1.0 + halo + trail) * edge_fade
        scan_col = mixc(hx("#CDEEFF"), accent, 0.12)
        c.over((x0, y0, x1, y1), np.broadcast_to(scan_col, uu.shape + (3,)), clip01(sline * 0.82) * np.maximum(sc_in, 0.0))
        # crisp bright core on top
        c.over((x0, y0, x1, y1), np.broadcast_to(hx("#F2FBFF"), uu.shape + (3,)), clip01(core * edge_fade * 0.95) * sc_in)

    # blush (soft warm patches on the screen, under the eyes)
    if face.blush > 0.001:
        bl = blur(blush * sc_in, 0.035 * R) * 0.60
        c.over((x0, y0, x1, y1), np.broadcast_to(hx("#FF9BC2"), uu.shape + (3,)), bl)

    glow_col = mixc(hx("#8F86F0"), hx(EYE_GLOW), 0.38)
    g_wide = blur(fmask, 0.175 * R) * 0.80 * face.glow
    g_tight = blur(fmask, 0.058 * R) * 0.88 * face.glow
    glow_a = clip01(g_wide + g_tight)
    c.over((x0, y0, x1, y1), np.broadcast_to(glow_col, uu.shape + (3,)), glow_a * 0.92, mode="screen")

    # bright core with a gentle vertical tint (white top -> EYE_GLOW bottom)
    tt = clip01((vv + 0.30) / 0.65)[..., None]
    core_col = hx("#FFFFFF") + (hx("#E3E0FF") - hx("#FFFFFF")) * tt
    core_a = clip01(fmask * (0.80 if True else 1.0))
    # keep the core crisp: only the anti-aliased edge is soft
    c.over((x0, y0, x1, y1), core_col, core_a)


# --------------------------------------------------------------------------
# orbital rings
# --------------------------------------------------------------------------
RING_A = dict(rx=1.255, ry=0.300, offv=0.170, w=0.0285, a=0.97, phase=0.6)
RING_B = dict(rx=1.140, ry=0.360, offv=0.235, w=0.0235, a=0.84, phase=3.9)


def _angdiff(a, b):
    return (a - b + math.pi) % (2 * math.pi) - math.pi


def draw_rings(c: Canvas, g: Geom, accent, rings: Rings, half: str, look: Look):
    R = g.Rp
    sc = rings.scale
    ext = 1.45 * R
    reg = c.region(g.cxp - ext, g.cyp - ext, g.cxp + ext, g.cyp + ext)
    if reg is None:
        return
    x0, y0, x1, y1, X, Y = reg
    u, v = g.loc(X, Y)
    total = np.zeros_like(u, dtype=np.float32)
    for base, rot in ((RING_A, rings.rot_a), (RING_B, rings.rot_b)):
        rx, ry = base["rx"] * sc, base["ry"] * sc
        dv = v - base["offv"]
        cr, sr = math.cos(math.radians(rot)), math.sin(math.radians(rot))
        ur = cr * u + sr * dv
        vr = -sr * u + cr * dv
        gv = np.sqrt((ur / rx) ** 2 + (vr / ry) ** 2)
        gx = (ur / (rx * rx)) / np.maximum(gv, 1e-4)
        gy = (vr / (ry * ry)) / np.maximum(gv, 1e-4)
        glen = np.sqrt(gx * gx + gy * gy)
        dist = np.abs(gv - 1.0) / np.maximum(glen, 1e-4)      # R units
        theta = np.arctan2(vr / ry, ur / rx)
        if half == "front":
            hm = smoothstep(-0.045, 0.045, vr)
        else:
            hm = 1.0 - smoothstep(-0.045, 0.045, vr)
        th0 = base["phase"] + rings.spin * (1.0 if base is RING_A else -0.72)
        runner = np.exp(-(_angdiff(theta, th0) ** 2) / (2 * 0.40 ** 2))
        width = base["w"] * (0.92 + 0.50 * runner)
        am = base["a"] * rings.alpha * (0.72 + 0.50 * runner)
        if half == "back":
            am *= 0.86
        if rings.style == "dash":
            dsh = smoothstep(-0.15, 0.15, np.sin(theta * 7.0 + rings.spin * 0.6 + base["phase"]))
            am *= 0.30 + 0.55 * dsh
            width *= 0.85
        m = aapx((width * 0.5 - dist) * R) * hm * am
        total = np.maximum(total, m)
    core = mixc(mixc(accent, WHITE, 0.90), hx("#86EDCB"), rings.color_boost * 0.78)
    c.over((x0, y0, x1, y1), np.broadcast_to(core, u.shape + (3,)), clip01(total))
    # glow (kept lighter on the rear half)
    gl = blur(total, 0.060 * R) * (0.70 if half == "front" else 0.42) * rings.glow
    gcol = mixc(mixc(accent, WHITE, 0.55), hx("#3ED3A8"), rings.color_boost * 0.85)
    c.over((x0, y0, x1, y1), np.broadcast_to(gcol, u.shape + (3,)), clip01(gl * 1.0), mode="screen")


# --------------------------------------------------------------------------
# frame renderer
# --------------------------------------------------------------------------
_BG_CACHE = {}


def _cached_background(c: Canvas, g: Geom, look: Look):
    key = (c.w, c.h, c.S, round(look.cx, 2), round(look.cy, 2), round(look.R, 2), look.floor_y, look.bg_white)
    bg = _BG_CACHE.get(key)
    if bg is None:
        if look.bg_white:
            c.rgb[:] = 1.0
            c.a[:] = 1.0
        else:
            draw_background(c, g, look)
        bg = c.rgb.copy()
        _BG_CACHE[key] = bg
    else:
        c.rgb[:] = bg
        c.a[:] = 1.0


def render_frame(look: Look, W: int = 640, H: int = 360, S: int = 3, transparent: bool = False,
                 only: Optional[str] = None) -> Canvas:
    """Render one frame.

    only=None        full Vee scene (background, shadow, rings, ears, shell, face, accessories, FX)
    only="overlay"   just the accessories + FX on a transparent canvas (for layer PNG exports)
    """
    accent = hx(look.accent if look.accent else THEMES.get(look.theme, look.theme))
    g = Geom(cx=look.cx, cy=look.cy - look.lift, R=look.R, S=S, tilt=look.tilt, squash=look.squash, yaw=look.yaw)
    c = Canvas(W, H, S)
    if only == "overlay":
        c.rgb[:] = 0.0
        c.a[:] = 0.0
        _accessory_impl(c, g, accent, look, None)
        _fx_impl(c, g, accent, look)
        return c
    if transparent or not look.background:
        c.rgb[:] = 0.0
        c.a[:] = 0.0
    else:
        _cached_background(c, g, look)
    if look.shadow > 0.001 and not transparent:
        draw_shadow(c, g, look, accent)
    draw_rings(c, g, accent, look.rings, "back", look)
    draw_ears(c, g, look)
    draw_shell(c, g, accent, look)
    draw_screen(c, g, accent, look)
    # (accessories & FX are layered here)
    _accessory_impl(c, g, accent, look, None)
    draw_rings(c, g, accent, look.rings, "front", look)
    _fx_impl(c, g, accent, look)
    return c


# --------------------------------------------------------------------------
# accessories (wardrobe layers, drawn in local R units)
# --------------------------------------------------------------------------
def local_region(c: Canvas, g: Geom, u0, v0, u1, v1, pad=0.05):
    u0 -= pad
    v0 -= pad
    u1 += pad
    v1 += pad
    pts = [g.to_px(a, b) for a in (u0, u1) for b in (v0, v1)]
    xs = [p[0] for p in pts]
    ys = [p[1] for p in pts]
    return c.region(min(xs), min(ys), max(xs), max(ys))


class MaskPen:
    """PIL vector pen mapped from local (u, v) R-units onto a canvas region."""

    def __init__(self, reg, g: Geom):
        self.x0, self.y0, self.x1, self.y1 = reg[:4]
        self.g = g
        self.im = Image.new("L", (self.x1 - self.x0, self.y1 - self.y0), 0)
        self.d = ImageDraw.Draw(self.im)

    def _p(self, u, v):
        x, y = self.g.to_px(u, v)
        return (x - self.x0, y - self.y0)

    def poly(self, pts, fill=255):
        self.d.polygon([self._p(u, v) for u, v in pts], fill=fill)

    def line(self, pts, width_r, fill=255, round_caps=True):
        wpx = max(1, int(round(width_r * self.g.Rp)))
        P = [self._p(u, v) for u, v in pts]
        self.d.line(P, fill=fill, width=wpx, joint="curve")
        if round_caps:
            r = wpx / 2.0
            for (x, y) in P:
                self.d.ellipse([x - r, y - r, x + r, y + r], fill=fill)

    def ellipse(self, cu, cv, ru, rv, fill=255, rot=0.0, n=44):
        ca, sa = math.cos(math.radians(rot)), math.sin(math.radians(rot))
        pts = []
        for i in range(n):
            a = 2 * math.pi * i / n
            x, y = ru * math.cos(a), rv * math.sin(a)
            pts.append((cu + ca * x - sa * y, cv + sa * x + ca * y))
        self.poly(pts, fill)

    def mask(self):
        return np.asarray(self.im, dtype=np.float32) / 255.0


def _over_mask(c, box, color, mask):
    x0, y0, x1, y1 = box
    color = np.asarray(color, dtype=np.float32)
    if color.ndim == 1:
        color = np.broadcast_to(color, mask.shape + (3,))
    c.over((x0, y0, x1, y1), color, clip01(mask))


# --------------------------------------------------------------------------
# 1) Vee Cap  (theme-aware baseball cap perched on top of the shell)
# --------------------------------------------------------------------------
def acc_cap(c, g, accent, look):
    R = g.Rp
    reg = local_region(c, g, -0.72, -1.32, 1.04, -0.34)
    if reg is None:
        return
    x0, y0, x1, y1, X, Y = reg
    u, v = g.loc(X, Y)
    box = (x0, y0, x1, y1)
    base = mixc(accent, hx("#2A2552"), 0.34)
    band_c = mixc(base, hx("#141230"), 0.34)
    visor_c = mixc(base, hx("#141230"), 0.40)

    def edge(uu):
        return -0.612 - 0.175 * (uu / 0.58) ** 2

    dome = aapx((1.0 - superell(u - 0.02, v + 0.765, 0.585, 0.475, 2.15)) * 0.45 * R * 1.3)
    under_edge = aapx((edge(u) - v) * R)
    crown = dome * under_edge
    # crown shading
    t = smoothstep(-0.61, -1.24, v)
    col = base[None, None, :] * (0.84 + 0.16 * t)[..., None]
    # soft sheen top-left
    sh = np.exp(-1.5 * blob(u, v, -0.14, -1.02, 0.30, 0.125, -20)) * 0.42
    col = col + (WHITE - col) * (sh * crown)[..., None]
    # seams
    for us in (-0.19, 0.23):
        seam = np.exp(-(((u - 0.02 - us * (1.0 + 0.25 * (v + 0.765))) / 0.012)) ** 2) * smoothstep(-0.63, -0.73, v) * smoothstep(-1.17, -1.05, v)
        col = col * (1.0 - 0.16 * seam * crown)[..., None]
    _over_mask(c, box, col, crown)

    # band strip
    strip = aapx((edge(u) - v) * R) * aapx((v - edge(u) - 0.066) * R) * dome
    strip_col = np.broadcast_to(band_c, u.shape + (3,)) * (0.94 + 0.10 * smoothstep(-0.64, -0.97, v))[..., None]
    hi_line = np.exp(-(((v - edge(u) - 0.006) / 0.008)) ** 2)
    strip_col = strip_col + (WHITE - strip_col) * (hi_line * 0.22)[..., None]
    _over_mask(c, box, strip_col, strip)

    # visor
    du = u - 0.425
    dv = v + 0.605
    ca, sa = math.cos(math.radians(10)), math.sin(math.radians(10))
    ur = ca * du + sa * dv
    vr = -sa * du + ca * dv
    vis = aapx((1.0 - superell(ur, vr, 0.425, 0.108, 2.5)) * 0.108 * R * 1.15)
    vcol = np.broadcast_to(visor_c, u.shape + (3,)).copy()
    vcol = vcol * (0.92 + 0.12 * smoothstep(0.05, -0.085, vr))[..., None]
    vgl = np.exp(-(((vr + 0.060) / 0.026) ** 2)) * smoothstep(0.41, 0.27, np.abs(ur - 0.02)) * 0.34
    vcol = vcol + (WHITE - vcol) * vgl[..., None]
    vedge = np.exp(-(((1.0 - superell(ur, vr, 0.425, 0.108, 2.5)) * 0.108) / 0.013) ** 2)
    vcol = vcol + (WHITE - vcol) * (vedge * 0.20)[..., None]
    _over_mask(c, box, vcol, vis)

    # button + embroidered V
    pen = MaskPen(reg, g)
    pen.ellipse(0.02, -1.242, 0.056, 0.050)
    btn = pen.mask()
    _over_mask(c, box, hx("#FFF4E2"), btn)
    pen = MaskPen(reg, g)
    pen.line([(-0.065, -0.955), (0.02, -0.800), (0.105, -0.955)], 0.050)
    emb = pen.mask() * crown
    _over_mask(c, box, hx("#FFF4E2"), emb * 0.96)


# --------------------------------------------------------------------------
# 2) Vee Shades (round sunglasses pushed up on the forehead)
# --------------------------------------------------------------------------
def acc_shades(c, g, accent, look):
    R = g.Rp
    reg = local_region(c, g, -0.92, -1.06, 0.92, -0.40)
    if reg is None:
        return
    x0, y0, x1, y1, X, Y = reg
    u, v = g.loc(X, Y)
    box = (x0, y0, x1, y1)
    gold = hx("#F1D08A")
    gold_d = hx("#C79E52")

    # temples (arms hugging the shell toward the ears)
    pen = MaskPen(reg, g)
    for s in (-1, 1):
        pts = []
        for i in range(13):
            t = i / 12.0
            # quadratic curve from hinge to ear
            p0 = (s * 0.455, -0.845)
            p1 = (s * 0.78, -0.915)
            p2 = (s * 0.895, -0.58)
            x_ = (1 - t) ** 2 * p0[0] + 2 * (1 - t) * t * p1[0] + t * t * p2[0]
            y_ = (1 - t) ** 2 * p0[1] + 2 * (1 - t) * t * p1[1] + t * t * p2[1]
            pts.append((x_, y_))
        pen.line(pts, 0.030)
    arms = pen.mask()
    shadow = blur(arms, 0.020 * R) * 0.30
    _over_mask(c, box, mixc(accent, hx("#1A1730"), 0.6), shadow * aapx((0.12 - v) * R * 0.0 + 1.0))
    _over_mask(c, box, gold_d, arms)

    # bridge
    pen = MaskPen(reg, g)
    pts = [(-0.115 + 0.23 * i / 10.0, -0.885 - 0.055 * math.sin(math.pi * i / 10.0)) for i in range(11)]
    pen.line(pts, 0.034)
    bridge = pen.mask()

    # frame rings + lenses
    frame = np.zeros_like(u)
    lens_mask = np.zeros_like(u)
    lens_col = np.zeros(u.shape + (3,), dtype=np.float32)
    for s in (-1, 1):
        cu, cv, rr = s * 0.285, -0.795, 0.178
        fr_w = 0.040
        du, dv = u - cu, v - cv
        dist = np.sqrt(du * du + dv * dv)
        ring_m = aapx((fr_w * 0.5 - np.abs(dist - rr)) * R)
        frame = np.maximum(frame, ring_m)
        lm = aapx((rr - dist) * R)
        # lens gradient: deep indigo top-left -> violet bottom-right + diagonal streaks
        tl = clip01((du + dv) / (2 * rr) + 0.5)
        lcol = mixp(hx("#3B3568"), hx("#191733"), tl)
        band1 = np.exp(-(((du * 0.866 + dv * 0.5) + 0.035) / 0.030) ** 2)
        band2 = np.exp(-(((du * 0.866 + dv * 0.5) - 0.045) / 0.018) ** 2)
        lcol = lcol + (WHITE - lcol) * (clip01(band1 * 0.42 + band2 * 0.22))[..., None]
        lcol = lcol + (mixc(accent, WHITE, 0.5) - lcol) * (clip01(0.75 - dist / rr) * 0.10)[..., None]
        take = lm > lens_mask
        lens_col = np.where(take[..., None], lcol, lens_col)
        lens_mask = np.maximum(lens_mask, lm)
    # drop shadow under the glasses on the shell
    all_m = clip01(np.maximum(np.maximum(frame, lens_mask), np.maximum(bridge, arms)))
    sh = blur(np.roll(np.roll(all_m, int(0.045 * R), axis=0), int(0.02 * R), axis=1), 0.035 * R) * 0.30
    _over_mask(c, box, mixc(accent, hx("#1C1838"), 0.65), sh)
    _over_mask(c, box, lens_col, lens_mask)
    # frame shading gold
    fcol = np.broadcast_to(gold, u.shape + (3,)) * (0.88 + 0.20 * smoothstep(0.05, -0.9, v))[..., None]
    fsh = np.exp(-1.6 * blob(u, v, -0.34, -0.90, 0.20, 0.07, -15)) * 0.5
    fcol = fcol + (WHITE - fcol) * fsh[..., None]
    _over_mask(c, box, fcol, clip01(np.maximum(np.maximum(frame, bridge), 0.0)))
    # tiny hinge rivets
    pen = MaskPen(reg, g)
    for s in (-1, 1):
        pen.ellipse(s * 0.475, -0.835, 0.026, 0.026)
    _over_mask(c, box, hx("#FFE9B8"), pen.mask())


# --------------------------------------------------------------------------
# 3) Vee Scarf (cream knit scarf with theme-coloured stripes + fluttering tail)
# --------------------------------------------------------------------------
def acc_scarf(c, g, accent, look, phase=0.0):
    R = g.Rp
    reg = local_region(c, g, -1.25, 0.42, 1.00, 1.60)
    if reg is None:
        return
    x0, y0, x1, y1, X, Y = reg
    u, v = g.loc(X, Y)
    box = (x0, y0, x1, y1)
    cream = hx("#F7EFE2")
    cream_d = hx("#D9CCBA")
    stripe = mixc(accent, hx("#FFFFFF"), 0.05)

    def vc(uu):
        return 0.712 + 0.130 * (uu / 0.84) ** 2

    # ---- band around the chin ----
    hb = 0.112
    du_band = np.abs(u) - 0.82
    end_caps = np.sqrt(np.maximum(du_band, 0.0) ** 2 + (v - vc(u)) ** 2)
    inside_band = np.where(np.abs(u) <= 0.82, np.abs(v - vc(u)), end_caps)
    band = aapx((hb - inside_band) * R)
    band *= aapx((v - 0.585) * R)
    tv = clip01((v - (vc(u) - hb)) / (2 * hb))
    knit = 0.5 + 0.5 * np.sin(u * 2 * math.pi / 0.064 + 0.8 * np.sin(v * 24.0))
    col = mixp(cream, cream_d, smoothstep(0.40, 1.0, tv) * 0.85)
    col = col * (0.93 + 0.09 * knit)[..., None]
    col = col + (WHITE - col) * (np.exp(-((tv - 0.07) / 0.09) ** 2) * 0.38)[..., None]
    # one thin accent stripe with a companion pin-line
    for off, wd in ((0.036, 0.017), (0.072, 0.008)):
        sm = np.exp(-(((v - vc(u) - off) / wd) ** 2))
        col = col + (stripe - col) * (sm * 0.88)[..., None]
    _over_mask(c, box, col, band)

    # ---- hanging tail on the left, fluttering ----
    n = 30
    tlen = 0.62
    wtail = 0.140
    tail_pts = []
    for i in range(n + 1):
        t = i / n
        px = -0.50 - 0.40 * t + 0.060 * math.sin(2.0 * math.pi * t + phase) * (0.25 + t)
        py = 0.800 + tlen * t + 0.022 * math.sin(2.0 * math.pi * t + phase + 0.8) * (0.25 + t)
        tail_pts.append((px, py))
    tail = np.zeros_like(u)
    for i, (px, py) in enumerate(tail_pts):
        t = i / n
        rad = wtail * (1.0 - 0.10 * t)
        d2 = (u - px) ** 2 + (v - py) ** 2
        tail = np.maximum(tail, aapx((rad - np.sqrt(d2)) * R))
    # cylindrical shading across the tail + knit rows along its length
    xs_ = [p[0] for p in tail_pts]
    ts_ = [i / n for i in range(n + 1)]
    tv_ = clip01((v - 0.80) / tlen)
    spine_u = np.interp(tv_, ts_, xs_)
    across = clip01((u - spine_u) / wtail * 0.5 + 0.5)
    rows = 0.5 + 0.5 * np.sin((v - 0.80) * 2 * math.pi / 0.060 + u * 3.0)
    tcol = cream + (cream_d - cream) * clip01((across - 0.42) * 1.7)[..., None]
    tcol = tcol * (0.94 + 0.08 * rows)[..., None]
    tcol = tcol + (WHITE - tcol) * (np.exp(-((across - 0.28) / 0.16) ** 2) * 0.16)[..., None]
    tt = clip01((v - 0.80) / tlen)
    for sp, wd in ((0.60, 0.026), (0.69, 0.011)):
        sm = np.exp(-(((tt - sp) / wd) ** 2))
        tcol = tcol + (stripe - tcol) * (sm * 0.88)[..., None]
    # drop shadow of the tail and band on the shell
    sh = blur(clip01(np.maximum(band, tail)), 0.045 * R)
    sh = np.roll(np.roll(sh, int(0.055 * R), axis=0), int(0.03 * R), axis=1) * 0.24
    _over_mask(c, box, mixc(accent, hx("#2A2440"), 0.55), sh * aapx((1.04 - np.sqrt(u * u + v * v)) * R))
    _over_mask(c, box, tcol, tail)

    # ---- knot where the tail leaves the band ----
    kx, ky, kr = -0.475, 0.800, 0.118
    kd = np.sqrt((u - kx) ** 2 + (v - ky) ** 2)
    knot = aapx((kr - kd + 0.006 * np.sin(np.arctan2(v - ky, u - kx) * 7 + 1.0)) * R)
    kt = clip01(((u - kx) * -0.5 + (v - ky) * 0.6) / (2 * kr) + 0.55)
    kcol = cream + (cream_d - cream) * kt[..., None]
    kr_rows = 0.5 + 0.5 * np.sin((v - ky) * 2 * math.pi / 0.050 + (u - kx) * 6.0)
    kcol = kcol * (0.93 + 0.09 * kr_rows)[..., None]
    kcol = kcol + (WHITE - kcol) * (np.exp(-2.4 * blob(u, v, kx - 0.035, ky - 0.045, 0.05, 0.035, -30)) * 0.45)[..., None]
    _over_mask(c, box, kcol, knot)
    _over_mask(c, box, cream_d, knot * clip01(0.35 * np.exp(-((kd - kr * 0.86) / 0.012) ** 2)))

    # ---- fringe at the tail end ----
    pen = MaskPen(reg, g)
    ex, ey = tail_pts[-1]
    for k in (-1.5, -0.5, 0.5, 1.5):
        fx_ = ex - 0.045 + k * 0.058
        pen.line([(fx_, ey - 0.02), (fx_ - 0.060 + 0.02 * math.sin(phase + k), ey + 0.115)], 0.032)
    fr = pen.mask() * aapx((1.50 - v) * R) * aapx((np.abs(u) + 0.0 + 1.25) * R)
    _over_mask(c, box, mixc(cream, cream_d, 0.35), fr)


# --------------------------------------------------------------------------
# 4) Vee Sleep Mask (silk night mask over the eyes, smile peeking out)
# --------------------------------------------------------------------------
def acc_sleepmask(c, g, accent, look):
    R = g.Rp
    reg = local_region(c, g, -0.98, -0.56, 0.98, 0.20)
    if reg is None:
        return
    x0, y0, x1, y1, X, Y = reg
    u, v = g.loc(X, Y)
    box = (x0, y0, x1, y1)
    silk = hx("#2E2C5E")
    silk_hi = hx("#4E4B8C")
    silk_lo = hx("#1D1B42")
    piping = mixc(accent, hx("#EDE8FF"), 0.62)

    # strap toward both ears (behind the mask body)
    pen = MaskPen(reg, g)
    for s in (-1, 1):
        p0 = (s * 0.60, -0.20)
        p1 = (s * 0.86, -0.24)
        p2 = (s * 0.985, -0.06)
        pts = []
        for i in range(11):
            t = i / 10.0
            x_ = (1 - t) ** 2 * p0[0] + 2 * (1 - t) * t * p1[0] + t * t * p2[0]
            y_ = (1 - t) ** 2 * p0[1] + 2 * (1 - t) * t * p1[1] + t * t * p2[1]
            pts.append((x_, y_))
        pen.line(pts, 0.085)
    strap = pen.mask()
    # strap stripe
    _over_mask(c, box, silk, strap)
    if True:
        pen = MaskPen(reg, g)
        for s in (-1, 1):
            p0 = (s * 0.60, -0.20)
            p1 = (s * 0.86, -0.24)
            p2 = (s * 0.985, -0.06)
            pts = []
            for i in range(11):
                t = i / 10.0
                x_ = (1 - t) ** 2 * p0[0] + 2 * (1 - t) * t * p1[0] + t * t * p2[0]
                y_ = (1 - t) ** 2 * p0[1] + 2 * (1 - t) * t * p1[1] + t * t * p2[1]
                pts.append((x_, y_ + 0.012))
            pen.line(pts, 0.020)
        _over_mask(c, box, piping, pen.mask() * strap)

    # mask body: soft union of two eye bumps + bridge
    bom = np.maximum.reduce([
        aapx((1.0 - superell(u + 0.285, v + 0.185, 0.395, 0.285, 2.7)) * 0.285 * R * 1.2),
        aapx((1.0 - superell(u - 0.285, v + 0.185, 0.395, 0.285, 2.7)) * 0.285 * R * 1.2),
        aapx((1.0 - superell(u, v + 0.185, 0.34, 0.27, 2.6)) * 0.27 * R * 1.2),
    ])
    # drop shadow of mask on the screen
    sh = blur(bom, 0.040 * R)
    sh = np.roll(sh, int(0.035 * R), axis=0) * 0.45
    _over_mask(c, box, hx("#0E0C1E"), sh)
    # silk shading: light from top-left
    tt = smoothstep(-0.48, 0.08, v)
    mcol = mix3(np.broadcast_to(silk_hi, u.shape + (3,)).copy(), silk_lo, tt * 0.85)
    mcol = mix3(mcol, silk, 0.25)
    # glossy sheen
    sh1 = np.exp(-1.7 * blob(u, v, -0.24, -0.36, 0.30, 0.085, -14)) * 0.42
    sh2 = np.exp(-2.2 * blob(u, v, 0.33, -0.37, 0.16, 0.055, 10)) * 0.22
    mcol = mcol + (WHITE - mcol) * (clip01(sh1 + sh2))[..., None]
    # piping along the outline (distance to the mask edge)
    inner = np.maximum.reduce([
        aapx((1.0 - superell(u + 0.285, v + 0.185, 0.395 - 0.038, 0.285 - 0.038, 2.7)) * 0.25 * R * 1.2),
        aapx((1.0 - superell(u - 0.285, v + 0.185, 0.395 - 0.038, 0.285 - 0.038, 2.7)) * 0.25 * R * 1.2),
        aapx((1.0 - superell(u, v + 0.185, 0.34 - 0.038, 0.27 - 0.038, 2.6)) * 0.23 * R * 1.2),
    ])
    pipe = clip01(bom - inner)
    _over_mask(c, box, mcol, bom)
    _over_mask(c, box, piping, pipe * 0.95)

    # embroidery: crescent moon + two stars (cream thread)
    pen = MaskPen(reg, g)
    # crescent = big circle minus offset circle
    pen.ellipse(-0.30, -0.205, 0.070, 0.070, fill=255)
    moon_full = pen.mask()
    pen = MaskPen(reg, g)
    pen.ellipse(-0.30 + 0.034, -0.205 - 0.022, 0.060, 0.060, fill=255)
    moon_cut = pen.mask()
    moon = clip01(moon_full - moon_cut)
    _over_mask(c, box, hx("#FFF1D6"), moon)
    pen = MaskPen(reg, g)
    # little four-point star (two thin diamonds)
    for (sx, sy, ss) in ((-0.375, -0.30, 0.034), (-0.175, -0.25, 0.024), (0.30, -0.30, 0.028), (0.395, -0.23, 0.018)):
        pen.poly([(sx, sy - ss), (sx + ss * 0.28, sy), (sx, sy + ss), (sx - ss * 0.28, sy)])
        pen.poly([(sx - ss, sy), (sx, sy + ss * 0.28), (sx + ss, sy), (sx, sy - ss * 0.28)])
    _over_mask(c, box, hx("#FFF1D6"), pen.mask() * bom)


# --------------------------------------------------------------------------
# 5) Vee Party Hat (striped cone + pompom) + confetti is an FX
# --------------------------------------------------------------------------
def acc_partyhat(c, g, accent, look):
    R = g.Rp
    reg = local_region(c, g, -0.62, -1.86, 0.72, -0.74)
    if reg is None:
        return
    x0, y0, x1, y1, X, Y = reg
    u, v = g.loc(X, Y)
    box = (x0, y0, x1, y1)
    cream = hx("#FFF3E0")
    c1 = mixc(accent, hx("#FF6FA5"), 0.0)        # theme accent
    c2 = hx("#FFC857")                           # warm gold alternate stripe

    # tilted cone: apex (0.14, -1.70), base centre (0.01, -1.00)
    apex = (0.14, -1.70)
    base_c = (0.01, -1.00)
    rb = 0.335
    # half-width at height v (linear from apex to base), small curve
    def halfw(vv):
        return rb * clip01((vv - apex[1]) / (base_c[1] - apex[1]))

    axis = lambda vv: apex[0] + (base_c[0] - apex[0]) * clip01((vv - apex[1]) / (base_c[1] - apex[1]))
    du = u - axis(v)
    cone = aapx((halfw(v) - np.abs(du)) * R) * aapx((v - apex[1]) * R) * aapx((base_c[1] + 0.078 - v) * R)
    # rounded base lip (ellipse bottom)
    lip = aapx((v - base_c[1]) * R) * aapx((1.0 - superell(u - base_c[0], (v - base_c[1]) / 0.36, rb, 0.078 * 0.36 / 0.36, 2.4)) * 0.078 * R)
    lip = lip * aapx((v - base_c[1] + 0.005) * R)
    cone = np.maximum(cone, lip)
    # diagonal stripes
    ph = (u * 0.85 + v * 0.80) * 2 * math.pi / 0.185
    stripe = smoothstep(-0.25, 0.25, np.sin(ph))
    col = c2[None, None, :] * (1 - stripe[..., None]) + c1[None, None, :] * stripe[..., None]
    # cream trim bands
    trim = np.exp(-(((v - (base_c[1] - 0.01)) / 0.030) ** 2))
    col = col + (cream - col) * (trim * 0.9)[..., None]
    # shading: left lit, right shaded; gloss streak
    across = clip01(du / np.maximum(halfw(v), 1e-3) * 0.5 + 0.5)
    shade = 0.80 + 0.30 * smoothstep(0.95, 0.15, across)
    col = col * shade[..., None]
    gl = np.exp(-(((across - 0.30) / 0.10) ** 2)) * 0.28
    col = col + (WHITE - col) * (gl * cone)[..., None]
    # drop shadow on shell
    sh = blur(cone, 0.05 * R)
    sh = np.roll(sh, int(0.06 * R), axis=0) * 0.28 * aapx((1.03 - np.sqrt(u * u + v * v)) * R)
    _over_mask(c, box, mixc(accent, hx("#1C1838"), 0.6), sh)
    _over_mask(c, box, col, cone)

    # pompom
    pcol_hi = hx("#FFE7C2")
    pcol_lo = hx("#E9B97E")
    pd = np.sqrt((u - apex[0]) ** 2 + (v - apex[1] + 0.015) ** 2)
    pom = aapx((0.092 - pd + 0.008 * np.sin(np.arctan2(v - apex[1], u - apex[0]) * 9)) * R)
    tt = clip01(((u - apex[0]) + (v - apex[1])) / 0.24 + 0.55)
    pcol = mixp(pcol_hi, pcol_lo, tt)
    _over_mask(c, box, pcol, pom)
    # fluffy texture dots
    _over_mask(c, box, WHITE, pom * clip01(0.35 * np.exp(-3.0 * blob(u, v, apex[0] - 0.03, apex[1] - 0.045, 0.04, 0.03, -30))))


# --------------------------------------------------------------------------
# 6) Vee Pins (enamel pins on the chin shell)
# --------------------------------------------------------------------------
PIN_STYLES = {
    "star":  ("#FFC857", "#FFF6DC"),
    "bolt":  ("#1F8E6E", "#FFF6DC"),
    "flame": ("#FF6B5E", "#FFF6DC"),
    "shield": ("#4C6FDF", "#FFF6DC"),
    "moon":  ("#3A3782", "#FFF6DC"),
    "heart": ("#F0508C", "#FFF6DC"),
    "leaf":  ("#39A86B", "#FFF6DC"),
    "mic":   ("#5A4AB0", "#FFF6DC"),
}


def _pin_icon_mask(pen: MaskPen, kind: str, cu, cv, s):
    """Draw the cream icon of a pin (s = pin radius in R units)."""
    if kind == "star":
        pts = []
        for i in range(10):
            a = -math.pi / 2 + i * math.pi / 5
            r = s * (0.62 if i % 2 == 0 else 0.27)
            pts.append((cu + r * math.cos(a), cv + r * math.sin(a)))
        pen.poly(pts)
    elif kind == "bolt":
        pen.poly([(cu + 0.08 * s, cv - 0.62 * s), (cu - 0.26 * s, cv + 0.06 * s), (cu - 0.02 * s, cv + 0.06 * s),
                  (cu - 0.10 * s, cv + 0.62 * s), (cu + 0.28 * s, cv - 0.10 * s), (cu + 0.03 * s, cv - 0.10 * s)])
    elif kind == "flame":
        pts = [(cu, cv - 0.62 * s), (cu + 0.28 * s, cv - 0.20 * s), (cu + 0.42 * s, cv + 0.14 * s), (cu + 0.30 * s, cv + 0.46 * s),
               (cu, cv + 0.60 * s), (cu - 0.30 * s, cv + 0.46 * s), (cu - 0.42 * s, cv + 0.14 * s), (cu - 0.22 * s, cv - 0.14 * s), (cu - 0.10 * s, cv + 0.06 * s)]
        pen.poly(pts)
    elif kind == "shield":
        pts = [(cu - 0.46 * s, cv - 0.42 * s), (cu, cv - 0.58 * s), (cu + 0.46 * s, cv - 0.42 * s), (cu + 0.44 * s, cv + 0.08 * s),
               (cu, cv + 0.60 * s), (cu - 0.44 * s, cv + 0.08 * s)]
        pen.poly(pts)
    elif kind == "moon":
        pen.ellipse(cu - 0.06 * s, cv, 0.50 * s, 0.50 * s)
    elif kind == "heart":
        pen.ellipse(cu - 0.22 * s, cv - 0.14 * s, 0.27 * s, 0.27 * s)
        pen.ellipse(cu + 0.22 * s, cv - 0.14 * s, 0.27 * s, 0.27 * s)
        pen.poly([(cu - 0.47 * s, cv + 0.0 * s), (cu + 0.47 * s, cv + 0.0 * s), (cu, cv + 0.58 * s)])
    elif kind == "leaf":
        pen.ellipse(cu, cv, 0.30 * s, 0.56 * s, rot=35)
    elif kind == "mic":
        pen.ellipse(cu, cv - 0.26 * s, 0.19 * s, 0.31 * s)
        pen.line([(cu, cv + 0.02 * s), (cu, cv + 0.30 * s)], 0.12 * s)
        pts = [(cu + 0.32 * s * math.cos(math.radians(a)), cv - 0.12 * s + 0.32 * s * math.sin(math.radians(a))) for a in range(10, 171, 16)]
        pen.line(pts, 0.105 * s)
        pen.line([(cu, cv + 0.16 * s), (cu, cv + 0.52 * s)], 0.12 * s)
        pen.line([(cu - 0.20 * s, cv + 0.52 * s), (cu + 0.20 * s, cv + 0.52 * s)], 0.12 * s)


def _draw_pin(c, g, cu, cv, s, kind, shadow=True):
    """Enamel pin centred (cu, cv) with radius s (R units)."""
    R = g.Rp
    reg = local_region(c, g, cu - s * 2.2, cv - s * 2.2, cu + s * 2.2, cv + s * 2.3, pad=0.0)
    if reg is None:
        return
    x0, y0, x1, y1, X, Y = reg
    u, v = g.loc(X, Y)
    box = (x0, y0, x1, y1)
    fill, icon = PIN_STYLES[kind]
    fillc = hx(fill)
    iconc = hx(icon)
    rim = hx("#FBF6EC")
    du, dv = u - cu, v - cv
    dist = np.sqrt(du * du + dv * dv)
    outer = aapx((s - dist) * R)
    inner = aapx((s * 0.80 - dist) * R)
    if shadow:
        sh = np.exp(-3.2 * (((du - 0.07 * s) ** 2 + (dv - 0.11 * s) ** 2) / (s * s)))
        _over_mask(c, box, mixc(hx("#2A2440"), hx("#6A6280"), 0.4), sh * 0.28)
    _over_mask(c, box, rim, outer)
    # enamel fill with domed shading
    tt = clip01((du + dv) / (2.2 * s) + 0.5)
    fcol = mix3(np.broadcast_to(mixc(fillc, WHITE, 0.28), u.shape + (3,)).copy(), mixc(fillc, hx("#1A1730"), 0.22), tt)
    _over_mask(c, box, fcol, inner)
    # icon
    pen = MaskPen(reg, g)
    _pin_icon_mask(pen, kind, cu, cv, s * 0.80)
    icon_m = pen.mask() * inner
    if kind == "moon":
        pen = MaskPen(reg, g)
        pen.ellipse(cu - 0.06 * s + 0.11 * s, cv - 0.07 * s, 0.42 * s, 0.42 * s)
        icon_m = clip01(icon_m - pen.mask())
        pen = MaskPen(reg, g)
        pen.ellipse(cu + 0.34 * s, cv - 0.30 * s, 0.085 * s, 0.085 * s)
        icon_m = np.maximum(icon_m, pen.mask() * inner)
    elif kind == "leaf":
        pen = MaskPen(reg, g)
        pen.line([(cu - 0.22 * s, cv + 0.22 * s), (cu + 0.26 * s, cv - 0.24 * s)], 0.09 * s)
        stem = pen.mask()
        icon_m = clip01(icon_m - stem)
        pen = MaskPen(reg, g)
        pen.line([(cu - 0.30 * s, cv + 0.36 * s), (cu - 0.10 * s, cv + 0.10 * s)], 0.10 * s)
        icon_m = np.maximum(icon_m, pen.mask() * inner)
    _over_mask(c, box, iconc, icon_m)
    # glass dome specular
    spec = np.exp(-2.6 * blob(u, v, cu - 0.36 * s, cv - 0.40 * s, 0.34 * s, 0.20 * s, -35)) * outer
    _over_mask(c, box, WHITE, spec * 0.55)


def acc_pins(c, g, accent, look):
    pins = look.fx.get("pins") or ["star", "heart"]
    slots = [(0.405, 0.690, 0.082), (0.225, 0.800, 0.072), (0.520, 0.560, 0.000)]
    for kind, (cu, cv, s) in zip(pins, slots):
        if s > 0 and kind:
            _draw_pin(c, g, cu, cv, s, kind)


# --------------------------------------------------------------------------
# FX layer (confetti, sparkles, sparks, hearts, mute badge...)
# --------------------------------------------------------------------------
def _star4_mask(u, v, cu, cv, s, R):
    """Four-point glint star centred (cu, cv), half-size s (R units)."""
    du = np.abs(u - cu) / s
    dv = np.abs(v - cv) / s
    f = np.sqrt(du) + np.sqrt(dv)
    return aapx((1.0 - f) * s * 0.62 * R) * 0.98


def fx_confetti(c, g, phase, count=46, seed=3):
    R = g.Rp
    rng = np.random.default_rng(seed)
    cols = [hx("#FF6FA5"), hx("#FFC857"), hx("#6FD6C2"), hx("#8C7BFF"), hx("#FF8F6B"), hx("#FFFFFF")]
    reg = local_region(c, g, -1.70, -1.95, 1.85, 1.22, pad=0.0)
    if reg is None:
        return
    x0, y0, x1, y1, X, Y = reg
    u, v = g.loc(X, Y)
    box = (x0, y0, x1, y1)
    # pre-generate particle descriptors
    for i in range(count):
        r = np.random.default_rng(seed * 1000 + i)
        u0 = r.uniform(-1.55, 1.65)
        v0 = r.uniform(-1.80, -0.55)
        speed = r.uniform(0.55, 1.15)
        sway = r.uniform(0.05, 0.16)
        freq = r.uniform(1.0, 2.4)
        ph = r.uniform(0, 2 * math.pi)
        size = r.uniform(0.045, 0.085)
        rot = r.uniform(0, math.pi)
        spin = r.uniform(-2.5, 2.5)
        col = cols[int(r.integers(0, len(cols)))]
        shape = int(r.integers(0, 3))
        # 2s loop: rise in first half, fall in second (confetti pops up then rains)
        vv = v0 + speed * phase * 2.4
        uu = u0 + sway * math.sin(2 * math.pi * freq * phase + ph)
        # wrap when below floor
        vv = -1.9 + ((vv + 1.9) % 2.9)
        fade = 1.0
        if vv > 0.95:
            fade = clip01((1.16 - vv) / 0.21)
        if vv < -1.45:
            fade = clip01((vv + 1.65) / 0.20)
        rr = rot + spin * phase * 2 * math.pi
        du, dv = u - uu, v - vv
        ca, sa = math.cos(rr), math.sin(rr)
        a1 = ca * du + sa * dv
        b1 = -sa * du + ca * dv
        if shape == 0:      # rectangle
            m = aapx((size * 0.55 - np.abs(a1)) * R) * aapx((size * 0.30 - np.abs(b1)) * R)
        elif shape == 1:    # circle
            m = aapx((size * 0.42 - np.sqrt(du * du + dv * dv)) * R)
        else:               # ribbon (thin long strip)
            m = aapx((size * 0.75 - np.abs(a1)) * R) * aapx((size * 0.16 - np.abs(b1)) * R)
        _over_mask(c, box, col, m * fade * 0.95)


def fx_sparkles(c, g, phase, specs, color=None, accent=None):
    """specs: list of (u, v, size, frequency(cycles), phase_offset, peak01)."""
    R = g.Rp
    col = color if color is not None else hx("#FFFFFF")
    gcol = mixc(accent, WHITE, 0.55) if accent is not None else col
    for (cu, cv, s, freq, off, peak) in specs:
        tw = 0.5 + 0.5 * math.sin(2 * math.pi * (freq * phase + off))
        tw = tw ** 1.5
        if tw < 0.04:
            continue
        ss = s * (0.55 + 0.55 * tw)
        pad = ss * 2.2 + 0.12
        reg = local_region(c, g, cu - pad, cv - pad, cu + pad, cv + pad, pad=0.0)
        if reg is None:
            continue
        x0, y0, x1, y1, X, Y = reg
        u, v = g.loc(X, Y)
        m = _star4_mask(u, v, cu, cv, ss, R) * tw * peak
        gl = blur(m, 0.055 * R) * 1.15
        c.over((x0, y0, x1, y1), np.broadcast_to(gcol, u.shape + (3,)), clip01(gl), mode="screen")
        c.over((x0, y0, x1, y1), np.broadcast_to(col, u.shape + (3,)), clip01(m))


def fx_hearts(c, g, phase, count=6, seed=11):
    """Small glowing hearts drifting up along both sides of Vee (kept in frame)."""
    R = g.Rp
    for i in range(count):
        r = np.random.default_rng(seed * 100 + i)
        side = -1 if i % 2 == 0 else 1
        u0 = side * r.uniform(0.92, 1.42)
        v0 = r.uniform(0.15, 0.62)
        rise = r.uniform(0.95, 1.32)
        sway = r.uniform(0.05, 0.13)
        freq = r.uniform(0.7, 1.3)
        ph = r.uniform(0, 2 * math.pi)
        size = r.uniform(0.095, 0.150)
        t = (phase + i / count) % 1.0
        vv = v0 - rise * t
        uu = u0 + sway * math.sin(2 * math.pi * freq * t + ph) - side * 0.10 * t
        fade = smoothstep(0.0, 0.14, t) * (1.0 - smoothstep(0.66, 1.0, t))
        if fade < 0.02:
            continue
        s = size * (0.72 + 0.38 * t)
        pad = s * 2.0
        reg = local_region(c, g, uu - pad, vv - pad, uu + pad, vv + pad, pad=0.0)
        if reg is None:
            continue
        x0, y0, x1, y1, X, Y = reg
        u, v = g.loc(X, Y)
        x = (u - uu) / s
        y = -(v - vv) / s + 0.12
        f = (x * x + y * y - 1.0) ** 3 - x * x * y ** 3
        m = clip01(-f * 9.0 + 0.5) * fade
        if m.max() <= 0:
            continue
        col = mixp(hx("#FF6FA5"), hx("#FFC2D8"), clip01((v - vv) / s * 0.35 + 0.55))
        gl = blur(m, 0.075 * R) * 0.75
        c.over((x0, y0, x1, y1), np.broadcast_to(hx("#FF8FBC"), u.shape + (3,)), clip01(gl), mode="screen")
        c.over((x0, y0, x1, y1), col, clip01(m))


def fx_charge(c, g, phase, level=1.0):
    """Charging sparks: green-white lightning bolts orbiting Vee on the ring plane."""
    R = g.Rp
    reg = local_region(c, g, -1.55, -1.50, 1.55, 1.30, pad=0.0)
    if reg is None:
        return
    x0, y0, x1, y1, X, Y = reg
    box = (x0, y0, x1, y1)
    green = hx("#1E9C7A")
    bright = hx("#E4FFF4")
    pen_core = MaskPen(reg, g)
    pen_dots = MaskPen(reg, g)
    n = 8
    for i in range(n):
        ti = (phase + i / n) % 1.0
        fade = math.sin(math.pi * ti) ** 0.75
        if fade < 0.05:
            continue
        ang = 2 * math.pi * (i / n) + 0.9 * ti + 0.5
        rad = 1.14 + 0.24 * math.sin(2 * math.pi * (phase + i * 0.41)) + 0.10 * ti
        cu = rad * math.cos(ang) * 1.10
        cv = rad * math.sin(ang) * 0.86 - 0.20 * ti + 0.06
        s = (0.50 + 0.50 * fade) * 0.150
        rot = 0.45 * math.sin(2 * math.pi * (phase + i * 0.21))
        pts = [(0.10, -0.95), (-0.50, 0.10), (-0.06, 0.10), (-0.22, 0.95), (0.52, -0.20), (0.06, -0.20), (0.34, -0.95)]
        ca, sa = math.cos(rot), math.sin(rot)
        tp = [(cu + s * (ca * px - sa * py), cv + s * (sa * px + ca * py)) for px, py in pts]
        pen_core.poly(tp, fill=int(255 * fade))
    m_bolts = pen_core.mask()
    # orbiting round sparks (smaller, opposite direction)
    for i in range(7):
        ti = (phase + i / 7.0 + 0.35) % 1.0
        fade = math.sin(math.pi * ti) ** 0.8
        if fade < 0.05:
            continue
        ang = -2 * math.pi * (i / 7.0) - 1.1 * ti + 1.2
        rad = 1.22 + 0.16 * math.sin(2 * math.pi * (phase * 2 + i * 0.3))
        cu = rad * math.cos(ang) * 1.08
        cv = rad * math.sin(ang) * 0.82 + 0.05
        pen_dots.ellipse(cu, cv, 0.036 + 0.02 * fade, 0.036 + 0.02 * fade, fill=int(255 * fade))
    m_dots = pen_dots.mask()
    # soft glow of the whole spark cloud
    gl_all = blur(np.maximum(m_bolts, m_dots), 0.085 * R)
    c.over(box, np.broadcast_to(mixc(green, bright, 0.25), m_bolts.shape + (3,)), clip01(gl_all * 1.15), mode="screen")
    # bright cores (bolts slightly green-tinted white, dots white-green)
    _over_mask(c, box, mixc(bright, WHITE, 0.35), m_bolts)
    _over_mask(c, box, bright, m_dots)


def fx_mute_badge(c, g, accent):
    """Round 'mic muted' badge pinned at the lower-right of Vee (state indicator)."""
    R = g.Rp
    cu, cv, s = 0.985, 0.70, 0.215
    reg = local_region(c, g, cu - s * 2.1, cv - s * 2.1, cu + s * 2.1, cv + s * 2.1, pad=0.0)
    if reg is None:
        return
    x0, y0, x1, y1, X, Y = reg
    u, v = g.loc(X, Y)
    box = (x0, y0, x1, y1)
    du, dv = u - cu, v - cv
    dist = np.sqrt(du * du + dv * dv)
    # soft shadow + badge disc
    sh = np.exp(-4.0 * (((du - 0.05) ** 2 + (dv - 0.09) ** 2) / (s * s))) * 0.30
    _over_mask(c, box, hx("#2A2440"), sh)
    disc = aapx((s - dist) * R)
    ring = aapx((s - dist) * R) * (1.0 - aapx((s * 0.88 - dist) * R))
    col = mixp(hx("#2B2850"), hx("#3D3970"), clip01((du + dv) / (2 * s) + 0.5))
    _over_mask(c, box, col, disc)
    _over_mask(c, box, mixc(accent, hx("#EDE8FF"), 0.55), ring)
    # mic glyph (cream) + slash
    pen = MaskPen(reg, g)
    k = s * 0.62
    pen.ellipse(cu, cv - 0.22 * k, 0.28 * k, 0.46 * k)
    pen.line([(cu, cv + 0.16 * k), (cu, cv + 0.58 * k)], 0.16 * k)
    # cradle arc
    pts = [(cu + 0.48 * k * math.cos(math.radians(a)), cv - 0.10 * k + 0.48 * k * math.sin(math.radians(a))) for a in range(20, 161, 10)]
    pen.line(pts, 0.14 * k)
    mic = pen.mask()
    _over_mask(c, box, hx("#FFF6EC"), mic * 0.95)
    # slash
    pen = MaskPen(reg, g)
    pen.line([(cu - 0.50 * k, cv - 0.52 * k), (cu + 0.50 * k, cv + 0.52 * k)], 0.20 * k)
    slash = pen.mask()
    _over_mask(c, box, hx("#2B2850"), slash * aapx((s * 0.92 - dist) * R))
    _over_mask(c, box, hx("#FF8FA3"), slash * 0.92)


def _accessory_impl(c, g, accent, look, only):
    names = [only] if only else list(look.accessories or ())
    phase = look.fx.get("scarf_wave", 0.0)
    for name in names:
        if name == "scarf":
            acc_scarf(c, g, accent, look, phase=phase)
        elif name == "cap":
            acc_cap(c, g, accent, look)
        elif name == "shades":
            acc_shades(c, g, accent, look)
        elif name == "partyhat":
            acc_partyhat(c, g, accent, look)
        elif name == "sleepmask":
            acc_sleepmask(c, g, accent, look)
        elif name == "pins":
            acc_pins(c, g, accent, look)


def _fx_impl(c, g, accent, look):
    fx = look.fx or {}
    phase = fx.get("phase", 0.0)
    if fx.get("confetti"):
        fx_confetti(c, g, phase, count=fx.get("confetti_count", 46), seed=fx.get("confetti_seed", 3))
    if fx.get("sparks"):
        fx_charge(c, g, phase)
    if fx.get("hearts"):
        fx_hearts(c, g, phase, count=fx.get("hearts_count", 5))
    if fx.get("sparkles"):
        col = fx.get("sparkle_color")
        fx_sparkles(c, g, phase, fx["sparkles"], color=col, accent=accent)
    if fx.get("mute_badge"):
        fx_mute_badge(c, g, accent)


_ACCESSORY_IMPL = _accessory_impl
_FX_IMPL = _fx_impl

