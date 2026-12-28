# SciSum — Scientific Paper Summarization
## Project handoff / سند انتقال پروژه به گفت‌وگوی جدید

**مالک پروژه:** Alireza Esmaeili-Fridouni  
**ریپازیتوری فعلی:** https://github.com/Alireza-Esmaeili-Fridouni/Summarization  
**تاریخ ثبت تصمیم‌ها:** 2026-12-24  
**وضعیت:** پروژه تحقیقاتی موجود است؛ تبدیل آن به محصول هنوز آغاز نشده است.

---

## 1. هدف و تصمیم‌های قبلی

هدف من ساخت یک پروژه End-to-End قابل ارائه در Portfolio برای موقعیت‌های AI Engineer، ML Engineer و NLP Engineer است؛ نه صرفاً یک Notebook یا یک Wrapper ساده برای LLM.

پس از بررسی پروژه‌های GitHub، ابتدا SciVer-SPARQL مطرح شد، اما ساخت خودکار Knowledge Graph با مدل‌های Open-weight مناسب یک ریسک فنی بزرگ و زمان‌بر بود. تصمیم گرفتم فعلاً Summarization را به پروژه اصلی مهندسی Portfolio تبدیل کنم و SciVer-SPARQL را به‌عنوان پروژه تحقیقاتی جداگانه نگه دارم.

نام پیشنهادی (هنوز نهایی نشده): **SciSum — Scientific Paper Summarization & LLM Evaluation Platform**.

**تصمیم مهم کاربر:** ورودی اصلی محصول باید URL مقاله علمی باشد، نه ورود دستی Title و Abstract. سیستم خودش اطلاعات مقاله را از منبع معتبر دریافت و خلاصه تولید کند.

محصول باید از داده‌های واقعی استفاده کند، قابل اجرا، تست‌پذیر و قابل استقرار باشد؛ دمو و مستندات باید روشن کنند خلاصه بر اساس عنوان و چکیده ساخته می‌شود، نه لزوماً متن کامل مقاله.

## 2. وضعیت فعلی ریپازیتوری (بر اساس بررسی GitHub)

- پروژه فعلی یک pipeline تحقیقاتی برای مقایسه مدل‌های زبانی و promptها در خلاصه‌سازی یک‌جمله‌ای مقالات علمی است؛ محصول deploy شده نیست.
- هدف prompt: یک جمله حداکثر ۳۰ کلمه، اما محدودیت فعلاً به صورت قطعی enforce نمی‌شود. Reference summary می‌تواند ۱۵ تا ۴۰ کلمه باشد.
- منبع داده: OpenReview / ICLR، سال‌های ۲۰۱۷ تا ۲۰۲۴.
- تعداد داده‌های جمع‌آوری‌شده: 24,478؛ پاک‌سازی‌شده: 11,120؛ Train: 8,896؛ Test: 2,224 (تقسیم 80/20 با random_state=42).
- فیلدهای CSV: urls, titles, abstracts, keywords, one_sentence_summary.
- سه prompting strategy: Standard zero-shot، CoT-style zero-shot و Directional Stimulus Prompting (با keywords).
- نتایج ذخیره‌شده برای ۱۶ مدل از خانواده‌های Llama، Qwen، Falcon، Mistral، Phi، Gemma و DeepSeek. فایل aggregate فعلی فقط زیرمجموعه‌ای از مدل‌ها را پوشش می‌دهد.
- متریک‌ها: BLEU، ROUGE-1، ROUGE-L، BERTScore P/R/F1، word count و sentence count.
- مدل‌ها با Hugging Face Transformers بارگذاری می‌شوند؛ مسیر 4-bit و PEFT/LoRA نیز وجود دارد.
- توجه: کد فعلی **آموزش یا Fine-tuning انجام نمی‌دهد**. گزینه load_type="qlora" به‌تنهایی به معنای آموزش QLoRA نیست.
- نتایج فوق از README، ساختار فایل‌ها، کد و artifacts ذخیره‌شده استخراج شده‌اند؛ مدل‌ها مجدداً اجرا نشده‌اند.

### فایل‌های مهم موجود

