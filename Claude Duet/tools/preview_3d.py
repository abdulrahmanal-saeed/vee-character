"""Still pictures of the 3D Vee (3d/preview.png) without a GPU: a small numpy ray tracer
that uses the same shapes and numbers as tools/build_glb.py (sphere shell, screen projected
from the front with the face texture, ellipsoid ears, tilted orbit rings, floor shadow).
It is only for the README picture and to check the model; the real renderer is 3d/index.html.

Run from the repo root:  python "Claude Duet/tools/preview_3d.py"   (numpy + Pillow)
"""
import math
from pathlib import Path

import numpy as np
from PIL import Image

ROOT = Path(__file__).resolve().parents[1]
FACE = np.asarray(Image.open(ROOT / "3d" / "textures" / "face.png").convert("RGBA")).astype(np.float32) / 255
EARS = {"silver": (0.85, 0.85, 0.89), "gold": (0.79, 0.64, 0.33), "copper": (0.75, 0.44, 0.25), "ice": (0.87, 0.95, 1.0)}


def hexrgb(h):
    h = h.lstrip("#"); return np.array([int(h[i:i + 2], 16) / 255 for i in (0, 2, 4)])


def rot_y(a):
    c, s = math.cos(a), math.sin(a); return np.array([[c, 0, s], [0, 1, 0], [-s, 0, c]])


def rot_x(a):
    c, s = math.cos(a), math.sin(a); return np.array([[1, 0, 0], [0, c, -s], [0, s, c]])


def rot_z(a):
    c, s = math.cos(a), math.sin(a); return np.array([[c, -s, 0], [s, c, 0], [0, 0, 1]])


def env(d):  # soft studio: bright top, lavender floor bounce
    t = np.clip(d[..., 1] * 0.5 + 0.5, 0, 1)[..., None]
    return (1 - t) * np.array([0.55, 0.52, 0.66]) + t * np.array([1.0, 1.0, 1.0])


