# Vee — نسخ الـSVG الجاهزة لمحرر Rive

## إيه ده؟

نسخ من ملفات **`Claude Duet/rive/svg/`** (المصدر، وبتتقرأ للقراءة فقط ومش معدولة)،
اتعدلت بس في **نقطة ارتكاز (origin) كل group** عشان الاستيراد في Rive يبقى صح:
لما بتلف أو تكبّر أي group في Rive، اللف والتكبير بيحصلوا حول نقطة ارتكاز Vee
نفسها — مش حول ركن الأرتبورد `(0,0)`.

- **المصدر:** `Claude Duet/rive/svg/` — 10 ملفات SVG، أرتبورد `1000×1000`، مركز Vee `(500,500)`.
- **النسخ الجاهزة:** `Open Code/rive-ready/svg/` — نفس الـ10 أسماء بالظبط.
- **الأرتبورد:** `1000×1000` زي ما هو.

## إيه اللي اتغير بالظبط؟

في النسخ الجاهزة بس، ولبعض الـgroups (المذكورة تحت):

قبل:

```xml
<g id="body"> ... المحتوى زي ما هو ... </g>
```

بعد:

```xml
<g id="body" transform="translate(500,500)"><g transform="translate(-500,-500)"> ... المحتوى زي ما هو ... </g></g>
```

- كل group مستهدفة خدت `transform="translate(cx,cy)"` = نقطة ارتكازها.
- كل اللي جواها اتلفّ في group إضافي `transform="translate(-cx,-cy)"`،
  يعني المحتوى اتحرك بـ `(-cx,-cy)`، فالشكل فضل في **نفس مكانه بالظبط** على الأرتبورد.
- الـgroup الداخلي (الـwrapper) **مقصود**: هو اللي بيرجّع الإحداثيات الأصلية جوه الـgroup،
  فلو Rive دمج/بسط الـwrapper، الشكل ومكان نقطة الارتكاز بيفضلوا صح برضه.
- **مفيش أي تغيير** في: الألوان، الأشكال، مسارات الـ`d`، الـstrokes، الـgradients، أسماء الـ`id`،
  ترتيب الطبقات، أو مقاس الأرتبورد. أي group مش في القائمة اتسابت زي ما هي
  (`shell`، `eye-glow`، `ring-front-glow`، وكل groups الدولاب والـeffects).

### الملفات اللي فيها تعديل (4 ملفات)

| الملف | عدد الـgroups اللي اتظبطت |
|---|---:|
| `00-vee-base.svg` | 12 |
| `01-eyes.svg` | 18 |
| `02-mouths.svg` | 9 |
| `03-ear-colours.svg` | 12 |

### ملفات اتنسخت زي ما هي (6 ملفات)

مفيش فيها أي group من القائمة المطلوبة، فمطابقة للمصدر بالبايت:

`04-wardrobe-body.svg`، `04-wardrobe-charm.svg`، `04-wardrobe-ears.svg`،
`04-wardrobe-face.svg`، `04-wardrobe-head.svg`، `05-effects.svg`

## نقاط الارتكاز

طرق حساب `(cx,cy)`:

- **ثابت `(500,500)`:** `body`، `screen`، `face`، `ring-front`، `ring-back` (نص Vee).
- **مركز الـbounding box المرئي:** لكل عين/فم/ودن، ولكل group من variants العيون والفم والودان،
  وكمان `shadow-layer` و`highlight`.
  الـbounding box بيتحسب من **رندر فعلي** للـgroup لوحدها بـ`resvg` بعرض 2000px (يعني بيشمل
  الـstroke والـrotate والـscale والـopacity)، والمركز = نص المدى الأفقي ونص المدى الرأسي
  للبكسلات اللي فيها ألفا > 0، ومتقرب لـ2 عشرية.
- **حاويات الـvariants** (`eye-L-variants`، `eye-R-variants`، `mouth-variants`، `ears-*`):
  ارتكازها = مركز الـbounding box لمجموع الأشكال اللي جواها.

### `00-vee-base.svg`

| الـgroup | نقطة الارتكاز | الطريقة |
|---|---|---|
| `shadow-layer` | `(500, 930)` | bounding box |
| `body` | `(500, 500)` | ثابت |
| `ring-back` | `(500, 500)` | ثابت |
| `ear-L` | `(228, 500)` | bounding box |
| `ear-R` | `(772, 500)` | bounding box |
| `screen` | `(500, 500)` | ثابت |
| `face` | `(500, 500)` | ثابت |
| `eye-L` | `(388, 474)` | bounding box |
| `eye-R` | `(612, 474)` | bounding box |
| `mouth` | `(500, 571)` | bounding box |
| `ring-front` | `(500, 500)` | ثابت |
| `highlight` | `(392, 318)` | bounding box |

### `01-eyes.svg`

| الـgroup | نقطة الارتكاز | الطريقة |
|---|---|---|
| `eye-L-variants` | `(389, 474)` | bounding box (كل variants العين الشمال) |
| `eye-L-oval` | `(388, 474)` | bounding box |
| `eye-L-wide` | `(388, 474)` | bounding box |
| `eye-L-happy` | `(388, 473.5)` | bounding box |
| `eye-L-closed` | `(388, 475)` | bounding box |
| `eye-L-line` | `(388, 474)` | bounding box |
| `eye-L-heart` | `(388, 467.5)` | bounding box |
| `eye-L-star` | `(388, 474)` | bounding box |
| `eye-L-spiral` | `(392.75, 469.25)` | bounding box |
| `eye-R-variants` | `(613, 474)` | bounding box (كل variants العين اليمين) |
| `eye-R-oval` | `(612, 474)` | bounding box |
| `eye-R-wide` | `(612, 474)` | bounding box |
| `eye-R-happy` | `(612, 473.5)` | bounding box |
| `eye-R-closed` | `(612, 475)` | bounding box |
| `eye-R-line` | `(612, 474)` | bounding box |
| `eye-R-heart` | `(612, 467.5)` | bounding box |
| `eye-R-star` | `(612, 474)` | bounding box |
| `eye-R-spiral` | `(616.75, 469.25)` | bounding box |

