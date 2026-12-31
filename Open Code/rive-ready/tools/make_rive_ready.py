#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
make_rive_ready.py
------------------
يقرأ ملفات الـSVG الأصلية من  Claude Duet/rive/svg/  (قراءة فقط)
ويكتب نسخًا جاهزة لـ Rive في  Open Code/rive-ready/svg/  بنفس الأسماء.

اللي بيتغير في النسخ فقط:
  * كل group مستهدفة بتاخد transform="translate(cx,cy)"  حيث (cx,cy) نقطة الارتكاز.
  * كل اللي جوه الـgroup بيتلفّ في <g transform="translate(-cx,-cy)">...</g>
    عشان الشكل يفضل في نفس مكانه بالظبط على الأرتبورد 1000×1000.
  * مفيش أي لون أو شكل أو id أو ترتيب عناصر بيتغير.

نقاط الارتكاز:
  * body / screen / face / ring-front / ring-back  →  (500, 500)
  * eye-L / eye-R / mouth / ear-L / ear-R          →  مركز الـbounding box المرئي للجزء
  * shadow-layer / highlight                        →  مركز الـbounding box المرئي
  * أي group variants للعيون والفم والودان
    (eye-L-*, eye-R-*, mouth-*, ears-*, ear-L-*, ear-R-*)
                                                     →  مركز الـbounding box المرئي للـgroup نفسها

الـbounding box بيتحسب من رندر فعلي (resvg) للـgroup لوحدها، فبيشمل
الـstrokes والـtransforms والـscale والـrotate.

