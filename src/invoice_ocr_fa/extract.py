"""Invoice field extraction from OCR *text*.

Input is the plain text produced by an OCR engine (bring your own OCR —
see the README for the honest scope).  Extraction is label-driven
heuristics over normalised Persian text; every field carries a
confidence score and flags explaining how it was obtained, and the
arithmetic of the invoice (line items, VAT, discount, grand total,
amount in words) is cross-checked and reported, never silently fixed.
"""

from __future__ import annotations

import re
from dataclasses import asdict, dataclass, field
from typing import Any

from .normalize import normalize_text, parse_amount, parse_persian_words
from .validators import (
    is_valid_jalali_date,
    normalize_sheba,
    validate_economic_code,
    validate_national_code,
    validate_phone,
    validate_sheba,
)

__all__ = ["LineItem", "Check", "InvoiceResult", "parse_invoice"]


@dataclass
class LineItem:
    """One invoice row: شرح، تعداد، قیمت واحد، مبلغ کل (تومان)."""

    description: str
    quantity: float
    unit_price: int | None
    total: int | None
    confidence: float = 0.8
    flags: list[str] = field(default_factory=list)


@dataclass
class Check:
    """One arithmetic/consistency cross-check."""

    name: str
    status: str  # "pass" | "fail" | "skipped"
    expected: int | float | None = None
    actual: int | float | None = None
    difference: int | float | None = None
    message: str = ""


@dataclass
class InvoiceResult:
    """Structured invoice plus per-field confidence/flags and checks."""

    invoice_number: str | None = None
    issue_date: str | None = None  # Jalali, YYYY-MM-DD
    due_date: str | None = None
    seller_name: str | None = None
    buyer_name: str | None = None
    seller_economic_code: str | None = None
    buyer_economic_code: str | None = None
    national_codes: list[str] = field(default_factory=list)
    sheba: str | None = None
    phones: list[str] = field(default_factory=list)
    items: list[LineItem] = field(default_factory=list)
    subtotal: int | None = None
    vat_rate_percent: float | None = None
    vat_amount: int | None = None
    discount: int | None = None
    grand_total: int | None = None
    currency: str = "تومان"
    amount_in_words: str | None = None
    amount_in_words_value: int | None = None
    field_meta: dict[str, dict[str, Any]] = field(default_factory=dict)
    checks: list[Check] = field(default_factory=list)

    @property
    def inconsistencies(self) -> list[Check]:
        """Checks that failed — the invoice does not add up there."""
        return [c for c in self.checks if c.status == "fail"]

    @property
    def mean_confidence(self) -> float:
        """Mean confidence over the fields that were found (0 if none)."""
        values = [m["confidence"] for m in self.field_meta.values()]
        return round(sum(values) / len(values), 3) if values else 0.0

    def to_dict(self) -> dict[str, Any]:
        data = asdict(self)
        data["inconsistencies"] = [asdict(c) for c in self.inconsistencies]
        data["mean_confidence"] = self.mean_confidence
        return data


# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------

_NUM = r"\d[\d,٬]*\d|\d"
_DATE_RE = re.compile(r"\b(1[34]\d{2})[/\-.](\d{1,2})[/\-.](\d{1,2})\b")
# Labels that terminate a name value on the same line.
_NAME_STOP = (
    r"(?:کد\s*اقتصادی|شناسه\s*ملی|کد\s*ملی|تلفن|موبایل|همراه|آدرس|نشانی|"
    r"شماره\s*ثبت|کد\s*پستی|شماره\s*حساب|شبا)\b"
)


def _meta(result: InvoiceResult, name: str, confidence: float,
          flags: list[str] | None = None, raw: str | None = None) -> None:
    result.field_meta[name] = {
        "confidence": round(confidence, 2),
        "flags": flags or [],
        **({"raw": raw.strip()} if raw else {}),
    }


def _search_labelled(text: str, labels: list[str]) -> re.Match[str] | None:
    """First ``label [:：]? value-to-end-of-line`` match for any label."""
    for label in labels:
        match = re.search(rf"{label}\s*[:：]?\s*(.+)", text)
        if match and match.group(1).strip(" :：-"):
            return match
    return None


def _clean_name(value: str) -> str | None:
    value = re.split(_NAME_STOP, value)[0]
    value = value.strip(" :：-،,|")
    value = re.sub(r"\s+", " ", value)
    return value or None


