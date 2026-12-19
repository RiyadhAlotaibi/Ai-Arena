<p align="center">
  <img src="https://capsule-render.vercel.app/api?type=waving&color=0:060A07,55:1B3A26,100:C8F58A&height=200&section=header&text=Ai-Arena&fontSize=62&fontColor=C8F58A&fontAlignY=36&desc=Attacker%20vs%20defender%20AI%20agents%20on%20a%20simulated%20network&descSize=16&descAlignY=58" width="100%" alt="Ai-Arena"/>
</p>

<p align="center">
  <a href="https://github.com/RiyadhAlotaibi/Ai-Arena/actions/workflows/tests.yml"><img src="https://github.com/RiyadhAlotaibi/Ai-Arena/actions/workflows/tests.yml/badge.svg" alt="Tests"/></a>
  <img src="https://img.shields.io/badge/python-3.10%2B-C8F58A?style=flat-square&labelColor=0C120E&logo=python&logoColor=C8F58A" alt="Python 3.10+"/>
  <img src="https://img.shields.io/badge/AI%20agents-RL%20%2B%20LLM-C8F58A?style=flat-square&labelColor=0C120E" alt="AI agents"/>
  <img src="https://img.shields.io/badge/MITRE-ATT%26CK%20mapped-C8F58A?style=flat-square&labelColor=0C120E" alt="MITRE ATT&CK"/>
  <img src="https://img.shields.io/badge/license-MIT-C8F58A?style=flat-square&labelColor=0C120E" alt="MIT license"/>
</p>

<div dir="rtl">

يتصارع في ساحة Ai-Arena **وكيل مهاجم** و**وكيل مدافع** على شبكة شركة محاكاة، بحركة واحدة لكل منهما في كل دور. يحاول المهاجم اختراق الشبكة ورفع صلاحياته والتنقل الجانبي بين أجهزتها وسرقة أثمن أصولها (crown jewels). أما المدافع فيقرأ تنبيهات كثيرة الضجيج ويحقق فيها، ويعزل الأجهزة ويرقع نقاط الضعف ويدوّر بيانات الاعتماد، مع الحفاظ على استمرار أعمال الشركة.

يتعلم الوكلاء بعضهم من بعض. فوكلاء التعلم المعزز (reinforcement learning) يتدربون بأسلوب self-play في مواجهة بعضهم وفي مواجهة خبراء مبرمجين يدويا، وينطلقون بلا أي معرفة مسبقة حتى يتعلموا **مجاراة الخبراء** في جانبي الرقعة. ويستطيع وكيل LLM مدعوم بـ Claude أن يجلس في أي من المقعدين، ويشرح كل حركة يقوم بها.

<p align="center">
  <img src="docs/battle.jpg" width="92%" alt="لوحة المتابعة الحية لمعارك Ai-Arena"/>
</p>

> كل شيء يجري داخل محاكاة. الأجهزة ونقاط الضعف والهجمات عناصر لعب مجردة تحكمها الاحتمالات. ولا يتعرض أي نظام حقيقي لمسح أو استغلال، وهذا ما يتيح للساحة أن تلعب آلاف المباريات في الدقيقة لأغراض التدريب.

## النتائج

بعد 30,000 حلقة (episode) من self-play على حاسوب محمول (نحو 5 دقائق)، أقيمت بطولة بنظام الدوري (round-robin) من 40 مباراة لكل مواجهة على الشبكات الثلاث كلها.

| الوكيل | الجهة | Elo | نسبة الفوز |
|---:|---:|---:|---:|
| heuristic | مدافع | 1257 | 63.6% |
| q (متعلم) | مهاجم | 1205 | 78.1% |
| heuristic | مهاجم | 1115 | 68.9% |
| q (متعلم) | مدافع | 1101 | 46.7% |
| random | مهاجم | 894 | 42.8% |
| random | مدافع | 428 | 0.0% |

نسبة فوز المهاجم في كل مواجهة (الصفوف تهاجم والأعمدة تدافع):

| | random | heuristic | q |
|---:|:---:|:---:|:---:|
| **random** | 100% | 3% | 25% |
| **heuristic** | 100% | 53% | 53% |
| **q** | 100% | 53% | 82% |

ما تكشفه الأرقام:

- يبدأ الوكيلان المتعلمان عند مستوى اللعب العشوائي (4% و0% أمام الخبراء)، ثم يرتقيان حتى يتساويا مع الخبراء المبرمجين يدويا: يفوز المهاجم المتعلم بنسبة 54% أمام المدافع الخبير، وهي النسبة نفسها التي يحققها المهاجم الخبير.
- يتغلب المهاجم المتعلم على المدافع المتعلم في 82% من المباريات، أي أن الهجوم في self-play متقدم حاليا على الدفاع.
- ما زال المدافع المتعلم يخسر ربع مبارياته أمام مهاجم عشوائي. فالدفاع أمام لعب كثير الضجيج لا يمكن التنبؤ به هو أصعب ما في اللعبة، وهو الهدف الرئيسي للجولة القادمة من العمل.

لإعادة إنتاج هذه الأرقام شغّل `ai-arena train` و`ai-arena tournament --save`.

## كيف تسير المباراة

</div>

```text
 Internet ----> DMZ ----------------> Internal -----------> Crown jewels
 attacker      web, mail, VPN        workstations, apps      domain controller,
               (entry points)        file servers            customer database
```

<div dir="rtl">

في كل دور يتحرك المهاجم أولا ثم يرد المدافع.

| حركات المهاجم | MITRE ATT&CK | حركات المدافع | الأثر |
|---:|:---:|---:|---:|
| مسح جهاز يمكن الوصول إليه | T1046 | التحقيق في جهاز | يؤكد اختراقه أو يبرئه (بدقة أعلى إذا كان تحت المراقبة) |
| استغلال نقطة ضعف | T1190, T1210, T1566, T1133, T1611, ... | عزل جهاز | يطرد المهاجم منه، لكنه يكلف وقت توقف في كل دور |
| رفع الصلاحيات | T1068 | استعادة جهاز | يعيد بناءه من نسخة نظيفة |
| استخراج بيانات الاعتماد | T1003 | ترقيع نقطة ضعف | يغلقها نهائيا (نقاط الضعف البشرية مثل التصيد الاحتيالي لا يمكن ترقيعها) |
| التنقل الجانبي ببيانات اعتماد مسروقة | T1021 | مراقبة جهاز | مستشعرات إضافية، فتصدر التنبيهات منه بوتيرة أعلى |
| تسريب البيانات من الأصل الأثمن | T1041 | تدوير بيانات الاعتماد | تصبح كل بيانات الاعتماد المسروقة عديمة الفائدة |

**يفوز المهاجم** إذا أتم تسريب البيانات من جهاز الأصل الأثمن، أو إذا أخرج المدافع جزءا كبيرا من الشبكة عن الخدمة حتى تتوقف أعمال الشركة (60 نقطة من وقت التوقف).
**يفوز المدافع** إذا صمد حتى ينتهي الوقت، أو إذا أغلق كل الطرق المؤدية إلى الداخل.

لا يرى المدافع المهاجم مباشرة أبدا، بل يرى التنبيهات فقط، ولكل حركة من حركات المهاجم فرصة لإطلاق تنبيه بحسب مقدار الضجيج الذي تحدثه. كما يظهر في ربع الأدوار إنذار كاذب (false positive)، لذا على المدافع أن يقرر ما يستحق الملاحقة.

## الوكلاء

| الوكيل | طريقة لعبه |
|---:|---:|
| `random` | أي حركة مسموحة. وهو الحد الأدنى الذي على كل وكيل آخر أن يتفوق عليه. |
| `heuristic` | قواعد خبراء مكتوبة يدويا: kill chain للمهاجم، وplaybook على طريقة SOC للمدافع. |
| `q` | تعلم معزز (Q-learning على خصائص مجردة)، مدرب بأسلوب self-play. ولأنه يتعلم من خصائص مثل المنطقة والصلاحية والضجيج بدلا من أسماء الأجهزة، يلعب نموذج واحد على كل الشبكات. |
| `llm` | يقرأ Claude ساحة المعركة على هيئة نص، ويختار حركته عبر مخرجات منظمة (structured output) ويشرح سبب اختياره. وإذا تعذر الوصول إلى API يستعين بالخبير في تلك الحركة. |

### التدريب بأسلوب self-play

تختار كل حلقة تدريب شبكة عشوائية، وتضع كل متعلم أمام خصم من مجموعة خصوم: المتعلم الآخر (ويتعلم كلاهما)، أو الخبير، أو اللعب العشوائي. وتنوع هذه المجموعة يمنع أيا من الطرفين من الإفراط في التكيف (overfitting) مع خصم واحد. وكل 1,500 حلقة يخوض المتعلمان مباريات بسياسة جشعة (greedy) أمام الخبراء، ومنها يتكون منحنى التعلم الظاهر في لوحة المتابعة.

## البدء السريع

</div>

