# Vee Character Design

ريبو تصميم الشخصيات والأعمال البصرية الخاصة بـ Vee. الفولدرات السبعة:

| الفولدر | المحتوى |
|---|---|
| [Main Character](Main%20Character/README.md) | كل حاجة خاصة بشخصية **Vee**: الأصل الثابت، قناع الكرة العايمة، ١٠ إيماءات متحركة، المواصفات، وأداة توليد القناع |
| [Claude Duet](Claude%20Duet/README.md) | تطوير Claude: ريج فيكتور بطبقات، ١٥ إيماءة GIF جديدة، [دولاب Vee](Claude%20Duet/wardrobe/index.html) بـ٢١ قطعة و٤ ألوان للودان، [مختبر سلوكيات](Claude%20Duet/behaviors/index.html) + [معاينة](Claude%20Duet/preview/index.html) |
| `Chatgpt Dot` | فولدر جاهز — لسه فاضي |
| `Instinct` | فولدر جاهز — لسه فاضي |
| `Open Code` | فولدر جاهز — لسه فاضي |
| [Gemini](Gemini/preview/index.html) | تطوير Gemini: دولاب إكسسوارات، محاكاة سلوكيات الكرة العائمة، محرك الإيماءات، ٣ إيماءات GIF جديدة + معاينة |
| `Stitch` | فولدر جاهز — لسه فاضي |

## المعاينة

- **صفحة الريبو:** <https://abdulrahmanal-saeed.github.io/vee-character/>
- **معاينة Vee مباشرة:** <https://abdulrahmanal-saeed.github.io/vee-character/Main%20Character/>
- **معاينة تطوير Gemini:** <https://abdulrahmanal-saeed.github.io/vee-character/Gemini/preview/>
- **معاينة تطوير Claude Duet:** <https://abdulrahmanal-saeed.github.io/vee-character/Claude%20Duet/preview/> · [الدولاب](https://abdulrahmanal-saeed.github.io/vee-character/Claude%20Duet/wardrobe/) · [مختبر السلوكيات](https://abdulrahmanal-saeed.github.io/vee-character/Claude%20Duet/behaviors/)

## اللي جوه `Main Character`

```text
Main Character/
  assets/base/vee.png          الشكل الكامل الثابت — 1600×1600
  assets/derived/vee-orb.png   قناع الكرة العايمة بخلفية شفافة — 512×512
  assets/gestures/*.gif        ١٠ إيماءات متحركة — 640×360، 30 فريم، 3 ثوانٍ
  tools/make_orb.py            توليد قناع الكرة من الشكل الكامل
  character.json               مواصفات الشخصية بصيغة يقرأها أي كود أو أداة
  character-spec.md            المواصفات التفصيلية وقواعد الإيماءات الجديدة
  index.html                   صفحة معاينة Vee
  README.md                    تفاصيل أصول Vee
```

> الريبو ده للتصميم بس — من غير كود تطبيق أندرويد أو أي بيانات شخصية.
