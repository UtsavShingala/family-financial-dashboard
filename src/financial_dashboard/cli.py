"""financial-dashboard command line. Commands are added phase by phase."""

from datetime import date, datetime

import typer

app = typer.Typer(
    help="Family Financial Dashboard — corporate filing intelligence.", no_args_is_help=True
)
db_app = typer.Typer(help="Database migrations.", no_args_is_help=True)
app.add_typer(db_app, name="db")

COLLECTORS = (
    "instruments",
    "industries",
    "index_members",
    "flows",
    "shareholding",
    "fundamentals",
    "fundamentals_wide",
    "eod",
    "bse_eod",
    "holidays",
    "board_meetings",
    "corporate_actions",
    "deals",
    "amfi",
    "rss",
)


SYMBOLS_OPT = typer.Option(None, "--symbol", "-s", help="for `bars`: NSE symbols")


def _day(value: str | None) -> date:
    from financial_dashboard.core.time import today_ist

    return datetime.strptime(value, "%Y-%m-%d").date() if value else today_ist()


@app.callback()
def main() -> None:
    """Family Financial Dashboard command line."""
    from financial_dashboard.core.logging import configure

    configure()


@app.command()
def version() -> None:
    """Print the package version."""
    from importlib.metadata import version as _v

    typer.echo(_v("financial-dashboard"))


@db_app.command("upgrade")
def db_upgrade() -> None:
    """Apply migrations (alembic upgrade head)."""
    from alembic import command
    from alembic.config import Config

    from financial_dashboard.core.settings import settings

    cfg = Config(str(settings.config_dir.parent / "alembic.ini"))
    command.upgrade(cfg, "head")
    typer.echo("database up to date")


@db_app.command("copy-from-sqlite")
def db_copy_from_sqlite(
    to: str = typer.Option(..., help="target URL, e.g. postgresql+psycopg://user:pw@host/db"),
    source: str = typer.Option(None, help="source URL; default is the SQLite file in DATA_DIR"),
) -> None:
    """Copy every table into another database (idempotent). Run `db upgrade` on the target first."""
    from financial_dashboard.core.settings import settings
    from financial_dashboard.db.copy import copy_all

    src = source or f"sqlite:///{(settings.data_dir / 'financial_dashboard.sqlite').as_posix()}"
    report = copy_all(src, to)
    for t, r in report.items():
        typer.echo(f"  {t:<22} source={r['source']:<7} target={r['target']}")
    bad = {t: r for t, r in report.items() if r["target"] < r["source"]}
    if bad:
        typer.echo(f"INCOMPLETE: {bad}")
        raise typer.Exit(1)
    typer.echo("copy complete")


@app.command()
def process(
    day: str = typer.Option(None, help="YYYY-MM-DD, default today (IST)"),
    refresh: bool = typer.Option(False, help="re-sweep BSE even if the day is on disk"),
    reextract: bool = typer.Option(False, help="re-run extraction on already processed filings"),
) -> None:
    """Sweep BSE for a day, persist, classify, extract, score. (Slice 0's run-today, DB-backed.)"""
    from financial_dashboard.jobs.pipeline import process_day
    from financial_dashboard.jobs.runner import run_job
    from financial_dashboard.read.events import day_events

    d = _day(day)
    s = run_job("bse_sweep", process_day, d, refresh=refresh, reextract=reextract)
    if not s:
        raise typer.Exit(1)
    typer.echo(
        f"{s['day']}: {s['filings']} filings, {s['passed_stage1']} passed stage 1, "
        f"{s['with_value']} newly valued, {s['llm_calls']} model calls, "
        f"{s['llm_pending']} awaiting a model, {s['bars']} intraday bars"
    )
    for e in day_events(d)[:15]:
        o, sc = e["order"], e["score"]
        val = f"₹{o['value_cr']:,.0f} cr" if o and o["value_cr"] is not None else "value ?"
        ratio = (
            f"{sc['order_to_mcap']:.0%} of mcap" if sc["order_to_mcap"] is not None else "ratio ?"
        )
        rev = " (revision)" if e["revision_of"] else ""
        typer.echo(
            f"  {e['symbol'] or '?':<12} {e['event_type']:<13} {e['group'] or '?':<3} {val:>14}  {ratio:>14}  {sc['tier']}{rev}"
        )


