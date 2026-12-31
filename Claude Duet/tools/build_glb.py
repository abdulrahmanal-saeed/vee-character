"""Builds 3d/vee.glb — Vee as a real 3D model, true to Main Character's design.

Parts (node names) and pivots:
  Vee                      root, on the floor plane
  ├─ shadow                soft floor shadow (y = -1.5)
  └─ body                  pivot at the sphere centre (0,0,0): bob, tilt, squash
     ├─ head               pivot at the sphere centre: look left/right/up/down, spin
     │  ├─ shell           glossy lavender sphere, radius 1   (#614FAF tint)
     │  ├─ shell_slot      small pill on top of the shell
     │  ├─ screen          dark face screen (#201E36) on the sphere, texture = live face
     │  ├─ ear_L / ear_R   satin silver ear pieces (4 colours as KHR_materials_variants)
     │  └─ ear_L_cap / ear_R_cap
     ├─ ring_1 / ring_2    thin orbit rings (tilted like the 2D design)
     │  └─ ring_N_spin     turns around the ring's axis; carries comet_N (the light dot)
The screen vertices are the 2D screen rectangle projected onto the sphere from the front,
so the face texture (3d/textures/face.png, drawn by the rig) lands exactly like the 2D design.
Sizes come from Main Character/character.json (shell r 427 on 1600 canvas) via rig/vee-rig.js
(shell r 300 in a 1000 box): 1 unit = shell radius.

Run from the repo root after tools/textures_3d.js:  python "Claude Duet/tools/build_glb.py"   (numpy + Pillow)
"""
import json
import math
import struct
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parents[1]
TEX = ROOT / "3d" / "textures"
OUT = ROOT / "3d" / "vee.glb"

ACCENT = "#614FAF"
EAR_STYLES = {  # base colour, metallic, roughness, (transmission)
    "silver": ("#D9D9E2", 1.0, 0.28, None),   # satin silver (default)
    "gold": ("#C9A453", 1.0, 0.55, None),     # matte gold
    "copper": ("#C0703F", 1.0, 0.35, None),   # warm copper
    "ice": ("#DFF3FF", 0.0, 0.05, 0.85),      # icy clear glass
}


def hex_rgb(h):
    h = h.lstrip("#")
    return [int(h[i:i + 2], 16) / 255 for i in (0, 2, 4)]


def mix(a, b, t):
    A, B = hex_rgb(a), hex_rgb(b)
    return [x + (y - x) * t for x, y in zip(A, B)]


def lin(c):  # sRGB -> linear (glTF colour factors are linear)
    return [((v + 0.055) / 1.055) ** 2.4 if v > 0.04045 else v / 12.92 for v in c]


# ------------------------------------------------------------------ geometry
def uv_sphere(r=1.0, ws=64, hs=48):
    pos, nor, uv, idx = [], [], [], []
    for iy in range(hs + 1):
        v = iy / hs
        th = v * math.pi
        for ix in range(ws + 1):
            u = ix / ws
            ph = u * 2 * math.pi
            x, y, z = -math.cos(ph) * math.sin(th), math.cos(th), math.sin(ph) * math.sin(th)
            pos.append((r * x, r * y, r * z)); nor.append((x, y, z)); uv.append((u, v))
    for iy in range(hs):
        for ix in range(ws):
            a = iy * (ws + 1) + ix + 1; b = iy * (ws + 1) + ix
            c = (iy + 1) * (ws + 1) + ix; d = (iy + 1) * (ws + 1) + ix + 1
            if iy != 0: idx += [a, b, d]
            if iy != hs - 1: idx += [b, c, d]
    return pos, nor, uv, idx


def screen_patch(r=1.006, nx=48, ny=36):
    """2D screen rectangle (x 271..729, y 331..669 in the 1000 box) projected onto the sphere from the front."""
    pos, nor, uv, idx = [], [], [], []
    for j in range(ny + 1):
        v = j / ny
        for i in range(nx + 1):
            u = i / nx
            X = (271 + 458 * u - 500) / 300
            Y = -(331 + 338 * v - 500) / 300
            Z = math.sqrt(max(0.0, r * r - X * X - Y * Y))
            n = math.sqrt(X * X + Y * Y + Z * Z)
            pos.append((X, Y, Z)); nor.append((X / n, Y / n, Z / n)); uv.append((u, v))  # glTF uv: v = 0 at the top
    for j in range(ny):
        for i in range(nx):
            a = j * (nx + 1) + i; b = a + 1; c = a + nx + 1; d = c + 1
            idx += [a, c, b, b, c, d]
    return pos, nor, uv, idx


