from financial_dashboard.classify.stage1 import classify, normalise


def test_normalise_collapses_and_unifies_corp_action():
    assert normalise("  Corp.  Action ") == "Corp Action"
    assert normalise(" Corp Action") == "Corp Action"
    assert normalise("Award of Order / Receipt of Order") == "Award of Order / Receipt of Order"
    assert normalise(None) == ""


def test_classify_order_win():
    row = {"CATEGORYNAME": "Company Update", "SUBCATNAME": "Award of Order / Receipt of Order"}
    assert classify(row) == "ORDER_WIN"


def test_classify_drops_noise():
    assert classify({"CATEGORYNAME": "AGM/EGM", "SUBCATNAME": "AGM"}) is None
    assert classify({"CATEGORYNAME": "Others", "SUBCATNAME": None}) is None
