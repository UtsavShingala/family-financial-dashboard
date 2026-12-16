"""FastAPI app: auth, read-only data routes, health, and a plain HTML debug page at /."""

from datetime import date
from html import escape

from fastapi import Depends, FastAPI
from fastapi.responses import HTMLResponse

from financial_dashboard.api import auth
from financial_dashboard.api.routers import copilot, data, portfolio
from financial_dashboard.classify.stage1 import event_types
from financial_dashboard.copilot.service import warm_up
from financial_dashboard.core.settings import settings
from financial_dashboard.core.time import today_ist
from financial_dashboard.read.events import day_events
from financial_dashboard.read.health import latest_runs

app = FastAPI(title="Family Financial Dashboard", version="0.3.0", lifespan=warm_up)
app.include_router(auth.router)
app.include_router(data.router)
app.include_router(portfolio.router)
app.include_router(copilot.router)


@app.get("/health")
@app.get("/api/health")
def health() -> dict:
    runs = latest_runs()
    return {
        "ok": all(r["ok"] is not False for r in runs),
        "today": today_ist().isoformat(),
        "llm_enabled": settings.llm_enabled,
        "auth_required": auth.auth_required(),
        "jobs": runs,
    }


def _pct(v: float | None) -> str:
    return "—" if v is None else f"{v:+.1f}%"


@app.get("/", response_class=HTMLResponse, dependencies=[Depends(auth.require_user)])
def page(day: date | None = None, type: str | None = None) -> str:
    """Debug view of the day's list. The real dashboard is the Next.js app in web/."""
    d = day or today_ist()
    events = day_events(d, event_type=type, include_revisions=False)
    rows = []
    for e in events:
        o, sc, mv, pr = e["order"], e["score"], e["moved"], e["precedent"]
        val = (
            f"₹{o['value_cr']:,.1f} cr"
            if o and o["value_cr"] is not None
            else (f"{o['currency']} {o['amount']:,.1f} {o['unit']}" if o else "—")
        )
        ratio = f"{sc['order_to_mcap']:.0%}" if sc["order_to_mcap"] is not None else "—"
        mcap = f"₹{e['mcap_cr']:,.0f} cr" if e["mcap_cr"] else "—"
        badge = "SME" if e["is_sme"] else (e["group"] or "")
        when = e["filed_at"][11:16] + (" mkt" if e["in_market_hours"] else " after")
        if mv:
            moved = (
                f"{_pct(mv['stock_pct'])}<br><small>vs mkt {_pct(mv['vs_market_pct'])} · "
                f"{mv['sessions']}d</small>"
            )
        elif e["moved_reason"] == "no_price_data":
            moved = "<small>no price data (not on NSE)</small>"
        else:
            moved = "<small>next session not closed yet</small>"
        prec = (
            f"<br><small>last {pr['n']}: median 5d {_pct(pr['median_ret_5d'])}, "
            f"{pr['gave_back']} gave it back</small>"
            if pr
            else ""
        )
        link = f'<a href="{escape(e["pdf_url"])}" target="_blank">PDF</a>' if e["pdf_url"] else ""
        text = e["summary"] or e["headline"][:180]
        quote = (
            f"<br><span class='ev'>“{escape(o['evidence'][:220])}”</span>"
            if o and o["evidence"]
            else ""
        )
        flag = " <small>(model pending)</small>" if e["llm_pending"] else ""
        rows.append(
            f"<tr class='{sc['tier'].lower()}'><td>{escape(e['symbol'] or '?')}<br>"
            f"<small>{escape(e['name'])}</small></td><td><small>{e['event_type']}</small></td>"
            f"<td>{badge}</td><td>{mcap}</td><td>{val}</td>"
            f"<td><b>{ratio}</b><br><small>{sc['tier']} · {sc['materiality']:.2f}</small></td>"
            f"<td>{moved}{prec}</td><td><small>{when}</small></td><td>{link}</td>"
            f"<td>{escape(text)}{flag}{quote}</td></tr>"
        )
    body = "\n".join(rows) or "<tr><td colspan=10>no material filings</td></tr>"
    types = " · ".join(f'<a href="/?day={d}&type={t}">{t}</a>' for t in event_types())
    return f"""<!doctype html><html><head><meta charset="utf-8"><title>Filings that matter {d}</title>
<style>
body{{font-family:system-ui,sans-serif;margin:24px;max-width:1400px}}
table{{border-collapse:collapse;width:100%}} td,th{{border-bottom:1px solid #ddd;padding:6px 8px;vertical-align:top;font-size:14px}}
th{{text-align:left;background:#f5f5f5}} .ev{{color:#666;font-size:12px}}
tr.extreme td b{{color:#b00}} tr.very_high td b{{color:#d60}} tr.high td b{{color:#080}} tr.not_material{{opacity:.5}}
</style></head><body>
<h2>Filings that matter — {d}{f" · {type}" if type else ""}</h2>
<p>Debug view. {len(events)} filings, ranked by materiality (size vs market cap, event type, novelty).
"Moved" is the change since the close before the first session that could trade the news.
This page shows what was filed and how big it is; it does not predict direction.
<a href="/?day={d}">all</a> · {types} · <a href="/health">health</a></p>
<table><tr><th>Company</th><th>Type</th><th>Grp</th><th>Mcap</th><th>Value</th><th>Ratio</th><th>Moved</th><th>Filed</th><th></th><th>What happened</th></tr>
{body}</table></body></html>"""
