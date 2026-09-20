"""PDF -> text with pdfplumber. Flags scanned PDFs for a later vision-model route."""

import logging
from pathlib import Path

import pdfplumber

log = logging.getLogger(__name__)

MAX_PAGES = 6  # order/result intimations are 2–3 pages; annexures beyond this rarely matter
MIN_TEXT_CHARS = 200  # below this across the first pages we assume an image-only PDF


def pdf_text(path: Path) -> tuple[str, bool]:
    """Return (text, is_scanned). Never raises on a bad PDF; returns ("", True) instead."""
    try:
        with pdfplumber.open(path) as pdf:
            parts = [(page.extract_text() or "") for page in pdf.pages[:MAX_PAGES]]
    except Exception as exc:  # corrupt / encrypted / not a pdf
        log.warning("pdf unreadable %s: %s", path.name, exc)
        return "", True
    text = "\n".join(parts)
    return text, len(text.strip()) < MIN_TEXT_CHARS
