"""
Streamlit dashboard for the valuation engine.
"""

import sqlite3
from pathlib import Path

import pandas as pd
import plotly.graph_objects as go
import streamlit as st

from engine.fetch import fetch_ticker
from engine.metrics import compute_valuation, compute_buy_priority_scores

ROOT = Path(__file__).resolve().parent
LATEST_CSV = ROOT / "data" / "latest.csv"
HISTORY_DB = ROOT / "data" / "history.db"

st.set_page_config(page_title="Valuation Terminal", layout="wide", initial_sidebar_state="collapsed")


# ---------------------------------------------------------------------------
# Design tokens
# ---------------------------------------------------------------------------

SECTION_COLORS = {
    "INFRA": "#5B8DBE",
    "ENERGY & COMMODITY": "#C97C3D",
    "AI / SEMIS": "#8B6FD6",
    "EM": "#D4A94A",
    "Business & Futuristic Overlay": "#D65F7A",
    "ROBOTICS": "#3FB8AF",
    "BTC": "#F7931A",
}

DEFAULT_ACCENT = "#8B949E"

STATUS_COLORS = {
    "Forward Expectations Manageable": "#4FBF7A",
    "Forward Expectations Elevated": "#E0A63A",
    "Forward Expectations Stretched": "#E0584F",
    "Insufficient data": "#8B949E",
}

BG = "#0D1117"
SURFACE = "#161B22"
BORDER = "#262C36"
TEXT = "#E6EDF3"
TEXT_MUTED = "#8B949E"


def section_color(section: str) -> str:
    return SECTION_COLORS.get(section, DEFAULT_ACCENT)


def status_color(classification: str) -> str:
    return STATUS_COLORS.get(classification, DEFAULT_ACCENT)


def quality_color(flag: str) -> str:
    if flag == "Solid":
        return "#4FBF7A"
    if flag.startswith("Watch"):
        return "#E0A63A"
    if flag.startswith("Caution"):
        return "#E0584F"
    return "#8B949E"


def anti_bubble_color(flag: str) -> str:
    if flag == "No bubble signal":
        return "#4FBF7A"
    if flag == "Mild multiple expansion":
        return "#E0A63A"
    if flag in ("Elevated multiple expansion", "High multiple expansion risk"):
        return "#E0584F"
    return "#8B949E"


def safe_float(value):
    try:
        if value is None or pd.isna(value):
            return None
        return float(value)
    except Exception:
        return None


def fmt_multiple(value) -> str:
    v = safe_float(value)
    return "n/a" if v is None else f"{v:.2f}x"


def fmt_net_debt(value) -> str:
    v = safe_float(value)
    if v is None:
        return "n/a"
    return f"Net cash ({abs(v):.2f}x)" if v < 0 else f"{v:.2f}x"


def fmt_pct(value, digits: int = 1) -> str:
    v = safe_float(value)
    return "n/a" if v is None else f"{v * 100:.{digits}f}%"


def fmt_signed_pct(value, digits: int = 1) -> str:
    v = safe_float(value)
    return "n/a" if v is None else f"{v * 100:+.{digits}f}%"


def fmt_signed_pp(value, digits: int = 1) -> str:
    v = safe_float(value)
    return "n/a" if v is None else f"{v * 100:+.{digits}f}pp"


def fmt_large_amount(value) -> str:
    v = safe_float(value)

    if v is None:
        return "n/a"

    abs_value = abs(v)

    if abs_value >= 1_000_000_000:
        return f"${v / 1_000_000_000:,.2f}B"

    if abs_value >= 1_000_000:
        return f"${v / 1_000_000:,.0f}M"

    if abs_value >= 1_000:
        return f"${v / 1_000:,.0f}K"

    return f"${v:,.0f}"


