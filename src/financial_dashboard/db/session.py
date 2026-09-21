"""Engine, sessions, and a dialect-neutral upsert. SQLite now, Postgres by changing DATABASE_URL."""

from collections.abc import Iterable, Iterator
from contextlib import contextmanager
from functools import lru_cache
from typing import Any

from sqlalchemy import Engine, create_engine, event
from sqlalchemy.dialects import postgresql, sqlite
from sqlalchemy.orm import Session, sessionmaker

from financial_dashboard.core.settings import settings


def database_url() -> str:
    if settings.database_url:
        return settings.database_url
    path = (settings.data_dir / "financial_dashboard.sqlite").as_posix()
    return f"sqlite:///{path}"


@lru_cache
def engine() -> Engine:
    url = database_url()
    kwargs = {"connect_args": {"timeout": 30}} if url.startswith("sqlite") else {}
    eng = create_engine(url, future=True, **kwargs)
    if url.startswith("sqlite"):

        @event.listens_for(eng, "connect")
        def _pragmas(dbapi_conn, _record):  # WAL = readers never block the writer
            cur = dbapi_conn.cursor()
            cur.execute("PRAGMA journal_mode=WAL")
            cur.execute("PRAGMA synchronous=NORMAL")
            cur.execute("PRAGMA foreign_keys=ON")
            cur.close()

    return eng


@lru_cache
def _factory() -> sessionmaker[Session]:
    return sessionmaker(bind=engine(), expire_on_commit=False, future=True)


@contextmanager
def session() -> Iterator[Session]:
    s = _factory()()
    try:
        yield s
        s.commit()
    except Exception:
        s.rollback()
        raise
    finally:
        s.close()


def upsert(
    s: Session,
    model: type,
    rows: Iterable[dict[str, Any]],
    conflict_cols: list[str],
    update_cols: list[str] | None = None,
    chunk: int = 500,
) -> int:
    """INSERT ... ON CONFLICT DO UPDATE for SQLite and Postgres. Returns rows sent."""
    rows = list(rows)
    if not rows:
        return 0
    # a multi-row VALUES needs identical keys on every row; pad missing ones with NULL
    keys: list[str] = []
    for r in rows:
        keys.extend(k for k in r if k not in keys)
    rows = [{k: r.get(k) for k in keys} for r in rows]
    # Postgres refuses one statement that updates the same row twice (CardinalityViolation), and
    # sources do repeat themselves: NSE once listed one board meeting twice in a single reply.
    # Keep the last row per key, which is what two separate updates would have left behind.
    rows = list({tuple(r.get(c) for c in conflict_cols): r for r in rows}.values())
    table = model.__table__
    dialect = s.get_bind().dialect.name
    insert = postgresql.insert if dialect == "postgresql" else sqlite.insert
    cols = update_cols if update_cols is not None else [c for c in keys if c not in conflict_cols]
    for i in range(0, len(rows), chunk):
        stmt = insert(table).values(rows[i : i + chunk])
        if cols:
            stmt = stmt.on_conflict_do_update(
                index_elements=conflict_cols, set_={c: getattr(stmt.excluded, c) for c in cols}
            )
        else:
            stmt = stmt.on_conflict_do_nothing(index_elements=conflict_cols)
        s.execute(stmt)
    return len(rows)