| فایل یا پوشه | نقش |
|---|---|
| README.md | شرح benchmark و دستورالعمل‌های فعلی |
| data_collector/ | جمع‌آوری تاریخی URL و metadata از OpenReview |
| data_collector/combine_all_csv.py | ترکیب فایل‌های داده |
| data-processing.ipynb | پاک‌سازی و تقسیم داده‌ها |
| dataset/ | CSV خام، پردازش‌شده، train و test |
| config.py | تنظیمات مدل، prompt و مسیر فایل‌ها |
| llm_loader.py | بارگذاری مدل، tokenizer و quantization |
| summarizer.py | تولید خلاصه single/batch |
| summarization_dataset.py | قالب‌بندی prompt و DataLoader |
| summarization_pipeline.py | pipeline inference دسته‌ای |
| main.py | اجرای benchmark مدل‌ها و promptها روی test split |
| evaluation.py | محاسبه متریک‌ها |
| results/ | خروجی‌های ارزیابی، از جمله result_summary.csv |
| .env-example | نمونه تنظیم متغیرهای محیطی |

پیوند مستقیم: https://github.com/Alireza-Esmaeili-Fridouni/Summarization/tree/main

### شکاف‌های فنی موجود

- فهرست مدل‌های فعال در config.py در زمان بررسی خالی بود.
- وابستگی‌ها pin نشده‌اند و اجرای فعلی برای CUDA/مدل‌های quantized طراحی شده است.
- batch_size=128 در main.py ممکن است برای منابع سخت‌افزاری محدود مناسب نباشد.
- config.py متغیرهای محیطی Hugging Face و OpenAI را اجباری می‌خواند، گرچه OpenAI در مسیر فعلی inference استفاده نمی‌شود.
- data_collector قدیمی وابسته به Selenium، selectorهای سالانه و مسیرهای hard-coded است؛ بهتر است برای محصول از adapterهای API مستقل استفاده شود.
- API، frontend، CI/CD، test suite، deployment و model training مستقل در نسخه بررسی‌شده وجود ندارند.
- در زمان بررسی LICENSE وجود نداشت؛ پیش از انتشار یا توزیع مجدد، شرایط مجوز مدل‌ها، منابع و دیتاست و مجوز مناسب پروژه بررسی شود.

## 3. تعریف MVP (نسخه کوچک اما End-to-End)

### جریان اصلی کاربر
1. کاربر URL مقاله را وارد می‌کند (در MVP: arXiv یا OpenReview).
2. سیستم منبع URL را تشخیص، اعتبارسنجی و شناسه مقاله را استخراج می‌کند.
3. از API یا مسیر مجاز منبع، عنوان و abstract و در صورت دسترس بودن keywords، نویسندگان و سال را می‌گیرد.
4. داده‌ها را پاک‌سازی و اعتبارسنجی می‌کند.
5. مدل Open-weight قابل اجرا با منابع موجود، abstract و title را خلاصه می‌کند.
6. خروجی به صورت یک جمله و حداکثر ۳۰ کلمه اعتبارسنجی می‌شود؛ در صورت عدم رعایت محدودیت، retry محدود یا وضعیت validation مشخص داشته باشد، بدون قطع کورکورانه جمله.
7. رابط کاربری خلاصه، عنوان، منبع، URL اصلی، تعداد کلمات و زمان inference را نشان می‌دهد.

### خارج از MVP
- دریافت متن کامل PDF و خلاصه‌سازی کل مقاله.
- پشتیبانی از تمام وب‌سایت‌ها، DOI، PubMed، Semantic Scholar و PDF مستقیم.
- آموزش مدل جدید، GPU orchestration، Kubernetes، احراز هویت عمومی و معماری microservice پیچیده.
- پیش‌بینی خودکار امتیاز ROUGE/BERTScore برای URLهایی که reference summary ندارند.

این موارد بعد از MVP و بر اساس نیاز واقعی اضافه شوند. استفاده از یک مدل سبک و یک prompt معتبر برای نسخه اولیه کافی است.

## 4. معماری پیشنهادی

~~~text
Paper URL
  -> URL Validator / Source Router
  -> Metadata Provider (arXiv / OpenReview)
  -> Metadata Schema & Validation
  -> Preprocessing
  -> Prompt Builder
  -> Model Loader / Inference
  -> Output Validation
  -> FastAPI Response
  -> Streamlit UI
~~~

در طراحی تولید metadata، APIهای رسمی یا مسیرهای مجاز اولویت دارند. نسخه‌های SDK و endpointهای منابع را هنگام پیاده‌سازی از مستندات فعلی بررسی کن. URLهای دلخواه نباید مستقیماً از سرور fetch شوند: منبع allowlist، کنترل redirect، timeout و حفاظت در برابر SSRF را در نظر بگیر. خطاهای URL نامعتبر، مقاله پیدا نشده، metadata ناقص، محدودیت نرخ و مدل در دسترس نبودن باید به شکل قابل فهم مدیریت شوند.

