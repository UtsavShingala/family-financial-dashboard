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
