"""Data fetch layer -- inclusive (quarterly/semiannual/annual), owner earnings,
and 3Y market-cap growth inputs for the anti-bubble detector."""
from __future__ import annotations

import logging
import time
from dataclasses import dataclass, field

import pandas as pd
import yfinance as yf
from tenacity import retry, stop_after_attempt, wait_exponential

from engine.metrics import PS_MAX, PS_MIN

log = logging.getLogger("engine.fetch")


@dataclass
class RawTickerData:
    ticker: str
    current_revenue_ttm: float
    current_market_cap: float
    historical_ps_series: pd.Series
    forward_revenue_estimate: float | None
    revenue_cadence: str = "quarterly"
    gross_margin: float | None = None
    operating_margin: float | None = None
    net_margin: float | None = None
    net_debt_to_ebitda: float | None = None
    interest_coverage: float | None = None
    free_cash_flow_ttm: float | None = None
    fcf_margin: float | None = None
    cash_conversion: float | None = None
    revenue_currency: str | None = None
    price_currency: str | None = None
    fx_rate_applied: float | None = None
    currency_note: str = ""
    revenue_cagr_3y: float | None = None
    revenue_cagr_5y: float | None = None
    roic: float | None = None
    share_count_cagr_3y: float | None = None
    buybacks_ttm: float | None = None
    dividends_ttm: float | None = None
    acquisitions_ttm: float | None = None
    price_return_6m: float | None = None
    benchmark_symbol: str | None = None
    benchmark_return_6m: float | None = None
    relative_strength_6m: float | None = None
    eps_revisions_up_30d: int | None = None
    eps_revisions_down_30d: int | None = None
    owner_earnings_ttm: float | None = None
    owner_earnings_yield: float | None = None
    maintenance_capex_ttm: float | None = None
    owner_earnings_method: str | None = None
    price_cagr_3y: float | None = None
    market_cap_cagr_3y: float | None = None
    roic_avg_3y: float | None = None
    roic_trend: float | None = None


def _safe_get(obj, key, default=None):
    if obj is None:
        return default
    try:
        getter = getattr(obj, "get", None)
        if callable(getter):
            val = getter(key, default)
            if val is not None:
                return val
    except Exception:
        pass
    try:
        val = getattr(obj, key, default)
        if val is not None:
            return val
    except Exception:
        pass
    return default


def _as_float(value):
    if value is None:
        return None
    try:
        out = float(value)
    except (TypeError, ValueError):
        return None
    try:
        if pd.isna(out):
            return None
    except Exception:
        pass
    return out


def _first_float(values):
    for value in values:
        parsed = _as_float(value)
        if parsed is not None:
            return parsed
    return None


def _get_metadata(tkr: yf.Ticker):
    info = {}
    try:
        fetched_info = tkr.info
        if isinstance(fetched_info, dict):
            info = fetched_info
    except Exception:
        pass

    fast_info = None
    try:
        fast_info = tkr.fast_info
    except Exception:
        pass
    return info, fast_info


def _market_data(tkr: yf.Ticker):
    info, fast_info = _get_metadata(tkr)
    price = _first_float((
        _safe_get(fast_info, "last_price"),
        _safe_get(info, "currentPrice"),
        _safe_get(info, "regularMarketPrice"),
        _safe_get(info, "previousClose"),
    ))
    shares = _first_float((
        _safe_get(fast_info, "shares_outstanding"),
        _safe_get(info, "sharesOutstanding"),
        _safe_get(info, "impliedSharesOutstanding"),
    ))
    market_cap = _first_float((
        _safe_get(fast_info, "market_cap"),
        _safe_get(info, "marketCap"),
    ))
    if market_cap is None and price is not None and shares is not None:
        market_cap = price * shares
    if shares is None and market_cap is not None and price is not None and price > 0:
        shares = market_cap / price
    return market_cap, price, shares


def _last_price_from_ticker(tkr: yf.Ticker) -> float | None:
    _, price, _ = _market_data(tkr)
    if price is not None:
        return price
    try:
        hist = tkr.history(period="1d", interval="1d")
        if hist is not None and not hist.empty and "Close" in hist.columns:
            return _as_float(hist["Close"].iloc[-1])
    except Exception:
        pass
    return None


@retry(stop=stop_after_attempt(3), wait=wait_exponential(multiplier=2, min=2, max=20))
def _get_ticker(symbol: str) -> yf.Ticker:
    return yf.Ticker(symbol)


_REVENUE_ROW_CANDIDATES = (
    "Total Revenue", "Total Revenues", "Revenue", "Net Revenue",
    "Operating Revenue", "Revenue From Continuing Operations", "Total Operating Revenue",
)


def _get_statement(tkr: yf.Ticker, attr_names: tuple[str, ...]) -> pd.DataFrame | None:
    for attr in attr_names:
        try:
            statement = getattr(tkr, attr, None)
            if statement is not None and not getattr(statement, "empty", True):
                return statement
        except Exception:
            pass
    return None


