import sys, pathlib
sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[1]))
import pandas as pd
from engine import fetch


class FakeTicker:
    ticker = "FAKE"
    def __init__(self, **frames):
        for k, v in frames.items():
            setattr(self, k, v)


def bs(**rows):
    return pd.DataFrame({pd.Timestamp("2025-12-31"): pd.Series(rows)})


def test_quarterly_balance_sheet_returned():
    t = FakeTicker(quarterly_balance_sheet=bs(**{"Total Debt": 1.0}), balance_sheet=None)
    assert fetch._balance_sheet_for_cadence(t, "quarterly") is t.quarterly_balance_sheet


def test_quarterly_falls_back_to_annual():
    t = FakeTicker(quarterly_balance_sheet=None, balance_sheet=bs(**{"Total Debt": 1.0}))
    assert fetch._balance_sheet_for_cadence(t, "quarterly") is t.balance_sheet


def test_ratio_basic_and_net_cash():
    b = bs(**{"Total Debt": 500.0, "Cash And Cash Equivalents": 100.0})
    assert fetch._net_debt_to_ebitda(b, 200.0) == 2.0
    b = bs(**{"Total Debt": 50.0, "Cash Cash Equivalents And Short Term Investments": 150.0})
    assert fetch._net_debt_to_ebitda(b, 100.0) == -1.0


def test_prefers_broader_cash_row():
    b = bs(**{"Total Debt": 300.0, "Cash And Cash Equivalents": 10.0,
              "Cash Cash Equivalents And Short Term Investments": 100.0})
    assert fetch._net_debt_to_ebitda(b, 100.0) == 2.0


def test_missing_cash_treated_as_zero():
    assert fetch._net_debt_to_ebitda(bs(**{"Total Debt": 300.0}), 100.0) == 3.0


def test_non_positive_or_missing_ebitda():
    b = bs(**{"Total Debt": 300.0})
    assert fetch._net_debt_to_ebitda(b, -5.0) is None
    assert fetch._net_debt_to_ebitda(b, 0) is None
    assert fetch._net_debt_to_ebitda(b, None) is None
    assert fetch._net_debt_to_ebitda(None, 10.0) is None