st.markdown(f"""
<style>
@import url('https://fonts.googleapis.com/css2?family=Space+Grotesk:wght@500;600;700&family=Inter:wght@400;500;600&family=IBM+Plex+Mono:wght@400;500;600&display=swap');

html, body, [class*="css"] {{
    font-family: 'Inter', sans-serif;
}}

.stApp {{
    background-color: {BG};
}}

h1, h2, h3 {{
    font-family: 'Space Grotesk', sans-serif !important;
    letter-spacing: -0.01em;
}}

[data-testid="stMetricValue"], .mono {{
    font-family: 'IBM Plex Mono', monospace !important;
}}

.terminal-header {{
    display: flex;
    align-items: baseline;
    justify-content: space-between;
    border-bottom: 1px solid {BORDER};
    padding-bottom: 14px;
    margin-bottom: 6px;
}}

.terminal-title {{
    font-family: 'Space Grotesk', sans-serif;
    font-size: 1.7rem;
    font-weight: 700;
    color: {TEXT};
    margin: 0;
}}

.terminal-sub {{
    color: {TEXT_MUTED};
    font-size: 0.85rem;
    font-family: 'IBM Plex Mono', monospace;
}}

.summary-row {{
    display: flex;
    gap: 10px;
    margin: 18px 0 22px 0;
    flex-wrap: wrap;
}}

.summary-card {{
    background: {SURFACE};
    border: 1px solid {BORDER};
    border-radius: 10px;
    padding: 12px 18px;
    flex: 1;
    min-width: 140px;
}}

.summary-card .label {{
    color: {TEXT_MUTED};
    font-size: 0.72rem;
    text-transform: uppercase;
    letter-spacing: 0.06em;
    margin-bottom: 4px;
}}

.summary-card .value {{
    font-family: 'IBM Plex Mono', monospace;
    font-size: 1.4rem;
    font-weight: 600;
    color: {TEXT};
}}

.chip-row {{
    display: flex;
    gap: 8px;
    flex-wrap: wrap;
    margin-bottom: 16px;
}}

.chip {{
    display: inline-flex;
    align-items: center;
    gap: 6px;
    background: {SURFACE};
    border: 1px solid {BORDER};
    border-radius: 999px;
    padding: 5px 12px;
    font-size: 0.78rem;
    color: {TEXT};
}}

.chip .dot {{
    width: 8px;
    height: 8px;
    border-radius: 50%;
    display: inline-block;
}}

.section-card {{
    background: {SURFACE};
    border: 1px solid {BORDER};
    border-left: 4px solid var(--accent);
    border-radius: 10px;
    padding: 14px 18px;
    margin-bottom: 10px;
}}

.section-card .sc-title {{
    font-family: 'Space Grotesk', sans-serif;
    font-weight: 600;
    font-size: 1.05rem;
    color: {TEXT};
    margin-bottom: 2px;
}}

.section-card .sc-sub {{
    color: {TEXT_MUTED};
    font-size: 0.8rem;
}}

.detail-card {{
    background: {SURFACE};
    border: 1px solid {BORDER};
    border-top: 3px solid var(--accent);
    border-radius: 10px;
    padding: 14px 16px;
    height: 100%;
}}

.detail-card .dc-label {{
    color: {TEXT_MUTED};
    font-size: 0.72rem;
    text-transform: uppercase;
    letter-spacing: 0.05em;
    margin-bottom: 6px;
}}

.detail-card .dc-value {{
    font-family: 'IBM Plex Mono', monospace;
    font-size: 1.5rem;
    font-weight: 600;
    color: {TEXT};
}}

.badge {{
    display: inline-block;
    padding: 3px 10px;
    border-radius: 6px;
    font-size: 0.78rem;
    font-weight: 500;
}}

[data-testid="stDataFrame"] {{
    border: 1px solid {BORDER};
    border-radius: 8px;
}}
/* ---- polish layer ---- */
#MainMenu, footer, [data-testid="stToolbar"] {{ visibility: hidden; height: 0; }}
.block-container {{ padding-top: 1.6rem; max-width: 1400px; }}

.hero {{
    position: relative;
    overflow: hidden;
    background: linear-gradient(135deg, #131a26 0%, #0f1520 55%, #14102a 100%);
    border: 1px solid {BORDER};
    border-radius: 16px;
    padding: 24px 28px;
    margin-bottom: 18px;
}}
.hero::after {{
    content: "";
    position: absolute; right: -80px; top: -80px;
    width: 280px; height: 280px; border-radius: 50%;
    background: radial-gradient(circle, rgba(139,111,214,.28), transparent 70%);
}}
.hero-top {{ display: flex; justify-content: space-between; align-items: flex-start; gap: 16px; flex-wrap: wrap; position: relative; z-index: 1; }}
.hero-title {{
    font-family: 'Space Grotesk', sans-serif; font-size: 2rem; font-weight: 700; margin: 0;
    background: linear-gradient(90deg, #E6EDF3, #A9B8FF);
    -webkit-background-clip: text; -webkit-text-fill-color: transparent;
}}
.hero-tag {{ color: {TEXT_MUTED}; font-size: .92rem; margin-top: 4px; }}
.fresh {{
    display: inline-flex; align-items: center; gap: 8px; padding: 6px 12px; border-radius: 999px;
    background: rgba(255,255,255,.04); border: 1px solid {BORDER};
    font-family: 'IBM Plex Mono', monospace; font-size: .78rem; color: {TEXT};
}}
.fresh .pulse {{ width: 8px; height: 8px; border-radius: 50%; background: var(--c); box-shadow: 0 0 0 0 var(--c); animation: pulse 2s infinite; }}
@keyframes pulse {{ 70% {{ box-shadow: 0 0 0 8px transparent; }} 100% {{ box-shadow: 0 0 0 0 transparent; }} }}

.summary-card, .detail-card, .pick-card {{ transition: transform .15s ease, border-color .15s ease, box-shadow .15s ease; }}
.summary-card:hover, .detail-card:hover, .pick-card:hover {{
    transform: translateY(-2px); border-color: #3a4352; box-shadow: 0 6px 20px rgba(0,0,0,.35);
}}
.summary-card .sub {{ color: {TEXT_MUTED}; font-size: .72rem; margin-top: 2px; }}

.pick-card {{
    background: {SURFACE}; border: 1px solid {BORDER}; border-top: 3px solid var(--accent);
    border-radius: 12px; padding: 14px 16px; min-height: 190px;
}}
.pick-card .rank {{ white-space: nowrap; overflow: hidden; text-overflow: ellipsis; color: {TEXT_MUTED}; font-size: .7rem; letter-spacing: .08em; text-transform: uppercase; }}
.pick-card .tk {{ font-family: 'Space Grotesk', sans-serif; font-size: 1.35rem; font-weight: 700; color: {TEXT}; }}
.pick-card .meta {{ color: {TEXT_MUTED}; font-size: .78rem; margin: 2px 0 8px 0; min-height: 2.4em; }}
.pick-card .score {{ font-family: 'IBM Plex Mono', monospace; font-size: 1.15rem; font-weight: 600; color: {TEXT}; }}
.pick-card .bar {{ height: 5px; border-radius: 3px; background: {BORDER}; margin: 6px 0 8px 0; overflow: hidden; }}
.pick-card .bar > span {{ display: block; height: 100%; background: var(--accent); }}

.section-title {{
    font-family: 'Space Grotesk', sans-serif; font-weight: 600; font-size: 1.05rem; color: {TEXT};
    margin: 22px 0 10px 0; display: flex; align-items: center; gap: 10px;
}}
.section-title::after {{ content: ""; flex: 1; height: 1px; background: {BORDER}; }}

button[data-baseweb="tab"] {{ font-family: 'Space Grotesk', sans-serif; font-weight: 600; padding: 10px 18px; }}
button[data-baseweb="tab"][aria-selected="true"] {{ color: {TEXT}; }}
[data-baseweb="tab-highlight"] {{ background: linear-gradient(90deg, #8B6FD6, #5B8DBE) !important; height: 3px !important; }}
.stButton > button {{ border-radius: 8px; border: 1px solid {BORDER}; }}
</style>
""", unsafe_allow_html=True)


def style_fig(fig, height: int = 340):
    """Shared Plotly look so every chart matches the terminal theme."""
    fig.update_layout(
        height=height,
        margin=dict(t=30, b=10, l=10, r=10),
        plot_bgcolor=SURFACE,
        paper_bgcolor="rgba(0,0,0,0)",
        font=dict(color=TEXT, family="Inter"),
        legend=dict(bgcolor="rgba(0,0,0,0)", orientation="h", y=-0.15),
        hoverlabel=dict(bgcolor=SURFACE, bordercolor=BORDER, font=dict(family="IBM Plex Mono")),
    )
    fig.update_xaxes(gridcolor=BORDER, zeroline=False)
    fig.update_yaxes(gridcolor=BORDER, zeroline=False)
    return fig