def torus_xz(R, rt, rs=12, ts=160):
    pos, nor, uv, idx = [], [], [], []
    for j in range(rs + 1):
        v = j / rs * 2 * math.pi
        for i in range(ts + 1):
            u = i / ts * 2 * math.pi
            cx, cz = R * math.cos(u), R * math.sin(u)
            x = (R + rt * math.cos(v)) * math.cos(u); y = rt * math.sin(v); z = (R + rt * math.cos(v)) * math.sin(u)
            n = np.array([x - cx, y, z - cz]); n /= np.linalg.norm(n)
            pos.append((x, y, z)); nor.append(tuple(n)); uv.append((i / ts, j / rs))
    for j in range(rs):
        for i in range(ts):
            a = j * (ts + 1) + i; b = a + 1; c = a + ts + 1; d = c + 1
            idx += [a, b, c, b, d, c]
    return pos, nor, uv, idx


def plane_xz(w, d):
    pos = [(-w / 2, 0, -d / 2), (w / 2, 0, -d / 2), (w / 2, 0, d / 2), (-w / 2, 0, d / 2)]
    return pos, [(0, 1, 0)] * 4, [(0, 0), (1, 0), (1, 1), (0, 1)], [0, 2, 1, 0, 3, 2]


def quat_axis(axis, deg):
    a = math.radians(deg) / 2
    s = math.sin(a)
    return [axis[0] * s, axis[1] * s, axis[2] * s, math.cos(a)]


def quat_mul(q, r):  # q * r  (apply r first)
    x1, y1, z1, w1 = q; x2, y2, z2, w2 = r
    return [w1 * x2 + x1 * w2 + y1 * z2 - z1 * y2, w1 * y2 - x1 * z2 + y1 * w2 + z1 * x2,
            w1 * z2 + x1 * y2 - y1 * x2 + z1 * w2, w1 * w2 - x1 * x2 - y1 * y2 - z1 * z2]


# ------------------------------------------------------------------ glTF writer
class GLB:
    def __init__(self):
        self.bin = bytearray()
        self.g = {"asset": {"version": "2.0", "generator": "Claude Duet tools/build_glb.py"},
                  "scene": 0, "scenes": [{"name": "Vee", "nodes": [0]}], "nodes": [], "meshes": [],
                  "materials": [], "accessors": [], "bufferViews": [], "buffers": [],
                  "textures": [], "images": [], "samplers": [{"magFilter": 9729, "minFilter": 9987, "wrapS": 33071, "wrapT": 33071}],
                  "extensionsUsed": ["KHR_materials_unlit", "KHR_materials_clearcoat", "KHR_materials_variants", "KHR_materials_transmission"]}

    def _view(self, data, target=None):
        while len(self.bin) % 4: self.bin.append(0)
        off = len(self.bin); self.bin += data
        v = {"buffer": 0, "byteOffset": off, "byteLength": len(data)}
        if target: v["target"] = target
        self.g["bufferViews"].append(v)
        return len(self.g["bufferViews"]) - 1

    def _acc(self, arr, ctype, typ, target, minmax=False):
        arr = np.asarray(arr)
        view = self._view(arr.tobytes(), target)
        a = {"bufferView": view, "componentType": ctype, "count": int(arr.shape[0]), "type": typ}
        if minmax:
            a["min"] = [float(x) for x in arr.min(axis=0)]; a["max"] = [float(x) for x in arr.max(axis=0)]
        self.g["accessors"].append(a)
        return len(self.g["accessors"]) - 1

    def geometry(self, geo):
        pos, nor, uv, idx = geo
        attrs = {"POSITION": self._acc(np.array(pos, np.float32), 5126, "VEC3", 34962, True),
                 "NORMAL": self._acc(np.array(nor, np.float32), 5126, "VEC3", 34962),
                 "TEXCOORD_0": self._acc(np.array(uv, np.float32), 5126, "VEC2", 34962)}
        it = np.uint16 if max(idx) < 65535 else np.uint32
        ind = self._acc(np.array(idx, it), 5123 if it == np.uint16 else 5125, "SCALAR", 34963)
        return attrs, ind

    def image(self, path, colors=None):
        data = Path(path).read_bytes()
        if colors:  # palette PNG keeps the alpha corners and cuts the size a lot
            import io
            from PIL import Image
            im = Image.open(path).convert("RGBA").quantize(colors=colors, method=Image.Quantize.FASTOCTREE, dither=Image.Dither.NONE)
            b = io.BytesIO(); im.save(b, "PNG", optimize=True); data = b.getvalue()
        view = self._view(data)
        self.g["images"].append({"bufferView": view, "mimeType": "image/png", "name": Path(path).stem})
        self.g["textures"].append({"source": len(self.g["images"]) - 1, "sampler": 0})
        return len(self.g["textures"]) - 1

    def material(self, m):
        self.g["materials"].append(m); return len(self.g["materials"]) - 1

    def mesh(self, name, geo, mat, extra=None):
        attrs, ind = geo
        prim = {"attributes": attrs, "indices": ind, "material": mat}
        if extra: prim.update(extra)
        self.g["meshes"].append({"name": name, "primitives": [prim]}); return len(self.g["meshes"]) - 1

    def node(self, name, **kw):
        n = {"name": name}; n.update({k: v for k, v in kw.items() if v is not None})
        self.g["nodes"].append(n); return len(self.g["nodes"]) - 1

    def write(self, path):
        while len(self.bin) % 4: self.bin.append(0)
        self.g["buffers"] = [{"byteLength": len(self.bin)}]
        js = json.dumps(self.g, separators=(",", ":")).encode()
        while len(js) % 4: js += b" "
        out = struct.pack("<III", 0x46546C67, 2, 12 + 8 + len(js) + 8 + len(self.bin))
        out += struct.pack("<II", len(js), 0x4E4F534A) + js + struct.pack("<II", len(self.bin), 0x004E4942) + bytes(self.bin)
        Path(path).write_bytes(out)
        return len(out)


