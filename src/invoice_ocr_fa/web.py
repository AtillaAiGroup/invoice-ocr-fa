"""Minimal Persian RTL web UI on the stdlib ``http.server``.

Paste OCR text, get the extracted fields plus the arithmetic
cross-checks.  White/orange, right-to-left, no JavaScript framework and
no external assets — the whole page is rendered server-side.
"""

from __future__ import annotations

import html
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from urllib.parse import parse_qs

from .extract import InvoiceResult, parse_invoice
from .normalize import format_toman
from .sample import SAMPLE_INVOICE

__all__ = ["render_page", "make_server", "serve"]

_CSS = """
*{box-sizing:border-box}body{margin:0;font-family:Tahoma,'Segoe UI',sans-serif;
background:#fff7f0;color:#222;line-height:1.9}
header{background:#fff;border-bottom:3px solid #f97316;padding:18px 24px}
header h1{margin:0;font-size:22px;color:#ea580c}
header p{margin:4px 0 0;color:#666;font-size:14px}
main{max-width:960px;margin:24px auto;padding:0 16px 40px}
.card{background:#fff;border:1px solid #fed7aa;border-radius:14px;
padding:20px;margin-bottom:20px;box-shadow:0 2px 10px rgba(249,115,22,.08)}
textarea{width:100%;min-height:260px;padding:12px;border:1px solid #fdba74;
border-radius:10px;font-family:inherit;font-size:15px;line-height:1.9}
button{background:#f97316;color:#fff;border:0;border-radius:10px;
padding:10px 28px;font-size:16px;cursor:pointer;font-family:inherit}
button:hover{background:#ea580c}
table{width:100%;border-collapse:collapse;font-size:15px}
th,td{border-bottom:1px solid #ffedd5;padding:8px;text-align:right}
th{color:#ea580c}
.pass{color:#15803d}.fail{color:#dc2626;font-weight:bold}.skipped{color:#888}
footer{text-align:center;color:#999;font-size:13px;padding:16px}
a{color:#ea580c}
"""


def _esc(value: object) -> str:
    return html.escape("—" if value is None else str(value))


def _result_html(result: InvoiceResult) -> str:
    rows = [
        ("شماره فاکتور", result.invoice_number),
        ("تاریخ صدور", result.issue_date),
        ("تاریخ سررسید", result.due_date),
        ("فروشنده", result.seller_name),
        ("خریدار", result.buyer_name),
        ("کد اقتصادی فروشنده", result.seller_economic_code),
        ("کد اقتصادی خریدار", result.buyer_economic_code),
        ("کد ملی", ", ".join(result.national_codes) or None),
        ("شماره شبا", result.sheba),
        ("تلفن", ", ".join(result.phones) or None),
        ("جمع جزء (تومان)", format_toman(result.subtotal)),
        ("تخفیف (تومان)", format_toman(result.discount)),
        ("مالیات بر ارزش افزوده (تومان)", format_toman(result.vat_amount)),
        ("مبلغ قابل پرداخت (تومان)", format_toman(result.grand_total)),
        ("مبلغ به حروف", result.amount_in_words),
        ("میانگین اطمینان", f"{result.mean_confidence:.2f}"),
    ]
    body = "".join(f"<tr><th>{_esc(k)}</th><td>{_esc(v)}</td></tr>" for k, v in rows)
    items = ""
    if result.items:
        item_rows = "".join(
            f"<tr><td>{_esc(i.description)}</td><td>{i.quantity:g}</td>"
            f"<td>{format_toman(i.unit_price)}</td><td>{format_toman(i.total)}</td></tr>"
            for i in result.items
        )
        items = ("<h3>اقلام</h3><table><tr><th>شرح</th><th>تعداد</th>"
                 "<th>قیمت واحد</th><th>مبلغ کل</th></tr>" + item_rows + "</table>")
    checks = "".join(
        f'<li class="{c.status}">{"✅" if c.status == "pass" else "❌" if c.status == "fail" else "⏭️"} '
        f"<code>{_esc(c.name)}</code> — {_esc(c.message)}</li>"
        for c in result.checks
    )
    return (f'<section class="card"><h2>فیلدهای استخراج‌شده</h2>'
            f"<table>{body}</table>{items}"
            f"<h3>بررسی سازگاری</h3><ul>{checks}</ul></section>")


def render_page(text: str = "", result: InvoiceResult | None = None) -> str:
    """Render the full RTL page (form, plus results when ``result`` given)."""
    shown = text if text else SAMPLE_INVOICE
    result_block = _result_html(result) if result is not None else ""
    return f"""<!DOCTYPE html>
<html lang="fa" dir="rtl">
<head><meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>استخراج فیلدهای فاکتور از متن OCR | AtillAI</title>
<style>{_CSS}</style></head>
<body>
<header><h1>🧾 استخراج فیلدهای فاکتور</h1>
<p>متن خروجی OCR فاکتور را بچسبانید؛ فیلدها استخراج و سازگاری حسابی آن‌ها بررسی می‌شود.
نمونهٔ آموزشی متن‌باز از <a href="https://atillai.ir">AtillAI</a> — نسخهٔ تولیدی (OCR + LLM) در atillai.ir</p></header>
<main>
<section class="card">
<form method="post" action="/">
<label for="text"><strong>متن OCR فاکتور</strong></label>
<textarea id="text" name="text">{html.escape(shown)}</textarea>
<p><button type="submit">استخراج و بررسی</button></p>
</form></section>
{result_block}
</main>
<footer>invoice-ocr-fa · MIT · <a href="https://atillai.ir">atillai.ir</a></footer>
</body></html>"""


class _Handler(BaseHTTPRequestHandler):
    def do_GET(self) -> None:  # noqa: N802 (stdlib naming)
        self._send(render_page())

    def do_POST(self) -> None:  # noqa: N802
        length = int(self.headers.get("Content-Length") or 0)
        raw = self.rfile.read(length).decode("utf-8", errors="replace")
        text = parse_qs(raw).get("text", [""])[0]
        self._send(render_page(text, parse_invoice(text)))

    def _send(self, page: str) -> None:
        body = page.encode("utf-8")
        self.send_response(200)
        self.send_header("Content-Type", "text/html; charset=utf-8")
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def log_message(self, format: str, *args: object) -> None:
        pass  # keep the console quiet


def make_server(host: str = "127.0.0.1", port: int = 8000) -> ThreadingHTTPServer:
    """Create (but do not start) the UI server — handy for tests."""
    return ThreadingHTTPServer((host, port), _Handler)


def serve(host: str = "127.0.0.1", port: int = 8000) -> None:
    """Run the web UI until interrupted (Ctrl+C)."""
    server = make_server(host, port)
    print(f"invoice-ocr-fa UI: http://{host}:{port}  (Ctrl+C to stop)")
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        pass
    finally:
        server.server_close()