def render(yaw=0.0, size=700, accent="#614FAF", ear="silver"):
    H = W = size
    eye = np.array([0.0, 0.35, 6.4]); fov = math.radians(30)
    ys, xs = np.mgrid[0:H, 0:W]
    px = (xs + 0.5) / W * 2 - 1; py = 1 - (ys + 0.5) / H * 2
    f = math.tan(fov / 2)
    fwd = -eye / np.linalg.norm(eye); right = np.cross(fwd, [0, 1, 0]); right /= np.linalg.norm(right); up = np.cross(right, fwd)
    d = fwd + px[..., None] * f * right + py[..., None] * f * up
    d /= np.linalg.norm(d, axis=-1, keepdims=True)
    R = rot_y(yaw); Ri = R.T  # model rotation (head + body turn together for the picture)
    o_l = Ri @ eye; d_l = d @ R  # ray in model space (row vectors: d @ R == (R^T d))

    img = np.ones((H, W, 3)) * np.array([0.965, 0.96, 0.975])
    depth = np.full((H, W), np.inf)
    # floor shadow
    t = (-1.5 - eye[1]) / d[..., 1]
    hit = (t > 0)
    pxz = eye[None, None, :] + d * t[..., None]
    r2 = (pxz[..., 0] / 1.05) ** 2 + (pxz[..., 2] / 1.05) ** 2
    sh = np.clip(1 - r2, 0, 1) ** 1.5 * 0.45 * hit
    img *= (1 - sh[..., None] * np.array([0.62, 0.65, 0.5]))

    def sphere_hit(o, dd, c, sc):  # ellipsoid centre c, semi-axes sc (model space)
        oo = (o - c) / sc; dv = dd / sc
        a = np.sum(dv * dv, -1); b = 2 * np.sum(oo * dv, -1); cc = np.sum(oo * oo) - 1
        disc = b * b - 4 * a * cc
        tt = np.where(disc > 0, (-b - np.sqrt(np.maximum(disc, 0))) / (2 * a), np.inf)
        tt = np.where(tt > 0, tt, np.inf)
        p = o + dd * tt[..., None]
        n = (p - c) / sc ** 2; n /= np.linalg.norm(n, axis=-1, keepdims=True) + 1e-9
        return tt, p, n

    L = np.array([-0.5, 0.8, 0.6]); L /= np.linalg.norm(L)
    Lm = Ri @ L
    view = -d_l

    # shell + screen
    t_s, p_s, n_s = sphere_hit(o_l, d_l, np.zeros(3), np.ones(3))
    base = 1 - (1 - hexrgb(accent)) * 0.45
    base = hexrgb(accent) + (np.ones(3) - hexrgb(accent)) * 0.55
    diff = np.clip(np.sum(n_s * Lm, -1), 0, 1)[..., None]
    refl = d_l - 2 * np.sum(d_l * n_s, -1, keepdims=True) * n_s
    fres = (1 - np.clip(np.sum(n_s * view, -1), 0, 1))[..., None] ** 3
    hv = (Lm + view) / np.linalg.norm(Lm + view, axis=-1, keepdims=True)
    spec = np.clip(np.sum(n_s * hv, -1), 0, 1)[..., None] ** 120
    col = base * (0.55 + 0.5 * diff) + env(refl @ R.T) * 0.25 * (0.3 + fres) + spec * 1.2
    # screen texture: front projection of the 2D screen rectangle
    u = (p_s[..., 0] * 300 + 500 - 271) / 458; v = (-p_s[..., 1] * 300 + 500 - 331) / 338
    ins = (u >= 0) & (u <= 1) & (v >= 0) & (v <= 1) & (p_s[..., 2] > 0)
    ui = np.clip((u * (FACE.shape[1] - 1)).astype(int), 0, FACE.shape[1] - 1)
    vi = np.clip((v * (FACE.shape[0] - 1)).astype(int), 0, FACE.shape[0] - 1)
    tex = FACE[vi, ui]
    a = (tex[..., 3:4] > 0.5) & ins[..., None]
    gloss = spec * 0.9 + env(refl @ R.T) * 0.08 * fres
    col = np.where(a, tex[..., :3] + gloss, col)
    m = t_s < depth; img[m] = np.clip(col[m], 0, 1); depth[m] = t_s[m]

    # ears
    ec = np.array(EARS[ear])
    for sx in (-1, 1):
        for c, sc, tint in ((np.array([sx * 0.93, 0, 0]), np.array([0.15, 0.447, 0.4]), ec), (np.array([sx * 1.055, 0, 0]), np.array([0.05, 0.34, 0.3]), ec * 0.82)):
            t_e, p_e, n_e = sphere_hit(o_l, d_l, c, sc)
            refl = d_l - 2 * np.sum(d_l * n_e, -1, keepdims=True) * n_e
            hv = (Lm + view) / np.linalg.norm(Lm + view, axis=-1, keepdims=True)
            sp = np.clip(np.sum(n_e * hv, -1), 0, 1)[..., None] ** 40
            ce = tint * (0.35 + 0.65 * env(refl @ R.T)) + sp * 0.8
            m = t_e < depth; img[m] = np.clip(ce[m], 0, 1); depth[m] = t_e[m]

    # orbit rings: sample points, project, depth-test against what is already drawn
    Rr = 392 / 300
    for zdeg in (-15, 15):
        M = rot_z(math.radians(zdeg)) @ rot_x(math.radians(17.5))
        th = np.linspace(0, 2 * math.pi, 4000)
        pts = np.stack([Rr * np.cos(th), np.zeros_like(th), Rr * np.sin(th)], -1) @ M.T + np.array([0, -52 / 300, 0])
        pts = pts @ R.T
        rel = pts - eye
        z = rel @ fwd
        sx_ = (rel @ right) / (z * f); sy_ = (rel @ up) / (z * f)
        ix = ((sx_ + 1) / 2 * W).astype(int); iy = ((1 - sy_) / 2 * H).astype(int)
        dist = np.linalg.norm(rel, axis=-1)
        ok = (ix >= 1) & (ix < W - 1) & (iy >= 1) & (iy < H - 1)
        for x_, y_, dd in zip(ix[ok], iy[ok], dist[ok]):
            for ox, oy in ((0, 0), (1, 0), (0, 1)):
                if dd < depth[y_ + oy, x_ + ox] + 0.02:
                    img[y_ + oy, x_ + ox] = img[y_ + oy, x_ + ox] * 0.25 + np.array([0.92, 0.9, 1.0]) * 0.75
    return Image.fromarray((img * 255).astype(np.uint8))


if __name__ == "__main__":
    views = [render(0), render(math.radians(-35)), render(math.radians(80), ear="gold"), render(math.radians(25), ear="ice", accent="#08786F")]
    W = sum(v.width for v in views)
    sheet = Image.new("RGB", (W, views[0].height), "white")
    x = 0
    for v in views:
        sheet.paste(v, (x, 0)); x += v.width
    out = ROOT / "3d" / "preview.png"
    sheet.save(out, optimize=True)
    print("wrote", out.relative_to(ROOT.parent))
