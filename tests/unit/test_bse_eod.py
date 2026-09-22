"""Reading BSE's daily file: the prices for companies NSE does not list."""

from datetime import date

from financial_dashboard.collect.bse import eod

HEADER = (
    "TradDt,BizDt,Sgmt,Src,FinInstrmTp,FinInstrmId,ISIN,TckrSymb,SctySrs,XpryDt,"
    "FininstrmActlXpryDt,StrkPric,OptnTp,FinInstrmNm,OpnPric,HghPric,LwPric,ClsPric,LastPric,"
    "PrvsClsgPric,UndrlygPric,SttlmPric,OpnIntrst,ChngInOpnIntrst,TtlTradgVol,TtlTrfVal,"
    "TtlNbOfTxsExctd,SsnId,NewBrdLotQty,Rmks,Rsvd1,Rsvd2,Rsvd3,Rsvd4\n"
)


def row(**kw) -> str:
    f = {
        "TradDt": "2026-09-22",
        "FinInstrmTp": "STK",
        "FinInstrmId": "531976",
        "ISIN": "INE010R01023",
        "TckrSymb": "ULTRACAB",
        "SctySrs": "X",
        "OpnPric": "8.30",
        "HghPric": "8.60",
        "LwPric": "8.20",
        "ClsPric": "8.34",
        "LastPric": "8.34",
        "PrvsClsgPric": "8.31",
        "TtlTradgVol": "195717",
        "TtlTrfVal": "1652173.00",
        "TtlNbOfTxsExctd": "412",
    }
    f.update(kw)
    cols = HEADER.strip().split(",")
    return ",".join(f.get(c, "") for c in cols) + "\n"


def file_bytes(*rows: str) -> bytes:
    return (HEADER + "".join(rows)).encode("utf-8-sig")


def test_one_scrip_is_read_as_a_days_prices():
    rows = eod.parse(file_bytes(row()), date(2026, 9, 22))
    assert len(rows) == 1
    r = rows[0]
    assert r["scrip_cd"] == "531976" and r["isin"] == "INE010R01023"
    assert r["symbol"] == "ULTRACAB" and r["series"] == "X"
    assert (r["close"], r["prev_close"], r["high"]) == (8.34, 8.31, 8.6)
    assert r["volume"] == 195717.0 and r["date"] == date(2026, 9, 22)


def test_rows_without_an_isin_or_a_close_are_left_out():
    data = file_bytes(row(ISIN=""), row(ClsPric=""), row(FinInstrmId=""))
    assert eod.parse(data, date(2026, 9, 22)) == []


def test_only_shares_are_kept():
    assert eod.parse(file_bytes(row(FinInstrmTp="IDX")), date(2026, 9, 22)) == []


def test_the_file_says_which_day_it_is_for():
    assert eod.file_day(file_bytes(row())) == date(2026, 9, 22)
    assert eod.file_day(b"nonsense") is None


def test_the_url_carries_the_day():
    assert "20260922" in eod.url_for(date(2026, 9, 22))