def _statement_series(statement: pd.DataFrame | None, *row_names: str) -> pd.Series | None:
    if statement is None or getattr(statement, "empty", True):
        return None
    row_lookup = {str(idx).strip().lower(): idx for idx in statement.index}
    for name in row_names:
        actual_row = row_lookup.get(str(name).strip().lower())
        if actual_row is None:
            continue
        raw = statement.loc[actual_row]
        if isinstance(raw, pd.DataFrame):
            raw = raw.iloc[0]
        series = pd.to_numeric(raw, errors="coerce").dropna().sort_index()
        if not series.empty:
            return series
    return None


def _extract_revenue_series(statement: pd.DataFrame | None) -> pd.Series:
    series = _statement_series(statement, *_REVENUE_ROW_CANDIDATES)
    return series if series is not None else pd.Series(dtype=float)


def _infer_cadence(series: pd.Series, source_hint: str | None = None) -> str:
    try:
        idx = pd.to_datetime(series.index)
        if getattr(idx, "tz", None) is not None:
            try:
                idx = idx.tz_localize(None)
            except Exception:
                pass
        if len(idx) < 2:
            return source_hint or "annual"
        gaps = pd.Series(idx).diff().dropna().dt.days
        if gaps.empty:
            return source_hint or "annual"
        median_gap = float(gaps.median())
        if median_gap <= 120:
            return "quarterly"
        if median_gap <= 220:
            return "semiannual"
        return "annual"
    except Exception:
        return source_hint or "annual"


def _periods_for_cadence(cadence: str) -> int:
    return {"quarterly": 4, "semiannual": 2, "annual": 1}.get(cadence, 4)


def _series_period_sum(series: pd.Series | None, cadence: str) -> float | None:
    if series is None or series.empty:
        return None
    periods = _periods_for_cadence(cadence)
    if periods <= 1:
        return _as_float(series.iloc[-1])
    window = series.iloc[-periods:]
    if window.empty:
        return None
    if len(window) >= periods:
        return float(window.sum())
    return float(window.mean() * periods)


def _revenue_ttm_from_series(series: pd.Series, cadence: str) -> float | None:
    return _series_period_sum(series, cadence)


def _revenue_series_with_cadence(tkr: yf.Ticker) -> tuple[pd.Series, str]:
    quarterly_stmt = _get_statement(tkr, ("quarterly_income_stmt", "quarterly_financials"))
    rev = _extract_revenue_series(quarterly_stmt)
    if not rev.empty:
        return rev, _infer_cadence(rev, source_hint="quarterly")
    annual_stmt = _get_statement(tkr, ("income_stmt", "financials"))
    rev = _extract_revenue_series(annual_stmt)
    if not rev.empty:
        return rev, _infer_cadence(rev, source_hint="annual")
    raise ValueError(
        "No quarterly, semiannual, or annual revenue statement available. "
        "This ticker may be an ETF/fund, a thinly listed foreign security, "
        "or unsupported by Yahoo Finance. Try the primary exchange-listed "
        "symbol or a US ADR where available."
    )


def _row_period_sum(statement, cadence, *row_names):
    series = _statement_series(statement, *row_names)
    return _series_period_sum(series, cadence)


def _row_latest(statement, *row_names):
    series = _statement_series(statement, *row_names)
    if series is None or series.empty:
        return None
    return _as_float(series.iloc[-1])


def _row_series(statement, *row_names):
    return _statement_series(statement, *row_names)


def _cagr(series: pd.Series | None, years: int) -> float | None:
    if series is None or len(series) <= years:
        return None
    start = _as_float(series.iloc[-(years + 1)])
    end = _as_float(series.iloc[-1])
    if start is None or end is None or start <= 0 or end <= 0:
        return None
    return (end / start) ** (1 / years) - 1


def _shares_lookup_from_series(shares_series: pd.Series | None) -> pd.Series | None:
    """Clean a raw shares-outstanding series into a sorted, tz-naive,
    positive-only lookup usable for as-of matching. Returns None if there's
    nothing usable, so callers can fall back to a constant share count."""
    if shares_series is None or shares_series.empty:
        return None
    s = shares_series.dropna()
    s = s[s > 0]
    if s.empty:
        return None
    try:
        s = s.copy()
        s.index = pd.to_datetime(s.index)
        if getattr(s.index, "tz", None) is not None:
            s.index = s.index.tz_localize(None)
        return s.sort_index()
    except Exception:
        return None


def _shares_as_of(shares_lookup: pd.Series | None, period_end, fallback: float | None) -> float | None:
    """Share count as of a given date: most recent report at/before that
    date; if the date predates every report on file, use the earliest known
    count (still far better than assuming today's count); otherwise fall
    back to the constant value."""
    if shares_lookup is not None and not shares_lookup.empty:
        prior = shares_lookup[shares_lookup.index <= period_end]
        if not prior.empty:
            return float(prior.iloc[-1])
        return float(shares_lookup.iloc[0])
    return fallback


