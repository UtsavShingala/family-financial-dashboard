from datetime import date

from financial_dashboard.collect.nse.eod import file_day
from financial_dashboard.jobs.backfill import plan_days

TODAY = date(2026, 9, 21)  # a Monday


def test_weekends_are_never_planned():
    days = plan_days(TODAY, 14, have=set(), closed=set())
    assert all(d.weekday() < 5 for d in days)
    assert date(2026, 9, 19) not in days and date(2026, 9, 20) not in days


def test_newest_day_comes_first_and_today_is_left_to_the_daily_job():
    days = plan_days(TODAY, 14, have=set(), closed=set())
    assert days[0] == date(2026, 9, 18)
    assert TODAY not in days
    assert days == sorted(days, reverse=True)


def test_days_we_have_and_known_holidays_are_skipped():
    have = {date(2026, 9, 18), date(2026, 9, 17)}
    closed = {date(2026, 9, 16)}
    days = plan_days(TODAY, 7, have, closed)
    assert days == [date(2026, 9, 15), date(2026, 9, 14)]


def test_nothing_to_do_when_everything_is_present():
    have = {date(2026, 9, d) for d in range(14, 19)}
    assert plan_days(TODAY, 7, have, closed=set()) == []


HEADER = b"SYMBOL, SERIES, DATE1, PREV_CLOSE, OPEN_PRICE\n"


def test_the_day_inside_a_delivery_file_is_read_from_its_first_row():
    data = HEADER + b"1018GS2026, GS, 30-Apr-2026, 103.40, 103.50\n"
    assert file_day(data) == date(2026, 4, 30)


def test_a_holiday_file_repeating_the_previous_session_does_not_match_the_holiday():
    data = HEADER + b"1018GS2026, GS, 30-Apr-2026, 103.40, 103.50\n"
    assert file_day(data) != date(2026, 5, 1)


def test_a_file_without_a_readable_date_gives_none():
    assert file_day(b"") is None
    assert file_day(b"<html>blocked</html>") is None
    assert file_day(HEADER + b"X, EQ, not-a-date, 1, 1\n") is None


def test_a_listed_weekend_session_is_planned():
    budget_sunday = date(2026, 2, 1)
    days = plan_days(date(2026, 2, 3), 5, have=set(), closed=set(), special={budget_sunday})
    assert budget_sunday in days
    assert date(2026, 1, 31) not in days  # an ordinary Saturday stays out


def test_special_sessions_are_read_from_config():
    from financial_dashboard.collect.nse.holidays import is_trading_day, special_sessions

    assert date(2026, 2, 1) in special_sessions()
    assert is_trading_day(date(2026, 2, 1))
    assert not is_trading_day(date(2026, 1, 31))


def test_nothing_before_2020_is_ever_planned():
    days = plan_days(date(2020, 1, 8), 30, have=set(), closed=set())
    assert min(days) == date(2020, 1, 1)
    assert all(d >= date(2020, 1, 1) for d in days)


def test_a_renamed_company_is_followed_back_through_its_old_tickers():
    from financial_dashboard.collect.nse.symbols import chain, parse

    rows = parse(
        b"NAME OF THE COMPANY,OLD SYMBOL,NEW SYMBOL,EFFECTIVE DATE\n"
        b"ETERNAL LIMITED,ZOMATO,ETERNAL,09-APR-2025\n"
        b"X LTD,OLDX,ZOMATO,01-JAN-2019\n"  # ZOMATO was some other company's ticker before
        b"BROKEN ROW,,NEW,01-JAN-2020\n"
    )
    assert len(rows) == 2
    changes = [(r["old_symbol"], r["new_symbol"], r["changed_on"]) for r in rows]
    assert chain(changes, "ETERNAL") == [("ZOMATO", date(2025, 4, 9)), ("OLDX", date(2019, 1, 1))]
    assert chain(changes, "TCS") == []
    # a loop in the data must not hang
    assert (
        chain([("A", "B", date(2020, 1, 1)), ("B", "A", date(2021, 1, 1))], "A")
        == [
            ("B", date(2021, 1, 1)),
            ("A", date(2020, 1, 1)),
        ][:1]
    )


def test_failures_are_waited_out_longer_each_time():
    from financial_dashboard.jobs.backfill import failure_pause

    assert [failure_pause(n) for n in (1, 2, 3, 9)] == [60, 120, 180, 300]
