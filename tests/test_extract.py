"""End-to-end extraction and arithmetic cross-checks."""

from invoice_ocr_fa import SAMPLE_INVOICE, parse_invoice


def test_sample_invoice_core_fields():
    r = parse_invoice(SAMPLE_INVOICE)
    assert r.invoice_number == "INV-1403-1042"
    assert r.issue_date == "1403-08-15"
    assert r.due_date == "1403-09-15"
    assert r.seller_name == "شرکت بازرگانی نمونه پارس"
    assert r.buyer_name == "فروشگاه رایانه مهر"
    assert r.seller_economic_code == "41123456789"
    assert r.buyer_economic_code == "41198765432"
    assert r.national_codes == ["0499370899"]
    assert r.sheba == "IR06 2960 0000 0010 0324 2000 01"
    assert r.phones == ["09123456789", "02188776655"]


def test_sample_invoice_totals_and_vat():
    r = parse_invoice(SAMPLE_INVOICE)
    assert r.subtotal == 27_500_000
    assert r.discount == 500_000
    assert r.vat_rate_percent == 9.0
    assert r.vat_amount == 2_430_000
    assert r.grand_total == 29_430_000
    assert r.amount_in_words_value == 29_430_000


def test_sample_invoice_all_checks_pass():
    r = parse_invoice(SAMPLE_INVOICE)
    assert r.inconsistencies == []
    assert {c.name: c.status for c in r.checks} == {
        "items_sum_vs_subtotal": "pass",
        "line_item_arithmetic": "pass",
        "vat_amount": "pass",
        "grand_total": "pass",
        "amount_in_words_vs_grand_total": "pass",
    }
    assert r.mean_confidence > 0.85


def test_pipe_table_items():
    r = parse_invoice(SAMPLE_INVOICE)
    assert [(i.description, i.quantity, i.unit_price, i.total) for i in r.items] == [
        ("مانیتور 24 اینچ", 2, 8_500_000, 17_000_000),
        ("کیبورد مکانیکی", 5, 1_200_000, 6_000_000),
        ("ماوس بی‌سیم", 10, 450_000, 4_500_000),
    ]


def test_space_separated_items():
    text = "کابل شبکه 4 250,000 1,000,000\nجمع جزء: 1,000,000 تومان"
    r = parse_invoice(text)
    assert len(r.items) == 1
    assert r.items[0].description == "کابل شبکه"
    assert r.items[0].total == 1_000_000


def test_labelled_items():
    text = "شرح: خدمات نصب تعداد 2 قیمت واحد 3,000,000 مبلغ کل 6,000,000"
    r = parse_invoice(text)
    assert len(r.items) == 1
    assert r.items[0].description == "خدمات نصب"
    assert r.items[0].quantity == 2
    assert r.items[0].total == 6_000_000


def test_sheba_line_is_not_a_line_item():
    r = parse_invoice("شماره شبا: IR06 2960 0000 0010 0324 2000 01")
    assert r.items == []
    assert r.sheba is not None


def test_vat_mismatch_is_flagged_not_fixed():
    text = SAMPLE_INVOICE.replace("۲٬۴۳۰٬۰۰۰", "۲٬۰۰۰٬۰۰۰")
    r = parse_invoice(text)
    failed = {c.name for c in r.inconsistencies}
    assert "vat_amount" in failed
    assert r.vat_amount == 2_000_000  # reported as printed, never corrected


def test_grand_total_mismatch_is_flagged():
    text = SAMPLE_INVOICE.replace("مبلغ قابل پرداخت: ۲۹٬۴۳۰٬۰۰۰",
                                   "مبلغ قابل پرداخت: ۳۰٬۰۰۰٬۰۰۰")
    r = parse_invoice(text)
    check = next(c for c in r.checks if c.name == "grand_total")
    assert check.status == "fail"
    assert check.difference == 570_000


def test_items_sum_mismatch_is_flagged():
    text = SAMPLE_INVOICE.replace("جمع جزء: ۲۷٬۵۰۰٬۰۰۰", "جمع جزء: ۲۸٬۵۰۰٬۰۰۰")
    r = parse_invoice(text)
    check = next(c for c in r.checks if c.name == "items_sum_vs_subtotal")
    assert check.status == "fail"
    assert check.difference == -1_000_000


def test_amount_in_words_mismatch_is_flagged():
    text = SAMPLE_INVOICE.replace("بیست و نه میلیون", "بیست و هشت میلیون")
    # The sample ships with Arabic ي in «بيست»; handle both spellings.
    text = text.replace("بيست و نه ميليون", "بيست و هشت ميليون")
    r = parse_invoice(text)
    check = next(c for c in r.checks
                 if c.name == "amount_in_words_vs_grand_total")
    assert check.status == "fail"


def test_invalid_jalali_date_flagged_low_confidence():
    r = parse_invoice("تاریخ صدور: 1404/12/30")
    assert r.issue_date == "1404-12-30"
    assert r.field_meta["issue_date"]["confidence"] < 0.5
    assert any("Jalali" in f for f in r.field_meta["issue_date"]["flags"])


def test_invalid_sheba_and_national_code_flagged():
    r = parse_invoice(
        "کد ملی خریدار: 0499370898\n"
        "شماره شبا: IR07 2960 0000 0010 0324 2000 01"
    )
    assert r.field_meta["national_codes"]["confidence"] < 0.5
    assert r.field_meta["sheba"]["confidence"] < 0.5
    assert any("FAILED" in f for f in r.field_meta["sheba"]["flags"])


def test_rial_totals_converted_with_flag():
    r = parse_invoice("جمع جزء: 100,000,000 ریال\nمبلغ قابل پرداخت: 100,000,000 ریال")
    assert r.subtotal == 10_000_000
    assert r.grand_total == 10_000_000
    assert any("ریال" in f for f in r.field_meta["subtotal"]["flags"])


def test_buyer_name_not_confused_by_economic_code_line():
    text = ("کد اقتصادی خریدار: 41198765432\n"
             "خریدار: فروشگاه رایانه مهر")
    r = parse_invoice(text)
    assert r.buyer_name == "فروشگاه رایانه مهر"
    assert r.buyer_economic_code == "41198765432"


def test_empty_and_garbage_text_do_not_raise():
    for text in ("", "   ", "hello world", "۱۲۳"):
        r = parse_invoice(text)
        assert r.grand_total is None
        assert r.items == []
        assert all(c.status == "skipped" for c in r.checks)


def test_field_meta_confidence_and_flags_present():
    r = parse_invoice(SAMPLE_INVOICE)
    for name in ("invoice_number", "issue_date", "seller_name", "sheba",
                 "subtotal", "vat_amount", "grand_total", "items"):
        meta = r.field_meta[name]
        assert 0 < meta["confidence"] <= 1
        assert isinstance(meta["flags"], list)