def _historical_ps_series(tkr, rev_series, years, shares=None, cadence="quarterly", shares_series=None):
    if shares is None:
        _, _, shares = _market_data(tkr)
    shares = _as_float(shares)
    if not shares:
        raise ValueError("No shares outstanding data available")

    shares_lookup = _shares_lookup_from_series(shares_series)

    periods = _periods_for_cadence(cadence)
    if periods > 1:
        rolling_ttm = rev_series.rolling(periods, min_periods=1).mean() * periods
    else:
        rolling_ttm = rev_series.copy()
    rolling_ttm = rolling_ttm.dropna()
    if rolling_ttm.empty:
        raise ValueError("Not enough revenue history to build a P/S series")

    try:
        rolling_ttm.index = pd.to_datetime(rolling_ttm.index)
    except Exception:
        pass
    if getattr(rolling_ttm.index, "tz", None) is not None:
        try:
            rolling_ttm = rolling_ttm.copy()
            rolling_ttm.index = rolling_ttm.index.tz_localize(None)
        except Exception:
            pass

    cutoff = rolling_ttm.index.max() - pd.DateOffset(years=years)
    rolling_ttm = rolling_ttm[rolling_ttm.index >= cutoff]
    if rolling_ttm.empty:
        raise ValueError("Not enough revenue history inside the requested lookback window")

    start = rolling_ttm.index.min() - pd.Timedelta(days=30)
    end = pd.Timestamp.today()

    try:
        history = tkr.history(start=start, end=end, interval="1d")
        prices = history["Close"] if history is not None and not history.empty else pd.Series(dtype=float)
    except Exception as exc:
        raise ValueError("No price history available") from exc

    if prices.empty:
        raise ValueError("No price history available")

    prices = prices.copy()
    if getattr(prices.index, "tz", None) is not None:
        try:
            prices.index = prices.index.tz_localize(None)
        except Exception:
            pass

    tolerance_days = {"quarterly": 5, "semiannual": 10, "annual": 20}.get(cadence, 10)
    ps_points = []
    for period_end, ttm_rev in rolling_ttm.items():
        window = prices[
            (prices.index >= period_end - pd.Timedelta(days=tolerance_days))
            & (prices.index <= period_end + pd.Timedelta(days=tolerance_days))
        ]
        ttm_rev = _as_float(ttm_rev)
        if window.empty or ttm_rev is None or ttm_rev <= 0:
            continue
        price = _as_float(window.iloc[-1])
        if price is None:
            continue
        shares_then = _shares_as_of(shares_lookup, period_end, shares)
        if not shares_then:
            continue
        ps_points.append((period_end, (price * shares_then) / ttm_rev))

    if not ps_points:
        raise ValueError("No historical P/S observations could be constructed")

    ps_index, ps_values = zip(*ps_points)
    return pd.Series(list(ps_values), index=list(ps_index)), prices


def _fallback_price_series(tkr: yf.Ticker, years: int = 5) -> pd.Series:
    for period in (f"{years}y", "3y", "1y", "6mo"):
        try:
            hist = tkr.history(period=period, interval="1d")
            if hist is not None and not hist.empty and "Close" in hist.columns:
                prices = hist["Close"].dropna()
                if not prices.empty:
                    if getattr(prices.index, "tz", None) is not None:
                        try:
                            prices.index = prices.index.tz_localize(None)
                        except Exception:
                            pass
                    return prices
        except Exception:
            pass
    return pd.Series(dtype=float)


def _forward_revenue_estimate(tkr: yf.Ticker) -> float | None:
    try:
        est = tkr.get_revenue_estimate()
    except Exception:
        return None
    if est is None or est.empty:
        return None
    row_lookup = {str(idx).strip().lower(): idx for idx in est.index}
    for row_label in ("+1y", "1y", "0y"):
        actual_row = row_lookup.get(row_label)
        if actual_row is None:
            continue
        row = est.loc[actual_row]
        if isinstance(row, pd.DataFrame):
            row = row.iloc[0]
        col_lookup = {str(c).strip().lower(): c for c in row.index}
        for col_label in ("avg", "avg. estimate", "average"):
            actual_col = col_lookup.get(col_label)
            if actual_col is None:
                continue
            value = _as_float(row[actual_col])
            if value is not None:
                return value
    return None


def _price_cagr(price_series: pd.Series | None, years: int = 3) -> float | None:
    if price_series is None or price_series.empty:
        return None
    try:
        s = price_series.copy()
        if getattr(s.index, "tz", None) is not None:
            try:
                s.index = s.index.tz_localize(None)
            except Exception:
                pass
        if len(s) < 2:
            return None
        end_date = s.index.max()
        target_date = end_date - pd.DateOffset(years=years)
        if s.index.min() > target_date:
            return None
        start_candidates = s[s.index <= target_date]
        if start_candidates.empty:
            return None
        start_date = start_candidates.index[-1]
        start_price = _as_float(start_candidates.iloc[-1])
        end_price = _as_float(s.iloc[-1])
        if start_price is None or end_price is None or start_price <= 0 or end_price <= 0:
            return None
        actual_years = (end_date - start_date).days / 365.25
        if actual_years <= 0:
            return None
        return (end_price / start_price) ** (1 / actual_years) - 1
    except Exception:
        return None


def _income_statement_for_cadence(tkr, cadence):
    if cadence == "annual":
        return _get_statement(tkr, ("income_stmt", "financials")), "annual"
    stmt = _get_statement(tkr, ("quarterly_income_stmt", "quarterly_financials"))
    if stmt is not None:
        return stmt, "quarterly"
    return _get_statement(tkr, ("income_stmt", "financials")), "annual"


