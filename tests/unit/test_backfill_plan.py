from datetime import date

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
