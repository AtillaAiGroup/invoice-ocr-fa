"""Render an :class:`InvoiceResult` as JSON or a Markdown report."""

from __future__ import annotations

import json

from .extract import InvoiceResult
from .normalize import format_toman

__all__ = ["to_json", "to_markdown"]

_LABELS = [
    ("invoice_number", "شماره فاکتور"),
    ("issue_date", "تاریخ صدور"),
    ("due_date", "تاریخ سررسید"),
    ("seller_name", "فروشنده"),
    ("buyer_name", "خریدار"),
    ("seller_economic_code", "کد اقتصادی فروشنده"),
    ("buyer_economic_code", "کد اقتصادی خریدار"),
    ("sheba", "شماره شبا"),
]


def to_json(result: InvoiceResult, *, indent: int = 2) -> str:
    """Serialise the full result (fields, meta, checks) as JSON."""
    return json.dumps(result.to_dict(), ensure_ascii=False, indent=indent)


def to_markdown(result: InvoiceResult) -> str:
    """Human-readable Persian Markdown report with validation outcome."""
    lines: list[str] = ["# گزارش استخراج فاکتور", ""]
    lines.append(f"- میانگین اطمینان: **{result.mean_confidence:.2f}**")
    for attr, label in _LABELS:
        value = getattr(result, attr)
        meta = result.field_meta.get(attr, {})
        conf = f" (اطمینان {meta['confidence']:.2f})" if meta else ""
        lines.append(f"- {label}: **{value if value is not None else '—'}**{conf}")
    if result.national_codes:
        lines.append(f"- کد ملی: **{', '.join(result.national_codes)}**")
    if result.phones:
        lines.append(f"- تلفن: **{', '.join(result.phones)}**")

    if result.items:
        lines += ["", "## اقلام", "",
                  "| شرح | تعداد | قیمت واحد (تومان) | مبلغ کل (تومان) |",
                  "|---|---:|---:|---:|"]
        for item in result.items:
            qty = int(item.quantity) if float(item.quantity).is_integer() else item.quantity
            lines.append(
                f"| {item.description} | {qty} | {format_toman(item.unit_price)} "
                f"| {format_toman(item.total)} |"
            )

    lines += ["", "## مبالغ (تومان)", ""]
    lines.append(f"- جمع جزء: **{format_toman(result.subtotal)}**")
    if result.discount is not None:
        lines.append(f"- تخفیف: **{format_toman(result.discount)}**")
    rate = f" ({result.vat_rate_percent:g}٪)" if result.vat_rate_percent else ""
    lines.append(f"- مالیات بر ارزش افزوده{rate}: **{format_toman(result.vat_amount)}**")
    lines.append(f"- مبلغ قابل پرداخت: **{format_toman(result.grand_total)}**")
    if result.amount_in_words:
        lines.append(
            f"- مبلغ به حروف: {result.amount_in_words}"
            f" (= {format_toman(result.amount_in_words_value)} تومان)"
        )

    lines += ["", "## بررسی سازگاری (Cross-checks)", ""]
    icons = {"pass": "✅", "fail": "❌", "skipped": "⏭️"}
    for check in result.checks:
        lines.append(f"- {icons.get(check.status, '?')} `{check.name}` — {check.message}")
    if result.inconsistencies:
        lines += ["", f"⚠️ **{len(result.inconsistencies)} ناسازگاری** در این فاکتور یافت شد؛ "
                      "مقادیر اصلاح نشده‌اند و نیازمند بازبینی انسانی هستند."]
    else:
        lines += ["", "✅ ناسازگاری حسابی یافت نشد."]
    lines.append("")
    return "\n".join(lines)