def freshness(as_of):
    """Return (label, colour) describing how stale the data is."""
    try:
        ts = pd.to_datetime(as_of, utc=True)
        age_h = (pd.Timestamp.now(tz="UTC") - ts).total_seconds() / 3600
    except Exception:
        return "unknown", DEFAULT_ACCENT
    if age_h < 36:
        return f"Fresh · {ts:%d %b %Y %H:%M} UTC", "#4FBF7A"
    if age_h < 96:
        return f"Aging · {ts:%d %b %Y %H:%M} UTC", "#E0A63A"
    return f"Stale · {ts:%d %b %Y %H:%M} UTC", "#E0584F"


def net_debt_color(value):
    v = safe_float(value)
    if v is None:
        return None
    if v < 0:
        return "#4FBF7A"
    return "#E0584F" if v > 3 else ("#E0A63A" if v > 2 else "#4FBF7A")


@st.cache_data(ttl=3600)
def load_latest() -> pd.DataFrame:
    if not LATEST_CSV.exists():
        return pd.DataFrame()

    return pd.read_csv(LATEST_CSV)


@st.cache_data(ttl=3600)
def load_history(ticker: str) -> pd.DataFrame:
    if not HISTORY_DB.exists():
        return pd.DataFrame()

    with sqlite3.connect(HISTORY_DB) as conn:
        df = pd.read_sql(
            "SELECT * FROM valuation_snapshots WHERE ticker = ? ORDER BY as_of",
            conn,
            params=(ticker,),
        )

    if not df.empty:
        df["as_of"] = pd.to_datetime(df["as_of"])

    return df