def _cashflow_statement_for_cadence(tkr, cadence):
    if cadence == "annual":
        return _get_statement(tkr, ("cashflow",)), "annual"
    stmt = _get_statement(tkr, ("quarterly_cashflow",))
    if stmt is not None:
        return stmt, "quarterly"
    return _get_statement(tkr, ("cashflow",)), "annual"


def _balance_sheet_for_cadence(tkr, cadence):
    if cadence == "annual":
        return _get_statement(tkr, ("balance_sheet",))
    # NOTE: never use `a or b` on DataFrames -- truthiness raises ValueError.
    stmt = _get_statement(tkr, ("quarterly_balance_sheet",))
    if stmt is not None:
        return stmt
    return _get_statement(tkr, ("balance_sheet",))


_DEBT_TOTAL_CANDIDATES = ("Total Debt",)
_DEBT_LONG_TERM_CANDIDATES = (
    "Long Term Debt", "Long Term Debt And Capital Lease Obligation", "Long Term Debt Noncurrent",
)
_DEBT_CURRENT_CANDIDATES = (
    "Current Debt", "Current Debt And Capital Lease Obligation", "Short Long Term Debt",
    "Current Debt And Capital Lease Obligations",
)


def _total_debt_latest(balance) -> float | None:
    """Total debt as of the latest period. Tries the direct 'Total Debt'
    aggregate row first; if that's absent (common for smaller-cap and
    non-US listings), falls back to summing long-term + current debt
    components, since at least one of those is almost always present."""
    direct = _as_float(_row_latest(balance, *_DEBT_TOTAL_CANDIDATES))
    if direct is not None:
        return direct
    lt = _as_float(_row_latest(balance, *_DEBT_LONG_TERM_CANDIDATES))
    st = _as_float(_row_latest(balance, *_DEBT_CURRENT_CANDIDATES))
    if lt is None and st is None:
        return None
    return (lt or 0.0) + (st or 0.0)


def _total_debt_series(balance) -> pd.Series | None:
    """Same fallback as _total_debt_latest, but as a period-indexed series
    for use where a full history is needed (e.g. per-period ROIC)."""
    direct = _statement_series(balance, *_DEBT_TOTAL_CANDIDATES)
    if direct is not None and not direct.empty:
        return direct
    lt = _statement_series(balance, *_DEBT_LONG_TERM_CANDIDATES)
    st = _statement_series(balance, *_DEBT_CURRENT_CANDIDATES)
    lt_empty = lt is None or lt.empty
    st_empty = st is None or st.empty
    if lt_empty and st_empty:
        return None
    lt = lt if not lt_empty else pd.Series(dtype=float)
    st = st if not st_empty else pd.Series(dtype=float)
    combined = lt.add(st, fill_value=0.0)
    return combined if not combined.empty else None


_CASH_CANDIDATES = (
    "Cash Cash Equivalents And Short Term Investments",
    "Cash And Cash Equivalents",
    "Cash Financial",
)


def _net_debt_to_ebitda(balance, ebitda) -> float | None:
    """(Total debt - cash & ST investments) / TTM EBITDA.

    Returns None when EBITDA is missing or <= 0 (ratio not meaningful), or
    when no debt data exists. Missing cash is treated as 0 (conservative).
    A negative result means net cash."""
    if balance is None or ebitda is None or ebitda <= 0:
        return None
    total_debt = _total_debt_latest(balance)
    if total_debt is None:
        return None
    cash = _row_latest(balance, *_CASH_CANDIDATES)
    return (total_debt - (cash or 0.0)) / ebitda


def _growth_durability(tkr: yf.Ticker) -> dict:
    out: dict = {}
    try:
        annual_stmt = _get_statement(tkr, ("income_stmt", "financials"))
        annual_rev = _statement_series(annual_stmt, *_REVENUE_ROW_CANDIDATES)
        for years in (3, 5):
            cagr = _cagr(annual_rev, years)
            if cagr is not None:
                out[f"revenue_cagr_{years}y"] = cagr
    except Exception:
        pass
    return out


def _roic_for_period(operating_income, pretax, tax, total_debt, equity, cash) -> float | None:
    if operating_income is None:
        return None
    tax_rate = (tax / pretax) if (pretax is not None and pretax > 0 and tax is not None) else 0.21
    tax_rate = min(max(tax_rate, 0.0), 0.5)
    nopat = operating_income * (1 - tax_rate)
    invested_capital = (total_debt or 0.0) + (equity or 0.0) - (cash or 0.0)
    if invested_capital > 0:
        return nopat / invested_capital
    return None


def _roic(tkr: yf.Ticker) -> float | None:
    try:
        income = _get_statement(tkr, ("income_stmt", "financials"))
        balance = _get_statement(tkr, ("balance_sheet",))
        operating_income = _as_float(_row_latest(income, "Operating Income", "EBIT"))
        pretax = _as_float(_row_latest(income, "Pretax Income"))
        tax = _as_float(_row_latest(income, "Tax Provision"))
        total_debt = _as_float(_total_debt_latest(balance))
        equity = _as_float(_row_latest(balance, "Stockholders Equity", "Common Stock Equity"))
        cash = _as_float(_row_latest(balance, "Cash And Cash Equivalents",
                                     "Cash Cash Equivalents And Short Term Investments"))
        return _roic_for_period(operating_income, pretax, tax, total_debt, equity, cash)
    except Exception:
        return None


