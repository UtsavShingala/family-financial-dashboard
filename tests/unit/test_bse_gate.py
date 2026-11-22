from datetime import date

import httpx

from financial_dashboard.jobs import bse_gate

TODAY = date(2026, 11, 23)


def test_no_cool_down_means_go():
    assert bse_gate.decide({}, TODAY) == "go"


def test_after_a_refusal_one_test_a_day_then_skip():
    state = {"refused_since": "2026-09-23", "tested_on": "2026-11-22"}
    assert bse_gate.decide(state, TODAY) == "test"  # a new day: one try
    state["tested_on"] = TODAY.isoformat()
    assert bse_gate.decide(state, TODAY) == "skip"  # already tried today


def test_what_counts_as_a_refusal():
    req = httpx.Request("GET", "https://api.bseindia.com/BseIndiaAPI/api/x")
    assert bse_gate.is_refusal(
        httpx.HTTPStatusError("403", request=req, response=httpx.Response(403, request=req))
    )
    nse = httpx.Request("GET", "https://www.nseindia.in/api/x")
    assert not bse_gate.is_refusal(
        httpx.HTTPStatusError("403", request=nse, response=httpx.Response(403, request=nse))
    )
    assert bse_gate.is_refusal(
        RuntimeError("GET failed after retries: https://www.bseindia.com/download/BhavCopy")
    )
    assert bse_gate.is_refusal(
        RuntimeError("BSE answered nothing for the first 5 companies; it is probably refusing")
    )
    assert not bse_gate.is_refusal(ValueError("a parsing bug"))


def test_the_wrapper_skips_quietly_and_records(tmp_path, monkeypatch):
    monkeypatch.setattr(bse_gate.settings, "data_dir", tmp_path)
    monkeypatch.setattr(bse_gate, "today_ist", lambda: TODAY)
    calls = []

    def refused():
        calls.append(1)
        req = httpx.Request("GET", "https://api.bseindia.com/x")
        raise httpx.HTTPStatusError("403", request=req, response=httpx.Response(403, request=req))

    job = bse_gate.guarded(refused)
    assert job() == {"skipped": "BSE still refusing (since 2026-11-23); next test tomorrow"}
    assert len(calls) == 1
    assert job() == {"skipped": "BSE cool-down: refused since 2026-11-23, tested today"}
    assert len(calls) == 1  # the second run did not ask BSE
    bse_gate.record(True, TODAY)
    assert bse_gate.decide(bse_gate._load(), TODAY) == "go"  # an answer ends the cool-down