def render_ticker_detail(row, show_trend: bool = True):
    """
    Renders the full ticker breakdown.
    Works for both stored rows and ad-hoc dictionary results.
    """
    ticker = row.get("ticker", "Unknown")
    accent = section_color(row.get("section", "")) if pd.notna(row.get("section")) else DEFAULT_ACCENT

    header_bits = [ticker]

    if pd.notna(row.get("section")):
        header_bits.append(f"{row['section']} · {row.get('layer', '')}")

    st.markdown(
        f'<div style="color:{TEXT_MUTED};font-size:0.85rem;margin-bottom:10px;">{" · ".join(header_bits)}</div>',
        unsafe_allow_html=True,
    )

    if row.get("currency_note") and pd.isna(row.get("fx_rate_applied")) and pd.notna(row.get("revenue_currency")):
        st.warning(f"⚠ {row['currency_note']}")

    def card(col, label, value, color=None):
        color = color or accent

        col.markdown(
            f"""
            <div class="detail-card" style="--accent:{color}">
                <div class="dc-label">{label}</div>
                <div class="dc-value">{value}</div>
            </div>
            """,
            unsafe_allow_html=True,
        )

    # -----------------------------------------------------------------
    # Valuation
    # -----------------------------------------------------------------
    st.markdown("##### Valuation")

    c1, c2, c3, c4 = st.columns(4)

    card(c1, "Current P/S", fmt_multiple(row.get("current_ps")))
    card(c2, "Historical median", fmt_multiple(row.get("hist_median_ps")))
    card(c3, "Forward P/S", fmt_multiple(row.get("forward_ps")))

    classification = row.get("expectations_classification", "Insufficient data")

    card(
        c4,
        "Expectations",
        classification.replace("Forward Expectations ", ""),
        color=status_color(classification),
    )

    if row.get("plain_explanation"):
        st.markdown(
            f'<div style="background:{SURFACE};border:1px solid {BORDER};border-left:4px solid {accent};'
            f'border-radius:8px;padding:12px 16px;margin:12px 0;color:{TEXT};font-size:0.92rem;line-height:1.5;">'
            f'{row["plain_explanation"]}</div>',
            unsafe_allow_html=True,
        )

    median_ps = safe_float(row.get("hist_median_ps"))
    p75_ps = safe_float(row.get("hist_p75_ps"))
    current_ps = safe_float(row.get("current_ps"))
    p90_ps = safe_float(row.get("hist_p90_ps"))
    forward_ps = safe_float(row.get("forward_ps"))

    fig = go.Figure(
        go.Bar(
            x=["Median", "75th pct", "Current", "90th pct", "Forward"],
            y=[median_ps, p75_ps, current_ps, p90_ps, forward_ps],
            marker_color=[TEXT_MUTED, TEXT_MUTED, accent, TEXT_MUTED, "#4FBF7A"],
            text=[
                f"{v:.1f}x" if v is not None else ""
                for v in [median_ps, p75_ps, current_ps, p90_ps, forward_ps]
            ],
            textposition="outside",
        )
    )

    fig.update_layout(
        height=320,
        margin=dict(t=20, b=10),
        plot_bgcolor=SURFACE,
        paper_bgcolor=BG,
        font=dict(color=TEXT, family="IBM Plex Mono"),
        yaxis=dict(title="Price / Sales (x)", gridcolor=BORDER),
        xaxis=dict(gridcolor=BORDER),
    )

    st.plotly_chart(fig, width="stretch")

    # -----------------------------------------------------------------
    # Blended valuation pillar, DCA allocation tier, expected CAGR
    # -----------------------------------------------------------------
    pillar = row.get("valuation_pillar")
    if pillar and pillar != "P/S growth-gap":
        st.caption(f"🔀 {pillar}")

    e1, e2, e3 = st.columns(3)

    alloc_label = row.get("allocation_classification", "Insufficient data")
    alloc_mult = safe_float(row.get("allocation_multiplier"))
    alloc_color = (
        "#4FBF7A" if alloc_mult is not None and alloc_mult >= 1.5
        else "#8FBF6A" if alloc_mult is not None and alloc_mult >= 1.0
        else "#E0A63A" if alloc_mult is not None and alloc_mult >= 0.75
        else "#E0584F" if alloc_mult is not None
        else DEFAULT_ACCENT
    )
    card(
        e1,
        "DCA allocation tier",
        f"{alloc_label} ({alloc_mult:.2f}x)" if alloc_mult is not None else alloc_label,
        color=alloc_color,
    )

    priority = safe_float(row.get("buy_priority_score"))
    card(e2, "Buy priority score", f"{priority:.0f} / 100" if priority is not None else "n/a")

    expected_cagr = safe_float(row.get("expected_cagr"))
    card(
        e3,
        "Expected CAGR (est.)",
        fmt_signed_pct(expected_cagr) if expected_cagr is not None else "n/a",
        color="#4FBF7A" if expected_cagr is not None and expected_cagr > 0 else DEFAULT_ACCENT,
    )

    if expected_cagr is not None:
        g = safe_float(row.get("expected_cagr_growth_component"))
        i = safe_float(row.get("expected_cagr_income_component"))
        r = safe_float(row.get("expected_cagr_reversion_component"))
        parts = []
        if g is not None:
            parts.append(f"growth {g*100:+.1f}%")
        if i is not None:
            parts.append(f"owner earnings yield {i*100:+.1f}%")
        if r is not None:
            parts.append(f"valuation reversion (3Y annualized) {r*100:+.1f}%")
        st.caption("Expected CAGR ≈ " + " + ".join(parts) + ". Rough estimate, not a forecast guarantee.")

    if show_trend:
        hist = load_history(ticker)

        if len(hist) > 1:
            st.markdown("##### P/S over time")

            line = go.Figure(
                go.Scatter(
                    x=hist["as_of"],
                    y=hist["current_ps"],
                    mode="lines+markers",
                    line=dict(color=accent, width=2),
                    marker=dict(size=5),
                )
            )

            line.update_layout(
                height=260,
                margin=dict(t=10, b=10),
                plot_bgcolor=SURFACE,
                paper_bgcolor=BG,
                font=dict(color=TEXT, family="IBM Plex Mono"),
                yaxis=dict(title="Current P/S (x)", gridcolor=BORDER),
                xaxis=dict(gridcolor=BORDER),
            )

            st.plotly_chart(line, width="stretch")

    else:
        st.caption("Trend history isn't tracked for ad-hoc lookups -- only for tickers in the configured watchlist.")

    # -----------------------------------------------------------------
    # Fundamentals overlay
    # -----------------------------------------------------------------
    st.markdown("##### Fundamentals")

    has_any_fundamental = any(
        pd.notna(row.get(f))
        for f in [
            "gross_margin",
            "operating_margin",
            "net_margin",
            "net_debt_to_ebitda",
            "fcf_margin",
            "cash_conversion",
        ]
    )

    if not has_any_fundamental:
        st.caption("No fundamentals data available for this ticker.")
    else:
        f1, f2, f3, f4 = st.columns(4)

        card(f1, "Operating margin", fmt_pct(row.get("operating_margin")))
        card(f2, "Net margin", fmt_pct(row.get("net_margin")))
        card(f3, "Net debt / EBITDA", fmt_net_debt(row.get("net_debt_to_ebitda")),
             color=net_debt_color(row.get("net_debt_to_ebitda")))
        card(f4, "FCF margin", fmt_pct(row.get("fcf_margin")))

    # -----------------------------------------------------------------
    # Owner earnings overlay
    # -----------------------------------------------------------------
    owner_yield = safe_float(row.get("owner_earnings_yield"))

    if owner_yield is not None:
        if owner_yield >= 0.04:
            owner_yield_color = "#4FBF7A"
        elif owner_yield >= 0.0:
            owner_yield_color = "#E0A63A"
        else:
            owner_yield_color = "#E0584F"
    else:
        owner_yield_color = DEFAULT_ACCENT

    if any(
        pd.notna(row.get(f))
        for f in [
            "owner_earnings_yield",
            "owner_earnings_ttm",
            "maintenance_capex_ttm",
        ]
    ):
        oe1, oe2, oe3 = st.columns(3)

        card(
            oe1,
            "Owner earnings yield",
            fmt_pct(owner_yield),
            color=owner_yield_color,
        )

        card(
            oe2,
            "Owner earnings (TTM)",
            fmt_large_amount(row.get("owner_earnings_ttm")),
        )

        card(
            oe3,
            "Maintenance capex (TTM)",
            fmt_large_amount(row.get("maintenance_capex_ttm")),
        )

        if row.get("owner_earnings_method"):
            st.caption(f"Owner earnings method: {row['owner_earnings_method']}")

    if has_any_fundamental:
        quality = row.get("quality_flag", "Insufficient data")
        qcolor = quality_color(quality)

        st.markdown(
            f'<div style="margin-top:12px;">'
            f'<span class="badge" style="background:{qcolor}22;color:{qcolor};border:1px solid {qcolor}55;">'
            f'{quality}</span></div>',
            unsafe_allow_html=True,
        )

        st.caption(
            "Fundamentals read: flags unprofitability, high leverage, or negative free cash flow."
        )

    # -----------------------------------------------------------------
    # Growth durability
    # -----------------------------------------------------------------
    st.markdown("##### Growth durability")

    if pd.isna(row.get("revenue_cagr_3y")) and pd.isna(row.get("revenue_cagr_5y")):
        st.caption("Not enough annual history available to compute a multi-year revenue CAGR.")
    else:
        d1, d2 = st.columns(2)

        card(d1, "Revenue CAGR (3Y)", fmt_pct(row.get("revenue_cagr_3y")))
        card(d2, "Revenue CAGR (5Y)", fmt_pct(row.get("revenue_cagr_5y")))

        st.caption(
            "Compare this to the forward growth estimate above."
        )

    # -----------------------------------------------------------------
    # Management
    # -----------------------------------------------------------------
    st.markdown("##### Management")

    has_mgmt = any(
        pd.notna(row.get(f))
        for f in [
            "roic",
            "share_count_cagr_3y",
            "buybacks_ttm",
            "dividends_ttm",
            "acquisitions_ttm",
        ]
    )

    if not has_mgmt:
        st.caption("No management/capital-allocation data available for this ticker.")
    else:
        m1, m2, m3, m4 = st.columns(4)

        card(m1, "ROIC", fmt_pct(row.get("roic")))

        persistence_label = row.get("roic_persistence_label", "Insufficient data")
        persistence_score = safe_float(row.get("roic_persistence_score"))
        persistence_color = (
            "#4FBF7A" if persistence_score is not None and persistence_score >= 70
            else "#E0A63A" if persistence_score is not None and persistence_score >= 45
            else "#E0584F" if persistence_score is not None
            else DEFAULT_ACCENT
        )
        card(
            m4,
            "ROIC persistence",
            f"{persistence_label} ({persistence_score:.0f})" if persistence_score is not None else persistence_label,
            color=persistence_color,
        )

        dilution = safe_float(row.get("share_count_cagr_3y"))

        if dilution is not None:
            dilution_text = f"{dilution * 100:+.1f}%"
            dilution_color = "#4FBF7A" if dilution < 0 else ("#E0A63A" if dilution < 0.03 else "#E0584F")
        else:
            dilution_text, dilution_color = "n/a", accent

        card(m2, "Share count CAGR (3Y)", dilution_text, color=dilution_color)

        allocation_parts = []

        for label, key in [
            ("Buybacks", "buybacks_ttm"),
            ("Dividends", "dividends_ttm"),
            ("M&A", "acquisitions_ttm"),
        ]:
            val = safe_float(row.get(key))

            if val is not None and val:
                allocation_parts.append(f"{label} ${val / 1e6:,.0f}M")

        card(m3, "Capital deployed (TTM)", " · ".join(allocation_parts) if allocation_parts else "n/a")

        st.caption(
            "Share count CAGR: negative = net buybacks, positive = dilution."
        )

    # -----------------------------------------------------------------
    # Risk / market context
    # -----------------------------------------------------------------
    st.markdown("##### Risk & market context")

    has_risk = pd.notna(row.get("relative_strength_6m")) or pd.notna(row.get("eps_revisions_up_30d"))

    if not has_risk:
        st.caption("No relative-strength or estimate-revision data available for this ticker.")
    else:
        k1, k2, k3 = st.columns(3)

        card(k1, "6M return", fmt_signed_pct(row.get("price_return_6m")))

        bm = row.get("benchmark_symbol", "benchmark")
        rel = safe_float(row.get("relative_strength_6m"))

        rel_color = (
            "#4FBF7A" if rel is not None and rel > 0
            else "#E0584F" if rel is not None and rel < 0
            else accent
        )

        card(k2, f"Vs. {bm} (6M)", fmt_signed_pp(rel), color=rel_color)

        up, down = row.get("eps_revisions_up_30d"), row.get("eps_revisions_down_30d")

        if pd.notna(up) or pd.notna(down):
            card(k3, "EPS revisions (30D)", f"↑{int(up) if pd.notna(up) else 0} / ↓{int(down) if pd.notna(down) else 0}")
        else:
            card(k3, "EPS revisions (30D)", "n/a")

        st.caption(
            "Relative strength compares 6-month price return to a region-appropriate index."
        )

    # -----------------------------------------------------------------
    # Anti-bubble detector
    # -----------------------------------------------------------------
    st.markdown("##### Anti-bubble detector")

    if pd.isna(row.get("multiple_expansion_gap_3y")):
        st.caption(
            "Not enough 3-year market cap and revenue history available to compute multiple expansion."
        )
    else:
        b1, b2, b3, b4 = st.columns(4)

        card(b1, "Market cap CAGR (3Y)", fmt_signed_pct(row.get("market_cap_cagr_3y")))
        card(b2, "Revenue CAGR (3Y)", fmt_signed_pct(row.get("revenue_cagr_3y")))

        gap = safe_float(row.get("multiple_expansion_gap_3y"))

        if gap is not None:
            if gap <= 0.05:
                gap_color = "#4FBF7A"
            elif gap <= 0.20:
                gap_color = "#E0A63A"
            else:
                gap_color = "#E0584F"

            gap_text = f"{gap * 100:+.1f}pp"
        else:
            gap_color = DEFAULT_ACCENT
            gap_text = "n/a"

        card(b3, "Multiple expansion gap", gap_text, color=gap_color)

        bubble_flag = row.get("anti_bubble_flag", "Insufficient data")

        card(
            b4,
            "Bubble read",
            bubble_flag,
            color=anti_bubble_color(bubble_flag),
        )

        if row.get("anti_bubble_note"):
            st.caption(row["anti_bubble_note"])
        else:
            st.caption(
                "Gap = 3-year market cap growth minus 3-year revenue growth."
            )