### Schema استاندارد پیشنهادی metadata

~~~json
{
  "title": "Example scientific paper",
  "abstract": "Abstract text...",
  "authors": ["Author Name"],
  "keywords": [],
  "year": 2024,
  "source": "arxiv",
  "url": "https://arxiv.org/abs/..."
}
~~~

keywords اختیاری است. وقتی keywords موجود نیست، از Standard prompt یا روش fallback صریح استفاده شود؛ keywords ساختگی نباید به نام metadata مقاله ارائه شوند.

### ساختار ماژولار اولیه (پیشنهادی، نه وضعیت فعلی)

~~~text
Summarization/
  src/scisum/
    ingestion/
      base.py
      arxiv.py
      openreview.py
      router.py
      schemas.py
    preprocessing.py
    prompts.py
    summarization/
      model_loader.py
      engine.py
      validation.py
    api/
      main.py
      schemas.py
  app/
    streamlit_app.py
  evaluation/
  training/                # بعد از MVP
  tests/
  data_collector/          # نگهداری history تحقیقاتی
  dataset/                 # یا ارجاع به داده نسخه‌بندی‌شده
  results/
  pyproject.toml
  .env.example
  Dockerfile
  docker-compose.yml
  .github/workflows/ci.yml
  README.md
~~~

در Refactoring ابتدا کدهای قابل استفاده فعلی شناسایی و بازاستفاده شوند؛ بازنویسی کل پروژه بدون دلیل ممنوع نیست اما توصیه نمی‌شود. از فقدان keyword و تفاوت نام ستون‌ها در dataset و API غافل نشو.

### API اولیه پیشنهادی

- GET /health — بررسی آماده بودن سرویس.
- POST /summarize — دریافت paper_url و در صورت نیاز model/prompt_strategy؛ بازگرداندن metadata، summary، model_id، prompt_strategy، word_count، latency_ms و validation_status.
- مدل فقط در startup یا به شکل cache مدیریت‌شده بارگذاری شود، نه در هر درخواست.
- اطلاعات محرمانه در env؛ بدون credential در Git و بدون ثبت متن حساس در log.

## 5. Production Pipeline و Evaluation Pipeline را جدا نگه دار

| Production | Offline Evaluation |
|---|---|
| URL مقاله | دیتاست با reference summary |
| جمع‌آوری metadata | نمونه‌های test ثابت و نسخه‌بندی‌شده |
| inference | مقایسه مدل و prompt |
| اعتبارسنجی ساختار و طول | ROUGE, BLEU, BERTScore |
| latency و word count | latency، word/sentence count، factual consistency |
| خلاصه قابل مشاهده با منبع | گزارش و artifact مقایسه |

بدون reference مناسب در URL جدید، ادعای ROUGE یا BERTScore واقعی نکن. Factual consistency باید جداگانه و با روش مستند ارزیابی شود؛ similarity به تنهایی صحت علمی نیست. از نشت داده جلوگیری شود و test split برای انتخاب مکرر hyperparameter استفاده نشود؛ در صورت نیاز validation جدا بساز.

## 6. توسعه بعد از MVP و ارزش Portfolio

- Benchmark منصفانه promptها و مدل‌های کوچک Open-weight با مقایسه کیفیت، latency، مصرف حافظه و هزینه محاسباتی.
- Fine-tuning واقعی LoRA/QLoRA روی train split، فقط در صورت دسترسی سخت‌افزاری و پس از ساخت baseline؛ مقایسه مدل پایه و مدل fine-tuned با همان test protocol.
- MLflow برای experiment tracking و artifact/model registry.
- DVC یا ابزار مشابه برای data versioning در صورت نیاز؛ دیتاست و checkpoint حجیم را بی‌دلیل در Git قرار نده.
- Batch URL summarization، caching بر اساس شناسه مقاله/نسخه مدل/prompt، خروجی CSV/JSON و history.
- اضافه کردن Crossref/DOI، Semantic Scholar، PubMed و سپس PDF parsing در صورت توجیه محصول.
- Docker و GitHub Actions، تست واحد، integration test با پاسخ mock شده، health endpoint، logging و دمو قابل مشاهده.
- Frontend اولیه Streamlit و Backend FastAPI؛ انتخاب‌های پیشنهادی دیگر PostgreSQL (در صورت نیاز persistence)، Prometheus (در صورت نیاز monitoring).
- Deployment متناسب با CPU/GPU، مدل و بودجه واقعی (مثلاً cloud VM یا محیط demo سازگار). سخت‌افزار و بودجه هنوز مشخص نشده‌اند.

