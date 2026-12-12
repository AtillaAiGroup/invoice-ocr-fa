"""Digit normalisation, amounts, Persian words and checksum validators."""

from invoice_ocr_fa import (
    is_valid_jalali_date,
    normalize_digits,
    normalize_text,
    parse_amount,
    parse_persian_words,
    validate_economic_code,
    validate_national_code,
    validate_phone,
    validate_sheba,
)

VALID_SHEBA = "IR062960000000100324200001"


def test_persian_digits_normalised():
    assert normalize_digits("۱۴۰۳/۰۸/۱۵") == "1403/08/15"


def test_arabic_digits_and_letters_normalised():
    # Arabic-Indic digits + Arabic ي/ك as OCR often emits them.
    assert normalize_text("فاكتور ١٢٣ خريدار") == "فاکتور 123 خریدار"


def test_amount_with_persian_digits_and_separator():
    assert parse_amount("۲۹٬۴۳۰٬۰۰۰ تومان") == 29_430_000
    assert parse_amount("1,250,000") == 1_250_000


def test_amount_in_rial_converted_to_toman():
    assert parse_amount("۱۲۵٬۰۰۰٬۰۰۰ ریال") == 12_500_000


def test_amount_missing_returns_none():
    assert parse_amount("تومان") is None
    assert parse_amount(None) is None


def test_persian_words_simple():
    assert parse_persian_words("یک میلیون و دویست هزار تومان") == 1_200_000
    assert parse_persian_words("پانصد و چهل و سه") == 543


def test_persian_words_sample_invoice_total():
    phrase = "بیست و نه میلیون و چهارصد و سی هزار تومان"
    assert parse_persian_words(phrase) == 29_430_000


def test_persian_words_unknown_token_returns_none():
    assert parse_persian_words("یک میلیون دلار") is None
    assert parse_persian_words("") is None


def test_sheba_valid_spaced_and_bare():
    assert validate_sheba("IR06 2960 0000 0010 0324 2000 01")
    assert validate_sheba(VALID_SHEBA[2:])  # bare 24 digits, IR assumed
    assert validate_sheba("ir062960000000100324200001")


def test_sheba_invalid_checksum_and_length():
    assert not validate_sheba("IR072960000000100324200001")  # check digits off
    assert not validate_sheba("IR06296000000010032420001")  # too short
    assert not validate_sheba("not-an-iban")
    assert not validate_sheba(None)


def test_national_code_checksum_valid():
    assert validate_national_code("0499370899")
    assert validate_national_code("۰۴۹۹۳۷۰۸۹۹")  # Persian digits


def test_national_code_checksum_invalid_and_repeated():
    assert not validate_national_code("0499370898")
    assert not validate_national_code("1111111111")
    assert not validate_national_code("12345")


def test_jalali_date_valid_and_leap_esfand():
    assert is_valid_jalali_date(1403, 8, 15)
    assert is_valid_jalali_date(1403, 12, 30)  # 1403 is a leap year
    assert not is_valid_jalali_date(1404, 12, 30)  # 1404 is not


def test_jalali_date_impossible_days():
    assert not is_valid_jalali_date(1403, 7, 31)  # مهر has 30 days
    assert not is_valid_jalali_date(1403, 13, 1)
    assert not is_valid_jalali_date(1403, 2, 0)


def test_phone_mobile_prefixes_and_landline():
    assert validate_phone("+989123456789") == "09123456789"
    assert validate_phone("00989123456789") == "09123456789"
    assert validate_phone("۰۹۱۲۳۴۵۶۷۸۹") == "09123456789"
    assert validate_phone("02188776655") == "02188776655"
    assert validate_phone("12345") is None


def test_economic_code_format_only():
    assert validate_economic_code("41123456789") == "41123456789"
    assert validate_economic_code("123") is None
    assert validate_economic_code("11111111111") is None
