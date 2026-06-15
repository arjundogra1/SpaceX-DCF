"""
SpaceX DCF — Interactive Dashboard
==================================

A Streamlit front-end over the same valuation engine used everywhere else in
this project. Adjust the assumptions in the sidebar and the entire model — FCF
schedule, terminal value, enterprise value and implied share price — recomputes
in real time.

Run with::

    streamlit run app/streamlit_app.py
"""

from __future__ import annotations

import os
import sys

# Make the project importable when Streamlit runs this file directly
# (Streamlit puts the *app/* folder on sys.path, not the project root).
_PROJECT_ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
if _PROJECT_ROOT not in sys.path:
    sys.path.insert(0, _PROJECT_ROOT)

import matplotlib.pyplot as plt  # noqa: E402
import pandas as pd  # noqa: E402
import streamlit as st  # noqa: E402

from data import assumptions as A  # noqa: E402
from data import spacex_financials as fin  # noqa: E402
from src import dcf_model as dcf  # noqa: E402
from src import sensitivity as sens  # noqa: E402
from src import visualizations as viz  # noqa: E402
from src import wacc as wacc_mod  # noqa: E402
from src.utils import format_billions, format_dollars, format_percent  # noqa: E402

st.set_page_config(page_title="SpaceX DCF Valuation", page_icon="🚀", layout="wide")
viz.apply_house_style()

SCENARIO_FACTORIES = {"Bear": A.bear_case, "Base": A.base_case, "Bull": A.bull_case}


def scenario_slider_defaults(scenario: str) -> dict:
    """Slider values that reproduce a given scenario when left untouched."""
    a = SCENARIO_FACTORIES[scenario]()
    return {
        "growth_mult": 1.0,
        "target_margin": float(a.operating_margin_anchors[max(a.operating_margin_anchors)]),
        "terminal_capex": float(a.capex_intensity_anchors[max(a.capex_intensity_anchors)]),
        "wacc": round(float(wacc_mod.resolve_wacc(a)), 4),
        "term_growth": float(a.terminal_growth_rate),
        "exit_mult": float(a.exit_ev_ebitda_multiple),
    }


def _reset_sliders_to_scenario() -> None:
    """Callback: when the scenario changes, reset every slider to its preset."""
    for key, value in scenario_slider_defaults(st.session_state.scenario).items():
        st.session_state[key] = value


# Initialise session state once, defaulting to the Base scenario.
if "initialized" not in st.session_state:
    st.session_state.scenario = "Base"
    for _key, _value in scenario_slider_defaults("Base").items():
        st.session_state[_key] = _value
    st.session_state.initialized = True


# ---------------------------------------------------------------------------
# Sidebar — inputs
# ---------------------------------------------------------------------------

st.sidebar.title("🚀 Assumptions")
st.sidebar.radio(
    "Scenario preset",
    list(SCENARIO_FACTORIES),
    index=1,
    key="scenario",
    on_change=_reset_sliders_to_scenario,
    help="Pick a preset, then fine-tune below. Changing the preset resets the sliders.",
)

st.sidebar.markdown("**Growth & profitability**")
growth_mult = st.sidebar.slider(
    "Revenue growth multiplier", 0.50, 1.50, step=0.05, key="growth_mult",
    help="Scales every segment's growth rate up or down.",
)
target_margin = st.sidebar.slider(
    "Mature operating margin", 0.05, 0.35, step=0.01, key="target_margin",
    help="Operating margin SpaceX converges to by 2035.",
)
terminal_capex = st.sidebar.slider(
    "Mature CapEx / revenue", 0.08, 0.30, step=0.01, key="terminal_capex",
    help="Capital intensity once infrastructure is built out.",
)

st.sidebar.markdown("**Discounting & terminal value**")
wacc = st.sidebar.slider(
    "WACC (discount rate)", 0.060, 0.160, step=0.001, key="wacc",
    format="%.3f",
)
term_growth = st.sidebar.slider(
    "Terminal growth rate", 0.000, 0.050, step=0.0025, key="term_growth",
    format="%.4f",
)
exit_mult = st.sidebar.slider(
    "Exit EV/EBITDA multiple", 10.0, 50.0, step=1.0, key="exit_mult",
)
method = st.sidebar.radio(
    "Headline terminal method",
    ["gordon", "exit_multiple", "average"],
    index=0,
    format_func=lambda m: {"gordon": "Gordon growth", "exit_multiple": "Exit multiple",
                           "average": "Average of both"}[m],
)

# ---------------------------------------------------------------------------
# Build assumptions and run the model
# ---------------------------------------------------------------------------

base_assumptions = SCENARIO_FACTORIES[st.session_state.scenario]()
tuned = sens.apply_override(base_assumptions, "growth_multiplier", growth_mult)
tuned = sens.apply_override(tuned, "target_operating_margin", target_margin)
tuned = sens.apply_override(tuned, "terminal_capex_intensity", terminal_capex)
tuned = tuned.with_overrides(
    terminal_growth_rate=term_growth,
    exit_ev_ebitda_multiple=exit_mult,
    wacc_override=wacc,
    label=f"{st.session_state.scenario} (custom)",
)
result = dcf.run_dcf(tuned, terminal_method=method)