def _roic_series(tkr: yf.Ticker, max_periods: int = 4) -> pd.Series:
    try:
        income = _get_statement(tkr, ("income_stmt", "financials"))
        balance = _get_statement(tkr, ("balance_sheet",))

        op_inc_s = _statement_series(income, "Operating Income", "EBIT")
        if op_inc_s is None or op_inc_s.empty:
            return pd.Series(dtype=float)

        pretax_s = _statement_series(income, "Pretax Income")
        tax_s = _statement_series(income, "Tax Provision")
        debt_s = _total_debt_series(balance)
        equity_s = _statement_series(balance, "Stockholders Equity", "Common Stock Equity")
        cash_s = _statement_series(balance, "Cash And Cash Equivalents",
                                   "Cash Cash Equivalents And Short Term Investments")

        values: dict = {}
        for period_end in list(op_inc_s.index)[-max_periods:]:
            operating_income = _as_float(op_inc_s.get(period_end))
            pretax = _as_float(pretax_s.get(period_end)) if pretax_s is not None else None
            tax = _as_float(tax_s.get(period_end)) if tax_s is not None else None
            total_debt = _as_float(debt_s.get(period_end)) if debt_s is not None else None
            equity = _as_float(equity_s.get(period_end)) if equity_s is not None else None
            cash = _as_float(cash_s.get(period_end)) if cash_s is not None else None

            roic = _roic_for_period(operating_income, pretax, tax, total_debt, equity, cash)
            if roic is not None:
                values[period_end] = roic

        return pd.Series(values).sort_index()
    except Exception:
        return pd.Series(dtype=float)


_SHARES_ROW_CANDIDATES = (
    "Ordinary Shares Number", "Share Issued", "Shares Issued",
    "Common Shares Outstanding", "Number of Shares Outstanding",
)


def _shares_outstanding_series(tkr: yf.Ticker) -> pd.Series:
    """Historical shares-outstanding series from the balance sheet, one point
    per reported period end. Used so historical P/S reflects the share count
    that actually existed at each point in time rather than today's count --
    using a constant current share count for every past period understates
    market cap (and therefore P/S) at every past date for a buyback-heavy
    company, and overstates it for a diluting one, biasing the whole
    historical percentile distribution the anchor is built from.
    """
    try:
        balance = _get_statement(tkr, ("balance_sheet",))
        series = _row_series(balance, *_SHARES_ROW_CANDIDATES)
        return series if series is not None else pd.Series(dtype=float)
    except Exception:
        return pd.Series(dtype=float)


def _share_dilution(tkr: yf.Ticker) -> float | None:
    try:
        shares = _shares_outstanding_series(tkr)
        return _cagr(shares, 3)
    except Exception:
        return None


def _capital_allocation(tkr: yf.Ticker, cadence: str) -> dict:
    out: dict = {}
    try:
        cashflow, cashflow_cadence = _cashflow_statement_for_cadence(tkr, cadence)
        buybacks = _row_period_sum(cashflow, cashflow_cadence, "Repurchase Of Capital Stock")
        dividends = _row_period_sum(cashflow, cashflow_cadence, "Cash Dividends Paid", "Common Stock Dividend Paid")
        acquisitions = _row_period_sum(cashflow, cashflow_cadence, "Net Business Purchase And Sale", "Purchase Of Business")
        if buybacks is not None:
            out["buybacks_ttm"] = abs(buybacks)
        if dividends is not None:
            out["dividends_ttm"] = abs(dividends)
        if acquisitions is not None:
            out["acquisitions_ttm"] = abs(acquisitions)
    except Exception:
        pass
    return out


def _owner_earnings(tkr, market_cap, fx_rate, revenue_ccy, price_ccy, cadence) -> dict:
    out: dict = {}
    try:
        income, income_cadence = _income_statement_for_cadence(tkr, cadence)
        cashflow, cashflow_cadence = _cashflow_statement_for_cadence(tkr, cadence)

        net_income = _row_period_sum(income, income_cadence, "Net Income", "Net Income Common Stockholders")
        op_cf = _row_period_sum(cashflow, cashflow_cadence, "Operating Cash Flow",
                                "Cash Flow From Continuing Operating Activities")
        da = _row_period_sum(cashflow, cashflow_cadence, "Depreciation And Amortization",
                             "Depreciation & Amortization", "Depreciation Amortization Depletion",
                             "Depreciation, Amortization & Depletion", "D&A")
        if da is None:
            da = _row_period_sum(income, income_cadence, "Depreciation And Amortization",
                                 "Depreciation & Amortization", "Depreciation Amortization Depletion",
                                 "Depreciation, Amortization & Depletion", "D&A")

        capex = _row_period_sum(cashflow, cashflow_cadence, "Capital Expenditure")
        capex_abs = abs(capex) if capex is not None else None

        maintenance_capex = None
        if capex_abs is not None:
            maintenance_capex = min(capex_abs, da) if (da is not None and da > 0) else capex_abs

        owner_native = None
        method = None
        if net_income is not None and da is not None and maintenance_capex is not None:
            owner_native = net_income + da - maintenance_capex
            method = "Net income + D&A - maintenance capex"
        elif op_cf is not None and maintenance_capex is not None:
            owner_native = op_cf - maintenance_capex
            method = "Operating cash flow - maintenance capex"

        if owner_native is None or method is None:
            return out

        def _to_price_ccy(value):
            if value is None:
                return None
            if fx_rate is not None:
                return value * fx_rate
            if revenue_ccy is None and price_ccy is None:
                return value
            if revenue_ccy == price_ccy:
                return value
            return None

        owner_price_ccy = _to_price_ccy(owner_native)
        maintenance_price_ccy = _to_price_ccy(maintenance_capex)

        if maintenance_price_ccy is not None:
            out["maintenance_capex_ttm"] = maintenance_price_ccy
        if owner_price_ccy is not None:
            out["owner_earnings_ttm"] = owner_price_ccy
            out["owner_earnings_method"] = method
            if market_cap and market_cap > 0:
                out["owner_earnings_yield"] = owner_price_ccy / market_cap
        return out
    except Exception:
        return out


