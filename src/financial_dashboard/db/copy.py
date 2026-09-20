"""One-off, idempotent copy of every table from one database to another (SQLite -> Postgres).

Two things a naive copy gets wrong:

1. Time zones. SQLite cannot store an offset, so an aware datetime is saved as its bare wall-clock
   fields. Filing times and price-bar times were written in IST; every bookkeeping column was
   written in UTC. Each naive value is re-labelled with the zone it was written in before it goes
   into a `timestamptz` column; otherwise every filing would shift by 5h30.
2. `announcement.revision_of` points at another announcement whose id may be *higher* (BSE lists
   newest first, so the original often got the later id). Rows go in with the link empty and the
   links are set in a second pass.

Re-running is safe: rows that already exist are skipped on their primary key.
"""

import logging
from datetime import UTC

from sqlalchemy import DateTime, Integer, create_engine, func, select, text, update
from sqlalchemy.dialects import postgresql, sqlite

from financial_dashboard.core.time import IST
from financial_dashboard.db.models import Base

log = logging.getLogger(__name__)

IST_COLUMNS = {
    ("announcement", "filed_at"),
    ("intraday_bar", "ts"),
    ("intraday_bar", "fetched_at"),  # written with a naive local now()
}
DEFERRED_LINKS = {"announcement": "revision_of"}


def copy_all(src_url: str, dst_url: str, chunk: int = 1000) -> dict[str, dict[str, int]]:
    src, dst = create_engine(src_url, future=True), create_engine(dst_url, future=True)
    insert = postgresql.insert if dst.dialect.name == "postgresql" else sqlite.insert
    report: dict[str, dict[str, int]] = {}

    for table in Base.metadata.sorted_tables:
        dt_cols = [c.name for c in table.columns if isinstance(c.type, DateTime)]
        pk = [c.name for c in table.primary_key.columns]
        link = DEFERRED_LINKS.get(table.name)
        links: list[dict] = []
        read = 0

        with src.connect() as s, dst.begin() as d:
            batch: list[dict] = []

            def flush(rows: list[dict], conn=d, tbl=table, keys=pk) -> None:
                if rows:
                    conn.execute(
                        insert(tbl).values(rows).on_conflict_do_nothing(index_elements=keys)
                    )

            for row in s.execute(select(table)).mappings():
                r = dict(row)
                for c in dt_cols:
                    v = r[c]
                    if v is not None and v.tzinfo is None:
                        r[c] = v.replace(tzinfo=IST if (table.name, c) in IST_COLUMNS else UTC)
                if link and r.get(link) is not None:
                    links.append({"row_id": r[pk[0]], "target": r[link]})
                    r[link] = None
                batch.append(r)
                read += 1
                if len(batch) >= chunk:
                    flush(batch)
                    batch = []
            flush(batch)

            if link and links:
                col = table.c[link]
                for ln in links:
                    d.execute(
                        update(table)
                        .where(table.c[pk[0]] == ln["row_id"], col.is_(None))
                        .values({link: ln["target"]})
                    )

            # explicit ids were inserted, so move the identity sequence past them
            if dst.dialect.name == "postgresql" and len(pk) == 1:
                id_col = table.c[pk[0]]
                if isinstance(id_col.type, Integer) and id_col.autoincrement in (True, "auto"):
                    d.execute(
                        text(
                            f"SELECT setval(pg_get_serial_sequence('{table.name}', '{pk[0]}'), "
                            f"COALESCE((SELECT MAX({pk[0]}) FROM {table.name}), 1))"
                        )
                    )
            written = d.execute(select(func.count()).select_from(table)).scalar_one()

        report[table.name] = {"source": read, "target": written}
        log.info("%-22s source=%-7d target=%d", table.name, read, written)
    return report
