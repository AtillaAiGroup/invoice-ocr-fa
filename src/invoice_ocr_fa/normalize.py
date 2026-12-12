"""Text normalisation for Persian/Arabic OCR output.

OCR engines routinely mix three digit systems (Latin, Persian ``۰-۹`` and
Arabic-Indic ``٠-٩``), Arabic code points (``ي``/``ك``) with Persian ones
(``ی``/``ک``), and several thousand separators on a single invoice.  Every
extractor in this package therefore works on text that has first passed
through :func:`normalize_text`, while the original line is kept for
provenance in the result flags.
"""

from __future__ import annotations

import re

__all__ = [
    "normalize_digits",
    "normalize_text",
    "parse_amount",
    "parse_persian_words",
    "format_toman",
]

_DIGIT_MAP: dict[str, str] = {}
for _i in range(10):
    _DIGIT_MAP[chr(0x06F0 + _i)] = str(_i)  # Persian ۰-۹
    _DIGIT_MAP[chr(0x0660 + _i)] = str(_i)  # Arabic-Indic ٠-٩

_LETTER_MAP = {
    "ي": "ی",  # Arabic yeh -> Persian yeh
    "ك": "ک",  # Arabic kaf -> Persian kaf
    "ة": "ه",  # teh marbuta
    "ؤ": "و",
    "إ": "ا",
    "أ": "ا",
    "ٱ": "ا",
    "ۀ": "ه",
    "‌": "‌",  # ZWNJ kept as-is
    "ـ": "",  # tatweel / kashida dropped
    "٪": "%",
    "٫": ".",  # Arabic decimal separator
}

# Arabic vowel marks / diacritics that OCR sometimes emits.
_DIACRITICS = re.compile(r"[\u064b-\u0652\u0670]")


def normalize_digits(text: str) -> str:
    """Convert Persian and Arabic-Indic digits to Latin digits."""
    return "".join(_DIGIT_MAP.get(ch, ch) for ch in text)


def normalize_text(text: str) -> str:
    """Normalise digits, Arabic code points and stray OCR artefacts.

    ZWNJ is preserved (it is meaningful in Persian words such as
    «می‌شود»); runs of spaces/tabs collapse to a single space per line.
    """
    out = _DIACRITICS.sub("", text)
    out = "".join(_LETTER_MAP.get(ch, ch) for ch in out)
    out = normalize_digits(out)
    lines = [re.sub(r"[ \t]+", " ", line).strip() for line in out.splitlines()]
    return "\n".join(lines)


# ---------------------------------------------------------------------------
# Amounts
# ---------------------------------------------------------------------------

_AMOUNT_RE = re.compile(r"-?\d[\d,٬\s]*\d|-?\d")


def parse_amount(raw: str | int | float | None) -> int | None:
    """Parse an amount token into an integer number of تومان.

    Accepts Persian/Arabic digits, ``,``/``٬`` thousand separators and a
    trailing currency word.  Amounts stated in ریال are converted
    (÷ 10); a rial amount that is not divisible by ten is rounded to the
    nearest تومان.  Returns ``None`` when no number is present.
    """
    if raw is None:
        return None
    if isinstance(raw, (int, float)):
        return int(round(raw))
    text = normalize_text(str(raw))
    is_rial = "ریال" in text
    match = _AMOUNT_RE.search(text.replace("٬", ","))
    if not match:
        return None
    digits = re.sub(r"[,\s]", "", match.group(0))
    try:
        value = int(digits)
    except ValueError:
        return None
    if is_rial:
        value = int(round(value / 10))
    return value


def format_toman(value: int | float | None) -> str:
    """Format an integer amount with thousand separators, e.g. ``29,430,000``."""
    if value is None:
        return "—"
    return f"{int(round(value)):,}"


# ---------------------------------------------------------------------------
# Amounts written in Persian words («مبلغ به حروف»)
# ---------------------------------------------------------------------------

_ONES = {
    "صفر": 0, "یک": 1, "دو": 2, "سه": 3, "چهار": 4, "پنج": 5,
    "شش": 6, "هفت": 7, "هشت": 8, "نه": 9, "ده": 10,
    "یازده": 11, "دوازده": 12, "سیزده": 13, "چهارده": 14, "پانزده": 15,
    "شانزده": 16, "هفده": 17, "هجده": 18, "نوزده": 19,
}
_TENS = {
    "بیست": 20, "سی": 30, "چهل": 40, "پنجاه": 50, "شصت": 60,
    "هفتاد": 70, "هشتاد": 80, "نود": 90,
}
_HUNDREDS = {
    "صد": 100, "یکصد": 100, "دویست": 200, "سیصد": 300, "چهارصد": 400,
    "پانصد": 500, "ششصد": 600, "هفتصد": 700, "هشتصد": 800, "نهصد": 900,
}
_SCALES = {
    "هزار": 1_000,
    "میلیون": 1_000_000,
    "میلیارد": 1_000_000_000,
    "تریلیون": 1_000_000_000_000,
}
_CURRENCY_WORDS = {"تومان", "ریال", "تمام", "فقط"}


def parse_persian_words(text: str | None) -> int | None:
    """Parse a Persian amount in words, e.g. «بیست و نه میلیون … تومان».

    Supports units/teens, tens, hundreds and the scales هزار / میلیون /
    میلیارد / تریلیون joined by «و».  Returns ``None`` if any token is
    unrecognised (rather than guessing), or if the text is empty.  A
    trailing ریال is converted to تومان (÷ 10, rounded).
    """
    if not text:
        return None
    cleaned = normalize_text(text)
    cleaned = re.sub(r"[:：،,()«»\-]", " ", cleaned)
    tokens = [t for t in cleaned.replace("‌", " ").split() if t and t != "و"]
    if not tokens:
        return None

    is_rial = "ریال" in tokens
    tokens = [t for t in tokens if t not in _CURRENCY_WORDS]
    if not tokens:
        return None

    total = 0
    current = 0
    seen_any = False
    for token in tokens:
        if token in _ONES:
            current += _ONES[token]
        elif token in _TENS:
            current += _TENS[token]
        elif token in _HUNDREDS:
            current += _HUNDREDS[token]
        elif token in _SCALES:
            scale = _SCALES[token]
            total += (current or 1) * scale
            current = 0
        elif token.isdigit():
            current += int(token)
        else:
            return None
        seen_any = True
    if not seen_any:
        return None
    value = total + current
    if is_rial:
        value = int(round(value / 10))
    return value