@st.cache_data(ttl=600, show_spinner=False)
def fetch_adhoc(symbol: str, history_years: int = 5) -> dict:
    """
    Live fetch + compute for a ticker outside the configured watchlist.
    """
    raw = fetch_ticker(symbol, history_years=history_years)

    result = compute_valuation(
        ticker=symbol,
        current_revenue_ttm=raw.current_revenue_ttm,
        current_market_cap=raw.current_market_cap,
        historical_ps_series=raw.historical_ps_series,
        forward_revenue_estimate=raw.forward_revenue_estimate,
        revenue_cadence=raw.revenue_cadence,
        gross_margin=raw.gross_margin,
        operating_margin=raw.operating_margin,
        net_margin=raw.net_margin,
        net_debt_to_ebitda=raw.net_debt_to_ebitda,
        interest_coverage=raw.interest_coverage,
        free_cash_flow_ttm=raw.free_cash_flow_ttm,
        fcf_margin=raw.fcf_margin,
        cash_conversion=raw.cash_conversion,
        revenue_currency=raw.revenue_currency,
        price_currency=raw.price_currency,
        fx_rate_applied=raw.fx_rate_applied,
        currency_note=raw.currency_note,
        revenue_cagr_3y=raw.revenue_cagr_3y,
        revenue_cagr_5y=raw.revenue_cagr_5y,
        roic=raw.roic,
        share_count_cagr_3y=raw.share_count_cagr_3y,
        buybacks_ttm=raw.buybacks_ttm,
        dividends_ttm=raw.dividends_ttm,
        acquisitions_ttm=raw.acquisitions_ttm,
        price_return_6m=raw.price_return_6m,
        benchmark_symbol=raw.benchmark_symbol,
        benchmark_return_6m=raw.benchmark_return_6m,
        relative_strength_6m=raw.relative_strength_6m,
        eps_revisions_up_30d=raw.eps_revisions_up_30d,
        eps_revisions_down_30d=raw.eps_revisions_down_30d,
        owner_earnings_ttm=raw.owner_earnings_ttm,
        owner_earnings_yield=raw.owner_earnings_yield,
        maintenance_capex_ttm=raw.maintenance_capex_ttm,
        owner_earnings_method=raw.owner_earnings_method,
        price_cagr_3y=raw.price_cagr_3y,
        market_cap_cagr_3y=raw.market_cap_cagr_3y,
        roic_avg_3y=raw.roic_avg_3y,
        roic_trend=raw.roic_trend,
    )

    return result.to_dict()


