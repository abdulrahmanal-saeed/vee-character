# Vee في Rive — الكيت الجاهز

كل اللي محتاجه عشان تعمل Vee في Rive: الطبقات جاهزة بأسماء واضحة، وقيم كل حركة فريم بفريم، ومواصفات الـState Machine كاملة. الشغل اللي فاضل جوه محرر Rive نفسه مكتوب تحت خطوة خطوة.

![كل الأجزاء بأسمائها](kit-overview.png)

## اللي في الكيت

```text
rive/
  svg/00-vee-base.svg          Vee كاملة: body ← ring-back, shell, ear-L, ear-R, screen ← face ← (eye-glow, eye-L, eye-R, mouth), ring-front-glow, ring-front, highlight + shadow-layer
  svg/01-eyes.svg              ٨ أشكال لكل عين: eye-L-oval / wide / happy / closed / line / heart / star / spiral (ونفسهم لـ eye-R)
  svg/02-mouths.svg            ٨ أفواه: mouth-smile / grin / open / o / flat / small / wavy / cat
  svg/03-ear-colours.svg       الودان بـ٤ ألوان: ears-silver / gold / copper / ice
  svg/04-wardrobe-head.svg     item-nightcap, partyhat, grad, cap, headset, hoodie (فيها acc-hoodie-back ورا الجسم), beanie, flowercrown, crown
  svg/04-wardrobe-ears.svg     item-earmuffs, headphones
  svg/04-wardrobe-face.svg     item-glasses, visor, sunglasses
  svg/04-wardrobe-body.svg     item-scarf, bowtie, suit, cape (فيها acc-cape-back ورا الجسم)
  svg/04-wardrobe-charm.svg    item-lantern, umbrella, balloon
  svg/05-effects.svg           fx-zzz, hearts, sparkle, sound-waves, check, question, notes, dizzy-stars, rain, sun-glints
                               + على الشاشة: screen-battery, battery-low, typing-dots, scan-line, blush
  animations/gesture_*.json    ١٥ إيماءة: قيم كل خاصية في كل فريم من الـ30 (كل 100ms)
  animations/idle.json         حركة الهدوء (٦ ثواني فيها رمشتين)
  animations/blend-poses.json  أوضاع الـblend: look_left/right/up/down، voice_0/voice_100، sleepy
  animations/expressions.json  الـ١٢ تعبير كقيم ثابتة
  state-machine.json           الـinputs والـlayers والـstates والانتقالات
  kit-overview.png             صورة كل جزء باسمه
```

**كل الملفات على نفس الأرتبورد 1000×1000**، ومركز Vee `(500, 500)` ونص قطر القشرة `300`. يعني لو استوردتهم كلهم في نفس الأرتبورد هيقعوا فوق بعض في مكانهم الصح من غير ما تحرك حاجة.

**اتشال من الـSVG عن قصد** (عشان Rive مش بيستورده كويس): البلور/الجلو، الـclip paths، والـpatterns. بداله:
- **الجلو:** فيه طبقات جاهزة بتدرّج شفاف (`eye-glow`، `ring-front-glow`). ولو نسختك من Rive فيها **Feather**، استخدمه على العينين والحلقة بدلها.
- **القص:** الجفن المايل (`lid`) والبدلة محتاجين Clipping في Rive (تحت).
- **ملمس الصوف والقطن:** لون سادة في الكيت. لو عايز الملمس، حط صورة texture صغيرة كـImage fill.

## الخطوات جوه Rive

> أسماء القوايم ممكن تختلف شوية حسب نسخة Rive. الفكرة نفسها ثابتة.