def build():
    G = GLB()
    sphere = G.geometry(uv_sphere(1.0, 64, 48))
    small = G.geometry(uv_sphere(1.0, 32, 24))
    scr = G.geometry(screen_patch())
    ring = G.geometry(torus_xz(392 / 300, 0.009))
    floor = G.geometry(plane_xz(2.4, 2.4))

    face_tex = G.image(TEX / "face.png", colors=192)
    shadow_tex = G.image(TEX / "shadow.png")

    m_shell = G.material({"name": "shell_glossy_lavender", "pbrMetallicRoughness": {"baseColorFactor": lin(mix(ACCENT, "#ffffff", 0.55)) + [1], "metallicFactor": 0, "roughnessFactor": 0.22},
                          "extensions": {"KHR_materials_clearcoat": {"clearcoatFactor": 1, "clearcoatRoughnessFactor": 0.04}}})
    m_slot = G.material({"name": "shell_slot", "pbrMetallicRoughness": {"baseColorFactor": lin(mix(ACCENT, "#ffffff", 0.75)) + [1], "metallicFactor": 0, "roughnessFactor": 0.3}})
    m_screen = G.material({"name": "screen_face", "alphaMode": "MASK", "alphaCutoff": 0.5, "pbrMetallicRoughness": {"baseColorTexture": {"index": face_tex}, "metallicFactor": 0, "roughnessFactor": 1},
                           "extensions": {"KHR_materials_unlit": {}}, "extras": {"note": "live face: replace the texture with the rig's screen drawing (3d/index.html does)"}})
    ear_mats = {}
    for k, (col, met, rough, trans) in EAR_STYLES.items():
        m = {"name": f"ear_{k}", "pbrMetallicRoughness": {"baseColorFactor": lin(hex_rgb(col)) + [1], "metallicFactor": met, "roughnessFactor": rough}}
        if trans: m["extensions"] = {"KHR_materials_transmission": {"transmissionFactor": trans}}
        ear_mats[k] = G.material(m)
    m_cap = G.material({"name": "ear_cap_satin", "pbrMetallicRoughness": {"baseColorFactor": lin(hex_rgb("#B8B8C4")) + [1], "metallicFactor": 1, "roughnessFactor": 0.45}})
    m_ring = G.material({"name": "ring_glow", "alphaMode": "BLEND", "pbrMetallicRoughness": {"baseColorFactor": lin(hex_rgb("#E2DDF6")) + [0.9], "metallicFactor": 0, "roughnessFactor": 1},
                         "extensions": {"KHR_materials_unlit": {}}})
    m_comet = G.material({"name": "ring_comet", "pbrMetallicRoughness": {"baseColorFactor": [1, 1, 1, 1], "metallicFactor": 0, "roughnessFactor": 1}, "extensions": {"KHR_materials_unlit": {}}})
    m_shadow = G.material({"name": "floor_shadow", "alphaMode": "BLEND", "pbrMetallicRoughness": {"baseColorTexture": {"index": shadow_tex}, "metallicFactor": 0, "roughnessFactor": 1},
                           "extensions": {"KHR_materials_unlit": {}}})

    G.g["extensions"] = {"KHR_materials_variants": {"variants": [{"name": f"ears_{k}"} for k in EAR_STYLES]}}
    variants = {"extensions": {"KHR_materials_variants": {"mappings": [{"material": ear_mats[k], "variants": [i]} for i, k in enumerate(EAR_STYLES)]}}}

    me_shell = G.mesh("shell", sphere, m_shell)
    me_slot = G.mesh("shell_slot", small, m_slot)
    me_screen = G.mesh("screen", scr, m_screen)
    me_ear = G.mesh("ear", small, ear_mats["silver"], variants)
    me_cap = G.mesh("ear_cap", small, m_cap)
    me_ring = G.mesh("ring", ring, m_ring)
    me_comet = G.mesh("comet", small, m_comet)
    me_shadow = G.mesh("shadow", floor, m_shadow)

    # nodes (children filled after creation)
    root = G.node("Vee", extras={"units": "1 = shell radius", "front": "+Z", "up": "+Y", "credit": "Design: Main Character (vee-character repo); 3D: Claude Duet"})
    shadow = G.node("shadow", mesh=me_shadow, translation=[0, -1.5, 0])
    body = G.node("body", extras={"pivot": "sphere centre", "drives": "bob y, tilt z, squash scale"})
    head = G.node("head", extras={"pivot": "sphere centre", "drives": "lookX -> rotation y, lookY -> rotation x, spin -> rotation y"})
    shell = G.node("shell", mesh=me_shell)
    slot_tilt = quat_axis((1, 0, 0), 29.4)
    slot = G.node("shell_slot", mesh=me_slot, translation=[0, 0.872, 0.49], rotation=slot_tilt, scale=[0.17, 0.045, 0.06])
    screen = G.node("screen", mesh=me_screen)
    earL = G.node("ear_L", mesh=me_ear, translation=[-0.93, 0, 0], scale=[0.15, 0.447, 0.4])
    earR = G.node("ear_R", mesh=me_ear, translation=[0.93, 0, 0], scale=[0.15, 0.447, 0.4])
    capL = G.node("ear_L_cap", mesh=me_cap, translation=[-1.055, 0, 0], scale=[0.05, 0.34, 0.3])
    capR = G.node("ear_R_cap", mesh=me_cap, translation=[1.055, 0, 0], scale=[0.05, 0.34, 0.3])
    rings = []
    for i, zdeg in enumerate((-15, 15), start=1):
        q = quat_mul(quat_axis((0, 0, 1), zdeg), quat_axis((1, 0, 0), 17.5))
        tube = G.node(f"ring_{i}_tube", mesh=me_ring)
        comet = G.node(f"comet_{i}", mesh=me_comet, translation=[392 / 300, 0, 0], scale=[0.03, 0.03, 0.03])
        spin = G.node(f"ring_{i}_spin", children=[comet], rotation=quat_axis((0, 1, 0), 180 * (i - 1)), extras={"drives": "ringPhase -> rotation y"})
        rings.append(G.node(f"ring_{i}", children=[tube, spin], translation=[0, -52 / 300, 0], rotation=q, extras={"drives": "ringTilt -> extra rotation z, ringScale -> scale"}))
    N = G.g["nodes"]
    N[head]["children"] = [shell, slot, screen, earL, earR, capL, capR]
    N[body]["children"] = [head] + rings
    N[root]["children"] = [shadow, body]
    size = G.write(OUT)
    return size


if __name__ == "__main__":
    n = build()
    print(f"wrote {OUT.relative_to(ROOT.parent)} ({n / 1024:.0f} KB)")
    # the same model as a script, so 3d/index.html also works when opened straight from disk (file://)
    import base64
    js = ROOT / "3d" / "vee-glb.js"
    js.write_text("/* generated by tools/build_glb.py: vee.glb as base64 */\nwindow.VEE_GLB_B64 = '" + base64.b64encode(OUT.read_bytes()).decode() + "';\n")
    print(f"wrote {js.relative_to(ROOT.parent)} ({js.stat().st_size / 1024:.0f} KB)")