def _fundamentals(tkr: yf.Ticker, revenue_ttm: float, cadence: str) -> dict:
    out: dict = {}
    ebitda = None
    net_income = None
    da = None

    try:
        income, income_cadence = _income_statement_for_cadence(tkr, cadence)
        cashflow, cashflow_cadence = _cashflow_statement_for_cadence(tkr, cadence)

        gross_profit = _row_period_sum(income, income_cadence, "Gross Profit")
        operating_income = _row_period_sum(
            income, income_cadence,
            "Operating Income", "Operating Income (Loss)", "EBIT",
            "Operating Earnings", "Pretax Income", "Profit Before Tax",
        )
        net_income = _row_period_sum(income, income_cadence, "Net Income", "Net Income Common Stockholders")
        interest_expense = _row_period_sum(income, income_cadence, "Interest Expense", "Interest Expense Non Operating")
        ebitda = _row_period_sum(income, income_cadence, "EBITDA", "Normalized EBITDA")

        da = _row_period_sum(
            cashflow, cashflow_cadence,
            "Depreciation And Amortization", "Depreciation & Amortization",
            "Depreciation Amortization Depletion", "Depreciation, Amortization & Depletion", "D&A",
        )
        if da is None:
            da = _row_period_sum(
                income, income_cadence,
                "Depreciation And Amortization", "Depreciation & Amortization",
                "Depreciation Amortization Depletion", "Depreciation, Amortization & Depletion", "D&A",
            )

        if ebitda is None and operating_income is not None and da is not None:
            ebitda = operating_income + da

        if operating_income is None and ebitda is not None and da is not None:
            operating_income = ebitda - da

        if revenue_ttm:
            if gross_profit is not None:
                out["gross_margin"] = gross_profit / revenue_ttm
            if operating_income is not None:
                out["operating_margin"] = operating_income / revenue_ttm
            if net_income is not None:
                out["net_margin"] = net_income / revenue_ttm

        if operating_income is not None and interest_expense:
            out["interest_coverage"] = operating_income / abs(interest_expense)
    except Exception:
        log.warning("%s: income statement fundamentals unavailable", getattr(tkr, "ticker", "?"), exc_info=True)

    try:
        balance = _balance_sheet_for_cadence(tkr, cadence)
        out_nd = _net_debt_to_ebitda(balance, ebitda)
        if out_nd is not None:
            out["net_debt_to_ebitda"] = out_nd
    except Exception:
        log.warning("%s: net debt / EBITDA failed", getattr(tkr, "ticker", "?"), exc_info=True)

    try:
        cashflow, cashflow_cadence = _cashflow_statement_for_cadence(tkr, cadence)
        fcf = _row_period_sum(cashflow, cashflow_cadence, "Free Cash Flow")
        if fcf is None:
            op_cf = _row_period_sum(cashflow, cashflow_cadence, "Operating Cash Flow",
                                    "Cash Flow From Continuing Operating Activities")
            capex = _row_period_sum(cashflow, cashflow_cadence, "Capital Expenditure")
            if op_cf is not None and capex is not None:
                fcf = op_cf - abs(capex)
        if fcf is not None:
            out["free_cash_flow_ttm"] = fcf
            if revenue_ttm:
                out["fcf_margin"] = fcf / revenue_ttm
            if net_income:
                out["cash_conversion"] = fcf / net_income
    except Exception:
        pass

    return out


_BENCHMARK_BY_SUFFIX = {
    ".NS": "^NSEI", ".BO": "^BSESN", ".T": "^N225", ".SW": "^SSMI",
    ".PA": "^FCHI", ".L": "^FTSE", ".HK": "^HSI", ".SR": "^TASI.SR",
    ".AD": "^ADI", ".AX": "^AXJO", ".ST": "^OMXS30", ".HE": "^OMXH25",
    ".CO": "^OMXC25", ".MI": "^FTSEMIB", ".DE": "^GDAXI", ".AS": "^AEX", ".MC": "^IBEX",
}


def _benchmark_for(symbol: str) -> str:
    for suffix, bm in _BENCHMARK_BY_SUFFIX.items():
        if symbol.endswith(suffix):
            return bm
    return "^GSPC"


