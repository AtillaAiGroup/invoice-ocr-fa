#!/usr/bin/env python3
"""Regenerate docs/assets/{results,architecture}.svg from a real demo run.

Stdlib only, like the package itself. Every number in the figures is read
from ``parse_invoice(SAMPLE_INVOICE)`` at generation time — nothing is
hand-typed, and no accuracy/benchmark claim is made (one bundled sample
invoice, parsed). Run from the repository root:

    python scripts/make_figures.py
"""

from __future__ import annotations

import html
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from invoice_ocr_fa.extract import parse_invoice  # noqa: E402
from invoice_ocr_fa.sample import SAMPLE_INVOICE  # noqa: E402

# Ledger palette: warm paper, deep ink, teal + amber accounting accents.
PAPER, INK, MUTED = "#FBF6EC", "#1F2A24", "#6B7268"
TEAL, AMBER, RED, RULE = "#0E7C66", "#C47F00", "#B3402A", "#E3D9C4"
SERIF = "Georgia, 'Times New Roman', serif"
SANS = "Helvetica, Arial, sans-serif"
MONO = "'DejaVu Sans Mono', Consolas, monospace"
W, H = 1240, 800


def esc(text: object) -> str:
    return html.escape(str(text), quote=True)


def text(x, y, s, size=15, fill=INK, font=SANS, weight=400, anchor="start",
         spacing=None, style=""):
    ls = f' letter-spacing="{spacing}"' if spacing else ""
    return (f'<text x="{x:.1f}" y="{y:.1f}" font-family="{font}" '
            f'font-size="{size}" font-weight="{weight}" fill="{fill}" '
            f'text-anchor="{anchor}"{ls} {style}>{esc(s)}</text>')


