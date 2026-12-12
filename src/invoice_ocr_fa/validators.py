"""Checksum / calendar validators for Iranian identifiers.

A field is only reported as *validated* when a real check passes:
ISO 13616 mod-97 for sheba/IBAN, the published weighted checksum for
کد ملی, and the actual Jalali calendar (including leap years) for dates.
Format-only fields (economic code, landline) are labelled as such by the
caller instead of being dressed up as verified.
"""

from __future__ import annotations

import re

from .normalize import normalize_digits

__all__ = [
    "validate_sheba",
    "normalize_sheba",
    "validate_national_code",
    "is_valid_jalali_date",
    "is_jalali_leap_year",
    "validate_phone",
    "validate_economic_code",
]


def normalize_sheba(raw: str | None) -> str | None:
    """Return the compact ``IR`` + 24-digit form, or ``None`` if malformed.

    Accepts spaces/dashes, Persian/Arabic digits, lowercase ``ir`` and a
    bare 24-digit number (the ``IR`` prefix is then assumed).
    """
    if not raw:
        return None
    text = normalize_digits(str(raw)).upper()
    text = re.sub(r"[\s\-]", "", text)
    if re.fullmatch(r"\d{24}", text):
        text = "IR" + text
    if not re.fullmatch(r"IR\d{24}", text):
        return None
    return text


def validate_sheba(raw: str | None) -> bool:
    """ISO 13616 mod-97 check for an Iranian sheba (IBAN)."""
    iban = normalize_sheba(raw)
    if iban is None:
        return False
    rearranged = iban[4:] + iban[:4]
    numeric = "".join(
        str(ord(ch) - 55) if ch.isalpha() else ch for ch in rearranged
    )
    return int(numeric) % 97 == 1


def validate_national_code(raw: str | None) -> bool:
    """کد ملی checksum: weights 10…2 over the first nine digits.

    Repeated-digit codes (e.g. ``1111111111``) satisfy the arithmetic but
    are not real codes, so they are rejected explicitly.
    """
    if not raw:
        return False
    digits = re.sub(r"[\s\-]", "", normalize_digits(str(raw)))
    if not re.fullmatch(r"\d{10}", digits):
        return False
    if len(set(digits)) == 1:
        return False
    total = sum(int(digits[i]) * (10 - i) for i in range(9))
    remainder = total % 11
    check = remainder if remainder < 2 else 11 - remainder
    return check == int(digits[9])


# 33-year Jalali leap cycle.
_JALALI_LEAP_REMAINDERS = {1, 5, 9, 13, 17, 22, 26, 30}


def is_jalali_leap_year(year: int) -> bool:
    """True if ``year`` is a Jalali leap year (اسفند has 30 days)."""
    return year % 33 in _JALALI_LEAP_REMAINDERS


def is_valid_jalali_date(year: int, month: int, day: int) -> bool:
    """True if the date exists on the Jalali calendar."""
    if not (1200 <= year <= 1600 and 1 <= month <= 12 and day >= 1):
        return False
    if month <= 6:
        return day <= 31
    if month <= 11:
        return day <= 30
    return day <= (30 if is_jalali_leap_year(year) else 29)


def validate_phone(raw: str | None) -> str | None:
    """Normalise an Iranian phone/mobile to ``09xxxxxxxxx`` / ``0xxxxxxxxxx``.

    Accepts ``+98``, ``0098`` and ``98`` prefixes and Persian digits.
    Returns ``None`` when the number does not fit an Iranian pattern.
    """
    if not raw:
        return None
    digits = re.sub(r"[\s\-()]", "", normalize_digits(str(raw)))
    if digits.startswith("+98"):
        digits = "0" + digits[3:]
    elif digits.startswith("0098"):
        digits = "0" + digits[4:]
    elif digits.startswith("98") and len(digits) == 12:
        digits = "0" + digits[2:]
    if re.fullmatch(r"09\d{9}", digits):  # mobile
        return digits
    if re.fullmatch(r"0[1-8]\d{9}", digits):  # landline with area code
        return digits
    return None


def validate_economic_code(raw: str | None) -> str | None:
    """Format check for کد اقتصادی (11–14 digits).

    There is no public checksum for the economic code, so this only
    confirms the shape; callers must flag it as format-checked, not
    verified.
    """
    if not raw:
        return None
    digits = re.sub(r"[\s\-]", "", normalize_digits(str(raw)))
    if re.fullmatch(r"\d{11,14}", digits) and len(set(digits)) > 1:
        return digits
    return None
