from datetime import date

from financial_dashboard.collect.bse.scrip_master import Scrip
from financial_dashboard.jobs.reconcile import plan_repairs
from financial_dashboard.jobs.scheduler import JOBS, load_schedule
from financial_dashboard.normalise.instruments import build_rows

D17, D18, D19, D20 = (date(2026, 9, d) for d in (17, 18, 19, 20))


def test_plan_repairs_resweeps_short_and_missing_days_only():
    days = [D17, D18, D19, D20]
    db = {D17: 706, D18: 900, D20: 28}  # 18th short, 19th absent
    bse = {D17: 706, D18: 928, D19: 456, D20: None}  # BSE gave no answer for the 20th
    resweep, eod = plan_repairs(days, db, bse, trading_days={D17, D18}, bar_days={D18})
    assert resweep == [D18, D19]
    assert eod == [D17]  # trading day without bars; weekend days never requested


def test_plan_repairs_ignores_days_where_we_hold_more_than_bse():
    resweep, _ = plan_repairs([D18], {D18: 930}, {D18: 928}, set(), set())
    assert resweep == []


def test_build_rows_prefers_active_and_adds_nse_only():
    scrips = {
        "1": Scrip("1", "AAA", "A Ltd", "INE1", "B", 100.0, None, "Suspended"),
        "2": Scrip("2", "AAA2", "A Ltd", "INE1", "A", 120.0, None, "Active"),
        "3": Scrip("3", "NOISIN", "No Isin Ltd", None, "X", None, None, "Active"),
        "4": Scrip("4", "SUSP", "Susp Ltd", "INE4", "B", 5.0, None, "Suspended"),
    }
    rows, skipped = build_rows(scrips, {"INE1": "AAANSE", "INE9": "NSEONLY"}, D18)
    by = {r["isin"]: r for r in rows}
    assert skipped == 1
    assert by["INE1"]["bse_scrip_cd"] == "2" and by["INE1"]["bse_status"] == "Active"
    assert by["INE1"]["nse_symbol"] == "AAANSE" and by["INE1"]["bse_symbol"] == "AAA2"
    assert by["INE4"]["bse_status"] == "Suspended" and by["INE4"]["is_illiquid"] is True
    assert by["INE9"]["nse_symbol"] == "NSEONLY" and "bse_scrip_cd" not in by["INE9"]


def test_every_scheduled_job_is_known_and_reconcile_is_scheduled():
    jobs = load_schedule()
    assert {spec["job"] for spec in jobs.values()} <= set(JOBS)
    assert any(spec["job"] == "reconcile" for spec in jobs.values())
    assert any(spec["job"] == "bse_sweep" for spec in jobs.values())


def test_dvr_share_class_is_left_unsized():
    scrips = {
        "1": Scrip(
            "1", "JISLJALEQS", "Jain Irrigation", "INE175A01038", "A", 2186.0, None, "Active"
        ),
        "2": Scrip(
            "2", "JISLDVREQS", "Jain Irrigation_DVR", "IN9175A01010", "A", 40.9, None, "Active"
        ),
    }
    by = {r["isin"]: r for r in build_rows(scrips, {}, D18)[0]}
    assert by["INE175A01038"]["mcap_cr"] == 2186.0 and by["INE175A01038"]["is_illiquid"] is False
    assert by["IN9175A01010"]["mcap_cr"] is None and by["IN9175A01010"]["is_illiquid"] is True


def test_price_repair_lists_only_missing_trading_days():
    from financial_dashboard.jobs.reconcile import missing_price_days

    days = [date(2026, 11, d) for d in range(5, 12)]
    trading = {date(2026, 11, d) for d in (5, 6, 8, 9, 11)}  # 8th: Diwali Muhurat, a Sunday
    have = {date(2026, 11, 6)}
    assert missing_price_days(days, trading, have) == [
        date(2026, 11, 5),
        date(2026, 11, 8),
        date(2026, 11, 9),
        date(2026, 11, 11),
    ]