def _amount_after_label(text: str, labels: list[str]) -> tuple[int | None, str | None, bool]:
    """(amount in تومان, raw line fragment, was_rial) for a labelled amount."""
    for label in labels:
        match = re.search(rf"{label}[^0-9\n]*?({_NUM})\s*(تومان|ریال)?", text)
        if match:
            raw = match.group(0)
            value = parse_amount(match.group(1) + (" ریال" if match.group(2) == "ریال" else ""))
            return value, raw, match.group(2) == "ریال"
    return None, None, False


def _jalali_from_match(match: re.Match[str]) -> tuple[str | None, bool]:
    year, month, day = (int(match.group(i)) for i in (1, 2, 3))
    if is_valid_jalali_date(year, month, day):
        return f"{year:04d}-{month:02d}-{day:02d}", True
    return f"{year:04d}-{month:02d}-{day:02d}", False


# ---------------------------------------------------------------------------
# Line items
# ---------------------------------------------------------------------------

_TOTAL_LINE = re.compile(
    r"^(?:جمع|مالیات|عوارض|تخفیف|مبلغ\s*قابل\s*پرداخت|مبلغ\s*به\s*حروف)\b"
    r"|قابل\s*پرداخت|به\s*حروف"
)


def _parse_items(lines: list[str]) -> list[LineItem]:
    items: list[LineItem] = []
    for line in lines:
        if _TOTAL_LINE.search(line):
            continue
        item = _parse_item_line(line)
        if item is not None:
            items.append(item)
    return items


def _finish_item(description: str, qty: float, unit: int | None,
                 total: int | None, base_confidence: float) -> LineItem | None:
    description = description.strip(" :：-،,|")
    description = re.sub(r"^\d+\s*[.)\-]?\s*", "", description)  # row number
    if not description or qty <= 0:
        return None
    flags: list[str] = []
    confidence = base_confidence
    if unit is not None and total is not None:
        if abs(qty * unit - total) <= 1:
            confidence = min(0.97, confidence + 0.12)
        else:
            confidence = 0.55
            flags.append(
                f"quantity×unit_price={int(qty * unit):,} != line total {total:,}"
            )
    elif total is not None and qty:
        unit = int(round(total / qty))
        flags.append("unit price derived from total ÷ quantity")
    return LineItem(description, qty, unit, total, round(confidence, 2), flags)


def _parse_item_line(line: str) -> LineItem | None:
    # 1) Labelled form: «شرح … تعداد 2 قیمت واحد … مبلغ …»
    labelled = re.search(
        rf"تعداد\s*[:：]?\s*(\d+(?:\.\d+)?).*?"
        rf"(?:قیمت\s*واحد|فی)\s*[:：]?\s*({_NUM}).*?"
        rf"(?:مبلغ\s*(?:کل)?|جمع)\s*[:：]?\s*({_NUM})",
        line,
    )
    if labelled:
        description = re.sub(r"^(?:شرح(?:\s*کالا|\s*خدمات)?\s*[:：]?)\s*", "", line[: labelled.start()])
        return _finish_item(
            description, float(labelled.group(1)),
            parse_amount(labelled.group(2)), parse_amount(labelled.group(3)), 0.85,
        )

    # 2) Pipe / tab separated table row.
    if "|" in line or "\t" in line:
        cells = [c.strip() for c in re.split(r"[|\t]", line) if c.strip()]
        numeric = [c for c in cells if re.fullmatch(rf"{_NUM}(?:\.\d+)?", c.replace("٬", ","))]
        if len(cells) >= 4 and len(numeric) >= 3:
            qty_s, unit_s, total_s = numeric[-3], numeric[-2], numeric[-1]
            desc_cells = [c for c in cells if c not in numeric[-3:]]
            # Drop a leading row-index cell from the description.
            if desc_cells and re.fullmatch(r"\d+", desc_cells[0]):
                desc_cells = desc_cells[1:]
            return _finish_item(
                " ".join(desc_cells), float(qty_s.replace(",", "")),
                parse_amount(unit_s), parse_amount(total_s), 0.85,
            )
        return None

    # 3) Space separated: «[ردیف] شرح … تعداد قیمت‌ واحد مبلغ‌ کل»
    match = re.match(
        rf"^(?:\d+\s+)?(?P<desc>.+?)\s+(?P<qty>\d+(?:\.\d+)?)\s+"
        rf"(?P<unit>{_NUM})\s+(?P<total>{_NUM})\s*(?:تومان|ریال)?$",
        line,
    )
    # Guard against label lines that merely contain three numbers
    # (e.g. a spaced sheba «IR06 2960 0000 …»): a real row has a Persian
    # description with no label colon and plausible money values.
    if (
        match
        and re.search(r"[آ-ی]", match.group("desc"))
        and ":" not in match.group("desc")
        and not re.search(r"شبا|تلفن|کد|تاریخ|شماره|فروشنده|خریدار|\bIR\b",
                          match.group("desc"), re.IGNORECASE)
        and (parse_amount(match.group("unit")) or 0) >= 100
        and (parse_amount(match.group("total")) or 0) >= 100
    ):
        return _finish_item(
            match.group("desc"), float(match.group("qty")),
            parse_amount(match.group("unit")), parse_amount(match.group("total")), 0.75,
        )
    return None