المتطلبات:  python -m pip install resvg-py pillow numpy
التشغيل:    python "Open Code/rive-ready/tools/make_rive_ready.py"
"""
from __future__ import annotations

import io
import json
import re
import shutil
from pathlib import Path

import numpy as np
import resvg_py
from PIL import Image

HERE = Path(__file__).resolve().parent
READY_DIR = HERE.parent                      # "Open Code/rive-ready"
OPEN_CODE_DIR = READY_DIR.parent             # "Open Code"
REPO_ROOT = OPEN_CODE_DIR.parent             # جذر الريبو
SOURCE_DIR = REPO_ROOT / "Claude Duet" / "rive" / "svg"
OUT_DIR = READY_DIR / "svg"
PIVOTS_JSON = READY_DIR / "pivots.json"

# --------------------------------------------------------------------------- قواعد الارتكاز
FIXED_PIVOTS = {
    "body": (500.0, 500.0),
    "screen": (500.0, 500.0),
    "face": (500.0, 500.0),
    "ring-front": (500.0, 500.0),
    "ring-back": (500.0, 500.0),
}

# groups ارتكازها = مركز الـbounding box المرئي الخاص بيها
BBOX_PIVOT_IDS = {
    "shadow-layer", "highlight",
    "eye-L", "eye-R", "mouth", "ear-L", "ear-R",
}
BBOX_PIVOT_RE = re.compile(
    r"^(?:"
    r"eye-(?:L|R)-variants|eye-(?:L|R)-(?:oval|wide|happy|closed|line|heart|star|spiral)|"
    r"mouth-variants|mouth-(?:smile|grin|open|o|flat|small|wavy|cat)|"
    r"ears-(?:silver|gold|copper|ice)|ear-(?:L|R)-(?:silver|gold|copper|ice)"
    r")$"
)

TAG_RE = re.compile(r"<g\b[^>]*>|</g>")


def is_target(group_id: str | None) -> bool:
    if not group_id:
        return False
    return group_id in FIXED_PIVOTS or group_id in BBOX_PIVOT_IDS or bool(BBOX_PIVOT_RE.match(group_id))


# --------------------------------------------------------------------------- قراءة شجرة الـ<g>
def scan_groups(svg: str):
    """يرجّع dict: open_start -> {open_end, close_start, close_end, id, tag, inner}"""
    stack: list[int] = []
    closes: dict[int, tuple[int, int]] = {}
    for m in TAG_RE.finditer(svg):
        if m.group(0).startswith("</"):
            if not stack:
                raise ValueError("unbalanced </g>")
            op = stack.pop()
            closes[op] = (m.start(), m.end())
        else:
            stack.append(m.start())
    if stack:
        raise ValueError("unbalanced <g>")
    out = {}
    for op, (cs, ce) in closes.items():
        oe = svg.index(">", op) + 1
        tag = svg[op:oe]
        mid = re.search(r'\bid="([^"]+)"', tag)
        out[op] = {
            "open_end": oe,
            "close_start": cs,
            "close_end": ce,
            "id": mid.group(1) if mid else None,
            "tag": tag,
            "inner": svg[oe:cs],
            "full": svg[op:ce],
        }
    return out


# --------------------------------------------------------------------------- الرندر والـbounding box
def render_rgba(svg_text: str, width: int) -> np.ndarray:
    png = resvg_py.svg_to_bytes(svg_string=svg_text, width=width)
    img = Image.open(io.BytesIO(png)).convert("RGBA")
    return np.asarray(img).astype(np.int16)


def isolated_svg(svg: str, group_full: str) -> str:
    """ملف SVG مؤقت فيه نفس الـdefs ونفس الأرتبورد بس الـgroup المطلوبة هي وحدها."""
    open_tag = re.search(r"<svg\b[^>]*>", svg).group(0)
    defs = "".join(re.findall(r"<defs>[\s\S]*?</defs>", svg))
    return (
        '<?xml version="1.0" encoding="UTF-8"?>\n'
        f"{open_tag}\n{defs}\n{group_full}\n</svg>\n"
    )


def bbox_pivot(svg: str, group_full: str, render_width: int = 2000):
    """مركز الـbounding box المرئي (نصف بكسل مفتوح) بالإحداثيات الأصلية للأرتبورد."""
    arr = render_rgba(isolated_svg(svg, group_full), render_width)
    alpha = arr[..., 3]
    ys, xs = np.nonzero(alpha > 0)
    if xs.size == 0:
        raise ValueError("empty render for group")
    scale = render_width / 1000.0
    left, right = xs.min(), xs.max() + 1
    top, bottom = ys.min(), ys.max() + 1
    cx = (left + right) / 2.0 / scale
    cy = (top + bottom) / 2.0 / scale
    bbox = (left / scale, top / scale, right / scale, bottom / scale)
    return (round(float(cx), 2), round(float(cy), 2)), tuple(round(float(v), 2) for v in bbox)


# --------------------------------------------------------------------------- التنسيق والتعديل
def fmt(n: float) -> str:
    s = f"{n:.2f}".rstrip("0").rstrip(".")
    return "0" if s in ("-0", "") else s


def process_svg(svg: str):
    groups = scan_groups(svg)
    pivots = {}
    edits = []  # (position, kind, payload) — kind: 'open' (replace) or 'insert' (before close)

    for op in sorted(groups):
        g = groups[op]
        gid = g["id"]
        if not is_target(gid):
            continue
        if gid in FIXED_PIVOTS:
            pivot = FIXED_PIVOTS[gid]
            rule = "fixed (500,500)"
            bbox = None
        else:
            pivot, bbox = bbox_pivot(svg, g["full"])
            rule = "bbox-centre"
        if 'transform=' in g["tag"]:
            raise ValueError(f"target group already has a transform: {gid}")
        cx, cy = pivot
        new_open = g["tag"][:-1] + f' transform="translate({fmt(cx)},{fmt(cy)})">'
        wrapper_open = f'<g transform="translate({fmt(-cx)},{fmt(-cy)})">'
        edits.append((op, g["open_end"], new_open + wrapper_open))  # replace [op, open_end)
        edits.append((g["close_start"], None, "</g>"))              # insert before original </g>
        pivots[gid] = {
            "pivot": [cx, cy],
            "rule": rule,
            "bbox": list(bbox) if bbox else None,
        }

    out = svg
    # التطبيق من آخر نقطة لأولها عشان المواضع متتأثرش
    for pos, end, text in sorted(edits, key=lambda e: e[0], reverse=True):
        if end is None:
            out = out[:pos] + text + out[pos:]
        else:
            out = out[:pos] + text + out[end:]
    return out, pivots


def main():
    OUT_DIR.mkdir(parents=True, exist_ok=True)
    manifest = {"source": "Claude Duet/rive/svg", "output": "Open Code/rive-ready/svg", "files": {}}
    for src in sorted(SOURCE_DIR.glob("*.svg")):
        svg = src.read_text(encoding="utf-8")
        new_svg, pivots = process_svg(svg)
        dst = OUT_DIR / src.name
        if pivots:
            dst.write_text(new_svg, encoding="utf-8", newline="")
        else:
            # مفيش أي group من القائمة في الملف → نسخة حرفية
            shutil.copyfile(src, dst)
        manifest["files"][src.name] = pivots
        print(f"{src.name}: {len(pivots)} groups transformed")
        for gid, info in pivots.items():
            print(f"   {gid:20s} translate({fmt(info['pivot'][0])},{fmt(info['pivot'][1])})  [{info['rule']}]")
    PIVOTS_JSON.write_text(json.dumps(manifest, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(f"\nwrote {OUT_DIR}")
    print(f"wrote {PIVOTS_JSON}")


if __name__ == "__main__":
    main()
