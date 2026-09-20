"""Logging setup shared by the CLI and the API."""

import logging
import sys

from financial_dashboard.core.settings import settings


def configure() -> None:
    for stream in (sys.stdout, sys.stderr):  # Windows consoles default to cp1252; we print ₹
        if hasattr(stream, "reconfigure"):
            stream.reconfigure(encoding="utf-8", errors="replace")
    logging.basicConfig(
        level=settings.log_level.upper(),
        format="%(asctime)s %(levelname)s %(name)s: %(message)s",
        datefmt="%H:%M:%S",
    )
    logging.getLogger("httpx").setLevel(logging.WARNING)
    logging.getLogger("pdfminer").setLevel(logging.ERROR)