def _period_return(price_series: pd.Series, months: int) -> float | None:
    if price_series is None or price_series.empty:
        return None
    try:
        price_series = price_series.copy()
        if getattr(price_series.index, "tz", None) is not None:
            try:
                price_series.index = price_series.index.tz_localize(None)
            except Exception:
                pass
        cutoff = price_series.index.max() - pd.DateOffset(months=months)
        window = price_series[price_series.index >= cutoff]
        if len(window) < 2:
            return None
        start_price = _as_float(window.iloc[0])
        end_price = _as_float(window.iloc[-1])
        if start_price is None or end_price is None or start_price == 0:
            return None
        return float(end_price / start_price - 1)
    except Exception:
        return None


_benchmark_history_cache: dict[str, pd.Series] = {}


def _benchmark_price_history(bm_symbol: str) -> pd.Series:
    if bm_symbol in _benchmark_history_cache:
        return _benchmark_history_cache[bm_symbol]
    try:
        hist = _get_ticker(bm_symbol).history(period="7mo")["Close"]
    except Exception:
        log.debug("benchmark %s: price history unavailable", bm_symbol)
        hist = pd.Series(dtype=float)
    _benchmark_history_cache[bm_symbol] = hist
    return hist


def _relative_strength(tkr, symbol, price_series=None) -> dict:
    out: dict = {}
    try:
        if price_series is not None and len(price_series) > 5:
            stock_hist = price_series
        else:
            stock_hist = tkr.history(period="7mo")["Close"]
        stock_return = _period_return(stock_hist, 6)
        if stock_return is None:
            return out
        out["price_return_6m"] = stock_return
        bm_symbol = _benchmark_for(symbol)
        out["benchmark_symbol"] = bm_symbol
        bm_hist = _benchmark_price_history(bm_symbol)
        bm_return = _period_return(bm_hist, 6)
        if bm_return is not None:
            out["benchmark_return_6m"] = bm_return
            out["relative_strength_6m"] = stock_return - bm_return
    except Exception as exc:
        log.debug("%s: relative strength unavailable (%s)", symbol, exc)
    return out


def _eps_revisions(tkr: yf.Ticker) -> dict:
    out: dict = {}
    try:
        rev = tkr.get_eps_revisions()
        if rev is None or rev.empty:
            return out
        row_lookup = {str(idx).strip().lower(): idx for idx in rev.index}
        for period_label in ("0y", "+1y", "0q", "+1q"):
            actual_row = row_lookup.get(period_label)
            if actual_row is None:
                continue
            row = rev.loc[actual_row]
            if isinstance(row, pd.DataFrame):
                row = row.iloc[0]
            up = None
            down = None
            for col in row.index:
                col_lower = str(col).strip().lower()
                if up is None and "up" in col_lower and "30" in col_lower:
                    up = _as_float(row[col])
                if down is None and "down" in col_lower and "30" in col_lower:
                    down = _as_float(row[col])
            if up is not None:
                out["eps_revisions_up_30d"] = int(up)
            if down is not None:
                out["eps_revisions_down_30d"] = int(down)
            if up is not None or down is not None:
                break
    except Exception:
        pass
    return out


def _fx_rate(from_ccy: str, to_ccy: str) -> float | None:
    if not from_ccy or not to_ccy:
        return None
    if from_ccy == to_ccy:
        return 1.0
    try:
        direct = _last_price_from_ticker(yf.Ticker(f"{from_ccy}{to_ccy}=X"))
        if direct:
            return float(direct)
    except Exception:
        pass
    try:
        inverse = _last_price_from_ticker(yf.Ticker(f"{to_ccy}{from_ccy}=X"))
        if inverse:
            return 1.0 / float(inverse)
    except Exception:
        pass
    return None


def _resolve_fx(tkr: yf.Ticker) -> tuple[str | None, str | None, float | None, str]:
    try:
        info, fast_info = _get_metadata(tkr)
        revenue_ccy = _safe_get(info, "financialCurrency")
        price_ccy = _safe_get(fast_info, "currency") or _safe_get(info, "currency")
        revenue_ccy = str(revenue_ccy).strip().upper() if revenue_ccy else None
        price_ccy = str(price_ccy).strip().upper() if price_ccy else None
    except Exception:
        return None, None, None, "Currency metadata unavailable."
    if not revenue_ccy or not price_ccy:
        return revenue_ccy, price_ccy, None, "Currency metadata incomplete -- unable to verify consistency."
    if revenue_ccy == price_ccy:
        return revenue_ccy, price_ccy, 1.0, ""
    rate = _fx_rate(revenue_ccy, price_ccy)
    if rate is None:
        return revenue_ccy, price_ccy, None, (
            f"Revenue reported in {revenue_ccy} but priced in {price_ccy}, and no FX rate could be "
            f"resolved -- P/S and margin figures for this ticker are UNRELIABLE, treat with caution."
        )
    return revenue_ccy, price_ccy, rate, (
        f"Revenue converted from {revenue_ccy} to {price_ccy} at {rate:.4g} "
        f"to match the share price currency."
    )


