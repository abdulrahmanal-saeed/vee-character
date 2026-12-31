"""Choreography for the "Vee Everyday" gesture pack (Open Code concept).

Six new 640x360 / 30-frame / 100 ms / infinite-loop gestures, each defined as a
pure function  t (0..1)  ->  vee_rig.Look.  Everything is periodic in t, so
frame 29 flows back into frame 0.

    Charging  - الشحن
    Greeting  - الترحيب
    Laughing  - الضحك
    Grateful  - الامتنان
    Scanning  - المسح
    Muted     - كتم الميكروفون
"""
from __future__ import annotations

import math

from vee_rig import Face, Look, Rings

FRAMES = 30
DURATION_MS = 100
W, H = 640, 360


def _ss(e0, e1, x):
    t = min(1.0, max(0.0, (x - e0) / (e1 - e0)))
    return t * t * (3 - 2 * t)


def window(t, a, b, fade=0.09):
    return _ss(a, a + fade, t) * (1.0 - _ss(b - fade, b, t))


def _clamp01(x):
    return max(0.0, min(1.0, x))


# --------------------------------------------------------------------------
# 1) Charging — content closed eyes, emerald charge orbit, bolts rising
# --------------------------------------------------------------------------
def charging(t):
    w = 2 * math.pi * t
    lift = 2.6 * math.sin(2 * w)
    face = Face(eyes="calm", mouth="smile", mouth_w=0.94, blush=0.22)
    rings = Rings(
        alpha=1.0,
        spin=4 * math.pi * t,
        rot_a=-17.0 + 4.5 * math.sin(w),
        rot_b=24.0 - 3.5 * math.sin(w + 0.7),
        scale=1.0 + 0.022 * math.sin(2 * w + 0.5),
        glow=1.65,
        color_boost=0.92,
    )
    return Look(
        cx=320.0, cy=177.0, R=98.0,
        tilt=1.6 * math.sin(w),
        squash=1.0 + 0.012 * math.sin(2 * w + 1.0),
        lift=lift,
        face=face, rings=rings,
        fx={"sparks": True, "phase": t},
    )


# --------------------------------------------------------------------------
# 2) Greeting — friendly hello: tilt, happy-eye smile, two little hops
# --------------------------------------------------------------------------
def greeting(t):
    w = 2 * math.pi * t
    tilt = (-6.5 * window(t, 0.02, 0.40, 0.10)
            + 7.0 * window(t, 0.28, 0.70, 0.10)
            - 2.0 * window(t, 0.62, 0.94, 0.10))
    b1 = math.sin(math.pi * _clamp01((t - 0.17) / 0.32)) if 0.17 < t < 0.49 else 0.0
    b2 = math.sin(math.pi * _clamp01((t - 0.55) / 0.25)) if 0.55 < t < 0.80 else 0.0
    lift = 7.0 * b1 + 4.0 * b2
    squash = 1.0 - 0.026 * (b1 + b2)

    # eye timeline: oval -> blink -> happy arcs -> open -> happy blink -> rest
    if 0.105 <= t < 0.17:
        eyes, eye_open = "oval", 1.0 - 0.86 * _clamp01((t - 0.105) / 0.065)
    elif 0.17 <= t < 0.565:
        eyes, eye_open = "happy", 1.0
    elif 0.565 <= t < 0.64:
        eyes, eye_open = "oval", 0.14 + 0.86 * _clamp01((t - 0.565) / 0.075)
    else:
        eyes, eye_open = "oval", 1.0
        if 0.82 <= t < 0.93:
            eye_open = 1.0 - 0.92 * math.sin(math.pi * (t - 0.82) / 0.11)

    happy = window(t, 0.15, 0.60, 0.07)
    look_x = 0.35 * window(t, 0.0, 0.16, 0.08) - 0.30 * window(t, 0.62, 0.86, 0.10)
    look_y = -0.35 * window(t, 0.0, 0.15, 0.07)
    brows = "raised" if 0.0 <= t < 0.70 else "none"
    brow_dy = -0.028 * happy - 0.018 * window(t, 0.0, 0.14, 0.07)
    face = Face(
        eyes=eyes, eye_open=eye_open, look_x=look_x, look_y=look_y,
        brow_l=brows, brow_r=brows, brow_dy=brow_dy,
        mouth="smile", mouth_w=1.0 + 0.24 * happy, mouth_dy=-0.012 * happy,
        blush=0.30 * happy,
    )
    rings = Rings(
        alpha=1.0,
        spin=w,
        rot_a=-17.0 + 3.0 * math.sin(w),
        rot_b=24.0 - 2.5 * math.sin(w),
        scale=1.0 + 0.055 * window(t, 0.15, 0.52, 0.13),
        glow=1.1,
    )
    sparkles = [
        (0.98, -1.06, 0.150, 1.0, 0.10, 1.0),
        (-1.06, -0.86, 0.120, 1.0, 0.36, 0.95),
        (1.34, 0.12, 0.100, 1.0, 0.62, 0.85),
        (-1.30, 0.42, 0.085, 1.0, 0.84, 0.8),
    ]
    return Look(
        cx=320.0, cy=176.0, R=98.0,
        tilt=tilt, squash=squash, lift=lift,
        face=face, rings=rings,
        fx={"sparkles": sparkles, "phase": t},
    )