### ١. الملف والأرتبورد
1. افتح [rive.app](https://rive.app) واعمل ملف جديد (بحسابك).
2. اعمل Artboard اسمه **Vee** بمقاس **1000 × 1000**، والخلفية شفافة.

### ٢. استيراد الطبقات
1. اسحب `svg/00-vee-base.svg` جوه الأرتبورد. هتلاقي الشجرة: `shadow-layer` و `body` وجواه كل الأجزاء بأسمائها.
2. حط الـ**Origin** بتاع `body` و `screen` و `face` في `(500, 500)` (نص Vee)، عشان اللف والتكبير يحصل من النص.
3. اسحب `01-eyes.svg`، وانقل `eye-L-variants` جوه `face` مكان `eye-L` القديم (وامسح القديم)، ونفس الكلام لـ `eye-R`.
4. حوّل `eye-L-variants` و `eye-R-variants` لـ **Solo** (جروب بيعرض عنصر واحد بس في نفس الوقت). نفس الحكاية مع `02-mouths.svg` ← `mouth-variants` جوه `face`، ويبقى Solo.
5. `03-ear-colours.svg`: خلّي `ears-silver/gold/copper/ice` Solo واحد بدل `ear-L` و `ear-R`.
6. ملفات الدولاب الخمسة: كل `slot-*` يبقى Solo، وزوّد فيه جروب فاضي اسمه `none` يكون أول عنصر. الأجزاء اللي ورا الجسم (`acc-cape-back` و `acc-hoodie-back`) انقلها **تحت** `shell` في الترتيب.
7. `05-effects.svg`: سيب كل `fx-*` في جروب اسمه `fx` فوق `body`، و `screen-*` جوه `screen`. خليهم كلهم opacity 0 في الأول.

### ٣. القص (Clipping)
- اعمل نسخة من مستطيل الشاشة واستخدمها **Clipping** لـ `face`، عشان العينين متطلعش برا الشاشة.
- اعمل نسخة من دايرة القشرة واستخدمها Clipping لـ `item-suit` و `highlight`.
- **الجفن المايل (lid):** مستطيل مايل فوق كل عين، شغال كـClipping، ولما يتحرك لتحت العين تبان مقفولة من فوق (قلق أو تفكير).

### ٤. الحركات (Timelines)
كل ملف في `animations/` فيه لكل فريم قيمة كل خاصية. **حط مفتاح (key) كل 0.1 ثانية**، والمدة 3 ثواني للإيماءة:

| في الـJSON | الخاصية في Rive |
|---|---|
| `body.x / y / rotation / scaleX / scaleY` | Position و Rotation و Scale لـ `body` |
| `screen.x / y / scaleX / scaleY / visible` | `screen` (في اللفة بتختفي لما تكون Vee مديّة ضهرها) |
| `face.x / y / opacity` | `face` |
| `eyeL.solo` و `eyeR.solo` | العنصر النشط في Solo العين (key بنوع Hold) |
| `eyeL.scaleY` / `eyeL.scale` | Scale Y للعين = فتحتها (الرمش)، و Scale = حجمها |
| `mouth.solo / scaleX / open` | Solo الفم + Scale X، و `open` = Scale Y لـ `mouth-open` |
| `ears.L.x / scaleX` و `ears.R.x / scaleX` | إزاحة كل ودن من مكانها + Scale X (لما Vee تبص على جنب) |
| `rings.rotation / scale / opacity / cometAngle` | Rotation و Scale لـ `ring-front` و `ring-back`، و Opacity، وزاوية النقطة اللي بتلف |
| `fx.*` | Opacity وحركة جروب الـfx المطابق |
| `wardrobe` | قطعة بتتلبس لوحدها في الإيماءة (زي النضارة في Searching) |

- **الـtimelines اللي هتعملها:** `idle` (تكرار)، و `gesture_<Name>` لكل واحدة من الـ١٥ (مرة واحدة)، و `look_left` و `look_right` و `look_up` و `look_down` و `voice_0` و `voice_100` و `sleepy` (من `blend-poses.json`)، و `blink`، وتايملاين لكل تعبير (من `expressions.json`).
- الـInterpolation: **Cubic** للحركة والتكبير، و **Hold** لتبديل الـSolo.
- الحركات العشرة الأصلية (Listening و Thinking…) مرجعها الـGIF في `Main Character/assets/gestures`. اعملهم timelines بنفس الأسماء.

### ٥. الـState Machine
اعمل State Machine اسمها **VeeMachine**. الـinputs والطبقات كلها في [`state-machine.json`](state-machine.json). باختصار:

| Input | النوع | الاستخدام |
|---|---|---|
| `mood` | Number 0–10 | المشاعر العشرة + Idle |
| `expression` | Number 0–11 | تعبير فوق المود |
| `g_Charging` … `g_Waiting` | Trigger ×15 | تشغيل إيماءة |
| `tiltX`, `tiltY` | Number −100..100 | الميل (الجيروسكوب) |
| `voiceLevel` | Number 0–100 | شدة الصوت |
| `sleepy` | Boolean | النعاس |
| `battery`, `beat` | Number 0–100 | البطارية، ونبض السماعة |
| `weather` | Number 0–4 | none / sun / rain / cloud / night |
| `earStyle` | Number 0–3 | silver / gold / copper / ice |
| `acc_head`, `acc_ears`, `acc_face`, `acc_body`, `acc_charm` | Number | قطعة الدولاب (0 = مفيش) |

**الطبقات (Layers):**
1. **Base:** Idle + المشاعر العشرة. من Any State لكل مود لما `mood == n`، والانتقال 200ms.
2. **Gesture:** `Empty`، ومنها لكل `gesture_X` لما يشتغل `g_X`. ترجع لـ`Empty` لما الحركة تخلص (Exit time 100%)، والانتقال 250ms.
3. **Expression:** `None` + الـ١٢ تعبير، والانتقال 150ms.
4. **Look:** Blend State بـ`tiltX` (بين `look_left` و `look_right`) و `tiltY` (بين `look_up` و `look_down`). الحلقة بتلف عكس الميل.
5. **Voice:** Blend 1D بـ`voiceLevel` بين `voice_0` و `voice_100`.
6. **Blink:** `blink` بيتكرر لوحده.
7. **Weather**، و **Ears**، و **Wardrobe_head / ears / face / body / charm:** كل واحدة state لكل قيمة، والتبديل بالـSolo.

جرّب كل ده في الـ**Play** جوه Rive من لوحة الـInputs.

### ٦. التصدير
1. من القائمة اختار **Export** ← للـruntime، وهيطلّعلك ملف `vee.riv`.
2. حطه في `Claude Duet/rive/export/vee.riv` وقولي، وأنا أراجع الأسماء والـinputs على المواصفات وأرفعه.
3. **الهدف:** الملف أقل من ~200KB، ويشتغل 60fps على Galaxy A15.

## التطبيق هيحرك الـinputs إزاي (مواصفات بس، من غير كود)

| اللي بيحصل في الموبايل | الـinput اللي يتغير |
|---|---|
| Vee بتسمع / بتفكر / بتتكلم | `mood` = Listening / Thinking / Speaking |
| الأمر اتنفذ / فشل / مستنية رد | `g_Nod` / `g_Shake` / `g_Waiting` |
| إشعار جديد | `g_Peek` |
| الموبايل اتوصل بالشاحن | `g_Charging` + `battery` = النسبة |
| البطارية أقل من ١٥٪ | `g_LowBattery` |
| بعد منتصف الليل | `sleepy` = true + `acc_head` = nightcap |
| هزّة (حساس الحركة) | `sleepy` = false + `g_WakeUp` |
| حدفة بعيدة (السحب) | `g_Dizzy`، والتطبيق بيرجع Vee لمكانها بـspring |
| الميل (`TYPE_GAME_ROTATION_VECTOR`) | `tiltX` و `tiltY`، تتنعّم وتتبعت ~٣٠ مرة في الثانية |
| الصوت (RMS من المايك أو من رد Vee) | `voiceLevel`، ~٢٠ مرة في الثانية |
| الطقس كل ٣٠ دقيقة | `weather` |
| مزيكا شغالة | `acc_ears` = headphones + `beat` من الإيقاع + `g_Dance` أول ما تبدأ |
| بحث / قراءة / تركيز | `acc_face` = glasses + `g_Searching` أو `expression` = Focus |
| طقم من الدولاب (JSON) | `acc_*` و `earStyle` و لون القشرة |
| المستخدم قال شكرًا / مدحها / نكتة | `g_Thanks` / `g_Shy` / `g_Giggle` |
| هدف اتحقق | `g_Spin` |

- اللانشر يوقّف الـState Machine لما الشاشة تتقفل أو Vee تختفي، عشان البطارية.
- لو ملف Rive فشل في التحميل، الـGIF الحالية تفضل احتياطي.

## إعادة التوليد

من جذر الريبو:

```bash
npm i @resvg/resvg-js   # للصورة بس
node "Claude Duet/tools/rive_kit.js"
```
