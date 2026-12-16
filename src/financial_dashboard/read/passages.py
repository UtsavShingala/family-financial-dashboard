"""Search over filings and news: by words, by meaning, and the two merged.

Words (PostgreSQL full text) are right for names, numbers and exact terms. Meaning (a small local
embedding model) finds "got a big government contract" in a filing that says "received a work order
from RVNL". Each gives its own ranking; reciprocal rank fusion adds 1 / (60 + place) from both, so
a passage near the top of either list wins without the two scores having to be comparable.
"""

import math
import threading
import time
from dataclasses import dataclass
from datetime import date

import numpy as np
from sqlalchemy import func, select, text

from financial_dashboard.core import embed
from financial_dashboard.db.models import Passage
from financial_dashboard.db.session import session

RRF_K = 60
POOL = 60  # candidates taken from each ranking before merging
REFRESH_S = 600


@dataclass(frozen=True)
class Hit:
    id: int
    kind: str
    symbol: str | None
    day: date
    title: str
    href: str | None
    source: str
    score: float


# PostgreSQL's own ranking gives "company" the weight of "railway". Here a passage scores the sum
# of its matched words' rarity (the idf half of BM25; the other half, how often a word repeats,
# says nothing in passages this short). Very common words cannot bring a passage in by themselves.
_LEXEMES = text("SELECT unnest(tsvector_to_array(to_tsvector('english', :q)))")
_HAVING = text("SELECT count(*) FROM passage WHERE words @@ CAST(:w AS tsquery)")
COMMON_SHARE = 0.10  # a word in more than a tenth of all passages only helps to rank
_df: dict[str, tuple[float, int]] = {}


def _quoted(word: str) -> str:
    return "'" + word.replace("'", "''") + "'"


def _rarity(s, q: str) -> list[tuple[str, float, bool]]:
    """(word stem, idf, common?) for the words of a question."""
    now = time.monotonic()
    if "" not in _df or now - _df[""][0] > REFRESH_S:
        _df[""] = (now, s.scalar(select(func.count()).select_from(Passage)) or 0)
    total = max(_df[""][1], 1)
    out = []
    for w in s.scalars(_LEXEMES, {"q": q}):
        if w not in _df or now - _df[w][0] > 24 * 3600:
            _df[w] = (now, s.scalar(_HAVING, {"w": _quoted(w)}) or 0)
        n = _df[w][1]
        if n:
            idf = math.log(1 + (total - n + 0.5) / (n + 0.5))
            out.append((w, idf, n > COMMON_SHARE * total))
    return out


class _Vectors:
    """Every vector in memory (about 90 MB for 60,000 passages), reloaded when new ones arrive.
    Stored as float16, held as float32: converting on every search took a quarter of a second."""

    def __init__(self) -> None:
        self.lock = threading.Lock()
        self.at = 0.0
        self.size = -1
        self.ids = np.empty(0, dtype=np.int64)
        self.m = np.empty((0, embed.DIM), dtype=np.float32)
        self.isin = np.empty(0, dtype="U12")
        self.day = np.empty(0, dtype="datetime64[D]")

    def load(self, s) -> "_Vectors":
        with self.lock:
            if self.size >= 0 and time.monotonic() - self.at < REFRESH_S:
                return self
            n = s.scalar(select(func.count(Passage.vector)))
            if n != self.size:
                rows = s.execute(
                    select(Passage.id, Passage.isin, Passage.day, Passage.vector).where(
                        Passage.vector.is_not(None)
                    )
                ).all()
                self.ids = np.array([r.id for r in rows], dtype=np.int64)
                self.isin = np.array([r.isin or "" for r in rows], dtype="U12")
                self.day = np.array([r.day for r in rows], dtype="datetime64[D]")
                raw = b"".join(r.vector for r in rows)
                self.m = np.frombuffer(raw, np.float16).reshape(-1, embed.DIM).astype(np.float32)
                self.size = n
            self.at = time.monotonic()
            return self


_vectors = _Vectors()


def by_words(s, q: str, isins: list[str] | None, since: date | None, n: int = POOL) -> list[int]:
    words = _rarity(s, q)
    rare = [w for w, _, common in words if not common] or [w for w, _, _ in words]
    if not rare:
        return []
    params: dict = {"any": " | ".join(_quoted(w) for w in rare), "isins": isins, "since": since}
    score = []
    for k, (w, idf, _) in enumerate(words):
        params[f"w{k}"], params[f"v{k}"] = _quoted(w), idf
        score.append(f"CASE WHEN p.words @@ CAST(:w{k} AS tsquery) THEN :v{k} ELSE 0 END")
    sql = f"""
        SELECT p.id FROM passage p
         WHERE p.words @@ CAST(:any AS tsquery)
           AND (CAST(:isins AS text[]) IS NULL OR p.isin = ANY(CAST(:isins AS text[])))
           AND (CAST(:since AS date) IS NULL OR p.day >= CAST(:since AS date))
         ORDER BY {" + ".join(score)} DESC, p.day DESC, p.id DESC LIMIT :n"""
    return list(s.scalars(text(sql), {**params, "n": n}))


def by_meaning(s, q: str, isins: list[str] | None, since: date | None, n: int = POOL) -> list[int]:
    v = embed.query(q)
    if v is None:
        return []
    x = _vectors.load(s)
    if not len(x.ids):
        return []
    scores = x.m @ v
    if isins is not None:
        scores[~np.isin(x.isin, isins)] = -np.inf
    if since is not None:
        scores[x.day < np.datetime64(since)] = -np.inf
    n = min(n, len(scores))
    top = np.argpartition(-scores, n - 1)[:n]
    top = top[np.argsort(-scores[top], kind="stable")]
    return [int(i) for i, s_ in zip(x.ids[top], scores[top], strict=True) if s_ > -np.inf]


def closeness(q: str) -> float | None:
    """How near the best passage anywhere is to the question, from the model: about 0.72-0.83 for
    something on record, below 0.70 for most things that are not. None without the model."""
    v = embed.query(q)
    if v is None:
        return None
    with session() as s:
        x = _vectors.load(s)
    return float((x.m @ v).max()) if len(x.ids) else None


def fuse(*rankings: list[int]) -> list[tuple[int, float]]:
    """Reciprocal rank fusion, best first. Pure."""
    score: dict[int, float] = {}
    for ranking in rankings:
        for place, i in enumerate(ranking):
            score[i] = score.get(i, 0.0) + 1 / (RRF_K + place + 1)
    return sorted(score.items(), key=lambda x: (-x[1], x[0]))


def search(
    q: str,
    isins: list[str] | None = None,
    since: date | None = None,
    k: int = 5,
    mode: str = "hybrid",  # hybrid | words | meaning
) -> list[Hit]:
    with session() as s:
        words = by_words(s, q, isins, since) if mode != "meaning" else []
        meaning = by_meaning(s, q, isins, since) if mode != "words" else []
        ranked = fuse(*(r for r in (words, meaning) if r))
        ids = [i for i, _ in ranked[: k * 3]]  # spares, as repeats of one story are dropped
        rows = {p.id: p for p in s.scalars(select(Passage).where(Passage.id.in_(ids)))}
        out, seen = [], set()
        for i, score in ranked[: k * 3]:
            p = rows[i]
            key = (p.symbol or "", p.title.lower()[:80])
            if key in seen:
                continue
            seen.add(key)
            out.append(Hit(p.id, p.kind, p.symbol, p.day, p.title, p.href, p.source, score))
            if len(out) == k:
                break
    return out