@app.command("run-today", hidden=True)
def run_today(day: str = typer.Option(None), refresh: bool = typer.Option(False)) -> None:
    """Alias kept from Slice 0."""
    process(day=day, refresh=refresh, reextract=False)


@app.command()
def collect(
    name: str = typer.Argument(..., help="one of: " + ", ".join(COLLECTORS) + ", bars"),
    day: str = typer.Option(None, help="YYYY-MM-DD where the collector takes a day"),
    symbols: list[str] = SYMBOLS_OPT,
) -> None:
    """Run one collector once, recorded in job_run like a scheduled run."""
    from financial_dashboard.jobs import collect as jobs
    from financial_dashboard.jobs.runner import run_job

    if name == "bars":
        result = run_job("bars", jobs.collect_bars, symbols or [])
    elif name in COLLECTORS:
        fn = getattr(jobs, f"collect_{name}")
        if name == "holidays":
            result = run_job(name, fn, _day(day).year)
        elif name in (
            "rss",
            "industries",
            "index_members",
            "fundamentals",
            "fundamentals_wide",
            "flows",
            "shareholding",
        ):
            result = run_job(name, fn)
        else:
            result = run_job(name, fn, _day(day))
    else:
        raise typer.BadParameter(
            f"unknown collector {name!r}; choose from {COLLECTORS + ('bars',)}"
        )
    typer.echo(result)
    if result is None:
        raise typer.Exit(1)


@app.command()
def reconcile(days: int = typer.Option(7, help="how many days back to verify")) -> None:
    """Compare our filing counts and price days with the exchanges; repair what is short."""
    from financial_dashboard.jobs.reconcile import run
    from financial_dashboard.jobs.runner import run_job

    result = run_job("reconcile", run, days)
    typer.echo(result)
    if result is None:
        raise typer.Exit(1)


@app.command()
def sectors() -> None:
    """Fill sectors from config/sectors.yaml and list holdings that still have none."""
    from financial_dashboard.jobs.collect import apply_sector_file
    from financial_dashboard.jobs.runner import run_job

    typer.echo(run_job("sectors", apply_sector_file))


@app.command()
def passages(
    limit: int = typer.Option(None, help="stop after this many vectors (for a trial run)"),
) -> None:
    """Add new filings and news to the co-pilot's search index. Safe to stop and run again."""
    from financial_dashboard.jobs.passages import build
    from financial_dashboard.jobs.runner import run_job

    typer.echo(run_job("passages", build, limit))


@app.command("expected-moves")
def expected_moves(
    symbols: str = typer.Option(
        None, help="comma-separated stocks, instead of holdings with results soon"
    ),
) -> None:
    """Options-implied expected moves (2 NSE requests per stock with options)."""
    from financial_dashboard.jobs.collect import collect_expected_moves
    from financial_dashboard.jobs.runner import run_job

    named = [x.strip().upper() for x in symbols.split(",") if x.strip()] if symbols else None
    typer.echo(run_job("expected_moves", collect_expected_moves, named))


@app.command("symbol-changes")
def symbol_changes() -> None:
    """Load NSE's list of ticker renames (one small file), so renamed companies keep their history."""
    from financial_dashboard.jobs.collect import collect_symbol_changes
    from financial_dashboard.jobs.runner import run_job

    typer.echo(run_job("symbol_changes", collect_symbol_changes))


@app.command("backfill-prices")
def backfill_prices(
    days_back: int = typer.Option(370, help="how far back to go, in calendar days"),
    max_days: int = typer.Option(None, help="stop after this many days (for a trial run)"),
    pause: float = typer.Option(20.0, help="seconds to wait between days"),
    since: str = typer.Option(
        None, help="load every missing day from this date (YYYY-MM-DD; never before 2020-01-01)"
    ),
) -> None:
    """Load past NSE daily prices, one day at a time. Safe to stop and run again."""
    from datetime import date
    from functools import partial

    from financial_dashboard.jobs.backfill import backfill_prices as run
    from financial_dashboard.jobs.runner import run_job

    start = date.fromisoformat(since) if since else None
    typer.echo(run_job("backfill_prices", partial(run, since=start), days_back, max_days, pause))


