"""
DCF Valuation Engine
====================

The heart of the project. Given a set of :class:`~data.assumptions.Assumptions`,
this module:

1. Builds a year-by-year **Free Cash Flow (FCF)** schedule:

   ::

       Revenue
       x Operating margin          -> EBIT
       - Taxes (on positive EBIT, after NOL carry-forward)
       = NOPAT  (net operating profit after tax)
       + Depreciation & Amortization (non-cash add-back)
       - Capital Expenditures
       - Change in Net Working Capital
       = Free Cash Flow

2. Discounts each FCF to today at the WACC.
3. Estimates a **terminal value** (Gordon growth *and* exit multiple).
4. Sums the present values into an **enterprise value**, bridges to **equity
   value**, and divides by shares to get an **implied price per share**.
5. Compares that to the $135 IPO price.

Everything is driven by the data/assumptions modules — no figures are hardcoded
here.
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Dict, List

import pandas as pd

from data import assumptions as A
from data import spacex_financials as fin
from src import revenue_projections as rev
from src import wacc as wacc_mod
from src.utils import (
    format_billions,
    format_dollars,
    format_percent,
    interpolate_anchors,
    linear_series,
    projection_years_list,
)

# Column names for the FCF schedule (kept as constants so charts/tables agree).
COL_REVENUE = "Revenue"
COL_MARGIN = "Operating Margin"
COL_EBIT = "EBIT"
COL_NOL_USED = "NOL Used"
COL_TAX = "Taxes"
COL_NOPAT = "NOPAT"
COL_DA = "D&A"
COL_CAPEX = "CapEx"
COL_NWC = "Change in NWC"
COL_FCF = "Free Cash Flow"
COL_EBITDA = "EBITDA"
COL_PERIOD = "Discount Period"
COL_DISCOUNT = "Discount Factor"
COL_PV_FCF = "PV of FCF"


@dataclass
class TerminalValue:
    """Terminal value under one method, plus its present value."""

    method: str            # "gordon" or "exit_multiple"
    undiscounted: float    # TV as of end of final projection year (USD billions)
    present_value: float   # discounted to today (USD billions)
    detail: str            # short human-readable description of the calc


@dataclass
class DcfResult:
    """Everything produced by a single DCF run."""

    assumptions: A.Assumptions
    schedule: pd.DataFrame                 # year-by-year FCF build
    discount_rate: float                   # WACC actually used
    wacc_detail: wacc_mod.WaccResult | None
    terminal_values: Dict[str, TerminalValue]
    headline_method: str

    pv_of_fcf: float                       # sum of PV(FCF), USD billions
    cash: float                            # USD billions
    debt: float                            # USD billions
    shares_outstanding: float              # billions of shares

    # Per-method results so the notebook/charts can show any of them.
    enterprise_value_by_method: Dict[str, float]
    equity_value_by_method: Dict[str, float]
    per_share_by_method: Dict[str, float]

    # ---- headline (selected method) convenience accessors -------------------
    @property
    def enterprise_value(self) -> float:
        return self.enterprise_value_by_method[self.headline_method]

    @property
    def equity_value(self) -> float:
        return self.equity_value_by_method[self.headline_method]

    @property
    def implied_share_price(self) -> float:
        return self.per_share_by_method[self.headline_method]

    @property
    def terminal_value_pct_of_ev(self) -> float:
        """Share of enterprise value coming from the terminal value.

        Typically 60-80% in a DCF — a key teaching point about how much of the
        answer rests on assumptions about the far future.
        """
        tv_pv = self.terminal_values[self.headline_method].present_value
        return tv_pv / self.enterprise_value if self.enterprise_value else float("nan")

    def upside_to_ipo(self, method: str | None = None) -> float:
        """Premium/(discount) of the IPO price vs the DCF value.

        Returns ``(IPO - DCF) / DCF``. Positive => the market is paying *more*
        than our DCF (i.e. the stock looks overvalued); negative => undervalued.
        """
        method = method or self.headline_method
        dcf_price = self.per_share_by_method[method]
        return (fin.IPO_PRICE_PER_SHARE - dcf_price) / dcf_price

    def verdict(self, method: str | None = None) -> str:
        """One-line over/under/fair valuation verdict vs the $135 IPO price."""
        method = method or self.headline_method
        dcf_price = self.per_share_by_method[method]
        premium = self.upside_to_ipo(method)
        # "Fairly valued" band: within +/-10%.
        if abs(premium) <= 0.10:
            stance = "fairly valued"
        elif premium > 0:
            stance = "overvalued"
        else:
            stance = "undervalued"
        return (
            f"At its $135 IPO price, SpaceX appears {stance} vs a "
            f"{method.replace('_', ' ')} DCF value of {format_dollars(dcf_price)} "
            f"({format_percent(abs(premium), 0)} "
            f"{'premium' if premium > 0 else 'discount'})."
        )


# ---------------------------------------------------------------------------
# Free cash flow schedule
# ---------------------------------------------------------------------------


def build_fcf_schedule(assumptions: A.Assumptions, discount_rate: float) -> pd.DataFrame:
    """Build the year-by-year free cash flow schedule.

    Implements the full Revenue -> FCF waterfall, including a **net operating
    loss (NOL) carry-forward**: SpaceX pays no tax while EBIT is negative, and
    accumulated losses shelter the first years of positive EBIT. (We start the
    carry-forward balance at zero — a conservative choice that ignores SpaceX's
    sizeable *pre-2026* accumulated losses, which would only reduce taxes
    further.)

    Parameters
    ----------
    assumptions:
        The full assumption bundle.
    discount_rate:
        WACC used to discount each year's FCF.

    Returns
    -------
    pd.DataFrame
        Indexed by calendar year, one row per projection year, with every line
        item from Revenue down to ``PV of FCF``.
    """
    years = projection_years_list(assumptions.first_year, assumptions.projection_years)

    revenue = rev.total_revenue_series(assumptions)
    margins = interpolate_anchors(assumptions.operating_margin_anchors, years)
    capex_intensity = interpolate_anchors(assumptions.capex_intensity_anchors, years)
    da_intensity = linear_series(assumptions.da_pct_start, assumptions.da_pct_end, years)

    records: List[Dict[str, float]] = []
    previous_revenue = fin.BASE_YEAR_REVENUE  # 2025 actual, for the first ΔNWC
    nol_balance = 0.0

    for period, year in enumerate(years, start=1):
        year_revenue = float(revenue[year])
        margin = margins[year]
        ebit = year_revenue * margin

        # --- Taxes with NOL carry-forward ---------------------------------
        if ebit <= 0:
            # Operating loss: no tax, and the loss adds to the NOL bank.
            nol_balance += -ebit
            nol_used = 0.0
            taxes = 0.0
        else:
            # Positive EBIT: prior losses shelter income before tax applies.
            nol_used = min(ebit, nol_balance)
            taxable_income = ebit - nol_used
            taxes = taxable_income * assumptions.tax_rate
            nol_balance -= nol_used
        nopat = ebit - taxes

        # --- Non-cash add-back and reinvestment ---------------------------
        depreciation = year_revenue * da_intensity[year]
        capex = year_revenue * capex_intensity[year]
        change_in_revenue = year_revenue - previous_revenue
        change_in_nwc = change_in_revenue * assumptions.nwc_pct_of_revenue_change

        free_cash_flow = nopat + depreciation - capex - change_in_nwc
        ebitda = ebit + depreciation

        discount_factor = 1.0 / (1.0 + discount_rate) ** period
        pv_fcf = free_cash_flow * discount_factor

        records.append(
            {
                "Year": year,
                COL_REVENUE: year_revenue,
                COL_MARGIN: margin,
                COL_EBIT: ebit,
                COL_NOL_USED: nol_used,
                COL_TAX: taxes,
                COL_NOPAT: nopat,
                COL_DA: depreciation,
                COL_CAPEX: capex,
                COL_NWC: change_in_nwc,
                COL_FCF: free_cash_flow,
                COL_EBITDA: ebitda,
                COL_PERIOD: period,
                COL_DISCOUNT: discount_factor,
                COL_PV_FCF: pv_fcf,
            }
        )
        previous_revenue = year_revenue

    return pd.DataFrame(records).set_index("Year")


# ---------------------------------------------------------------------------
# Terminal value
# ---------------------------------------------------------------------------


def terminal_value_gordon(
    final_year_fcf: float, discount_rate: float, terminal_growth: float
) -> float:
    """Gordon growth (perpetuity) terminal value.

    ``TV = FCF_final * (1 + g) / (WACC - g)``. Values the stream of cash flows
    *after* the explicit forecast, assuming they grow forever at ``g``. Requires
    ``WACC > g`` (otherwise the geometric series diverges).
    """
    if discount_rate <= terminal_growth:
        raise ValueError(
            f"WACC ({discount_rate:.3f}) must exceed terminal growth "
            f"({terminal_growth:.3f}) for the Gordon growth model."
        )
    return final_year_fcf * (1 + terminal_growth) / (discount_rate - terminal_growth)


def terminal_value_exit_multiple(final_year_ebitda: float, ev_ebitda_multiple: float) -> float:
    """Exit-multiple terminal value: ``TV = EBITDA_final * (EV/EBITDA)``.

    Values the business at the end of the forecast the way an acquirer / the
    market would — as a multiple of EBITDA — using multiples observed for
    comparable companies.
    """
    return final_year_ebitda * ev_ebitda_multiple


# ---------------------------------------------------------------------------
# Full valuation
# ---------------------------------------------------------------------------


def run_dcf(assumptions: A.Assumptions, terminal_method: str | None = None) -> DcfResult:
    """Run the complete DCF and return all intermediate and final results.

    Parameters
    ----------
    assumptions:
        Full assumption bundle.
    terminal_method:
        Which terminal method drives the headline number: ``"gordon"`` or
        ``"exit_multiple"``. Defaults to ``assumptions.terminal_method``. Both
        methods (and their average) are always computed and returned.

    Returns
    -------
    DcfResult
        Schedule, WACC, both terminal values, EV/equity/per-share by method, and
        verdict helpers.
    """
    headline_method = terminal_method or assumptions.terminal_method

    # WACC: respect an explicit override (sensitivity table), else compute it.
    if assumptions.wacc_override is not None:
        discount_rate = assumptions.wacc_override
        wacc_detail = None
    else:
        wacc_detail = wacc_mod.compute_wacc(assumptions)
        discount_rate = wacc_detail.wacc

    schedule = build_fcf_schedule(assumptions, discount_rate)

    periods = assumptions.projection_years
    final_year = assumptions.last_year
    final_fcf = float(schedule.loc[final_year, COL_FCF])
    final_ebitda = float(schedule.loc[final_year, COL_EBITDA])
    terminal_discount_factor = 1.0 / (1.0 + discount_rate) ** periods

    # --- Terminal value: both methods --------------------------------------
    tv_gordon_undisc = terminal_value_gordon(
        final_fcf, discount_rate, assumptions.terminal_growth_rate
    )
    tv_exit_undisc = terminal_value_exit_multiple(
        final_ebitda, assumptions.exit_ev_ebitda_multiple
    )

    terminal_values: Dict[str, TerminalValue] = {
        "gordon": TerminalValue(
            method="gordon",
            undiscounted=tv_gordon_undisc,
            present_value=tv_gordon_undisc * terminal_discount_factor,
            detail=(
                f"FCF_{final_year} {format_billions(final_fcf)} x "
                f"(1+{format_percent(assumptions.terminal_growth_rate)}) / "
                f"({format_percent(discount_rate)} - "
                f"{format_percent(assumptions.terminal_growth_rate)})"
            ),
        ),
        "exit_multiple": TerminalValue(
            method="exit_multiple",
            undiscounted=tv_exit_undisc,
            present_value=tv_exit_undisc * terminal_discount_factor,
            detail=(
                f"EBITDA_{final_year} {format_billions(final_ebitda)} x "
                f"{assumptions.exit_ev_ebitda_multiple:.0f}x"
            ),
        ),
    }

    pv_of_fcf = float(schedule[COL_PV_FCF].sum())
    cash = fin.CASH_AND_EQUIVALENTS_POST_IPO
    debt = fin.TOTAL_DEBT
    shares = fin.SHARES_OUTSTANDING

    # --- Enterprise -> equity -> per share, for each method ----------------
    enterprise_value_by_method: Dict[str, float] = {}
    equity_value_by_method: Dict[str, float] = {}
    per_share_by_method: Dict[str, float] = {}

    for method, tv in terminal_values.items():
        enterprise_value = pv_of_fcf + tv.present_value
        # Equity bridge: EV + cash - debt = equity value.
        equity_value = enterprise_value + cash - debt
        per_share = equity_value / shares
        enterprise_value_by_method[method] = enterprise_value
        equity_value_by_method[method] = equity_value
        per_share_by_method[method] = per_share

    # Average of the two terminal methods (a common practitioner cross-check).
    avg_tv_pv = sum(terminal_values[m].present_value for m in ("gordon", "exit_multiple")) / 2
    avg_tv_undisc = sum(terminal_values[m].undiscounted for m in ("gordon", "exit_multiple")) / 2
    terminal_values["average"] = TerminalValue(
        method="average",
        undiscounted=avg_tv_undisc,
        present_value=avg_tv_pv,
        detail="mean of Gordon growth and exit-multiple terminal values",
    )
    avg_ev = sum(enterprise_value_by_method[m] for m in ("gordon", "exit_multiple")) / 2
    enterprise_value_by_method["average"] = avg_ev
    equity_value_by_method["average"] = avg_ev + cash - debt
    per_share_by_method["average"] = (avg_ev + cash - debt) / shares

    return DcfResult(
        assumptions=assumptions,
        schedule=schedule,
        discount_rate=discount_rate,
        wacc_detail=wacc_detail,
        terminal_values=terminal_values,
        headline_method=headline_method,
        pv_of_fcf=pv_of_fcf,
        cash=cash,
        debt=debt,
        shares_outstanding=shares,
        enterprise_value_by_method=enterprise_value_by_method,
        equity_value_by_method=equity_value_by_method,
        per_share_by_method=per_share_by_method,
    )


def implied_share_price(assumptions: A.Assumptions, terminal_method: str | None = None) -> float:
    """Shortcut returning just the headline implied share price (USD)."""
    return run_dcf(assumptions, terminal_method).implied_share_price


def print_valuation_summary(result: DcfResult) -> None:
    """Print a compact, human-readable summary of a DCF result."""
    print("=" * 60)
    print(f"DCF VALUATION SUMMARY — {result.assumptions.label} case")
    print("=" * 60)
    print(f"WACC (discount rate):        {format_percent(result.discount_rate, 2)}")
    print(f"PV of explicit FCFs (10y):   {format_billions(result.pv_of_fcf)}")
    print("-" * 60)
    for method in ("gordon", "exit_multiple", "average"):
        ev = result.enterprise_value_by_method[method]
        price = result.per_share_by_method[method]
        tv = result.terminal_values.get(method)
        tv_note = f"  [TV PV {format_billions(tv.present_value)}]" if tv else ""
        print(
            f"{method.replace('_', ' ').title():<14} "
            f"EV {format_billions(ev):>10} | "
            f"price {format_dollars(price):>9}{tv_note}"
        )
    print("-" * 60)
    print(f"Headline method:             {result.headline_method.replace('_', ' ')}")
    print(f"Terminal value % of EV:      {format_percent(result.terminal_value_pct_of_ev, 0)}")
    print(f"IPO price:                   {format_dollars(fin.IPO_PRICE_PER_SHARE)}")
    print(result.verdict())


if __name__ == "__main__":
    base_result = run_dcf(A.base_case())
    print_valuation_summary(base_result)
