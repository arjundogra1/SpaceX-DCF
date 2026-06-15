"""
Sensitivity & Scenario Analysis
===============================

A single-point DCF estimate is almost meaningless — what matters is the *range*
and which assumptions drive it. This module provides three lenses:

A. **Two-variable data table** — implied share price for every combination of
   WACC and terminal growth rate (the classic banker's data table).
B. **Tornado** — how much the price moves when each assumption is flexed to its
   low/high in isolation, sorted by impact.
C. **Scenarios** — complete Bull / Base / Bear bundles compared side by side,
   plus a comparable-companies cross-check for the football-field chart.

All three reuse the same DCF engine (:func:`src.dcf_model.run_dcf`).
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Dict, List

import pandas as pd

from data import assumptions as A
from data import spacex_financials as fin
from src import dcf_model as dcf
from src import revenue_projections as rev


# ---------------------------------------------------------------------------
# Override application (shared by the tornado)
# ---------------------------------------------------------------------------


def apply_override(assumptions: A.Assumptions, key: str, value: float) -> A.Assumptions:
    """Return a copy of ``assumptions`` with a single (possibly *meta*) override.

    Most keys map directly onto :class:`Assumptions` fields. Three keys are
    "meta" levers that reshape several fields at once, so a one-variable
    sensitivity stays economically meaningful:

    - ``growth_multiplier`` — scales *all* segment growth rates up/down.
    - ``target_operating_margin`` — rescales the positive part of the margin
      ramp so the mature (year-10) margin equals ``value``.
    - ``terminal_capex_intensity`` — rescales the back half of the CapEx ramp so
      the mature CapEx/revenue equals ``value``.

    Parameters
    ----------
    assumptions:
        The starting bundle (unchanged; a copy is returned).
    key:
        Field name or meta-lever name.
    value:
        New value to apply.
    """
    if key == "growth_multiplier":
        scaled = {
            seg: tuple(rate * value for rate in rates)
            for seg, rates in assumptions.segment_growth.items()
        }
        return assumptions.with_overrides(segment_growth=scaled)

    if key == "target_operating_margin":
        anchors = assumptions.operating_margin_anchors
        mature_year = max(anchors)
        base_target = anchors[mature_year]
        factor = value / base_target if base_target else 1.0
        # Scale only the profitable anchors; the early-loss anchors are anchored
        # to reported reality and shouldn't move.
        rescaled = {
            year: (margin * factor if margin > 0 else margin)
            for year, margin in anchors.items()
        }
        return assumptions.with_overrides(operating_margin_anchors=rescaled)

    if key == "terminal_capex_intensity":
        anchors = assumptions.capex_intensity_anchors
        mature_year = max(anchors)
        base_terminal = anchors[mature_year]
        factor = value / base_terminal if base_terminal else 1.0
        # Move the back half of the ramp (years from the profitability era on);
        # near-term CapEx is locked in by infrastructure already being built.
        rescaled = {
            year: (intensity * factor if year >= 2029 else intensity)
            for year, intensity in anchors.items()
        }
        return assumptions.with_overrides(capex_intensity_anchors=rescaled)

    # Direct field override (wacc_override, terminal_growth_rate, tax_rate, ...).
    return assumptions.with_overrides(**{key: value})


# ---------------------------------------------------------------------------
# A. Two-variable data table: WACC x terminal growth
# ---------------------------------------------------------------------------


def wacc_growth_data_table(
    base_assumptions: A.Assumptions | None = None,
    wacc_grid: List[float] | None = None,
    growth_grid: List[float] | None = None,
) -> pd.DataFrame:
    """Implied share price for each (WACC, terminal growth) pair.

    Uses the **Gordon growth** terminal method, since terminal growth only
    affects that method. The result is the matrix behind the sensitivity heatmap.

    Returns
    -------
    pd.DataFrame
        Rows indexed by WACC, columns by terminal growth rate, values = implied
        price per share (USD). Index/column labels are the raw decimals.
    """
    base_assumptions = base_assumptions or A.base_case()
    wacc_grid = wacc_grid or A.WACC_GRID
    growth_grid = growth_grid or A.TERMINAL_GROWTH_GRID

    matrix: Dict[float, Dict[float, float]] = {}
    for wacc_value in wacc_grid:
        row: Dict[float, float] = {}
        for growth_value in growth_grid:
            scenario = base_assumptions.with_overrides(
                wacc_override=wacc_value, terminal_growth_rate=growth_value
            )
            result = dcf.run_dcf(scenario, terminal_method="gordon")
            row[growth_value] = result.per_share_by_method["gordon"]
        matrix[wacc_value] = row

    table = pd.DataFrame(matrix).T  # rows = WACC, columns = growth
    table.index.name = "WACC"
    table.columns.name = "Terminal Growth"
    return table.sort_index()


# ---------------------------------------------------------------------------
# B. Tornado: one-variable sensitivity
# ---------------------------------------------------------------------------


@dataclass
class TornadoRow:
    """Sensitivity of the implied price to one variable."""

    label: str
    low_price: float       # price at the downside value
    high_price: float      # price at the upside value
    base_price: float
    low_value: float
    high_value: float

    @property
    def swing(self) -> float:
        """Total price range (upside - downside)."""
        return self.high_price - self.low_price

    @property
    def abs_swing(self) -> float:
        return abs(self.swing)


def tornado_analysis(
    base_assumptions: A.Assumptions | None = None,
    terminal_method: str = "gordon",
) -> List[TornadoRow]:
    """Flex each assumption to its low/high in isolation and measure the swing.

    Returns the rows sorted by absolute impact (largest first) — i.e. ready to
    draw as a tornado chart. ``terminal_method`` selects which headline price is
    being stress-tested.
    """
    base_assumptions = base_assumptions or A.base_case()
    base_price = dcf.run_dcf(base_assumptions, terminal_method).per_share_by_method[
        terminal_method
    ]

    rows: List[TornadoRow] = []
    for label, key, downside_value, upside_value in A.TORNADO_VARIABLES:
        low_assumptions = apply_override(base_assumptions, key, downside_value)
        high_assumptions = apply_override(base_assumptions, key, upside_value)
        low_price = dcf.run_dcf(low_assumptions, terminal_method).per_share_by_method[
            terminal_method
        ]
        high_price = dcf.run_dcf(high_assumptions, terminal_method).per_share_by_method[
            terminal_method
        ]
        rows.append(
            TornadoRow(
                label=label,
                low_price=low_price,
                high_price=high_price,
                base_price=base_price,
                low_value=downside_value,
                high_value=upside_value,
            )
        )

    rows.sort(key=lambda r: r.abs_swing, reverse=True)
    return rows


def tornado_dataframe(
    base_assumptions: A.Assumptions | None = None, terminal_method: str = "gordon"
) -> pd.DataFrame:
    """Tornado analysis as a tidy DataFrame (handy for the notebook/Streamlit)."""
    rows = tornado_analysis(base_assumptions, terminal_method)
    return pd.DataFrame(
        [
            {
                "Variable": r.label,
                "Downside Price": r.low_price,
                "Upside Price": r.high_price,
                "Base Price": r.base_price,
                "Swing": r.abs_swing,
            }
            for r in rows
        ]
    )


# ---------------------------------------------------------------------------
# C. Scenario analysis + comparables cross-check
# ---------------------------------------------------------------------------


def scenario_results() -> Dict[str, dcf.DcfResult]:
    """Run Bull / Base / Bear and return the full DcfResult for each."""
    return {
        "Bull": dcf.run_dcf(A.bull_case()),
        "Base": dcf.run_dcf(A.base_case()),
        "Bear": dcf.run_dcf(A.bear_case()),
    }


def scenario_table() -> pd.DataFrame:
    """Compare Bull / Base / Bear implied prices and key drivers in one table."""
    results = scenario_results()
    records = []
    for name, result in results.items():
        records.append(
            {
                "Scenario": name,
                "WACC": result.discount_rate,
                "Rev 2035 ($B)": result.schedule[dcf.COL_REVENUE].iloc[-1],
                "FCF 2035 ($B)": result.schedule[dcf.COL_FCF].iloc[-1],
                "Gordon ($/sh)": result.per_share_by_method["gordon"],
                "Exit Multiple ($/sh)": result.per_share_by_method["exit_multiple"],
                "Average ($/sh)": result.per_share_by_method["average"],
                "Verdict vs $135": result.verdict("average").split("appears ")[1].split(" vs")[0],
            }
        )
    return pd.DataFrame(records).set_index("Scenario")


def comparable_implied_prices(revenue_basis: float | None = None) -> pd.DataFrame:
    """Implied SpaceX share price from each comparable's price/sales multiple.

    A cross-check, not a DCF: we apply each comp's market-cap/revenue multiple to
    a SpaceX revenue base (default: next-year, 2026E, revenue to give some credit
    for growth) and divide the resulting equity value by shares outstanding.

    Returns
    -------
    pd.DataFrame
        One row per comparable with its P/S multiple and the implied price.
    """
    if revenue_basis is None:
        # 2026E revenue — a forward base that gives the comps some growth credit
        # without picking an arbitrarily distant year.
        revenue_basis = float(rev.total_revenue_series(A.base_case()).iloc[0])

    records = []
    for comp in fin.COMPARABLES.values():
        implied_equity = comp.price_to_sales * revenue_basis
        implied_price = implied_equity / fin.SHARES_OUTSTANDING
        records.append(
            {
                "Comparable": f"{comp.name} ({comp.ticker})",
                "P/S": comp.price_to_sales,
                "Implied Equity ($B)": implied_equity,
                "Implied Price ($/sh)": implied_price,
            }
        )
    frame = pd.DataFrame(records).set_index("Comparable")
    return frame.sort_values("Implied Price ($/sh)")


def football_field_data() -> pd.DataFrame:
    """Assemble valuation ranges for the football-field chart.

    Each row is a method/scenario with a low and high implied price:

    - DCF Bear/Base/Bull — low = Gordon, high = exit multiple (the two terminal
      methods bracket the scenario).
    - Comparable companies — low/high across the comp P/S set.

    The $135 IPO price is added by the chart as a reference line.
    """
    results = scenario_results()
    rows = []
    for name in ("Bear", "Base", "Bull"):
        result = results[name]
        gordon = result.per_share_by_method["gordon"]
        exit_mult = result.per_share_by_method["exit_multiple"]
        rows.append(
            {
                "Method": f"DCF — {name} case",
                "Low": min(gordon, exit_mult),
                "High": max(gordon, exit_mult),
                "Mid": result.per_share_by_method["average"],
            }
        )

    comps = comparable_implied_prices()
    rows.append(
        {
            "Method": "Comparable companies (P/S)",
            "Low": comps["Implied Price ($/sh)"].min(),
            "High": comps["Implied Price ($/sh)"].max(),
            "Mid": comps["Implied Price ($/sh)"].median(),
        }
    )
    return pd.DataFrame(rows)


if __name__ == "__main__":
    pd.set_option("display.width", 120)
    pd.set_option("display.float_format", lambda v: f"{v:,.2f}")
    print("SCENARIO TABLE\n", scenario_table(), "\n")
    print("TORNADO (Gordon)\n", tornado_dataframe(), "\n")
    print("COMPARABLES\n", comparable_implied_prices(), "\n")
    print("WACC x GROWTH DATA TABLE (implied $/share, Gordon)\n",
          wacc_growth_data_table().round(2))
