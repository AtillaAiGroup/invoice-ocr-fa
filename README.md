# invoice-ocr-fa 🧾

![Measured demo output: money waterfall, per-field confidence and arithmetic cross-checks on the bundled sample invoice](docs/assets/results.svg)

![Architecture: OCR text to audited invoice fields](docs/assets/architecture.svg)

**استخراج فیلدهای فاکتور فارسی از متن خروجی OCR — اقلام، مالیات بر ارزش
افزوده، تخفیف و مبلغ قابل پرداخت، همراه با بررسی سازگاری حسابی و
اعتبارسنجی چک‌سام شبا و کد ملی.**

**Invoice field extraction from Persian OCR text — line items, VAT,
discount and grand total, with arithmetic cross-checks and checksum
validation for sheba/IBAN and national code (کد ملی).**

[![CI](https://github.com/AtillaAiGroup/invoice-ocr-fa/actions/workflows/ci.yml/badge.svg)](https://github.com/AtillaAiGroup/invoice-ocr-fa/actions/workflows/ci.yml)
[![Python](https://img.shields.io/badge/python-3.10%2B-blue)](https://www.python.org/)
[![License: MIT](https://img.shields.io/badge/license-MIT-green)](LICENSE)
[![AtillAI](https://img.shields.io/badge/by-AtillAI-orange)](https://atillai.ir)

---

## دامنهٔ صادقانهٔ این پروژه | Honest scope

> **فارسی:** این مخزن فقط **لایهٔ متنی** است: تصویر را OCR نمی‌کند.
> متن ساده‌ای را که موتور OCR شما تولید کرده می‌گیرد و به فیلدهای
> ساخت‌یافته تبدیل می‌کند («OCR خودتان را بیاورید»). نسخهٔ تولیدی
> AtillAI — خط لولهٔ OCR + LLM روی تصویر فاکتور — در
> [atillai.ir](https://atillai.ir) ارائه می‌شود. هیچ عدد دقت/بنچمارکی
> برای این نمونه ادعا نمی‌شود؛ خروجی‌های زیر از اجرای واقعی روی فایل
> نمونه به دست آمده‌اند.
>
> **English:** This repository is the **text layer only** — it does not
> OCR images. Feed it the plain text your OCR engine produced ("bring
> your own OCR") and it returns structured, validated fields. The
> production AtillAI pipeline (OCR + LLM over invoice images) lives at
> [atillai.ir](https://atillai.ir). No accuracy/benchmark figures are
> claimed for this sample; the outputs below are from actually running
> it on the bundled example.

## چه چیزی استخراج می‌شود؟ | What is extracted

| فیلد / Field | نرمال‌سازی / Normalisation | اعتبارسنجی / Validation |
|---|---|---|
| شماره فاکتور | متن/عدد | برچسب «شماره فاکتور» |
| تاریخ صدور و سررسید | جلالی `YYYY-MM-DD` | تقویم واقعی جلالی، شامل سال کبیسه |
| فروشنده / خریدار | نام تمیز (حذف برچسب‌های بعدی) | هیوریستیک برچسبی، با پرچم |
| کد اقتصادی فروشنده/خریدار | ۱۱ تا ۱۴ رقم | فقط قالب (چک‌سام عمومی ندارد — صادقانه برچسب می‌خورد) |
| کد ملی | ۱۰ رقم | چک‌سام وزنی منتشرشده؛ کدهای تکراری رد می‌شوند |
| شماره شبا (IBAN) | گروه‌بندی‌شده `IR06 2960 …` | ISO 13616 mod-97 |
| تلفن / موبایل | `09…` و ثابت با کد شهر | الگوی شماره‌گذاری ایران، پیشوند `+98`/`0098` |
| اقلام (شرح، تعداد، قیمت واحد، مبلغ کل) | تومان، ارقام فارسی/عربی | تعداد × قیمت واحد = مبلغ ردیف |
| جمع جزء، تخفیف، مالیات بر ارزش افزوده (نرخ و مبلغ)، مبلغ قابل پرداخت | تومان؛ ریال ÷ ۱۰ با پرچم | بررسی متقابل حسابی (پایین) |
| مبلغ به حروف | پارس عدد فارسی («بیست و نه میلیون…») | مقایسه با مبلغ قابل پرداخت |

هر فیلد **اطمینان (confidence)** و **پرچم (flags)** دارد که می‌گوید
چطور به دست آمده و آیا اعتبارسنجی شده است. مقدار ناسازگار هرگز
بی‌صدا «اصلاح» نمی‌شود؛ در گزارش به‌عنوان ناسازگاری اعلام می‌شود.

## بررسی‌های متقابل | Cross-checks

1. `items_sum_vs_subtotal` — جمع اقلام در برابر جمع جزء
2. `line_item_arithmetic` — تعداد × قیمت واحد برای هر ردیف
3. `vat_amount` — مالیات در برابر نرخ × (جمع جزء − تخفیف)؛ اگر نرخ
   چاپ نشده باشد، نرخ ضمنی گزارش می‌شود
4. `grand_total` — مبلغ قابل پرداخت در برابر جمع جزء − تخفیف + مالیات
5. `amount_in_words_vs_grand_total` — مبلغ به حروف در برابر مبلغ نهایی

## نصب | Install

```bash
pip install git+https://github.com/AtillaAiGroup/invoice-ocr-fa.git
# یا برای توسعه / or for development:
git clone https://github.com/AtillaAiGroup/invoice-ocr-fa.git
cd invoice-ocr-fa && pip install -e ".[dev]"
```

Python 3.10+، **بدون هیچ وابستگی زمان اجرا** (فقط کتابخانهٔ استاندارد).
Zero runtime dependencies — standard library only.

## استفاده | Usage

### خط فرمان | CLI

```bash
atillai-invoice demo                          # فاکتور نمونهٔ داخلی (Markdown)
atillai-invoice demo --format json
atillai-invoice parse examples/sample_invoice_ocr.txt --format json
atillai-invoice parse examples/sample_invoice_ocr.txt --format md -o report.md
cat ocr-output.txt | atillai-invoice parse - --format json   # stdin
atillai-invoice serve --port 8000             # رابط وب فارسی راست‌چین
```

### رابط وب | Web UI

`atillai-invoice serve` یک صفحهٔ فارسی RTL سفید/نارنجی روی
`http.server` کتابخانهٔ استاندارد بالا می‌آورد: متن OCR را بچسبانید،
فیلدهای استخراج‌شده و نتیجهٔ بررسی‌های سازگاری را ببینید. بدون
فریم‌ورک و بدون دارایی خارجی.

### پایتون | Python API

```python
from invoice_ocr_fa import parse_invoice, to_json, to_markdown

with open("ocr-output.txt", encoding="utf-8") as fh:
    result = parse_invoice(fh.read())

print(result.invoice_number, result.issue_date)
print(result.seller_name, "->", result.buyer_name)
for item in result.items:
    print(item.description, item.quantity, item.unit_price, item.total)
print("grand total (تومان):", result.grand_total)
print("mean confidence:", result.mean_confidence)
for problem in result.inconsistencies:      # [] یعنی فاکتور جور است
    print("⚠️", problem.name, problem.message)
print(to_markdown(result))                   # یا to_json(result)
```

## مثال | Example

ورودی: [`examples/sample_invoice_ocr.txt`](examples/sample_invoice_ocr.txt)
— متن OCR واقع‌نمایانه و «کثیف»: حروف عربی `ي/ك`، ارقام فارسی،
جداکنندهٔ `٬` و ردیف‌های جداشده با `|`. خروجی واقعی
`atillai-invoice parse examples/sample_invoice_ocr.txt --format md`
(کوتاه‌شده):

```markdown
# گزارش استخراج فاکتور
- میانگین اطمینان: **0.91**
- شماره فاکتور: **INV-1403-1042** (اطمینان 0.95)
- تاریخ صدور: **1403-08-15** (اطمینان 0.97)
- فروشنده: **شرکت بازرگانی نمونه پارس** (اطمینان 0.85)
- خریدار: **فروشگاه رایانه مهر** (اطمینان 0.85)
- شماره شبا: **IR06 2960 0000 0010 0324 2000 01** (اطمینان 0.98)

| شرح | تعداد | قیمت واحد (تومان) | مبلغ کل (تومان) |
|---|---:|---:|---:|
| مانیتور 24 اینچ | 2 | 8,500,000 | 17,000,000 |
| کیبورد مکانیکی | 5 | 1,200,000 | 6,000,000 |
| ماوس بی‌سیم | 10 | 450,000 | 4,500,000 |

- جمع جزء: **27,500,000**
- تخفیف: **500,000**
- مالیات بر ارزش افزوده (9٪): **2,430,000**
- مبلغ قابل پرداخت: **29,430,000**
- مبلغ به حروف: بیست و نه میلیون و چهارصد و سی هزار تومان (= 29,430,000 تومان)

- ✅ `items_sum_vs_subtotal` — sum of line items vs subtotal (جمع جزء)
- ✅ `vat_amount` — VAT vs rate × (subtotal − discount)
- ✅ `grand_total` — grand total vs subtotal − discount + VAT
- ✅ `amount_in_words_vs_grand_total` — amount in words (به حروف) vs grand total
```

## معماری | Architecture

```
OCR text ──▶ normalize ──▶ extract ──▶ cross-check ──▶ JSON / Markdown / Web UI
             ارقام و       برچسب‌ها،    جمع اقلام،
             حروف عربی     اقلام، مبالغ  مالیات، مبلغ نهایی
                           + validators (mod-97، کد ملی، جلالی)
```

```
src/invoice_ocr_fa/
├── normalize.py   # ارقام فارسی/عربی، حروف عربی، مبالغ، عدد به حروف
├── validators.py  # شبا mod-97، کد ملی، تاریخ جلالی، تلفن، کد اقتصادی
├── extract.py     # استخراج فیلدها + اقلام + بررسی متقابل حسابی
├── report.py      # خروجی JSON و گزارش Markdown فارسی
├── cli.py         # atillai-invoice parse|demo|serve
├── web.py         # رابط وب RTL با http.server (بدون وابستگی)
└── sample.py      # فاکتور نمونهٔ داخلی برای demo
tests/             # ۴۱ تست pytest
examples/          # sample_invoice_ocr.txt
```

## محدودیت‌ها | Limitations

- استخراج **برچسب‌محور** است؛ فاکتوری بدون برچسب‌های رایج فارسی
  («جمع جزء»، «مالیات بر ارزش افزوده»، …) ممکن است ناقص خوانده شود —
  در آن صورت فیلد `None` و بررسی `skipped` می‌شود، نه حدس زده‌شده.
- ردیف اقلام در سه قالب پشتیبانی می‌شود: جداشده با `|`/تب،
  فاصله‌ای (`شرح تعداد قیمت مبلغ`) و برچسب‌دار
  (`تعداد … قیمت واحد … مبلغ کل …`).
- نام فروشنده/خریدار هیوریستیک است و اطمینان پایین‌تری دارد.
- کد اقتصادی چک‌سام عمومی ندارد؛ فقط قالبش بررسی می‌شود.

Label-driven heuristics: an invoice without the usual Persian labels
yields `None`/`skipped`, never a guess. Names are heuristic (lower
confidence); the economic code is format-checked only.

## تست‌ها | Tests

```bash
pip install -e ".[dev]"
python -m pytest -q        # 41 tests
```

پوشش: نرمال‌سازی ارقام، شبای معتبر/نامعتبر، چک‌سام کد ملی، تاریخ
جلالی و کبیسه، مبالغ و ریال→تومان، عدد به حروف، اقلام در سه قالب،
ناسازگاری مالیات/جمع/به‌حروف، CLI (فایل، stdin، demo) و رفت‌وبرگشت
رابط وب. CI روی Python 3.10 تا 3.12 اجرا می‌شود.

## شکل‌ها | Figures

شکل‌های بالای این صفحه خروجی واقعی اجرای دمو روی فاکتور نمونه‌اند و با `python scripts/make_figures.py` (فقط کتابخانهٔ استاندارد) از نو ساخته می‌شوند؛ هیچ عددی دستی نوشته نشده است.

The figures at the top are the real demo output on the bundled sample invoice, regenerated by `python scripts/make_figures.py` (stdlib only) — no hand-typed numbers.

## مجوز | License

MIT — © AtillAI. ساخته‌شده توسط [AtillAI](https://atillai.ir)؛
نسخهٔ تولیدی OCR + LLM برای فاکتور و اسناد فارسی در atillai.ir.