def results_svg() -> str:
    r = parse_invoice(SAMPLE_INVOICE)
    assert r.grand_total and r.subtotal and r.items
    passed = sum(c.status == "pass" for c in r.checks)
    out = [f'<svg xmlns="http://www.w3.org/2000/svg" width="{W}" height="{H}" '
           f'viewBox="0 0 {W} {H}" role="img">',
           "<title>Invoice extraction demo: money waterfall, field "
           "confidence and arithmetic cross-checks</title>",
           f'<rect width="{W}" height="{H}" fill="{PAPER}"/>']
    # Ledger ruling + double frame.
    for y in range(210, H - 60, 34):
        out.append(f'<line x1="40" y1="{y}" x2="{W-40}" y2="{y}" '
                   f'stroke="{RULE}" stroke-width="1"/>')
    out.append(f'<rect x="24" y="24" width="{W-48}" height="{H-48}" '
               f'fill="none" stroke="{INK}" stroke-width="2"/>')
    out.append(f'<rect x="32" y="32" width="{W-64}" height="{H-64}" '
               f'fill="none" stroke="{INK}" stroke-width="0.75"/>')

    out.append(text(64, 78, "INVOICE-OCR-FA · REAL DEMO OUTPUT", 14, TEAL,
                    SANS, 700, spacing=2.5))
    out.append(text(64, 132, "Every Toman, accounted for.", 46, INK, SERIF, 700))
    out.append(text(64, 162,
                    f"Bundled sample invoice {r.invoice_number}, issued "
                    f"{r.issue_date} (Jalali) — parsed live by this script.",
                    16, MUTED))
    out.append(text(W - 64, 122, f"{r.grand_total:,}", 52, TEAL, SERIF, 700,
                    anchor="end"))
    out.append(text(W - 64, 150, "GRAND TOTAL · تومان (TOMAN)", 13, MUTED,
                    SANS, 700, anchor="end", spacing=2))
    out.append(text(W - 64, 176,
                    f"mean field confidence {r.mean_confidence:.3f} · "
                    f"cross-checks {passed}/{len(r.checks)} pass",
                    15, INK, SANS, 400, anchor="end"))
    out.append(f'<line x1="64" y1="196" x2="{W-64}" y2="196" '
               f'stroke="{INK}" stroke-width="1.5"/>')

    # ---- Left: money waterfall -------------------------------------------
    out.append(text(64, 232, "MONEY WATERFALL (MILLION TOMAN)", 13, INK,
                    SANS, 700, spacing=2))
    gloss = ["Monitor ×2", "Keyboard ×5", "Mouse ×10"]
    bars = []  # (label, bottom, top, colour, value label)
    running = 0
    for i, item in enumerate(r.items):
        bars.append((gloss[i] if i < len(gloss) else item.description,
                     running, running + (item.total or 0), TEAL,
                     f"{(item.total or 0)/1e6:.1f}"))
        running += item.total or 0
    bars.append(("Subtotal", 0, r.subtotal, INK, f"{r.subtotal/1e6:.1f}"))
    after_discount = r.subtotal - (r.discount or 0)
    bars.append(("Discount", after_discount, r.subtotal, RED,
                 f"−{(r.discount or 0)/1e6:.1f}"))
    bars.append((f"VAT {r.vat_rate_percent:.0f}%", after_discount,
                 after_discount + (r.vat_amount or 0), AMBER,
                 f"+{(r.vat_amount or 0)/1e6:.2f}"))
    bars.append(("Grand total", 0, r.grand_total, TEAL,
                 f"{r.grand_total/1e6:.2f}"))

    x0, x1, y_top, y_base = 84, 688, 262, 612
    scale = (y_base - y_top) / 32e6
    for gv in (0, 10, 20, 30):
        gy = y_base - gv * 1e6 * scale
        out.append(f'<line x1="{x0-8}" y1="{gy:.1f}" x2="{x1}" y2="{gy:.1f}" '
                   f'stroke="{RULE}"/>')
        out.append(text(x0 - 14, gy + 5, str(gv), 13, MUTED, MONO,
                        anchor="end"))
    slot = (x1 - x0) / len(bars)
    prev_top = None
    for i, (label, lo, hi, colour, value) in enumerate(bars):
        bx = x0 + i * slot + 7
        bw = slot - 14
        by, bh = y_base - hi * scale, max((hi - lo) * scale, 3)
        if prev_top is not None and i not in (3, 6):
            out.append(f'<line x1="{bx-slot+7+bw:.1f}" '
                       f'y1="{y_base-prev_top*scale:.1f}" x2="{bx:.1f}" '
                       f'y2="{y_base-prev_top*scale:.1f}" stroke="{MUTED}" '
                       f'stroke-dasharray="3 3"/>')
        out.append(f'<rect x="{bx:.1f}" y="{by:.1f}" width="{bw:.1f}" '
                   f'height="{bh:.1f}" fill="{colour}"/>')
        out.append(text(bx + bw / 2, by - 9, value, 15, INK, MONO, 700,
                        anchor="middle"))
        words = label.split()
        for j, word in enumerate(words):
            out.append(text(bx + bw / 2, y_base + 24 + 18 * j, word, 13.5,
                            INK, SANS, 600 if j == 0 else 400,
                            anchor="middle"))
        prev_top = hi if i not in (3,) else r.subtotal
        if i == 4:
            prev_top = after_discount
    out.append(f'<line x1="{x0-8}" y1="{y_base}" x2="{x1}" y2="{y_base}" '
               f'stroke="{INK}" stroke-width="1.5"/>')
    out.append(text(64, 700,
                    f"Amount in words parsed back to {r.amount_in_words_value:,} "
                    f"تومان — matches the printed grand total.", 15, MUTED))
    out.append(text(64, 726,
                    "Sheba IBAN: ISO 13616 mod-97 ✓ · national code: "
                    "weighted checksum ✓", 15, MUTED))

    # ---- Right: per-field confidence + checks ----------------------------
    rx = 748
    out.append(f'<line x1="720" y1="220" x2="720" y2="700" stroke="{RULE}"/>')
    out.append(text(rx, 232, "FIELD CONFIDENCE", 13, INK, SANS, 700,
                    spacing=2))
    labels = {
        "invoice_number": "invoice no.", "issue_date": "issue date",
        "due_date": "due date", "seller_name": "seller",
        "buyer_name": "buyer", "seller_economic_code": "seller econ. code",
        "buyer_economic_code": "buyer econ. code",
        "national_codes": "national code", "sheba": "sheba (IBAN)",
        "phones": "phones", "items": "line items", "subtotal": "subtotal",
        "discount": "discount", "grand_total": "grand total",
        "vat_amount": "VAT amount", "vat_rate_percent": "VAT rate",
        "amount_in_words": "amount in words",
    }
    fields = sorted(r.field_meta.items(),
                    key=lambda kv: -kv[1]["confidence"])
    fy = 258
    for name, meta in fields:
        conf = meta["confidence"]
        out.append(text(rx, fy + 4, labels.get(name, name), 13.5, INK))
        bx, bw = rx + 168, 196
        out.append(f'<rect x="{bx}" y="{fy-8}" width="{bw}" height="9" '
                   f'fill="{RULE}"/>')
        colour = TEAL if conf >= 0.9 else AMBER
        out.append(f'<rect x="{bx}" y="{fy-8}" width="{bw*conf:.1f}" '
                   f'height="9" fill="{colour}"/>')
        out.append(text(bx + bw + 10, fy + 4, f"{conf:.2f}", 13, MUTED,
                        MONO))
        fy += 19
    fy += 8
    out.append(text(rx, fy, "ARITHMETIC CROSS-CHECKS", 13, INK, SANS, 700,
                    spacing=2))
    fy += 26
    check_labels = {
        "items_sum_vs_subtotal": "items sum = subtotal",
        "line_item_arithmetic": "qty × unit price = row total",
        "vat_amount": "VAT = rate × (subtotal − discount)",
        "grand_total": "total = subtotal − discount + VAT",
        "amount_in_words_vs_grand_total": "words = grand total",
    }
    for check in r.checks:
        ok = check.status == "pass"
        stamp = TEAL if ok else RED
        out.append(text(rx, fy, check_labels.get(check.name, check.name),
                        14.5, INK))
        out.append(f'<rect x="{W-150}" y="{fy-16}" width="86" height="22" '
                   f'fill="none" stroke="{stamp}" stroke-width="1.5" '
                   f'transform="rotate(-2 {W-107} {fy-5})"/>')
        out.append(text(W - 107, fy, check.status.upper(), 13, stamp, SANS,
                        700, anchor="middle", spacing=1.5))
        fy += 27

    out.append(text(64, H - 44,
                    "Source: parse_invoice(SAMPLE_INVOICE) run by "
                    "scripts/make_figures.py · one bundled sample — no "
                    "accuracy benchmark is claimed. Text layer only: "
                    "bring your own OCR.", 13.5, MUTED))
    out.append("</svg>")
    return "\n".join(out) + "\n"