@app.command("fill-history")
def fill_history(
    step: str = typer.Argument(
        ..., help="corporate_actions | deals | announcements | results (run one at a time)"
    ),
    symbols: str = typer.Option(None, help="results only: comma-separated symbols, for a trial"),
) -> None:
    """One-off history for the events module, 20-25 s between NSE requests. Safe to stop and
    run again: finished months, days and companies are skipped."""
    from functools import partial

    from financial_dashboard.jobs.history import STEPS
    from financial_dashboard.jobs.runner import run_job

    if step not in STEPS:
        raise typer.BadParameter(f"choose one of {', '.join(STEPS)}")
    fn = STEPS[step]
    if symbols and step == "results":
        fn = partial(fn, symbols=symbols.split(","))
    typer.echo(run_job(f"fill_{step}", fn))


@app.command()
def replay() -> None:
    """Test the price warnings on history (about a minute). On demand, not scheduled."""
    from financial_dashboard.jobs.replay import run
    from financial_dashboard.jobs.runner import run_job

    typer.echo(run_job("replay", run))


@app.command()
def forecast() -> None:
    """Run the Forecast lab (about ten minutes of CPU). On demand, needs the `forecast` extra."""
    from financial_dashboard.jobs.forecast import run
    from financial_dashboard.jobs.runner import run_job

    typer.echo(run_job("forecast", run))


@app.command("repair-session")
def repair_session(
    day: str = typer.Argument(..., help="the trading day to load, YYYY-MM-DD"),
    from_file: str = typer.Option(None, help="the day whose file NSE put this session in"),
    legacy: bool = typer.Option(False, help="read NSE's older CM bhavcopy instead"),
) -> None:
    """Load one trading day the backfill missed (one or two requests)."""
    from datetime import date

    from financial_dashboard.jobs.backfill import repair_session as run
    from financial_dashboard.jobs.runner import run_job

    file_day = date.fromisoformat(from_file) if from_file else None
    typer.echo(run_job("repair_session", run, date.fromisoformat(day), file_day, legacy))


@app.command("backfill-bse")
def backfill_bse(
    days_back: int = typer.Option(370, help="how far back to go, in calendar days"),
    max_days: int = typer.Option(None, help="stop after this many days (for a trial run)"),
    pause: float = typer.Option(3.0, help="seconds to wait between days"),
) -> None:
    """Load past BSE daily prices for the companies NSE does not list."""
    from financial_dashboard.jobs.backfill import backfill_bse as run
    from financial_dashboard.jobs.runner import run_job

    typer.echo(run_job("backfill_bse", run, days_back, max_days, pause))


@app.command()
def doctor() -> None:
    """Check that the data can be trusted: fresh, complete, no copied days, backed up."""
    from financial_dashboard.measure.doctor import run_checks, summary

    result = summary(run_checks())
    for f in result["findings"]:
        typer.echo(f"  [{f['status']:<4}] {f['title']}: {f['detail']}")
    typer.echo(f"overall: {result['status']}")
    if result["status"] == "fail":
        raise typer.Exit(1)


@app.command()
def tidy() -> None:
    """Delete week-old temporary files and old job records. The database keeps the information."""
    from financial_dashboard.jobs.runner import run_job
    from financial_dashboard.jobs.tidy import run

    typer.echo(run_job("tidy", run))


@app.command()
def backup() -> None:
    """Dump the database to data/backup (and to BACKUP_COPY_DIR when set)."""
    from financial_dashboard.jobs.backup import run
    from financial_dashboard.jobs.runner import run_job

    result = run_job("backup", run)
    typer.echo(result)
    if result is None:
        raise typer.Exit(1)