```bash
git clone https://github.com/RiyadhAlotaibi/Ai-Arena.git
cd Ai-Arena
python -m venv .venv
source .venv/bin/activate          # Windows: .venv\Scripts\activate
pip install -e .

ai-arena battle --attacker q --defender heuristic --scenario corporate
ai-arena serve                     # dashboard on http://127.0.0.1:8000
```

<div dir="rtl">

النماذج المدربة مرفقة بالمستودع، لذا يعمل وكيلا `q` فورا. ولتدريب نماذجك الخاصة وتحديث جدول الصدارة:

</div>

```bash
ai-arena train --episodes 30000     # about 3 minutes on a laptop
ai-arena tournament --games 40 --save
```

<div dir="rtl">

### استخدام وكيل LLM

</div>

```bash
pip install -e ".[llm]"
ant auth login                      # or set ANTHROPIC_API_KEY
ai-arena battle --attacker llm --defender q
```

<div dir="rtl">

النموذج الافتراضي هو `claude-opus-5-5`، ويمكن تغييره عبر `AIARENA_LLM_MODEL`. وكل حركة تعني استدعاء API واحدا، لذا قد يصل عدد الاستدعاءات في المباراة الكاملة إلى نحو 140.

## الشبكات

| الشبكة | الأجهزة | الأدوار | القصة |
|---:|:---:|:---:|---:|
| `corporate` | 9 | 70 | خوادم ويب وبريد وVPN، ومحطات عمل، وخادم ملفات، ووحدة تحكم بالمجال (domain controller)، وقاعدة بيانات العملاء |
| `startup` | 5 | 45 | تطبيق ويب، وخادم CI، وحاسوب محمول لمطور، وحساب سحابي، وقاعدة بيانات الإنتاج |
| `cloud` | 6 | 60 | بوابة API، ومشغّل CI، وعقد Kubernetes، وخزنة أسرار، ومخزن كائنات |

الشبكات ملفات JSON عادية في [`aiarena/scenarios`](aiarena/scenarios). أضف ملفا وسيظهر في CLI وفي لوحة المتابعة.

## واجهة REST API

| الطريقة | المسار | الوصف |
|---:|---:|---:|
| `POST` | <span dir="ltr">`/api/battle`</span> | تشغيل مباراة: `{"scenario", "attacker", "defender", "seed"}`. ويعيد كل إطاراتها لإعادة عرضها |
| `GET` | <span dir="ltr">`/api/scenarios`</span> | الشبكات بأجهزتها وروابطها ونقاط ضعفها |
| `GET` | <span dir="ltr">`/api/agents`</span> | الوكلاء ومدى توفر كل منهم |
| `GET` | <span dir="ltr">`/api/leaderboard`</span> | تصنيفات Elo ومصفوفة المواجهات |
| `GET` | <span dir="ltr">`/api/training`</span> | منحنى التعلم في self-play |

المباريات حتمية مع أي قيمة seed محددة، لذا يمكن إعادة أي معركة كما جرت تماما.

## هيكل المشروع

</div>

```text
aiarena/
  env.py          the simulated network, moves, alerts and win conditions
  match.py        runs a match, hands out rewards, records frames
  agents/         random, heuristic, Q-learning and LLM agents
  training.py     self-play training loop and evaluation
  tournament.py   round-robin tournament with Elo ratings
  api.py          FastAPI server
  static/         live battle dashboard (single page, no build step)
  scenarios/      network definitions
  models/         trained Q-tables, leaderboard and learning curve
tests/            environment rules, agents, training and API
```

<div dir="rtl">

## خارطة الطريق

- وكلاء Deep RL (DQN وPPO) تعتمد على graph features
- مباريات LLM ضد LLM مع ذاكرة تمتد عبر الأدوار
- محرر سيناريوهات داخل لوحة المتابعة
- تصدير مسارات الهجوم إلى طبقات MITRE ATT&CK Navigator

## المؤلف

من تطوير **Riyadh Alotaibi**، خبير تقنية معلومات ومتخصص في الذكاء الاصطناعي ومهندس قواعد بيانات، مقيم في الرياض بالمملكة العربية السعودية.

[![GitHub](https://img.shields.io/badge/GitHub-RiyadhAlotaibi-C8F58A?style=flat-square&labelColor=0C120E&logo=github&logoColor=C8F58A)](https://github.com/RiyadhAlotaibi)

إذا استخدمت Ai-Arena في عملك أو بنيت عليه، فيرجى الإبقاء على إشعار حقوق النشر ونسب العمل إلى مؤلفه الأصلي.

## الترخيص

حقوق النشر: Copyright (c) 2026 Riyadh Alotaibi. والمشروع منشور بموجب [MIT License](LICENSE).

</div>