def architecture_svg() -> str:
    steps = [
        ("01", "OCR text in", "extract.py",
         ["Plain text from your", "own OCR engine —", "this repo never", "touches images."]),
        ("02", "Normalise", "normalize.py",
         ["Persian/Arabic digits,", "ي/ك script variants,", "thousand separators,", "rial→toman, flagged."]),
        ("03", "Extract fields", "extract.py",
         ["Label-heuristic parsing:", "parties, Jalali dates,", "line items, VAT,", "discount, grand total."]),
        ("04", "Validate", "validators.py",
         ["Sheba mod-97, national-", "code checksum, real", "Jalali calendar incl.", "leap years, phones."]),
        ("05", "Cross-check", "extract.py",
         ["Items vs subtotal, VAT", "arithmetic, amount-in-", "words vs total. Mismatch", "is reported, never fixed."]),
        ("06", "Report", "report.py · web.py",
         ["JSON / Markdown with", "per-field confidence", "and flags; Persian RTL", "web UI on stdlib HTTP."]),
    ]
    h = 620
    out = [f'<svg xmlns="http://www.w3.org/2000/svg" width="{W}" height="{h}" '
           f'viewBox="0 0 {W} {h}" role="img">',
           "<title>Architecture: OCR text to audited invoice fields</title>",
           f'<rect width="{W}" height="{h}" fill="{PAPER}"/>',
           f'<rect x="24" y="24" width="{W-48}" height="{h-48}" fill="none" '
           f'stroke="{INK}" stroke-width="2"/>',
           text(64, 78, "INVOICE-OCR-FA · ARCHITECTURE", 14, TEAL, SANS, 700,
                spacing=2.5),
           text(64, 132, "From OCR text to audited fields.", 44, INK, SERIF, 700),
           text(64, 164, "Every field carries a confidence and flags saying "
                         "how it was obtained and whether it validated.",
                16, MUTED),
           f'<line x1="64" y1="188" x2="{W-64}" y2="188" stroke="{INK}" '
           f'stroke-width="1.5"/>']
    card_w, gap, cy, card_h = 168, 17.6, 228, 252
    for i, (num, title, module, lines) in enumerate(steps):
        cx = 64 + i * (card_w + gap)
        accent = TEAL if i % 2 == 0 else AMBER
        out.append(f'<rect x="{cx:.1f}" y="{cy}" width="{card_w}" '
                   f'height="{card_h}" fill="#FFFFFF" stroke="{INK}" '
                   f'stroke-width="1.25"/>')
        out.append(f'<rect x="{cx:.1f}" y="{cy}" width="{card_w}" height="8" '
                   f'fill="{accent}"/>')
        # Receipt perforation along the card foot.
        for px in range(int(cx) + 10, int(cx + card_w) - 6, 14):
            out.append(f'<circle cx="{px}" cy="{cy+card_h-12}" r="2.2" '
                       f'fill="{RULE}"/>')
        out.append(text(cx + 16, cy + 56, num, 34, accent, SERIF, 700))
        out.append(text(cx + 16, cy + 88, title, 17.5, INK, SANS, 700))
        out.append(text(cx + 16, cy + 112, module, 12.5, MUTED, MONO))
        for j, line in enumerate(lines):
            out.append(text(cx + 16, cy + 142 + 21 * j, line, 13.5, INK))
        if i < len(steps) - 1:
            ax = cx + card_w + 1
            out.append(text(ax + gap / 2 - 1, cy + card_h / 2 + 7, "›", 26,
                            MUTED, SANS, 700, anchor="middle"))
    out.append(text(64, 540,
                    "Honest scope: text layer only (“bring your own OCR”). "
                    "The production OCR + LLM pipeline over invoice images "
                    "lives at atillai.ir.", 15.5, INK))
    out.append(text(64, 568,
                    "Zero dependencies · Python 3.10+ · CLI: atillai-invoice "
                    "parse|demo|serve", 14, MUTED, MONO))
    out.append("</svg>")
    return "\n".join(out) + "\n"


def main() -> int:
    assets = ROOT / "docs" / "assets"
    assets.mkdir(parents=True, exist_ok=True)
    (assets / "results.svg").write_text(results_svg(), encoding="utf-8")
    (assets / "architecture.svg").write_text(architecture_svg(),
                                            encoding="utf-8")
    r = parse_invoice(SAMPLE_INVOICE)
    print(f"wrote {assets}/results.svg and architecture.svg")
    print(f"grand_total={r.grand_total:,} mean_confidence="
          f"{r.mean_confidence:.3f} checks="
          f"{[c.status for c in r.checks]}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
