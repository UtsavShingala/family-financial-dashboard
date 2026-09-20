"""Hand-labelled accuracy check for extraction (phase 2 exit test: right on >= 85% of 30 filings).

`sample()` writes a CSV of order filings with what regex and the model extracted, plus three empty
columns for a human: the true value in ₹ crore, whether it is a real business order, and notes.
`score()` reads the filled sheet back and reports accuracy per method. A value counts as right
when it is within 1% of the human figure; "no value" is right when the human left the value blank.
"""

import csv
import random
from dataclasses import dataclass
from pathlib import Path

from sqlalchemy import select

from financial_dashboard.collect.bse.announcements import PDF_BASES
from financial_dashboard.core.settings import settings
from financial_dashboard.db.models import Announcement, AnnouncementExtract, Instrument
from financial_dashboard.db.session import session

COLUMNS = [
    "announcement_id",
    "filed_on",
    "company",
    "symbol",
    "mcap_cr",
    "headline",
    "pdf_url",
    "method",
    "model",
    "extracted_value_cr",
    "extracted_currency",
    "extracted_amount",
    "evidence",
    "model_says_real_order",
    "HUMAN_value_cr",
    "HUMAN_is_real_order(y/n)",
    "HUMAN_notes",
]


def default_path() -> Path:
    return settings.out_dir / "label_sample_order_win.csv"


def sample(
    n: int = 30, event_type: str = "ORDER_WIN", seed: int = 7, path: Path | None = None
) -> Path:
    """Random, reproducible sample of original (non-revision) filings of one event type."""
    path = path or default_path()
    with session() as s:
        rows = s.execute(
            select(Announcement, AnnouncementExtract, Instrument)
            .join(AnnouncementExtract, AnnouncementExtract.announcement_id == Announcement.id)
            .outerjoin(Instrument, Instrument.isin == Announcement.isin)
            .where(Announcement.event_type == event_type, Announcement.revision_of.is_(None))
            .order_by(Announcement.id)
        ).all()
    random.Random(seed).shuffle(rows)
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("w", newline="", encoding="utf-8-sig") as f:  # utf-8-sig so Excel shows ₹
        w = csv.writer(f)
        w.writerow(COLUMNS)
        for a, e, i in rows[:n]:
            w.writerow(
                [
                    a.id,
                    a.filed_on.isoformat(),
                    (i.name if i else a.company_name) or "",
                    ((i.nse_symbol or i.bse_symbol) if i else "") or "",
                    i.mcap_cr if i and i.mcap_cr else "",
                    " ".join((a.headline or "").split())[:300],
                    (PDF_BASES[0] + a.attachment) if a.attachment else "",
                    e.method,
                    e.model or "",
                    "" if e.value_cr is None else e.value_cr,
                    e.currency or "",
                    "" if e.amount is None else e.amount,
                    " ".join((e.evidence or "").split())[:300],
                    "" if e.is_material_event is None else ("y" if e.is_material_event else "n"),
                    "",
                    "",
                    "",
                ]
            )
    return path


@dataclass(frozen=True)
class Accuracy:
    labelled: int
    value_right: int
    value_wrong: int
    real_order_flag_right: int
    real_order_flag_checked: int
    wrong_ids: tuple[int, ...]

    @property
    def value_accuracy(self) -> float | None:
        return self.value_right / self.labelled if self.labelled else None


def _num(v: str) -> float | None:
    v = (v or "").replace(",", "").strip()
    try:
        return float(v) if v else None
    except ValueError:
        return None


def is_right(extracted: float | None, human: float | None, tol: float = 0.01) -> bool:
    if human is None:
        return extracted is None
    if extracted is None:
        return False
    return abs(extracted - human) <= max(tol * abs(human), 0.01)


def score(path: Path | None = None) -> Accuracy:
    """Only rows where the human filled the real-order column count as labelled."""
    path = path or default_path()
    labelled = right = flag_right = flag_checked = 0
    wrong: list[int] = []
    with path.open(encoding="utf-8-sig", newline="") as f:
        for row in csv.DictReader(f):
            real = (row.get("HUMAN_is_real_order(y/n)") or "").strip().lower()
            if real not in {"y", "n"}:
                continue
            labelled += 1
            human = _num(row.get("HUMAN_value_cr", "")) if real == "y" else None
            if is_right(_num(row.get("extracted_value_cr", "")), human):
                right += 1
            else:
                wrong.append(int(row["announcement_id"]))
            model_flag = (row.get("model_says_real_order") or "").strip().lower()
            if model_flag in {"y", "n"}:
                flag_checked += 1
                flag_right += model_flag == real
    return Accuracy(labelled, right, labelled - right, flag_right, flag_checked, tuple(wrong))