# --------------------------------------------------------------------------
# 3) Laughing — 3 "ha-ha-ha" bounces, squeezed happy eyes, big open smile
# --------------------------------------------------------------------------
def laughing(t):
    w = 2 * math.pi * t
    p = 0.5 - 0.5 * math.cos(3 * w)            # open-close of the laugh
    s3 = math.sin(3 * w)
    lift = 3.5 + 5.0 * s3
    squash = 1.0 + 0.030 * s3
    tilt = 4.6 * math.sin(2 * w + 0.5)
    face = Face(
        eyes="happy",
        mouth="grin", mouth_open=0.46 + 0.54 * p, mouth_w=0.96,
        blush=0.5,
    )
    rings = Rings(
        alpha=1.0,
        spin=w,
        rot_a=-17.0 + 4.5 * math.sin(3 * w + 0.3),
        rot_b=24.0 - 5.0 * math.sin(3 * w - 0.8),
        scale=1.0 + 0.036 * math.sin(3 * w + 0.6),
        glow=1.1,
    )
    sparkles = [
        (1.00, -1.02, 0.120, 3.0, 0.08, 0.95),
        (-1.04, -0.90, 0.105, 3.0, 0.42, 0.9),
        (1.30, 0.16, 0.085, 3.0, 0.74, 0.8),
        (-1.28, 0.34, 0.080, 3.0, 0.26, 0.8),
    ]
    return Look(
        cx=320.0, cy=176.0, R=98.0,
        tilt=tilt, squash=squash, lift=lift,
        face=face, rings=rings,
        fx={"sparkles": sparkles, "phase": t},
    )


# --------------------------------------------------------------------------
# 4) Grateful — heart eyes, warm blush, floating hearts, heartbeat ring pulse
# --------------------------------------------------------------------------
def grateful(t):
    w = 2 * math.pi * t
    beat = 0.5 - 0.5 * math.cos(2 * w)         # two beats per loop
    face = Face(
        eyes="heart", mouth="smile", mouth_w=0.90, mouth_dy=-0.008,
        blush=0.78, heart_scale=0.93 + 0.10 * beat,
    )
    rings = Rings(
        alpha=1.0,
        spin=w,
        rot_a=-17.0 + 2.2 * math.sin(w),
        rot_b=24.0 - 2.2 * math.sin(w),
        scale=1.0 + 0.052 * beat,
        glow=1.3,
    )
    return Look(
        cx=320.0, cy=176.0, R=98.0,
        tilt=3.2 * math.sin(w),
        squash=1.0 + 0.010 * math.sin(2 * w),
        lift=2.4 * math.sin(2 * w + 0.9),
        face=face, rings=rings,
        fx={"hearts": True, "hearts_count": 6, "phase": t},
    )


# --------------------------------------------------------------------------
# 5) Scanning — a glowing scan bar sweeps the face, eyes follow it
# --------------------------------------------------------------------------
def scanning(t):
    w = 2 * math.pi * t
    sy = -math.cos(w)                          # -1 (top) -> +1 (bottom) -> back
    face = Face(
        eyes="oval", eye_open=0.86,
        look_x=0.0, look_y=0.72 * sy,
        mouth="smile", mouth_w=0.76,
        scan_y=sy * 0.96,
    )
    rings = Rings(
        alpha=1.0,
        spin=4 * math.pi * t,
        rot_a=-17.0 + 1.5 * math.sin(w),
        rot_b=24.0 + 1.5 * math.sin(w),
        scale=0.945 + 0.018 * math.cos(2 * w + 0.4),
        glow=1.25,
    )
    return Look(
        cx=320.0, cy=176.0, R=99.0,
        tilt=2.0 * math.sin(w + 0.5),
        squash=1.0,
        lift=1.8 * math.sin(2 * w),
        face=face, rings=rings,
        fx={"phase": t},
    )