def fetch_ticker(symbol: str, history_years: int = 5) -> RawTickerData:
    tkr = _get_ticker(symbol)

    rev_series, revenue_cadence = _revenue_series_with_cadence(tkr)
    native_revenue_ttm = _revenue_ttm_from_series(rev_series, revenue_cadence)
    if native_revenue_ttm is None or native_revenue_ttm <= 0:
        raise ValueError(f"{symbol}: no positive TTM-like revenue available")

    market_cap, _, shares = _market_data(tkr)
    if market_cap is None or market_cap <= 0:
        raise ValueError(
            f"{symbol}: no market cap available from Yahoo Finance metadata. "
            "The symbol may be invalid, thinly traded, delisted, or unsupported by yfinance."
        )

    revenue_ccy, price_ccy, fx_rate, currency_note = _resolve_fx(tkr)
    ps_rev_series = rev_series * fx_rate if fx_rate else rev_series
    current_revenue_ttm = (
        _revenue_ttm_from_series(ps_rev_series, revenue_cadence) if fx_rate else native_revenue_ttm
    )
    if current_revenue_ttm is None or current_revenue_ttm <= 0:
        raise ValueError(f"{symbol}: no positive converted TTM-like revenue available")

    if fx_rate and fx_rate != 1.0:
        native_ps = market_cap / native_revenue_ttm
        converted_ps = market_cap / current_revenue_ttm
        native_plausible = PS_MIN <= native_ps <= PS_MAX
        converted_plausible = PS_MIN <= converted_ps <= PS_MAX
        if native_plausible and not converted_plausible:
            current_revenue_ttm = native_revenue_ttm
            ps_rev_series = rev_series
            currency_note = (
                f"Yahoo tags this ticker's financials as {revenue_ccy} vs. a {price_ccy} share "
                f"price, but converting at {fx_rate:.4g} produces an implausible P/S "
                f"({converted_ps:.2f}x) while leaving the figures unconverted gives a plausible "
                f"one ({native_ps:.2f}x) -- treating {revenue_ccy} currency tag as incorrect and "
                "using unconverted figures."
            )
            fx_rate = None

    shares_series = _shares_outstanding_series(tkr)

    try:
        hist_ps, price_series = _historical_ps_series(
            tkr, ps_rev_series, years=history_years, shares=shares, cadence=revenue_cadence,
            shares_series=shares_series,
        )
    except Exception:
        current_ps = market_cap / current_revenue_ttm
        hist_ps = pd.Series([current_ps], index=[pd.Timestamp.today()])
        price_series = _fallback_price_series(tkr, years=history_years)

    cagr_price_series = _fallback_price_series(tkr, years=history_years)
    if cagr_price_series is None or cagr_price_series.empty:
        cagr_price_series = price_series

    forward_rev = _forward_revenue_estimate(tkr)
    if forward_rev and fx_rate:
        forward_rev = forward_rev * fx_rate

    fundamentals = _fundamentals(tkr, native_revenue_ttm, revenue_cadence)

    extras: dict = {}
    extras.update(_growth_durability(tkr))
    roic_series = _roic_series(tkr)
    if not roic_series.empty:
        extras["roic"] = float(roic_series.iloc[-1])
        extras["roic_avg_3y"] = float(roic_series.tail(3).mean())
        if len(roic_series) >= 2:
            extras["roic_trend"] = float(roic_series.iloc[-1] - roic_series.iloc[0])
    dilution = _share_dilution(tkr)
    if dilution is not None:
        extras["share_count_cagr_3y"] = dilution
    extras.update(_capital_allocation(tkr, revenue_cadence))
    extras.update(_owner_earnings(tkr, market_cap, fx_rate, revenue_ccy, price_ccy, revenue_cadence))
    extras.update(_relative_strength(tkr, symbol, price_series=price_series))
    extras.update(_eps_revisions(tkr))

    price_cagr_3y = _price_cagr(cagr_price_series, 3)
    market_cap_cagr_3y = None
    if price_cagr_3y is not None:
        share_cagr = extras.get("share_count_cagr_3y")
        if share_cagr is not None and share_cagr > -1:
            market_cap_cagr_3y = ((1 + price_cagr_3y) * (1 + share_cagr)) - 1
        else:
            market_cap_cagr_3y = price_cagr_3y
    extras["price_cagr_3y"] = price_cagr_3y
    extras["market_cap_cagr_3y"] = market_cap_cagr_3y

    return RawTickerData(
        ticker=symbol,
        current_revenue_ttm=current_revenue_ttm,
        current_market_cap=float(market_cap),
        historical_ps_series=hist_ps,
        forward_revenue_estimate=forward_rev,
        revenue_cadence=revenue_cadence,
        revenue_currency=revenue_ccy,
        price_currency=price_ccy,
        fx_rate_applied=fx_rate,
        currency_note=currency_note,
        **fundamentals,
        **extras,
    )


def fetch_watchlist(tickers: list[str], history_years: int = 5, pause_seconds: float = 1.0):
    for symbol in tickers:
        try:
            yield symbol, fetch_ticker(symbol, history_years=history_years)
        except Exception as exc:  # noqa: BLE001
            log.warning("Failed to fetch %s: %s", symbol, exc)
            yield symbol, exc
        time.sleep(pause_seconds)