df = load_latest()

_fresh_label, _fresh_color = freshness(df["as_of"].max()) if not df.empty and "as_of" in df.columns else ("no data", DEFAULT_ACCENT)

st.markdown(
    f"""
    <div class="hero">
        <div class="hero-top">
            <div>
                <div class="hero-title">Valuation Terminal</div>
                <div class="hero-tag">Is the price asking for more growth than the market expects? {len(df)} tickers, ranked by expectations, quality and buy priority.</div>
            </div>
            <div class="fresh" style="--c:{_fresh_color}"><span class="pulse"></span>{_fresh_label}</div>
        </div>
    </div>
    """,
    unsafe_allow_html=True,
)

if df.empty:
    st.info(
        "No watchlist data yet. Run `python -m engine.run` locally, or trigger the "
        "'Refresh valuation data' workflow from the GitHub Actions tab. The Ad-hoc "
        "search tab below works regardless."
    )


# ---------------------------------------------------------------------------
# Summary strip
# ---------------------------------------------------------------------------

if not df.empty:
    if "expectations_classification" in df.columns:
        n_manageable = (df["expectations_classification"] == "Forward Expectations Manageable").sum()
        n_elevated = (df["expectations_classification"] == "Forward Expectations Elevated").sum()
        n_stretched = (df["expectations_classification"] == "Forward Expectations Stretched").sum()
    else:
        n_manageable = n_elevated = n_stretched = 0

    avg_gap = None

    if "growth_gap" in df.columns and df["growth_gap"].notna().any():
        avg_gap = df["growth_gap"].dropna().mean() * 100

    n_total = len(df)
    n_cheap = int(df["allocation_classification"].isin(["Deep Undervalued", "Undervalued"]).sum()) \
        if "allocation_classification" in df.columns else 0
    n_flags = int(df["plain_explanation"].astype(str).str.startswith("⚠").sum()) \
        if "plain_explanation" in df.columns else 0
    pct = lambda n: f"{n / n_total * 100:.0f}% of watchlist" if n_total else ""

    st.markdown(
        f"""
        <div class="summary-row">
            <div class="summary-card"><div class="label">Tickers</div><div class="value">{n_total}</div>
                <div class="sub">{n_flags} with data flags</div></div>
            <div class="summary-card"><div class="label" style="color:#4FBF7A">Undervalued tiers</div>
                <div class="value">{n_cheap}</div><div class="sub">{pct(n_cheap)}</div></div>
            <div class="summary-card"><div class="label">Avg growth gap</div>
                <div class="value">{f'{avg_gap:+.1f}%' if avg_gap is not None else 'n/a'}</div>
                <div class="sub">required minus forecast</div></div>
            <div class="summary-card"><div class="label" style="color:{STATUS_COLORS['Forward Expectations Manageable']}">Manageable</div>
                <div class="value">{n_manageable}</div><div class="sub">{pct(n_manageable)}</div></div>
            <div class="summary-card"><div class="label" style="color:{STATUS_COLORS['Forward Expectations Elevated']}">Elevated</div>
                <div class="value">{n_elevated}</div><div class="sub">{pct(n_elevated)}</div></div>
            <div class="summary-card"><div class="label" style="color:{STATUS_COLORS['Forward Expectations Stretched']}">Stretched</div>
                <div class="value">{n_stretched}</div><div class="sub">{pct(n_stretched)}</div></div>
        </div>
        """,
        unsafe_allow_html=True,
    )


tab_overview, tab_payday, tab_detail, tab_search = st.tabs(
    ["Watchlist", "Payday allocation", "Ticker detail", "Ad-hoc search"]
)


# ---------------------------------------------------------------------------
# Watchlist tab
# ---------------------------------------------------------------------------

