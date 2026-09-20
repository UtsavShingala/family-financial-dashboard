from financial_dashboard.measure.labels import COLUMNS, is_right, score


def test_is_right_tolerance_and_blank_handling():
    assert is_right(161.0, 161.0) and is_right(160.5, 161.0) and not is_right(150.0, 161.0)
    assert is_right(None, None) and not is_right(161.0, None) and not is_right(None, 161.0)


def test_score_counts_only_labelled_rows(tmp_path):
    import csv

    p = tmp_path / "s.csv"
    rows = [
        {
            "announcement_id": 1,
            "extracted_value_cr": "161",
            "model_says_real_order": "y",
            "HUMAN_value_cr": "161",
            "HUMAN_is_real_order(y/n)": "y",
        },
        {
            "announcement_id": 2,
            "extracted_value_cr": "70",
            "model_says_real_order": "",
            "HUMAN_value_cr": "7",
            "HUMAN_is_real_order(y/n)": "y",
        },
        {
            "announcement_id": 3,
            "extracted_value_cr": "",
            "model_says_real_order": "n",
            "HUMAN_value_cr": "",
            "HUMAN_is_real_order(y/n)": "n",
        },
        {
            "announcement_id": 4,
            "extracted_value_cr": "5",
            "model_says_real_order": "",
            "HUMAN_value_cr": "",
            "HUMAN_is_real_order(y/n)": "",
        },
    ]
    with p.open("w", newline="", encoding="utf-8-sig") as f:
        w = csv.DictWriter(f, fieldnames=COLUMNS)
        w.writeheader()
        for r in rows:
            w.writerow({c: r.get(c, "") for c in COLUMNS})
    a = score(p)
    assert a.labelled == 3 and a.value_right == 2 and a.wrong_ids == (2,)
    assert a.real_order_flag_checked == 2 and a.real_order_flag_right == 2
