"""CLI, report rendering and the stdlib web UI."""

import io
import json
import threading
import urllib.parse
import urllib.request

from invoice_ocr_fa import SAMPLE_INVOICE, parse_invoice, to_json, to_markdown
from invoice_ocr_fa.cli import main
from invoice_ocr_fa.web import make_server, render_page


def test_cli_parse_file_json(tmp_path, capsys):
    path = tmp_path / "invoice.txt"
    path.write_text(SAMPLE_INVOICE, encoding="utf-8")
    assert main(["parse", str(path), "--format", "json"]) == 0
    data = json.loads(capsys.readouterr().out)
    assert data["grand_total"] == 29_430_000
    assert data["inconsistencies"] == []


def test_cli_parse_stdin_markdown(monkeypatch, capsys):
    monkeypatch.setattr("sys.stdin", io.StringIO(SAMPLE_INVOICE))
    assert main(["parse", "-", "--format", "md"]) == 0
    out = capsys.readouterr().out
    assert "29,430,000" in out
    assert "مالیات بر ارزش افزوده" in out


def test_cli_demo_json(capsys):
    assert main(["demo", "--format", "json"]) == 0
    data = json.loads(capsys.readouterr().out)
    assert data["invoice_number"] == "INV-1403-1042"
    assert len(data["items"]) == 3


def test_cli_missing_file_returns_2(capsys):
    assert main(["parse", "does-not-exist.txt"]) == 2
    assert "not found" in capsys.readouterr().err


def test_markdown_report_contains_items_and_checks():
    md = to_markdown(parse_invoice(SAMPLE_INVOICE))
    assert "| مانیتور 24 اینچ | 2 | 8,500,000 | 17,000,000 |" in md
    assert "`vat_amount`" in md
    assert "ناسازگاری حسابی یافت نشد" in md


def test_json_report_is_serialisable_with_meta():
    data = json.loads(to_json(parse_invoice(SAMPLE_INVOICE)))
    assert data["field_meta"]["sheba"]["flags"] == ["mod-97 ok"]
    assert data["mean_confidence"] > 0.85


def test_web_page_is_rtl_persian_with_sample():
    page = render_page()
    assert 'lang="fa" dir="rtl"' in page
    assert "استخراج فیلدهای فاکتور" in page
    assert "atillai.ir" in page


def test_web_server_get_and_post_round_trip():
    server = make_server("127.0.0.1", 0)
    port = server.server_address[1]
    thread = threading.Thread(target=server.serve_forever, daemon=True)
    thread.start()
    try:
        with urllib.request.urlopen(f"http://127.0.0.1:{port}/", timeout=5) as resp:
            assert resp.status == 200
            assert "textarea" in resp.read().decode("utf-8")
        body = urllib.parse.urlencode({"text": SAMPLE_INVOICE}).encode("utf-8")
        with urllib.request.urlopen(f"http://127.0.0.1:{port}/", data=body,
                                    timeout=5) as resp:
            page = resp.read().decode("utf-8")
        assert "29,430,000" in page
        assert "فروشگاه رایانه مهر" in page
    finally:
        server.shutdown()
        server.server_close()
        thread.join(timeout=5)