def render_overview_section():
    """Top picks + three at-a-glance charts shown above the watchlist table."""
    # Top picks
    if "buy_priority_score" in df.columns and df["buy_priority_score"].notna().any():
        st.markdown('<div class="section-title">Top buy-priority picks</div>', unsafe_allow_html=True)
        top = df.dropna(subset=["buy_priority_score"]).nlargest(5, "buy_priority_score")
        cols = st.columns(len(top))
        for i, (col, (_, r)) in enumerate(zip(cols, top.iterrows()), start=1):
            acc = section_color(r.get("section", "")) if pd.notna(r.get("section")) else DEFAULT_ACCENT
            score = safe_float(r.get("buy_priority_score")) or 0.0
            ps, med = safe_float(r.get("current_ps")), safe_float(r.get("hist_median_ps"))
            rel = f"{(ps / med - 1) * 100:+.0f}% vs own median P/S" if ps and med else "n/a"
            col.markdown(
                f"""
                <div class="pick-card" style="--accent:{acc}">
                    <div class="rank">#{i} · {r.get('section', '') if pd.notna(r.get('section')) else ''}</div>
                    <div class="tk">{r['ticker']}</div>
                    <div class="meta">{r.get('allocation_classification', '')} · {rel}</div>
                    <div class="score">{score:.1f}<span style="color:{TEXT_MUTED};font-size:.75rem"> / 100</span></div>
                    <div class="bar"><span style="width:{max(0, min(score, 100))}%"></span></div>
                    <span class="badge" style="background:{quality_color(str(r.get('quality_flag', '')))}22;color:{quality_color(str(r.get('quality_flag', '')))}">{r.get('quality_flag', 'n/a')}</span>
                </div>
                """,
                unsafe_allow_html=True,
            )

    st.markdown('<div class="section-title">Market map</div>', unsafe_allow_html=True)
    c1, c2 = st.columns([3, 2])

    # Scatter: price vs own history (x) against forecast growth (y)
    need = {"current_ps", "hist_median_ps", "forward_revenue_growth", "expectations_classification"}
    if need.issubset(df.columns):
        m = df.copy()
        m["rel"] = pd.to_numeric(m["current_ps"], errors="coerce") / pd.to_numeric(m["hist_median_ps"], errors="coerce")
        m["fg"] = pd.to_numeric(m["forward_revenue_growth"], errors="coerce").clip(upper=1.0) * 100
        m = m.replace([float("inf"), float("-inf")], pd.NA).dropna(subset=["rel", "fg"])
        fig = go.Figure()
        for cls, colr in STATUS_COLORS.items():
            sub = m[m["expectations_classification"] == cls]
            if sub.empty:
                continue
            fig.add_trace(go.Scatter(
                x=sub["rel"], y=sub["fg"], mode="markers", name=cls.replace("Forward Expectations ", ""),
                text=sub["ticker"],
                marker=dict(size=11, color=colr, opacity=.85, line=dict(width=1, color=BG)),
                hovertemplate="<b>%{text}</b><br>P/S vs median: %{x:.2f}x<br>Fwd growth: %{y:.0f}%<extra></extra>",
            ))
        fig.add_vline(x=1, line_dash="dot", line_color=TEXT_MUTED)
        fig.update_layout(title="Price vs own history, against forecast growth",
                          xaxis_title="Current P/S ÷ historical median (left = cheaper than usual)",
                          yaxis_title="Forward revenue growth % (capped at 100)")
        c1.plotly_chart(style_fig(fig, 380), width="stretch")

    # Donut: expectations mix
    if "expectations_classification" in df.columns:
        vc = df["expectations_classification"].value_counts()
        fig = go.Figure(go.Pie(
            labels=[v.replace("Forward Expectations ", "") for v in vc.index], values=vc.values, hole=.62,
            marker=dict(colors=[status_color(v) for v in vc.index], line=dict(color=BG, width=2)),
            textinfo="label+value", sort=False,
        ))
        fig.update_layout(title="Expectations mix", showlegend=False,
                          annotations=[dict(text=f"{len(df)}<br>tickers", showarrow=False, font=dict(size=16, color=TEXT))])
        c2.plotly_chart(style_fig(fig, 380), width="stretch")

    # Bars: DCA tiers
    if "allocation_classification" in df.columns:
        order = ["Deep Undervalued", "Undervalued", "Fair Value", "Expensive", "Very Expensive", "Insufficient data"]
        palette = ["#2f9e5f", "#4FBF7A", "#8B949E", "#E0A63A", "#E0584F", "#4a5260"]
        vc = df["allocation_classification"].value_counts().reindex(order).dropna()
        fig = go.Figure(go.Bar(x=vc.index, y=vc.values, text=vc.values, textposition="outside",
                               marker_color=[palette[order.index(i)] for i in vc.index]))
        fig.update_layout(title="DCA tiers", yaxis_title="Tickers")
        st.plotly_chart(style_fig(fig, 280), width="stretch")

    st.markdown('<div class="section-title">Full watchlist</div>', unsafe_allow_html=True)


def render_watchlist_tab():
    if df.empty:
        st.caption("Nothing to show yet -- run the engine to populate the watchlist.")
        return

    render_overview_section()

    has_sections = "section" in df.columns and df["section"].notna().any()

    if has_sections:
        chips = "".join(
            f'<span class="chip"><span class="dot" style="background:{section_color(s)}"></span>{s}</span>'
            for s in sorted(df["section"].dropna().unique())
        )

        st.markdown(f'<div class="chip-row">{chips}</div>', unsafe_allow_html=True)

        sections = ["All"] + sorted(df["section"].dropna().unique())
        section_filter = st.selectbox("Filter by section", sections, label_visibility="collapsed")

        filtered = df if section_filter == "All" else df[df["section"] == section_filter]
    else:
        filtered = df

    cols = [
        "ticker",
        "current_ps",
        "hist_median_ps",
        "forward_ps",
        "forward_revenue_growth",
        "growth_gap",
        "expectations_classification",
    ]

    if has_sections:
        cols = ["ticker", "section", "layer", "portfolio_weight"] + cols[1:]

    if "quality_flag" in filtered.columns:
        cols.append("quality_flag")

    if "anti_bubble_flag" in filtered.columns:
        cols.append("anti_bubble_flag")

    if "buy_priority_score" in filtered.columns:
        cols.append("buy_priority_score")

    if "allocation_classification" in filtered.columns:
        cols.append("allocation_classification")

    view = filtered[[c for c in cols if c in filtered.columns]].copy()

    # Surface the sanity-guard warnings (units/currency mismatches, structural
    # breaks, etc.) that compute_valuation() records in plain_explanation --
    # otherwise a row can show extreme numbers with no visible reason why.
    if "plain_explanation" in filtered.columns:
        view["Data flag"] = filtered["plain_explanation"].apply(
            lambda text: "⚠ Check data" if isinstance(text, str) and text.startswith("⚠") else ""
        )

    if "forward_revenue_growth" in view.columns:
        view["forward_revenue_growth"] = view["forward_revenue_growth"] * 100

    if "growth_gap" in view.columns:
        view["growth_gap"] = view["growth_gap"] * 100

    if "portfolio_weight" in view.columns:
        view["portfolio_weight"] = view["portfolio_weight"] * 100

    rename_map = {
        "section": "Section",
        "layer": "Layer",
        "portfolio_weight": "Target wt %",
        "current_ps": "Current P/S",
        "hist_median_ps": "Median P/S",
        "forward_ps": "Forward P/S",
        "forward_revenue_growth": "Fwd growth %",
        "growth_gap": "Growth gap %",
        "expectations_classification": "Expectations",
        "quality_flag": "Fundamentals",
        "anti_bubble_flag": "Bubble Read",
        "buy_priority_score": "Buy Priority",
        "allocation_classification": "DCA Tier",
    }

    view = view.rename(columns=rename_map)

    sort_options = [c for c in view.columns if c != "ticker"]
    if "Buy Priority" in sort_options:
        default_sort = "Buy Priority"
    elif "Growth gap %" in sort_options:
        default_sort = "Growth gap %"
    else:
        default_sort = sort_options[0]

    sort_col = st.selectbox("Sort by", sort_options, index=sort_options.index(default_sort))

    view = view.sort_values(sort_col, ascending=sort_col in ("Ticker",))

    column_config = {
        "Current P/S": st.column_config.NumberColumn(format="%.2fx"),
        "Median P/S": st.column_config.NumberColumn(format="%.2fx"),
        "Forward P/S": st.column_config.NumberColumn(format="%.2fx"),
        "Fwd growth %": st.column_config.NumberColumn(format="%.1f%%"),
        "Growth gap %": st.column_config.NumberColumn(format="%+.1f%%"),
        "Buy Priority": st.column_config.NumberColumn(format="%.1f"),
    }

    if "Target wt %" in view.columns:
        max_wt = float(view["Target wt %"].max()) if not view.empty and pd.notna(view["Target wt %"].max()) else 1.0

        column_config["Target wt %"] = st.column_config.ProgressColumn(
            format="%.2f%%",
            min_value=0,
            max_value=max_wt,
        )

    st.dataframe(view, width="stretch", hide_index=True, column_config=column_config)