### `02-mouths.svg`

| الـgroup | نقطة الارتكاز | الطريقة |
|---|---|---|
| `mouth-variants` | `(500, 570.75)` | bounding box (كل الأفواه) |
| `mouth-smile` | `(500, 571)` | bounding box |
| `mouth-grin` | `(500, 574)` | bounding box |
| `mouth-open` | `(500, 565.75)` | bounding box |
| `mouth-o` | `(500, 564)` | bounding box |
| `mouth-flat` | `(500, 565.5)` | bounding box |
| `mouth-small` | `(500, 563.25)` | bounding box |
| `mouth-wavy` | `(500, 566)` | bounding box |
| `mouth-cat` | `(500, 564)` | bounding box |

### `03-ear-colours.svg`

| الـgroup | نقطة الارتكاز | الطريقة |
|---|---|---|
| `ears-silver` | `(500, 500)` | bounding box (الودان الاتنين) |
| `ear-L-silver` | `(228, 500)` | bounding box |
| `ear-R-silver` | `(772, 500)` | bounding box |
| `ears-gold` | `(500, 500)` | bounding box (الودان الاتنين) |
| `ear-L-gold` | `(228, 500)` | bounding box |
| `ear-R-gold` | `(772, 500)` | bounding box |
| `ears-copper` | `(500, 500)` | bounding box (الودان الاتنين) |
| `ear-L-copper` | `(228, 500)` | bounding box |
| `ear-R-copper` | `(772, 500)` | bounding box |
| `ears-ice` | `(500, 500)` | bounding box (الودان الاتنين) |
| `ear-L-ice` | `(228, 500)` | bounding box |
| `ear-R-ice` | `(772, 500)` | bounding box |

> القيم دي كمان محفوظة في [`pivots.json`](pivots.json) مع الـbounding box الخام لكل group.

## التحقق — الفرق بكسل بكسل

السكربت `tools/verify_render.py` بيرندر كل ملف أصلي ونسخته الجاهزة بـ`resvg`
(عرض 1000px، RGBA شفاف)، ويقارن البكسلات واحد واحد، وكمان بيتأكد إن:

- قائمة الـ`id` زي ما هي بالترتيب؛
- كل group مستهدفة عندها `transform="translate(cx,cy)"` والـwrapper الداخلي `translate(-cx,-cy)`؛
- الـgroups اللي مش مستهدفة اتسابت زي ما هي.

النتيجة على النسخة الحالية:

```text
file                          max  diff_px   diff_%  status
00-vee-base.svg                 0        0  0.0000%    PASS
01-eyes.svg                     0        0  0.0000%    PASS
02-mouths.svg                   0        0  0.0000%    PASS
03-ear-colours.svg              0        0  0.0000%    PASS
04-wardrobe-body.svg            0        0  0.0000%    PASS
04-wardrobe-charm.svg           0        0  0.0000%    PASS
04-wardrobe-ears.svg            0        0  0.0000%    PASS
04-wardrobe-face.svg            0        0  0.0000%    PASS
04-wardrobe-head.svg            0        0  0.0000%    PASS
05-effects.svg                  0        0  0.0000%    PASS
total differing pixels across all files: 0
RESULT: PASS
```

**صفر فرق** في كل الملفات العشرة: الصورة الأصلية والصورة الجاهزة متطابقتين
بكسل بكسل (أقصى فرق 0 من 255).

## التشغيل وإعادة التوليد

المتطلبات (Python 3.10+):

```bash
python -m pip install resvg-py pillow numpy
```

من جذر الريبو:

```bash
# 1) يبني النسخ في Open Code/rive-ready/svg/ ويحدّث pivots.json
python "Open Code/rive-ready/tools/make_rive_ready.py"

# 2) يقارن كل أصل بنسخته بكسل بكسل (يرجع exit code 1 لو فيه فرق)
python "Open Code/rive-ready/tools/verify_render.py"
```

- `tools/make_rive_ready.py`: بيقرأ من `Claude Duet/rive/svg/` (من غير أي تعديل عليه)،
  بيحسب نقاط الارتكاز من الرندر، وبيكتب النسخ في `svg/`.
- `tools/verify_render.py`: المقارنة البكسلية + فحص الهيكل.

## هيكل الفولدر

```text
Open Code/rive-ready/
  README.md              الملف ده
  pivots.json            نقاط الارتكاز + bounding boxes لكل group (توليد آلي)
  svg/                   الـ10 ملفات SVG الجاهزة للاستيراد في Rive
    ├─ 00-vee-base.svg
    ├─ 01-eyes.svg
    ├─ 02-mouths.svg
    ├─ 03-ear-colours.svg
    ├─ 04-wardrobe-body.svg
    ├─ 04-wardrobe-charm.svg
    ├─ 04-wardrobe-ears.svg
    ├─ 04-wardrobe-face.svg
    ├─ 04-wardrobe-head.svg
    └─ 05-effects.svg
  tools/
    ├─ make_rive_ready.py    مولّد النسخ
    └─ verify_render.py      المقارنة البكسلية
```

المصدر: `Claude Duet/rive/svg/` (اقرأ `Claude Duet/rive/README.md` لشرح الطبقات وأسماء الأجزاء).