implied = result.implied_share_price
premium = result.upside_to_ipo()

# ---------------------------------------------------------------------------
# Header & headline metrics
# ---------------------------------------------------------------------------

st.title("SpaceX DCF Valuation")
st.caption(
    f"Is the largest IPO in history worth ~$1.77T?  •  "
    f"IPO {fin.IPO_DATE} at {format_dollars(fin.IPO_PRICE_PER_SHARE)}/share "
    f"(~{fin.IPO_IMPLIED_MARKET_CAP / 1000:.2f}T market cap)"
)

col1, col2, col3, col4 = st.columns(4)
col1.metric("Implied value / share", format_dollars(implied))
col2.metric("IPO price", format_dollars(fin.IPO_PRICE_PER_SHARE))
col3.metric(
    "IPO premium to DCF",
    format_percent(abs(premium), 0),
    delta=("overvalued" if premium > 0 else "undervalued"),
    delta_color="inverse",
)
col4.metric("WACC", format_percent(result.discount_rate, 2))

verdict = result.verdict()
(st.error if premium > 0.10 else st.success if premium < -0.10 else st.info)(verdict)

# ---------------------------------------------------------------------------
# Tabs
# ---------------------------------------------------------------------------

tab_val, tab_cash, tab_sens, tab_data = st.tabs(
    ["💰 Valuation", "💵 Cash flows", "📊 Sensitivity", "🔢 Data"]
)

with tab_val:
    left, right = st.columns(2)
    with left:
        st.subheader("What drives the value")
        fig = viz.valuation_breakdown(tuned, method=method if method != "average" else "gordon", save=False)
        st.pyplot(fig)
        plt.close(fig)
        st.metric("Enterprise value", format_billions(result.enterprise_value, 0))
        st.metric("Equity value", format_billions(result.equity_value, 0))
    with right:
        st.subheader("Valuation range vs IPO")
        fig = viz.football_field(save=False)
        st.pyplot(fig)
        plt.close(fig)
    st.caption(
        f"Equity bridge: Enterprise value {format_billions(result.enterprise_value, 1)} "
        f"+ cash {format_billions(result.cash, 1)} − debt {format_billions(result.debt, 1)} "
        f"= equity {format_billions(result.equity_value, 1)}; "
        f"÷ {result.shares_outstanding:.1f}B shares = {format_dollars(implied)}."
    )

with tab_cash:
    left, right = st.columns(2)
    with left:
        st.subheader("Revenue by segment")
        fig = viz.revenue_stacked_area(tuned, save=False)
        st.pyplot(fig)
        plt.close(fig)
    with right:
        st.subheader("Free cash flow by year")
        fig = viz.fcf_over_time(tuned, save=False)
        st.pyplot(fig)
        plt.close(fig)
    st.subheader("Operating margin trajectory")
    fig = viz.margin_trajectory(tuned, save=False)
    st.pyplot(fig)
    plt.close(fig)

with tab_sens:
    st.subheader("Scenario comparison")
    fig = viz.scenario_comparison(save=False)
    st.pyplot(fig)
    plt.close(fig)
    left, right = st.columns(2)
    with left:
        st.subheader("WACC × terminal growth")
        fig = viz.sensitivity_heatmap(save=False)
        st.pyplot(fig)
        plt.close(fig)
    with right:
        st.subheader("Tornado (what matters most)")
        fig = viz.tornado_chart(save=False)
        st.pyplot(fig)
        plt.close(fig)

with tab_data:
    st.subheader("Free cash flow schedule")
    schedule = result.schedule.copy()
    money_cols = [dcf.COL_REVENUE, dcf.COL_EBIT, dcf.COL_TAX, dcf.COL_NOPAT,
                  dcf.COL_DA, dcf.COL_CAPEX, dcf.COL_NWC, dcf.COL_FCF,
                  dcf.COL_EBITDA, dcf.COL_PV_FCF]
    styler = schedule.style.format(
        {col: "${:,.1f}B" for col in money_cols}
        | {dcf.COL_MARGIN: "{:.1%}", dcf.COL_DISCOUNT: "{:.3f}",
           dcf.COL_NOL_USED: "${:,.1f}B", dcf.COL_PERIOD: "{:.0f}"}
    )
    st.dataframe(styler, use_container_width=True)

    st.subheader("Implied price — WACC × terminal growth (Gordon)")
    table = sens.wacc_growth_data_table(tuned)
    table.index = [f"{w:.2%}" for w in table.index]
    table.columns = [f"{g:.2%}" for g in table.columns]
    st.dataframe(
        table.style.format("${:,.0f}").background_gradient(cmap="RdYlGn", vmin=0, vmax=270),
        use_container_width=True,
    )

st.sidebar.markdown("---")
st.sidebar.caption(
    "Educational model. Figures are illustrative / partly hypothetical. "
    "Not investment advice."
)
