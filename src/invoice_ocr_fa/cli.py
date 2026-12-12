"""Command-line interface: ``atillai-invoice parse|demo|serve``."""

from __future__ import annotations

import argparse
import sys
from pathlib import Path

from .extract import parse_invoice
from .report import to_json, to_markdown
from .sample import SAMPLE_INVOICE

__all__ = ["main", "build_parser"]


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="atillai-invoice",
        description="Extract structured fields from Persian invoice OCR text "
                    "(text layer only — bring your own OCR). By AtillAI, atillai.ir.",
    )
    sub = parser.add_subparsers(dest="command", required=True)

    parse_cmd = sub.add_parser("parse", help="parse an OCR .txt file (or stdin with '-')")
    parse_cmd.add_argument("file", help="path to OCR text file, or '-' for stdin")
    parse_cmd.add_argument("--format", choices=["json", "md"], default="json")
    parse_cmd.add_argument("-o", "--output", help="write to this file instead of stdout")

    demo_cmd = sub.add_parser("demo", help="parse the built-in sample invoice")
    demo_cmd.add_argument("--format", choices=["json", "md"], default="md")
    demo_cmd.add_argument("--show-text", action="store_true",
                          help="print the sample OCR text before the result")

    serve_cmd = sub.add_parser("serve", help="run the Persian RTL web UI")
    serve_cmd.add_argument("--host", default="127.0.0.1")
    serve_cmd.add_argument("--port", type=int, default=8000)
    return parser


def _emit(rendered: str, output: str | None) -> None:
    if output:
        Path(output).write_text(rendered + "\n", encoding="utf-8")
    else:
        print(rendered)


def main(argv: list[str] | None = None) -> int:
    args = build_parser().parse_args(argv)

    if args.command == "serve":
        from .web import serve

        serve(args.host, args.port)
        return 0

    if args.command == "demo":
        if args.show_text:
            print(SAMPLE_INVOICE)
        result = parse_invoice(SAMPLE_INVOICE)
        print(to_json(result) if args.format == "json" else to_markdown(result))
        return 0

    # parse
    if args.file == "-":
        text = sys.stdin.read()
    else:
        path = Path(args.file)
        if not path.is_file():
            print(f"error: file not found: {path}", file=sys.stderr)
            return 2
        text = path.read_text(encoding="utf-8", errors="replace")
    result = parse_invoice(text)
    _emit(to_json(result) if args.format == "json" else to_markdown(result),
          args.output)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