with tab_overview:
    render_watchlist_tab()


# ---------------------------------------------------------------------------
# Payday allocation tab -- turns the engine from an analysis tool into an
# allocation engine: given a monthly contribution, deploy it top-down by
# Buy Priority Score, sized per-ticker by its DCA allocation multiplier.
# ---------------------------------------------------------------------------

def render_payday_tab():
    if df.empty:
        st.caption("Nothing to show yet -- run the engine to populate the watchlist.")
        return

    if "buy_priority_score" not in df.columns or df["buy_priority_score"].isna().all():
        st.caption(
            "No Buy Priority Score available -- re-run `python -m engine.run` to compute it "
            "(it's calculated cross-sectionally across the whole watchlist)."
        )
        return

    st.caption(
        "Deploys a monthly contribution top-down by Buy Priority Score, sized within each "
        "ticker's target portfolio weight by its valuation-driven DCA multiplier. This is a "
        "sizing aid, not investment advice -- always sanity-check before placing real orders."
    )

    contribution = st.number_input(
        "Monthly contribution ($)", min_value=0.0, value=1000.0, step=50.0
    )

    alloc_df = df.copy()
    alloc_df["allocation_multiplier"] = pd.to_numeric(
        alloc_df.get("allocation_multiplier", 1.0), errors="coerce"
    ).fillna(1.0)
    alloc_df["portfolio_weight"] = pd.to_numeric(
        alloc_df.get("portfolio_weight", 0.0), errors="coerce"
    ).fillna(0.0)

    # Base $ per ticker = contribution split by target portfolio weight (falls
    # back to an even split if weights aren't populated, e.g. ad-hoc-only data).
    if alloc_df["portfolio_weight"].sum() > 0:
        base_weight = alloc_df["portfolio_weight"] / alloc_df["portfolio_weight"].sum()
    else:
        base_weight = pd.Series(1.0 / len(alloc_df), index=alloc_df.index)

    raw_dollars = contribution * base_weight * alloc_df["allocation_multiplier"]

    # Multipliers mean the tiers don't sum back to the contribution amount by
    # construction (that's the point -- cheap names get MORE than their base
    # weight), so rescale the whole set back to the contribution total.
    total_raw = raw_dollars.sum()
    if total_raw > 0:
        alloc_df["Buy $ this payday"] = raw_dollars * (contribution / total_raw)
    else:
        alloc_df["Buy $ this payday"] = 0.0

    view_cols = [
        "ticker", "buy_priority_score", "allocation_classification",
        "allocation_multiplier", "Buy $ this payday",
    ]
    view = alloc_df[[c for c in view_cols if c in alloc_df.columns]].copy()
    view = view.rename(columns={
        "ticker": "Ticker",
        "buy_priority_score": "Buy Priority",
        "allocation_classification": "DCA Tier",
        "allocation_multiplier": "Multiplier",
    })
    view = view.sort_values("Buy Priority", ascending=False)

    st.dataframe(
        view,
        width="stretch",
        hide_index=True,
        column_config={
            "Buy Priority": st.column_config.NumberColumn(format="%.1f"),
            "Multiplier": st.column_config.NumberColumn(format="%.2fx"),
            "Buy $ this payday": st.column_config.NumberColumn(format="$%.2f"),
        },
    )


with tab_payday:
    render_payday_tab()


# ---------------------------------------------------------------------------
# Ticker detail tab
# ---------------------------------------------------------------------------

with tab_detail:
    if df.empty:
        st.caption("Nothing to show yet -- run the engine to populate the watchlist.")
    else:
        ticker = st.selectbox("Ticker", sorted(df["ticker"].unique()))
        row = df[df["ticker"] == ticker].iloc[0]

        render_ticker_detail(row, show_trend=True)


# ---------------------------------------------------------------------------
# Ad-hoc search tab
# ---------------------------------------------------------------------------

with tab_search:
    st.caption(
        "Look up any ticker outside your configured watchlist -- runs a live fetch "
        "against Yahoo Finance, separate from the tracked data above."
    )

    col_a, col_b = st.columns([4, 1])

    symbol_input = col_a.text_input(
        "Ticker symbol",
        placeholder="e.g. MSFT, RELIANCE.NS, 6758.T, BHP.AX",
        label_visibility="collapsed",
    )

    lookup_clicked = col_b.button("Look up", width="stretch")

    if lookup_clicked and symbol_input.strip():
        symbol = symbol_input.strip().upper()

        with st.spinner(f"Fetching live data for {symbol}..."):
            try:
                st.session_state["adhoc_result"] = fetch_adhoc(symbol)
                st.session_state["adhoc_error"] = None
            except Exception as exc:  # noqa: BLE001
                st.session_state["adhoc_result"] = None
                st.session_state["adhoc_error"] = f"Couldn't fetch {symbol}: {exc}"

    if st.session_state.get("adhoc_error"):
        st.error(st.session_state["adhoc_error"])

    elif st.session_state.get("adhoc_result"):
        render_ticker_detail(st.session_state["adhoc_result"], show_trend=False)

    elif not lookup_clicked:
        st.caption("Enter a ticker above and click Look up.")