## 7. Roadmap پیشنهادی

| مرحله | خروجی قابل بررسی |
|---|---|
| 1 — Audit & Refactor | بررسی main/config/data، dependency lock، تست baseline و ساختار ماژولار |
| 2 — URL ingestion | arXiv/OpenReview adapters، schema، router، validation و تست‌های mock |
| 3 — Inference & API | انتخاب مدل سبک بر اساس منابع و benchmark، خلاصه ۳۰ کلمه‌ای، FastAPI |
| 4 — UI & Integration | Streamlit با ورودی URL و نمایش خلاصه، متادیتا، خطا و metrics قابل محاسبه |
| 5 — Reproducibility & Deployment | Docker، CI، README، یک دستور اجرای local، deployment و دمو |
| 6 — Benchmark & Fine-tuning | ارزیابی دقیق، MLflow و در صورت نیاز LoRA/QLoRA واقعی |

زمان قبلاً حدود چهار هفته برای نسخه اولیه کامل مطرح شده بود؛ تخمین وابسته به زمان آزاد، سخت‌افزار و دامنه است، نه تعهد. ابتدا یک vertical slice کامل (URL -> summary -> UI) بساز، بعد سراغ بهبودها برو.

## 8. معیار پذیرش MVP

- URL معتبر از arXiv و OpenReview قابل پردازش باشد (تست هر منبع).
- داده‌های مقاله معتبر، خلاصه یک‌جمله‌ای و وضعیت کنترل طول برگردند.
- منبع اصلی و مدل استفاده‌شده نشان داده شود؛ نتیجه به عنوان خلاصه abstract معرفی شود.
- خطاهای رایج به شکل قابل فهم مدیریت شوند.
- تست‌های واحد/یکپارچه برای router، schema، prompt، خروجی و API موجود باشند.
- اجرای reproducible با dependencyهای مشخص و یک مسیر اجرای محلی مستند ممکن باشد.
- مدل خودکار از روی فرض انتخاب نشود؛ ابتدا حافظه و امکانات سخت‌افزار بررسی شود.
- README شامل شرح مسئله، دیاگرام معماری، نمونه ورودی/خروجی، راه‌اندازی، روش ارزیابی، محدودیت‌ها و دمو باشد.

## 9. مواردی که هنوز تصمیم نهایی ندارند

- مدل نهایی Open-weight و اندازه آن؛ نیازمند تعیین بودجه VRAM/RAM و سرعت هدف.
- اینکه توسعه در branch جدید از همان repository باشد یا repository مستقل؛ پیشنهاد اولیه حفظ کار فعلی و توسعه در branch جداگانه است.
- انتخاب محل Deployment و هزینه آن.
- نیاز به Fine-tuning، DVC، MLflow و پایگاه داده در نسخه‌های بعدی.
- تعداد و دامنه مقالات قابل دسترسی و سیاست cache.

هیچ کدام از معماری پیشنهادی، UI فرضی یا roadmap بالا هنوز در GitHub پیاده نشده‌اند. این سند وضعیت فعلی و برنامه آینده را از هم جدا می‌کند.

## 10. پیام آماده برای شروع چت جدید

این فایل را به چت جدید ضمیمه کن و بنویس:

> این سند تمام زمینه و تصمیم‌های قبلی پروژه Summarization من را دارد. قصد دارم ریپازیتوری موجود را به یک پروژه End-to-End مناسب Portfolio برای AI/ML Engineering تبدیل کنم. ورودی اصلی باید URL مقاله باشد و سیستم خودش Title/Abstract را استخراج و خلاصه یک‌جمله‌ای تولید کند. لطفاً بر اساس سند ادامه بده، ابتدا وضعیت فعلی GitHub و امکانات سخت‌افزاری من را بررسی کن و سپس قدم‌به‌قدم MVP را توسعه بده. قبل از تغییرات مهم، برنامه و تصمیم‌های فنی را با من هماهنگ کن. میان قابلیت‌های موجود و پیشنهادی تمایز قائل شو و نتیجه‌ای که واقعاً تست نشده را قطعی اعلام نکن.

