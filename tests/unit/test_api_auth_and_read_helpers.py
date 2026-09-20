from fastapi.testclient import TestClient

from financial_dashboard.api import auth
from financial_dashboard.api.main import app
from financial_dashboard.core.settings import settings
from financial_dashboard.read.calendar import is_results_meeting
from financial_dashboard.read.stock import cap_bucket, price_stats


def test_open_when_no_password_is_configured(monkeypatch):
    monkeypatch.setattr(settings, "family_password", "")
    c = TestClient(app)
    assert c.get("/api/me").json() == {"auth_required": False, "authenticated": True}
    assert c.get("/api/search", params={"q": "a"}).json()["results"] == []  # too short: no DB hit


def test_password_gate_login_cookie_and_logout(monkeypatch):
    monkeypatch.setattr(settings, "family_password", "open-sesame")
    monkeypatch.setattr(settings, "jwt_secret", "test-secret")
    auth._failures.clear()
    c = TestClient(app)
    assert c.get("/api/search", params={"q": "a"}).status_code == 401
    assert c.get("/api/me").json() == {"auth_required": True, "authenticated": False}
    assert c.post("/api/login", json={"password": "nope"}).status_code == 401
    r = c.post("/api/login", json={"password": "open-sesame"})
    assert r.status_code == 200 and auth.COOKIE in r.cookies
    assert c.get("/api/me").json()["authenticated"] is True
    assert c.get("/api/search", params={"q": "a"}).status_code == 200
    c.post("/api/logout")
    assert c.get("/api/search", params={"q": "a"}).status_code == 401


def test_login_is_rate_limited(monkeypatch):
    monkeypatch.setattr(settings, "family_password", "open-sesame")
    auth._failures.clear()
    c = TestClient(app)
    codes = [c.post("/api/login", json={"password": "x"}).status_code for _ in range(10)]
    assert codes[: auth.MAX_FAILURES] == [401] * auth.MAX_FAILURES and codes[-1] == 429
    auth._failures.clear()


def test_tampered_or_foreign_token_is_rejected(monkeypatch):
    monkeypatch.setattr(settings, "family_password", "open-sesame")
    monkeypatch.setattr(settings, "jwt_secret", "secret-a")
    token = auth.make_token()
    assert auth.token_valid(token)
    monkeypatch.setattr(settings, "jwt_secret", "secret-b")
    assert (
        not auth.token_valid(token)
        and not auth.token_valid("garbage")
        and not auth.token_valid(None)
    )


def test_cap_bucket_and_price_stats():
    assert cap_bucket(17776) == "Small cap" and cap_bucket(250000) == "Large cap"
    assert (
        cap_bucket(40000) == "Mid cap"
        and cap_bucket(114) == "Micro cap"
        and cap_bucket(None) is None
    )
    bars = [
        {
            "date": f"2026-09-{d:02d}",
            "close": c,
            "vwap": c - 1,
            "high": c + 2,
            "low": c - 2,
            "deliv_pct": p,
        }
        for d, c, p in [(15, 100.0, 40.0), (16, 102.0, 50.0), (17, 101.0, 60.0), (18, 110.0, 30.0)]
    ]
    st = price_stats(bars)
    assert st["close"] == 110.0 and st["chg_1d_pct"] == 8.91 and st["chg_1w_pct"] is None
    assert (
        st["deliv_pct"] == 30.0 and st["deliv_pct_avg20"] == 50.0
    )  # average of the prior days only
    assert st["range_high"] == 112.0 and st["range_low"] == 98.0 and st["close_vs_vwap_pct"] == 0.92
    assert price_stats([]) is None


def test_results_meeting_detection():
    assert is_results_meeting("Financial Results", None)
    assert is_results_meeting(
        "Board Meeting Intimation", "to consider unaudited results for the quarter"
    )
    assert not is_results_meeting("Board Meeting Intimation", "to consider and approve Buyback")
