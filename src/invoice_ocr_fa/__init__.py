"""invoice-ocr-fa — invoice field extraction from Persian OCR text.

Honest scope: this is the *text* layer.  It does not perform image OCR;
feed it the plain text your OCR engine produced and it returns
structured, checksum-validated fields with arithmetic cross-checks.
The production OCR+LLM pipeline lives at https://atillai.ir.

>>> from invoice_ocr_fa import parse_invoice, SAMPLE_INVOICE
>>> result = parse_invoice(SAMPLE_INVOICE)
>>> result.grand_total
29430000
>>> result.inconsistencies
[]
"""

from .extract import Check, InvoiceResult, LineItem, parse_invoice
from .normalize import (
    format_toman,
    normalize_digits,
    normalize_text,
    parse_amount,
    parse_persian_words,
)
from .report import to_json, to_markdown
from .sample import SAMPLE_INVOICE
from .validators import (
    is_valid_jalali_date,
    validate_economic_code,
    validate_national_code,
    validate_phone,
    validate_sheba,
)

__version__ = "0.1.0"

__all__ = [
    "__version__",
    "parse_invoice",
    "InvoiceResult",
    "LineItem",
    "Check",
    "SAMPLE_INVOICE",
    "normalize_text",
    "normalize_digits",
    "parse_amount",
    "parse_persian_words",
    "format_toman",
    "validate_sheba",
    "validate_national_code",
    "validate_phone",
    "validate_economic_code",
    "is_valid_jalali_date",
    "to_json",
    "to_markdown",
]