@app.command()
def outcomes() -> None:
    """Compute forward returns (1d / 5d / 20d vs market) for scored events."""
    from financial_dashboard.jobs.runner import run_job
    from financial_dashboard.measure.outcomes import compute

    typer.echo(run_job("outcomes", compute))


@app.command("label-sample")
def label_sample(
    n: int = typer.Option(30, help="how many filings"),
    event_type: str = typer.Option("ORDER_WIN"),
) -> None:
    """Write a CSV of filings with what was extracted, for a human to fill in the truth."""
    from financial_dashboard.measure.labels import sample

    path = sample(n=n, event_type=event_type)
    typer.echo(f"wrote {path}")
    typer.echo("fill the three HUMAN_ columns (open each PDF), save, then run: label-score")


@app.command("label-score")
def label_score() -> None:
    """Score extraction against the hand-filled sheet. Phase 2 target: >= 85% values right."""
    from financial_dashboard.measure.labels import default_path, score

    a = score()
    if not a.labelled:
        typer.echo(f"no labelled rows yet in {default_path()}")
        raise typer.Exit(1)
    typer.echo(
        f"labelled {a.labelled}: values right {a.value_right}, wrong {a.value_wrong} "
        f"-> {a.value_accuracy:.0%}"
    )
    if a.real_order_flag_checked:
        typer.echo(
            f"model real-order flag right on {a.real_order_flag_right} of "
            f"{a.real_order_flag_checked}"
        )
    if a.wrong_ids:
        typer.echo(f"wrong announcement ids: {list(a.wrong_ids)}")


# 8210 for the API and 3210 for the website: 8000 and 3000 belong to another project on this PC.
# The website reads the same number from web/next.config.ts (API_URL).
API_PORT = 8210


@app.command()
def serve(
    port: int = typer.Option(API_PORT, help="port for the API"),
    # On Windows the reloader restarts the server with a Ctrl+C, which only arrives when the API
    # runs in a console window. Started in the background, use no --reload and restart it instead.
    reload: bool = typer.Option(False, help="restart when the code changes (run it in a terminal)"),
) -> None:
    """Run the API. The website in web/ talks to it."""
    from pathlib import Path

    import uvicorn

    src = Path(__file__).resolve().parents[1]
    uvicorn.run(
        "financial_dashboard.api.main:app",
        host="127.0.0.1",
        port=port,
        reload=reload,
        reload_dirs=[str(src)] if reload else None,
    )


@app.command("copilot-serve")
def copilot_serve(port: int = typer.Option(8211)) -> None:
    """The co-pilot alone, as its own small service. The dashboard does not need it running."""
    import uvicorn

    uvicorn.run("financial_dashboard.api.copilot_app:app", host="127.0.0.1", port=port)


@app.command()
def ask(question: str) -> None:
    """Ask the co-pilot from the terminal."""
    from financial_dashboard.copilot.service import ask as run

    for e in run(question):
        if e["event"] == "meta":
            typer.echo(f"[{e['title']}]")
        elif e["event"] in ("line", "summary"):
            typer.echo(("  - " if e.get("item") else "") + e["text"].replace("**", ""))
        elif e["event"] == "done":
            typer.echo(f"({e['ms']} ms)")


@app.command("copilot-eval")
def copilot_eval(show: bool = typer.Option(False, help="list the questions it got wrong")) -> None:
    """Score the co-pilot on questions held back from tuning. Quote these; never tune on them."""
    from financial_dashboard.copilot.evaluate import report

    typer.echo(report(show))


@app.command()
def scheduler() -> None:
    """Run every collector on its cadence (config/schedules.yaml). Blocks until Ctrl+C."""
    from financial_dashboard.jobs.scheduler import main as run

    run()


@app.command()
def health() -> None:
    """Last run per job."""
    from financial_dashboard.read.health import latest_runs

    for r in latest_runs():
        state = "ok" if r["ok"] else ("FAILED" if r["ok"] is False else "running")
        typer.echo(
            f"  {r['job']:<20} {state:<8} {r['finished_at'] or r['started_at']}  {r['message'] or ''}"
        )


if __name__ == "__main__":
    app()