# ---------------------------------------------------------------------------
# Main entry point
# ---------------------------------------------------------------------------


def parse_invoice(text: str) -> InvoiceResult:
    """Extract structured fields from OCR invoice text.

    Never raises on malformed input: missing/invalid fields are ``None``
    (or empty) with the reason recorded in ``field_meta`` flags, and
    arithmetic disagreements appear in ``checks``/``inconsistencies``.
    """
    result = InvoiceResult()
    norm = normalize_text(text or "")
    lines = [ln for ln in norm.splitlines() if ln.strip()]

    # --- invoice number -------------------------------------------------
    match = re.search(
        r"(?:شماره\s*(?:فاکتور|صورتحساب|صورت\s*حساب)|فاکتور\s*(?:فروش\s*)?شماره|"
        r"سریال\s*فاکتور)\s*[:：]?\s*([A-Za-z0-9][A-Za-z0-9\-/]*)",
        norm,
    )
    if match:
        result.invoice_number = match.group(1)
        _meta(result, "invoice_number", 0.95, raw=match.group(0))

    # --- dates ----------------------------------------------------------
    for attr, labels in (
        ("issue_date", [r"تاریخ\s*(?:صدور|فاکتور|صورتحساب)"]),
        ("due_date", [r"(?:تاریخ\s*)?سررسید", r"مهلت\s*پرداخت(?:\s*تا)?"]),
    ):
        found = None
        for label in labels:
            m = re.search(rf"{label}\s*[:：]?\s*.*?({_DATE_RE.pattern})", norm)
            if m:
                # Re-match the date itself for clean groups.
                found = _DATE_RE.search(m.group(0))
                break
        if found:
            value, valid = _jalali_from_match(found)
            setattr(result, attr, value)
            _meta(result, attr, 0.97 if valid else 0.4,
                  [] if valid else ["not a real Jalali calendar date"],
                  raw=found.group(0))
    if result.issue_date is None:
        first = _DATE_RE.search(norm)
        if first:
            value, valid = _jalali_from_match(first)
            result.issue_date = value
            _meta(result, "issue_date", 0.7 if valid else 0.35,
                  ["first date in text; no «تاریخ صدور» label"]
                  + ([] if valid else ["not a real Jalali calendar date"]),
                  raw=first.group(0))

    # --- seller / buyer names -------------------------------------------
    for attr, labels in (
        ("seller_name", [r"نام\s*فروشنده", r"فروشنده", r"عرضه\s*کننده"]),
        ("buyer_name", [r"نام\s*خریدار", r"خریدار", r"مشتری"]),
    ):
        for label in labels:
            done = False
            for m in re.finditer(rf"{label}\s*[:：]?\s*(.+)", norm):
                name = _clean_name(m.group(1))
                # «خریدار» also appears inside «کد ملی خریدار …» — a purely
                # numeric "name" means the label was not a name label.
                if name and not re.fullmatch(r"[\d\s\-/]+", name):
                    setattr(result, attr, name)
                    _meta(result, attr, 0.85, ["label heuristic"], raw=m.group(0))
                    done = True
                    break
            if done:
                break

    # --- economic codes ---------------------------------------------------
    for attr, labels in (
        ("seller_economic_code", [r"کد\s*اقتصادی\s*فروشنده"]),
        ("buyer_economic_code", [r"کد\s*اقتصادی\s*خریدار"]),
    ):
        m = _search_labelled(norm, labels)
        if m:
            code = validate_economic_code(re.search(r"[\d\s\-]{11,}", m.group(1)).group(0)
                                           if re.search(r"[\d\s\-]{11,}", m.group(1)) else None)
            if code:
                setattr(result, attr, code)
                _meta(result, attr, 0.8,
                      ["format check only; no public checksum"], raw=m.group(0))
    if result.seller_economic_code is None and result.buyer_economic_code is None:
        m = _search_labelled(norm, [r"کد\s*اقتصادی"])
        if m and re.search(r"\d{11,14}", m.group(1)):
            code = validate_economic_code(re.search(r"\d{11,14}", m.group(1)).group(0))
            if code:
                result.seller_economic_code = code
                _meta(result, "seller_economic_code", 0.65,
                      ["unlabelled economic code; assumed seller",
                       "format check only; no public checksum"], raw=m.group(0))

    # --- national codes ---------------------------------------------------
    seen: list[str] = []
    for m in re.finditer(r"کد\s*ملی[^0-9\n]*(\d{10})\b", norm):
        code = m.group(1)
        if code not in seen:
            seen.append(code)
    result.national_codes = seen
    if seen:
        valid = [validate_national_code(c) for c in seen]
        _meta(result, "national_codes", 0.97 if all(valid) else 0.45,
              [f"{c}: checksum {'ok' if v else 'FAILED'}"
               for c, v in zip(seen, valid)])

    # --- sheba --------------------------------------------------------------
    sheba_match = re.search(r"\bIR[\d\s\-]{24,}\b", norm, re.IGNORECASE)
    if sheba_match is None:
        labelled = re.search(r"شبا[^0-9\n]*(\d[\d\s\-]{22,}\d)", norm)
        sheba_match = labelled
    if sheba_match:
        compact = normalize_sheba(sheba_match.group(0).split("شبا")[-1]
                                  if "شبا" in sheba_match.group(0)
                                  else sheba_match.group(0))
        if compact:
            ok = validate_sheba(compact)
            result.sheba = " ".join(compact[i:i + 4] for i in range(0, len(compact), 4))
            _meta(result, "sheba", 0.98 if ok else 0.4,
                  ["mod-97 ok"] if ok else ["mod-97 FAILED"], raw=sheba_match.group(0))

    # --- phones ---------------------------------------------------------------
    phones: list[str] = []
    for m in re.finditer(
            r"(?<!\d)(?:\+98|0098|0)9(?:[\s\-]?\d){9}(?!\d)|(?<!\d)0[1-8](?:[\s\-]?\d){9}(?!\d)", norm):
        normalised = validate_phone(m.group(0))
        if normalised and normalised not in phones:
            phones.append(normalised)
    result.phones = phones
    if phones:
        _meta(result, "phones", 0.9, ["Iranian numbering pattern"])

    # --- line items -------------------------------------------------------------
    result.items = _parse_items(lines)
    if result.items:
        _meta(result, "items",
              sum(i.confidence for i in result.items) / len(result.items),
              [f"{len(result.items)} row(s) parsed"])

    # --- totals -------------------------------------------------------------------
    totals_spec: list[tuple[str, list[str]]] = [
        ("subtotal", [r"جمع\s*(?:جزء|جزئی|اقلام|کل\s*اقلام)",
                      r"مبلغ\s*قبل\s*از\s*مالیات", r"جمع\s*ردیف\s*ها"]),
        ("discount", [r"(?:جمع\s*)?تخفیف"]),
        ("grand_total", [r"مبلغ\s*قابل\s*پرداخت", r"جمع\s*قابل\s*پرداخت",
                         r"جمع\s*نهایی", r"مبلغ\s*نهایی", r"جمع\s*کل\s*فاکتور",
                         r"جمع\s*کل"]),
    ]
    for attr, labels in totals_spec:
        value, raw, was_rial = _amount_after_label(norm, labels)
        if value is not None:
            setattr(result, attr, value)
            _meta(result, attr, 0.92,
                  ["converted from ریال (÷10)"] if was_rial else [], raw=raw)

    # VAT: amount and (optionally) the printed rate, e.g. «(۹٪)».
    vat = re.search(
        rf"(?:مالیات\s*بر\s*ارزش\s*افزوده|مالیات\s*و\s*عوارض|عوارض\s*و\s*مالیات)"
        rf"(?:\s*\(\s*(\d+(?:\.\d+)?)\s*%\s*\))?[^0-9\n]*?({_NUM})\s*(تومان|ریال)?",
        norm,
    )
    if vat:
        if vat.group(1):
            result.vat_rate_percent = float(vat.group(1))
        result.vat_amount = parse_amount(
            vat.group(2) + (" ریال" if vat.group(3) == "ریال" else ""))
        _meta(result, "vat_amount", 0.92,
              ["converted from ریال (÷10)"] if vat.group(3) == "ریال" else [],
              raw=vat.group(0))
        if result.vat_rate_percent is not None:
            _meta(result, "vat_rate_percent", 0.95, ["printed on invoice"])

    # --- amount in words ------------------------------------------------------------
    words_match = _search_labelled(
        norm, [r"مبلغ\s*به\s*حروف", r"به\s*حروف", r"مبلغ\s*قابل\s*پرداخت\s*به\s*حروف"])
    if words_match:
        phrase = words_match.group(1).strip(" :：-")
        result.amount_in_words = phrase
        result.amount_in_words_value = parse_persian_words(phrase)
        _meta(result, "amount_in_words",
              0.9 if result.amount_in_words_value is not None else 0.4,
              [] if result.amount_in_words_value is not None
              else ["could not parse Persian number words"], raw=words_match.group(0))

    result.checks = _cross_check(result)
    return result


