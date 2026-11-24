from datetime import UTC, date, datetime, timedelta

from financial_dashboard.measure.doctor import (
    FAIL,
    OK,
    WARN,
    Finding,
    check_backup,
    check_day_sizes,
    check_duplicate_days,
    check_holdings_priced,
    check_impossible_prices,
    check_isin_coverage,
    check_jobs,
    check_prices_fresh,
    summary,
)

MON = date(2026, 9, 21)
NOW = datetime(2026, 9, 21, 6, 0, tzinfo=UTC)


def test_friday_prices_on_a_monday_are_up_to_date():
    assert check_prices_fresh(date(2026, 9, 18), MON, set()).status == OK


def test_one_missing_session_warns_and_two_fail():
    assert check_prices_fresh(date(2026, 9, 17), MON, set()).status == WARN
    f = check_prices_fresh(date(2026, 9, 16), MON, set())
    assert f.status == FAIL and "17 Sep" in f.detail and "18 Sep" in f.detail


def test_a_known_holiday_is_not_a_missing_day():
    assert check_prices_fresh(date(2026, 9, 17), MON, {date(2026, 9, 18)}).status == OK


def test_no_prices_at_all_fails():
    assert check_prices_fresh(None, MON, set()).status == FAIL


def test_the_holiday_copy_bug_is_caught_by_matching_fingerprints():
    days = [
        (date(2026, 4, 29), 5.0e9, 1.20e6),
        (date(2026, 4, 30), 5.2e9, 1.21e6),
        (date(2026, 5, 1), 5.2e9, 1.21e6),  # same volume and same closes: a copy
        (date(2026, 5, 4), 4.9e9, 1.19e6),
    ]
    f = check_duplicate_days(days)
    assert f.status == FAIL and "01 May 2026" in f.detail
    assert check_duplicate_days(days[:2]).status == OK


def test_a_thin_day_is_flagged_against_the_usual_size():
    sizes = {date(2026, 9, d): 3200 for d in range(1, 9)}
    assert check_day_sizes(sizes).status == OK
    sizes[date(2026, 9, 9)] = 1500
    f = check_day_sizes(sizes)
    assert f.status == WARN and "09 Sep" in f.detail


def test_impossible_prices_scale_from_warn_to_fail():
    assert check_impossible_prices(0, 90_000).status == OK
    assert check_impossible_prices(3, 90_000).status == WARN
    assert check_impossible_prices(500, 90_000).status == FAIL


def test_isin_coverage_under_97_percent_warns():
    assert check_isin_coverage(995, 1000).status == OK
    assert check_isin_coverage(900, 1000).status == WARN
    assert check_isin_coverage(0, 0).status == WARN


def run(job, ok=True, minutes_ago=5, message=""):
    at = NOW - timedelta(minutes=minutes_ago)
    return {"job": job, "ok": ok, "finished_at": at, "started_at": at, "message": message}


def test_a_failed_collector_fails_and_names_itself():
    f = check_jobs([run("bse_sweep"), run("eod", ok=False, message="HTTP 403")], NOW)
    assert f.status == FAIL and "eod" in f.detail and "HTTP 403" in f.detail


def test_a_bse_refusal_is_not_a_failed_collector():
    refused = "RuntimeError: BSE answered nothing for the first 5 companies; it is probably ref"
    f = check_jobs([run("nse_sweep"), run("fundamentals_wide", ok=False, message=refused)], NOW)
    assert f.status != FAIL
    nse_403 = "HTTPStatusError: 403 for https://www.nseindia.in/api/x"
    assert check_jobs([run("nse_sweep"), run("eod", ok=False, message=nse_403)], NOW).status == FAIL


def test_a_quiet_scheduler_warns_with_the_age_of_the_last_sweep():
    f = check_jobs([run("bse_sweep", minutes_ago=30 * 60)], NOW)
    assert f.status == WARN and "30.0 hours" in f.detail


def test_a_sweep_from_this_morning_is_normal_now_that_bse_is_asked_rarely():
    f = check_jobs([run("bse_sweep", minutes_ago=15 * 60)], NOW)
    assert f.status == OK and "15.0 hours" in f.detail


def test_the_doctors_own_failure_does_not_keep_it_failing():
    assert check_jobs([run("bse_sweep"), run("doctor", ok=False)], NOW).status == OK


def test_a_sweep_that_never_ran_fails():
    assert check_jobs([], NOW).status == FAIL


def test_backup_states():
    assert check_backup(None, False).status == FAIL
    assert check_backup(50, True).status == WARN
    same_disk = check_backup(3, False)
    assert same_disk.status == WARN and "BACKUP_COPY_DIR" in same_disk.detail
    assert check_backup(3, True).status == OK


def test_holdings_without_a_price_are_named():
    assert check_holdings_priced([], 7).status == OK
    f = check_holdings_priced(["XYZ"], 7)
    assert f.status == WARN and "XYZ" in f.detail


def test_summary_takes_the_worst_status():
    ok, warn, fail = (Finding("c", s, "t", "d") for s in (OK, WARN, FAIL))
    assert summary([ok, ok])["status"] == OK
    assert summary([ok, warn])["status"] == WARN
    s = summary([ok, warn, fail])
    assert s["status"] == FAIL and (s[OK], s[WARN], s[FAIL]) == (1, 1, 1)


def test_an_nse_sweep_counts_as_filings_arriving_while_bse_is_quiet():
    f = check_jobs([run("bse_sweep", minutes_ago=40 * 60), run("nse_sweep", minutes_ago=60)], NOW)
    assert f.status == OK and "60 min" in f.detail


def test_a_missing_session_is_caught_from_prev_close():
    from financial_dashboard.measure.doctor import check_missing_sessions

    normal = (date(2026, 1, 30), date(2026, 1, 29), 2400, 3)  # three ex-dates that day
    after_budget_sunday = (date(2026, 2, 2), date(2026, 1, 30), 2400, 2000)
    assert check_missing_sessions([normal]).status == "ok"
    f = check_missing_sessions([normal, after_budget_sunday])
    assert f.status == "warn" and "30 Jan 2026 and 02 Feb 2026" in f.detail


def test_a_smaller_market_years_ago_is_not_a_thin_day():
    # 2,000 stocks a day back then and 3,400 now: each day is judged against its neighbours
    sizes = {date(2020, 1, 1) + timedelta(days=i): 2000 for i in range(60)}
    sizes |= {date(2026, 1, 1) + timedelta(days=i): 3400 for i in range(60)}
    assert check_day_sizes(sizes).status == OK
    sizes[date(2020, 1, 30)] = 900
    assert "30 Jan 2020" in check_day_sizes(sizes).detail


def test_only_scheduled_jobs_count():
    from financial_dashboard.measure.doctor import scheduled_jobs

    names = scheduled_jobs()
    assert {"eod", "nse_sweep", "backup", "results"} <= names
    assert "fundamentals" not in names  # taken off the schedule: its old failure must not linger
