# راهنمای آموزشی هش ویدیو، شباهت‌سنجی و معماری سرویس

**مرتبط با پروژه:** `video-hash-detector`  
**مخاطب:** محصول / مهندسی / Trust & Safety  
**هدف:** بفهمید الان چه هشی حساب می‌کنیم، چرا بعضی ادیت‌ها شکست می‌خورند، چه جایگزین‌هایی هست، پیچیدگی جستجو چقدر است، و داده در معماری فعلی چگونه حرکت می‌کند.

---

## فهرست

1. [دو خانوادهٔ کاملاً متفاوت هش](#1-دو-خانوادهٔ-کاملاً-متفاوت-هش)
2. [SHA-256 در این پروژه یعنی چه؟](#2-sha-256-در-این-پروژه-یعنی-چه)
3. [pHash چگونه کار می‌کند؟](#3-phash-چگونه-کار-میکند)
4. [سایر متدهای هش ادراکی](#4-سایر-متدهای-هش-ادراکی)
5. [چرا تست شما این نتایج را داد؟](#5-چرا-تست-شما-این-نتایج-را-داد)
6. [برای بهبود (کنتراست/روشنایی/…) چه می‌شود کرد؟](#6-برای-بهبود-چه-میشود-کرد)
7. [جستجو در بانک هش: پیچیدگی و ساختار داده](#7-جستجو-در-بانک-هش-پیچیدگی-و-ساختار-داده)
8. [معماری سرویس فعلی و جریان داده](#8-معماری-سرویس-فعلی-و-جریان-داده)
9. [منابع کوتاه برای مطالعه / تماشا](#9-منابع-کوتاه-برای-مطالعه--تماشا)
10. [جمع‌بندی عملی برای فاز بعد](#10-جمعبندی-عملی-برای-فاز-بعد)

---

## 1. دو خانوادهٔ کاملاً متفاوت هش

| ویژگی | هش رمزنگاری (Cryptographic) | هش ادراکی (Perceptual) |
|--------|-----------------------------|-------------------------|
| مثال | SHA-256, MD5, SHA-1 | pHash, dHash, aHash, PDQ, PhotoDNA |
| هدف | یکتا بودن فایل بایت‌به‌بایت | شباهت «ظاهری» محتوا |
| تغییر ۱ بیت/پیکسل | خروجی تقریباً کاملاً عوض می‌شود (avalanche) | خروجی نزدیک می‌ماند اگر ظاهر شبیه باشد |
| مقایسه | برابری دقیق (`==`) | فاصله Hamming / کسینوسی + آستانه |
| کاربرد در مودریشن | کپی دقیق همان فایل | ری‌انکد، resize ملایم، کپی نزدیک |

در این پروژه **هر دو** را با هم استفاده می‌کنیم:

1. **SHA-256** روی کل فایل → کپی دقیق  
2. **pHash روی فریم‌های نمونه‌برداری‌شده** → شباهت بصری ویدیو

---

## 2. SHA-256 در این پروژه یعنی چه؟

### ایده
SHA-256 یک تابع یک‌طرفه روی **بایت‌های خام فایل** است. خروجی ۶۴ کاراکتر hex (۲۵۶ بیت) است.

```
file bytes  ──►  SHA-256  ──►  "a3f1…9c"   (exact fingerprint)
```

### رفتار
- اگر دو فایل **بایت‌به‌بایت یکی** باشند → هش **۱۰۰٪ یکسان**  
- اگر فقط یک بایت فرق کند (حتی متادیتای کانتینر) → هش **کاملاً فرق** می‌کند  
- برای تشخیص «همان صحنه با کیفیت پایین‌تر» **تقریباً بی‌فایده** است

### نقش در سیستم ما
در مسیر تشخیص:

1. اول SHA-256 probe را با بانک سیاه چک می‌کنیم  
2. اگر برابر بود → `MATCH` فوری با similarity = 1.0  
3. اگر نه → سراغ مقایسهٔ ادراکی فریم‌ها می‌رویم

این همان «هش ثابت / exact» است که در معماری کلان مودریشن گفتیم: سریع، قطعی، ارزان.

---

## 3. pHash چگونه کار می‌کند؟

ما از کتابخانهٔ `ImageHash` با الگوریتم **`phash`** استفاده می‌کنیم (قابل تنظیم به `dhash` / `whash` در `config.yaml`).

### شهود
به‌جای هش روی فایل، هش روی **ظاهر تصویر** ساخته می‌شود: ساختار روشنایی سطح‌پایین تصویر، نه رنگ/بایت دقیق.

### مراحل تقریبی pHash (DCT-based)

1. تصویر به grayscale  
2. resize به سایز کوچک (مثلاً ۳۲×۳۲)  
3. اعمال **DCT** (تبدیل کسینوسی گسسته) → حوزهٔ فرکانس  
4. نگه‌داشتن بلوک فرکانس‌های پایین (گوشهٔ بالا-چپ؛ ساختار کلی، نه جزئیات نویز)  
5. مقایسهٔ هر ضریب با میانه → بیت ۰/۱  
6. خروجی: یک بیت‌رشتهٔ فشرده (در تنظیم ما با `hash_size=16` عملاً هش قوی‌تر/بلندتر از ۶۴ بیت کلاسیک)

### مقایسهٔ دو pHash
فاصلهٔ **Hamming** = تعداد بیت‌های متفاوت.

```
similarity_frame ≈ 1 - (hamming / bit_length)
```

در کد ما فاصلهٔ نرمال‌شده `[0,1]` داریم و اگر ≤ `frame_match_distance` (پیش‌فرض ۰٫۱۵) باشد، آن فریم «match» حساب می‌شود.

### تبدیل ویدیو به «امضا»
ویدیو = دنباله‌ای از فریم‌ها:

```
Video
  → sample frames every ~1s (min 8, max 64)
  → pHash(each frame)
  → VideoSignature { sha256, frame_hashes[], duration, fps }
```

شباهت ویدیو ≈ نسبت فریم‌هایی که جفت خوب پیدا کردند + معکوس میانگین فاصله.

---

## 4. سایر متدهای هش ادراکی

### سطح تصویر (Image-level)

| الگوریتم | ایدهٔ اصلی | نقاط قوت تقریبی | ضعف تقریبی |
|----------|------------|-----------------|------------|
| **aHash** | میانگین روشنایی بلوک‌ها | خیلی سریع | حساس به نور/کنتراست، FP بیشتر |
| **dHash** | گرادیان افقی پیکسل‌های مجاور | نسبت به تغییر نور کمی بهتر از aHash | هندسه/کراپ سخت |
| **pHash** | DCT فرکانس پایین | فشرده‌سازی و blur ملایم | کنتراست شدید، کراپ سنگین، چرخش زیاد |
| **wHash** | موجک (wavelet) | بعضی distortionها | پیاده‌سازی/تنظیم حساس‌تر |
| **PDQ (Meta)** | DCT صنعتی‌تر + quality score (۲۵۶ بیت) | استاندارد صنعت / ThreatExchange | هنوز به ادیت خصمانه حساس |
| **PhotoDNA** | proprietary، غیرقابل‌برگشت ادعایی | CSAM/known-bad صنعتی | لایسنس/دسترسی، نه open کامل |
| **CNN / Embedding** | بردار عمیق معنایی | مقاوم‌تر به ادیت بصری | گران‌تر، نیاز GPU/مدل |

کتابخانهٔ فعلی ما (`ImageHash`) همین حالا `phash | dhash | whash | average_hash | colorhash` را دارد؛ فقط با عوض کردن `hashing.perceptual_algo` در `config.yaml` قابل تست است.

### سطح ویدیو (Video-level)

| روش | توضیح کوتاه |
|-----|-------------|
| **Frame sampling + image hash** (روش فعلی ما) | ساده، قابل فهم، خوب برای MVP |
| **vPDQ** | PDQ روی فریم‌ها + match subsequence؛ جستجوی خطی سنگین‌تر مگر با FAISS |
| **TMK+PDQF** | هش با بعد زمانی (Fourier روی فریم‌ها)؛ مناسب کپی نزدیک هم‌طول؛ lookup نزدیک ثابت با ایندکس |
| **Audio fingerprint** (اختیاری) | اگر صدا حفظ شده باشد سیگنال کمکی قوی است |

---

## 5. چرا تست شما این نتایج را داد؟

مشاهدهٔ شما با رفتار تئوری pHash هم‌خوان است:

| ادیت شما | انتظار از سیستم فعلی | چرا؟ |
|----------|----------------------|------|
| کوتاه/بلند کردن زمان | ممکن است هنوز شباهت قابل‌قبول بدهد | فریم‌های هم‌پوشان هنوز match می‌شوند؛ پنجرهٔ زمانی ±۳ ثانیه در matcher کمک می‌کند |
| کشیدن یک خط ثابت روی تصویر | معمولاً هنوز نزدیک می‌ماند | ساختار کلی DCT عوض می‌شود ولی اغلب نه فاجعه‌بار |
| تغییر زیاد کنتراست / شفافیت / روشنایی | افت شدید similarity | pHash روی luma/فرکانس پایین است؛ تغییر global illumination/contrast توزیع ضرایب را جابه‌جا می‌کند → Hamming بالا |

**نکتهٔ مهم:** pHash «معنای صحنه» را نمی‌فهمد؛ فقط اثرانگشت ساختار بصری سطح‌پایین است. بنابراین ادیت‌هایی که هیستوگرام روشنایی را عوض کنند، دشمن طبیعی‌اش هستند.

---

## 6. برای بهبود چه می‌شود کرد؟

به ترتیب هزینه/فایده برای فاز بعد:

### A) سریع و کم‌هزینه (پیکربندی / پیش‌پردازش)
1. **Normalization قبل از هش:** histogram equalization ملایم، CLAHE، یا تبدیل به فضای مقاوم‌تر  
2. **Multi-hash voting:** همزمان `phash + dhash + whash`؛ امتیاز ترکیبی  
3. **آستانه‌های REVIEW را بازتر کنید** برای دستهٔ «احتمالاً همان ویدیو با ادیت نور»  
4. افزایش `max_frames` / کاهش فاصلهٔ نمونه‌برداری برای ویدیوهای کوتاه‌شده

### B) صنعتی‌تر (پیشنهاد جدی برای مقیاس ملی)
1. جایگزینی/افزودن **PDQ** و سپس **vPDQ** برای ویدیو  
2. ایندکس **FAISS** روی هش فریم‌ها برای جستجوی سریع در بانک بزرگ  
3. لایهٔ **embedding مدل بینایی** (مثلاً CLIP/video encoder سبک) فقط برای موارد REVIEW یا missهای نوری

### C) دفاع در برابر ادیت خصمانه
هیچ هش ادراکی کلاسیک کامل نیست. ترکیب لایه‌ای (exact → perceptual → ML → human) همان الگوی CETaS/صنعت است.

---

## 7. جستجو در بانک هش: پیچیدگی و ساختار داده

فرض کنید بانک سیاه `N` ویدیو دارد و هر ویدیو حدود `F` فریم هش‌شده دارد. probe هم `Fq` فریم دارد.

### وضعیت فعلی پروژه (MVP)

**ساختار داده:**
- SQLite جدول `blacklist_videos`
- ستون JSON از `frame_hashes`
- برای هر detect: **اسکن خطی همهٔ ردیف‌ها**

**Time complexity تقریبی مقایسهٔ ادراکی:**

```
O(N · Fq · F)     # برای هر ویدیوی سیاه، هر فریم probe با فریم‌های کاندید
```

با بهینه‌سازی پنجرهٔ زمانی محلی کمی کمتر می‌شود ولی از نظر asymptotic هنوز خطی نسبت به N است.

**Space:**
- هر فریم: چند ده بایت hex هش  
- هر ویدیو: `O(F)`  
- کل بانک: `O(N · F)` + فایل‌های رسانه روی دیسک

برای دمو و هزاران ویدیو قابل قبول است؛ برای میلیون‌ها نه.

### Exact lookup (SHA-256)
با ایندکس روی `exact_sha256`:

```
O(1) متوسط با hash index / B-tree index
```

### وقتی بانک بزرگ شد — ساختارهای استاندارد صنعت

| ساختار | کاربرد | پیچیدگی جستجو تقریبی |
|--------|--------|----------------------|
| **Hash Map** روی SHA-256 | کپی دقیق | ≈ O(1) |
| **Brute-force Hamming** | بانک کوچک | O(N) یا O(N·F·Fq) |
| **Multi-index hashing / LSH** | نزدیک‌ترین همسایه در فضای بیت | زیرخطی تقریبی |
| **FAISS (IVF/HNSW) روی embedding یا بیت** | مقیاس بزرگ | تقریبی ≪ O(N) |
| **Bloom filter** | prefilter «آیا ممکن است در مجموعه باشد؟» | O(k) بسیار سریع، با FP کنترل‌شده |
| **TMK fixed-length + FAISS** | ویدیو هم‌طول/نزدیک | نزدیک lookup سریع |
| **vPDQ + FAISS frame index** | subsequence | فیلتر کاندید سپس verify دقیق |

الگوی توصیه‌شده در مقیاس:

```
Probe
  → SHA-256 exact map          (O(1))
  → FAISS top-K frame candidates
  → precise pairwise verify (vPDQ/TMK/our matcher)
  → threshold → MATCH | REVIEW | IGNORE
```

---

## 8. معماری سرویس فعلی و جریان داده

### چرا ۴ API کافی بود؟
چون میکروسرویس یک مسئولیت دارد: **Ingest blacklist + Detect probe**.

| API | نقش |
|-----|-----|
| `GET /api/health` | زنده بودن + آستانه‌ها + وضعیت stub کافکا |
| `GET /api/blacklist` | فهرست اثرانگشت‌های ذخیره‌شده |
| `POST /api/blacklist/upload` | ورود دادهٔ سیاه (multipart) |
| `POST /api/detect` | هش + مقایسه + تصمیم |

ورودی امروز: **HTTP multipart**.  
قرارداد داخلی: `VideoIngestor` → مسیر فایل محلی.  
فردا: Kafka فقط یک Adapter دیگر روی همان قرارداد است (قبلاً stub شده).

### لایه‌ها داخل کد

```
Browser / Client
    │  multipart POST
    ▼
FastAPI routes  (app/api/routes.py)
    │
    ├─ BlacklistService  → UploadIngestor → VideoHasher → SQLite
    └─ DetectService     → UploadIngestor → VideoHasher
                                │
                                ▼
                         compare vs all blacklist signatures
                                │
                                ▼
                         decide(MATCH/REVIEW/IGNORE)
                                │
                                ▼
                         DetectionEvent audit row + JSON result
```

### سازگاری با ورودی‌های دیگر
هر منبعی که بتواند فایل را روی دیسک/object storage بگذارد، همان `detect_path()` را صدا می‌زند:

- Upload HTTP (الان)  
- Kafka consumer (آینده)  
- CLI `scripts/cli.py` (الان)  
- Folder watcher / S3 event (آینده)

این همان معماری hexagonal سبک است: هستهٔ hashing/matching به HTTP وابسته نیست.

### نگهداری فایل‌ها
- رسانهٔ سیاه: `data/blacklist_media/`  
- آپلود تست: `data/uploads/`  
- متادیتا + هش‌ها: `data/video_hash.db` (SQLite)  

در پروداکشن: فایل‌ها → Object Storage؛ DB → Postgres؛ فقط هش/امضا در DB بماند.

---

## 9. منابع کوتاه برای مطالعه / تماشا

### مفاهیم پایه (حتماً بخوانید)
1. [Wikipedia — Perceptual hashing](https://en.wikipedia.org/wiki/Perceptual_hashing) — تعریف کوتاه و تفاوت با crypto hash  
2. [pHash.org](https://www.phash.org/) — تعریف رسمی perceptual hash و کاربردها  
3. [Hacker Factor — «Looks Like It» (pHash کلاسیک)](https://www.hackerfactor.com/blog/index.php?/archives/432-Looks-Like-It.html) — توضیح قدم‌به‌قدم DCT pHash  
4. [Jens Segers — Perceptual image hashes](https://jenssegers.com/perceptual-image-hashes) — مقایسهٔ aHash / dHash / pHash خیلی خوانا  
5. [ImageHash Python library](https://github.com/JohannesBuchner/imagehash) — همان خانواده‌ای که در پروژه استفاده شده  

### صنعتی / ویدیو
6. [Meta ThreatExchange — PDQ](https://github.com/facebook/ThreatExchange/tree/main/pdq)  
7. [Meta ThreatExchange — vPDQ](https://github.com/facebook/ThreatExchange/tree/main/vpdq) — پیچیدگی `O(n·Fc·Fq)` و نقش FAISS  
8. [Meta ThreatExchange — TMK](https://github.com/facebook/ThreatExchange/tree/main/tmk)  
9. [Microsoft PhotoDNA](https://www.microsoft.com/en-us/photodna)  
10. [Tech Coalition — Video Hash Benchmark (PDF)](https://technologycoalition.org/wp-content/uploads/Tech-Coalition-Video-Hash-Benchmark-Paper.pdf)  

### مقاله/ارزیابی مقاومت
11. [USENIX — robustness of perceptual hashing](https://www.usenix.org/system/files/sec22-jain.pdf)  
12. [arXiv — Assessing PHAs (PhotoDNA/PDQ/NeuralHash)](https://arxiv.org/html/2406.00918v1)  

### ویدیوی یوتیوب (جستجوهای پیشنهادی — عنوان‌ها پایدارتر از لینک مستقیم‌اند)
در YouTube این‌ها را جستجو کنید:
- `Perceptual Hashing explained`
- `pHash image hashing DCT`
- `Facebook PDQ hash ThreatExchange`
- `FAISS similarity search explained`

(لینک‌های یوتیوب زود می‌میرند؛ جستجوی عنوان معمولاً بهتر است.)

### بلاگ کوتاه فارسی‌پسند از نظر سادگی زبان
- Medium: [Similarity hashing and perceptual hashes](https://billatnapier.medium.com/similarity-hashing-and-perceptial-hashes-963fba36c8b5)  
- Medium: [Image embedding using pHash](https://medium.com/@rajatraturi95/image-embedding-using-perceptual-hashing-phash-technique-a4d46e977f28)  

---

## 10. جمع‌بندی عملی برای فاز بعد

1. **الان:** SHA-256 (exact) + pHash فریم‌ها (near-dup ملایم) — برای دمو درست است.  
2. **نقطهٔ ضعف مشاهده‌شده شما (contrast/brightness):** انتظار‌رفته است؛ با normalization + multi-hash یا PDQ/embedding بهتر می‌شود.  
3. **جستجو الان خطی است**؛ برای مقیاس باید FAISS/LSH اضافه شود.  
4. **معماری API چهارتایی** برای میکروسرویس تشخیص کافی و تمیز است؛ ورودی Kafka فقط Adapter می‌خواهد.

اگر بخواهی قدم بعدی پیاده‌سازی باشد، منطقی‌ترین ترتیب این است:
1) پیش‌پردازش مقاوم به نور + تست A/B روی همان ویدیوهای خودت  
2) فعال‌سازی multi-algo (`phash+dhash`)  
3) پروتوتایپ PDQ/vPDQ  
4) ایندکس FAISS وقتی N از چند هزار رد شد  

---

*این سند همراه Canvas معماری در Cursor قابل مشاهده است.*