# ---------------------------------------------------------------------------
# Cross-checks
# ---------------------------------------------------------------------------


def _check(name: str, expected: int | float | None, actual: int | float | None,
           message: str, tolerance: float = 1) -> Check:
    if expected is None or actual is None:
        return Check(name, "skipped", expected, actual, None,
                     f"{message} — not enough fields extracted")
    diff = actual - expected
    status = "pass" if abs(diff) <= tolerance else "fail"
    return Check(name, status, expected, actual, diff,
                 message if status == "pass"
                 else f"{message} — differs by {diff:+,} تومان")


def _cross_check(r: InvoiceResult) -> list[Check]:
    checks: list[Check] = []

    items_sum = (sum(i.total for i in r.items if i.total is not None)
                 if r.items and all(i.total is not None for i in r.items) else None)
    checks.append(_check("items_sum_vs_subtotal", r.subtotal, items_sum,
                         "sum of line items vs subtotal (جمع جزء)"))

    bad_rows = [i for i in r.items
                if i.unit_price is not None and i.total is not None
                and abs(i.quantity * i.unit_price - i.total) > 1]
    if r.items:
        checks.append(Check(
            "line_item_arithmetic",
            "fail" if bad_rows else "pass",
            message=("quantity×unit price = line total for every row"
                     if not bad_rows else
                     f"{len(bad_rows)} row(s) where quantity×unit price != total: "
                     + "; ".join(i.description for i in bad_rows)),
        ))

    taxable = None
    if r.subtotal is not None:
        taxable = r.subtotal - (r.discount or 0)
    expected_vat = None
    if taxable is not None and r.vat_rate_percent is not None:
        expected_vat = round(taxable * r.vat_rate_percent / 100)
    vat_check = _check("vat_amount", expected_vat, r.vat_amount,
                       "VAT vs rate × (subtotal − discount)", tolerance=2)
    if vat_check.status == "skipped" and taxable and r.vat_amount is not None:
        inferred = round(r.vat_amount / taxable * 100, 2)
        vat_check.message = (f"no printed VAT rate; implied rate is {inferred}% "
                             "of (subtotal − discount)")
    checks.append(vat_check)

    expected_total = None
    if r.subtotal is not None and r.vat_amount is not None:
        expected_total = r.subtotal - (r.discount or 0) + r.vat_amount
    checks.append(_check("grand_total", expected_total, r.grand_total,
                         "grand total vs subtotal − discount + VAT", tolerance=2))

    checks.append(_check("amount_in_words_vs_grand_total", r.grand_total,
                         r.amount_in_words_value,
                         "amount in words (به حروف) vs grand total"))
    return checks