# --------------------------------------------------------------------------
# 6) Muted — half-lidded eyes, pressed lips, dashed dim orbit, mic-off badge
# --------------------------------------------------------------------------
def muted(t):
    w = 2 * math.pi * t
    face = Face(
        eyes="oval", eye_open=0.54,
        look_x=0.32 * math.sin(w), look_y=0.10,
        brow_l="low", brow_r="low",
        mouth="flat", mouth_w=0.92,
    )
    rings = Rings(
        alpha=0.86,
        spin=w,
        rot_a=-17.0, rot_b=24.0,
        scale=0.965,
        style="dash",
        glow=0.45,
    )
    return Look(
        cx=320.0, cy=176.0, R=98.0,
        tilt=1.2 * math.sin(w),
        squash=1.0,
        lift=1.2 * math.sin(2 * w + 0.5),
        face=face, rings=rings,
        fx={"mute_badge": True, "phase": t},
    )


# --------------------------------------------------------------------------
# registry (metadata + anchors in 640x360 frame space)
# --------------------------------------------------------------------------
GESTURES = [
    {
        "id": "Charging", "title_ar": "الشحن", "file": "Charging.gif", "fn": charging,
        "anchor": {"cx": 320.0, "cy": 177.0, "diameter": 196.0},
        "role": "أثناء توصيل الشاحن أو امتلاء البطارية",
        "trigger": "ACTION_POWER_CONNECTED / BATTERY_LOW→CHARGING",
        "desc_ar": "عينان مغمضتان بامتنان، مدار أخضر زمردي يتوهج ويلف أسرع، وشرارات برق صغيرة تطلع حواليه.",
        "mood": "Charging",
    },
    {
        "id": "Greeting", "title_ar": "الترحيب", "file": "Greeting.gif", "fn": greeting,
        "anchor": {"cx": 320.0, "cy": 176.0, "diameter": 196.0},
        "role": "أول ما يفتح التطبيق أو بعد كلمة التنبيه",
        "trigger": "APP_OPEN / WAKE_WORD (first 3 s)",
        "desc_ar": "ميلة خفيفة، عينان مبتسمتان على شكل قوسين، نطّتان صغيرتان ووميض نجوم — «أهلًا!».",
        "mood": "Happy",
    },
    {
        "id": "Laughing", "title_ar": "الضحك", "file": "Laughing.gif", "fn": laughing,
        "anchor": {"cx": 320.0, "cy": 176.0, "diameter": 196.0},
        "role": "بعد نكتة أو رد مضحك أو نجاح كبير",
        "trigger": "INTENT_FUNNY / BIG_WIN",
        "desc_ar": "٣ نطّات «ها-ها-ها» مع فم مفتوح يعلّى ويقفل، عيون مضغوطة من الضحك وخدود وردية.",
        "mood": "Happy",
    },
    {
        "id": "Grateful", "title_ar": "الامتنان", "file": "Grateful.gif", "fn": grateful,
        "anchor": {"cx": 320.0, "cy": 176.0, "diameter": 196.0},
        "role": "ردًا على شكر أو مجاملة أو مهمة خلصت",
        "trigger": "USER_THANKS / TASK_DONE",
        "desc_ar": "عينان بشكل قلبين متوهجين ينبضان مع القلب، خدود وردية، وقلوب صغيرة طايرة حواليه.",
        "mood": "Love",
    },
    {
        "id": "Scanning", "title_ar": "المسح", "file": "Scanning.gif", "fn": scanning,
        "anchor": {"cx": 320.0, "cy": 176.0, "diameter": 198.0},
        "role": "قراءة شاشة/باركود/مستند أو بحث بصري",
        "trigger": "SCAN_START / READING_SCREEN",
        "desc_ar": "شريط مسح مضيء يمسح الشاشة من فوق لتحت، والعينان تتبعانه، والمدار بيضيق شوية ويلف أسرع.",
        "mood": "Focus",
    },
    {
        "id": "Muted", "title_ar": "كتم الميكروفون", "file": "Muted.gif", "fn": muted,
        "anchor": {"cx": 320.0, "cy": 176.0, "diameter": 196.0},
        "role": "لما الميكروفون مقفول أو Vee مش بتسمع",
        "trigger": "MIC_MUTED / LISTENING_OFF",
        "desc_ar": "عيون نص مغمضة ونظرة جانبية، فم خط مستقيم، المدار بقى متقطع وخافت، وشارة «مايك مكتوم» حمراء.",
        "mood": "Calm",
    },
]

GESTURE_BY_ID = {g["id"]: g for g in GESTURES}


def frame_look(gesture_id: str, frame_index: int, frames: int = FRAMES) -> Look:
    g = GESTURE_BY_ID[gesture_id]
    t = (frame_index % frames) / frames
    return g["fn"](t)
