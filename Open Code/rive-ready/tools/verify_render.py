#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
verify_render.py
----------------
يقارن كل ملف SVG أصلي في  Claude Duet/rive/svg/  بالنسخة الجاهزة في
Open Code/rive-ready/svg/  بنفس الاسم:

  1) يرندر الاتنين PNG بنفس الإعدادات (resvg، عرض 1000 بكسل، RGBA شفاف).
  2) يقارن البكسلات بكسل بكسل (R, G, B, A).
  3) يطبع جدول: أقصى فرق، عدد البكسلات اللي فيها فرق، نسبة البكسلات المختلفة.
  4) يرجع exit code = 1 لو أي ملف عدّى الحدود المسموحة.

الحدود: أقصى فرق مسموح <= 2 من 255، ونسبة البكسلات المختلفة <= 0.02% من 1,000,000 بكسل.
(المتوقع عمليًا صفر أو فرق تقريب واحد على حواف الـanti-aliasing.)

كمان بيتأكد إن كل group مستهدفة في النسخة عندها transform="translate(cx,cy)"
وإن اللي جواها متلفّ في wrapper بـ translate(-cx,-cy)، وإن مفيش أي id اتغير.

المتطلبات:  python -m pip install resvg-py pillow numpy
التشغيل:    python "Open Code/rive-ready/tools/verify_render.py"
"""
from __future__ import annotations

import io
import re
import sys
from pathlib import Path

import numpy as np
import resvg_py
from PIL import Image

from make_rive_ready import (  # نفس الفولدر
    FIXED_PIVOTS,
    OUT_DIR,
    PIVOTS_JSON,
    SOURCE_DIR,
    is_target,
    scan_groups,
)

WIDTH = 1000
MAX_ABS_DIFF = 2          # من 255
MAX_DIFF_FRACTION = 0.0002  # 0.02% من البكسلات


def render(svg_text: str) -> np.ndarray:
    png = resvg_py.svg_to_bytes(svg_string=svg_text, width=WIDTH)
    return np.asarray(Image.open(io.BytesIO(png)).convert("RGBA")).astype(np.int16)


def check_structure(src_svg: str, dst_svg: str, name: str) -> list[str]:
    """يتأكد إن الـids زي ما هي، وإن الـgroups المستهدفة اتلفّت صح."""
    errors: list[str] = []
    src_groups = scan_groups(src_svg)
    dst_groups = scan_groups(dst_svg)

    def ids(svg: str) -> list[str]:
        return re.findall(r'\bid="([^"]+)"', svg)

    if ids(src_svg) != ids(dst_svg):
        errors.append(f"{name}: قائمة الـid اتغيرت!")

    src_tags = {g["id"]: g["tag"] for g in src_groups.values() if g["id"]}
    dst_by_id = {g["id"]: g for g in dst_groups.values() if g["id"]}
    for gid, tag in src_tags.items():
        if gid not in dst_by_id:
            errors.append(f"{name}: group {gid} مش موجود في النسخة")
            continue
        dtag = dst_by_id[gid]["tag"]
        if not is_target(gid):
            if dtag != tag:
                errors.append(f"{name}: group {gid} المفروض متتغيرش لكن الـtag اتغير")
            continue
        m = re.search(r' transform="translate\(([-0-9.]+),([-0-9.]+)\)"', dtag)
        if not m:
            errors.append(f"{name}: group {gid} مفيهوش transform=translate")
            continue
        cx, cy = float(m.group(1)), float(m.group(2))
        if gid in FIXED_PIVOTS and abs(cx - 500) > 1e-9 or gid in FIXED_PIVOTS and abs(cy - 500) > 1e-9:
            errors.append(f"{name}: group {gid} pivot مش (500,500)")
        inner = dst_by_id[gid]["inner"]
        expected = f'<g transform="translate({fmt_num(-cx)},{fmt_num(-cy)})">'
        if not inner.startswith(expected):
            errors.append(f"{name}: group {gid} ناقصه wrapper {expected}")
    return errors


def fmt_num(n: float) -> str:
    s = f"{n:.2f}".rstrip("0").rstrip(".")
    return "0" if s in ("-0", "") else s


def main() -> int:
    try:
        sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    except Exception:
        pass
    files = sorted(p.name for p in SOURCE_DIR.glob("*.svg"))
    out_files = sorted(p.name for p in OUT_DIR.glob("*.svg"))
    ok = True
    if files != out_files:
        print("FAIL: قائمة الملفات مختلفة عن المصدر:", set(files) ^ set(out_files))
        ok = False

    print(f"render width = {WIDTH}px, tolerance: max_abs_diff <= {MAX_ABS_DIFF}/255, "
          f"diff_pixels <= {MAX_DIFF_FRACTION * 100:.2f}%\n")
    print(f"{'file':28s} {'max':>4s} {'diff_px':>8s} {'diff_%':>8s} {'status':>7s}")
    print("-" * 62)
    total_diff_px = 0
    for name in files:
        src_svg = (SOURCE_DIR / name).read_bytes().decode("utf-8")
        dst_path = OUT_DIR / name
        dst_svg = dst_path.read_bytes().decode("utf-8")
        a = render(src_svg)
        b = render(dst_svg)
        if a.shape != b.shape:
            print(f"{name:28s} FAIL: shape mismatch {a.shape} vs {b.shape}")
            ok = False
            continue
        diff = np.abs(a - b)
        max_diff = int(diff.max())
        per_px = diff.max(axis=2)
        diff_px = int((per_px > 0).sum())
        frac = diff_px / per_px.size
        status = "PASS" if max_diff <= MAX_ABS_DIFF and frac <= MAX_DIFF_FRACTION else "FAIL"
        if status == "FAIL":
            ok = False
        total_diff_px += diff_px
        print(f"{name:28s} {max_diff:4d} {diff_px:8d} {frac * 100:7.4f}% {status:>7s}")
        for err in check_structure(src_svg, dst_svg, name):
            ok = False
            print("   ", err)

    print("-" * 62)
    print(f"total differing pixels across all files: {total_diff_px}")
    print("RESULT:", "PASS ✅" if ok else "FAIL ❌")
    return 0 if ok else 1


if __name__ == "__main__":
    try:
        sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    except Exception:
        pass
    sys.exit(main())
