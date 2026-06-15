"""
Revenue Projections (by segment)
================================

SpaceX is really four businesses bolted together, each with a very different
growth profile, so we forecast them **separately** rather than applying one
blended growth rate:

- **Starlink** — hypergrowth satellite internet (the bull case).
- **Launch Services** — already dominant and relatively mature.
- **Starship** — high-variance wild card (NASA HLS today, Moon/Mars later).
- **xAI** — newest segment (Grok, Colossus compute leasing).

Each segment grows in three phases (hypergrowth -> deceleration -> maturing).
We then sum the segments to get total company revenue, which feeds the DCF.

Historical note
---------------
SpaceX's S-1 discloses *total* revenue back to 2021 but a segment split only for
2025. For the 2021-2024 portion of the signature revenue chart we apportion the
(real) historical totals using clearly-labelled **estimated** segment shares —
they illustrate Starlink's rise and are not represented as reported figures.
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Dict, List

import pandas as pd

from data import assumptions as A
from data import spacex_financials as fin
from src.utils import expand_phase_growth, projection_years_list

# Estimated segment *shares* for historical years where the S-1 gives only the
# total (2021-2024). Clearly illustrative: they show Starlink scaling from a
# sliver to the majority of revenue. xAI is ~nil before its 2026 merger but
# carries a small pro-forma contribution in 2024 to bridge to the 2025 split.
_HISTORICAL_SHARE_ESTIMATES: Dict[int, Dict[str, float]] = {
    2021: {"starlink": 0.08, "launch": 0.87, "starship": 0.05, "xai": 0.00},
    2022: {"starlink": 0.25, "launch": 0.68, "starship": 0.05, "xai": 0.02},
    2023: {"starlink": 0.42, "launch": 0.50, "starship": 0.06, "xai": 0.02},
    2024: {"starlink": 0.53, "launch": 0.34, "starship": 0.07, "xai": 0.06},
}

# Column order used everywhere so chart layers / legends stay consistent.
SEGMENT_KEYS: List[str] = ["starlink", "launch", "starship", "xai"]
SEGMENT_LABELS: Dict[str, str] = {key: fin.SEGMENTS[key].name for key in SEGMENT_KEYS}


@dataclass
class RevenueProjection:
    """Result of a segment revenue forecast.

    Attributes
    ----------
    by_segment:
        Wide DataFrame indexed by projection year (2026-2035); one column per
        segment (display names), values in USD billions.
    total:
        Series of total revenue per projection year (USD billions).
    growth_by_segment:
        The per-year growth rate actually applied to each segment (for display).
    """

    by_segment: pd.DataFrame
    total: pd.Series
    growth_by_segment: Dict[str, List[float]]


def project_segment_revenue(assumptions: A.Assumptions) -> RevenueProjection:
    """Forecast revenue for each segment across the projection horizon.

    For each segment we start at its 2025 base revenue and compound it forward
    using phase-based growth: phase 1 (years 1-3), phase 2 (years 4-6), phase 3
    (years 7-10). The growth rates come from ``assumptions.segment_growth``.

    Parameters
    ----------
    assumptions:
        Supplies per-segment phase growth and the projection horizon.

    Returns
    -------
    RevenueProjection
        Per-segment wide table, total-per-year series, and the applied growth.
    """
    years = projection_years_list(assumptions.first_year, assumptions.projection_years)

    segment_series: Dict[str, List[float]] = {}
    growth_applied: Dict[str, List[float]] = {}

    for key in SEGMENT_KEYS:
        base_revenue = fin.SEGMENTS[key].revenue_2025
        yearly_growth = expand_phase_growth(
            assumptions.segment_growth[key],
            assumptions.projection_years,
            A.PHASE_1_LAST_YEAR,
            A.PHASE_2_LAST_YEAR,
        )
        growth_applied[key] = yearly_growth

        # Compound forward from the 2025 base.
        revenues: List[float] = []
        previous = base_revenue
        for growth_rate in yearly_growth:
            previous = previous * (1 + growth_rate)
            revenues.append(previous)
        segment_series[key] = revenues

    by_segment = pd.DataFrame(
        {SEGMENT_LABELS[key]: segment_series[key] for key in SEGMENT_KEYS},
        index=pd.Index(years, name="Year"),
    )
    total = by_segment.sum(axis=1)
    total.name = "Total Revenue"

    return RevenueProjection(
        by_segment=by_segment,
        total=total,
        growth_by_segment=growth_applied,
    )


def total_revenue_series(assumptions: A.Assumptions) -> pd.Series:
    """Convenience: total revenue per projection year (what the DCF consumes)."""
    return project_segment_revenue(assumptions).total


def build_history_and_projection(assumptions: A.Assumptions) -> pd.DataFrame:
    """Assemble the full 2021-2035 segment revenue table for charting.

    Combines (a) estimated historical splits for 2021-2024, (b) the actual 2025
    segment split from the S-1, and (c) the model's 2026-2035 projection. Adds a
    ``Period`` column tagging each row as ``Historical (est.)``, ``Actual`` or
    ``Projected`` so the chart can style them differently.

    Returns
    -------
    pd.DataFrame
        Wide table indexed by year with one column per segment plus ``Total`` and
        ``Period``.
    """
    rows: Dict[int, Dict[str, float]] = {}
    period: Dict[int, str] = {}

    # (a) Estimated historical splits applied to the real reported totals.
    for year, shares in _HISTORICAL_SHARE_ESTIMATES.items():
        total = fin.REVENUE_BY_YEAR[year]
        rows[year] = {SEGMENT_LABELS[k]: total * shares[k] for k in SEGMENT_KEYS}
        period[year] = "Historical (est.)"

    # (b) Actual 2025 segment split.
    rows[fin.BASE_YEAR] = {
        SEGMENT_LABELS[k]: fin.SEGMENTS[k].revenue_2025 for k in SEGMENT_KEYS
    }
    period[fin.BASE_YEAR] = "Actual"

    # (c) Projection.
    projection = project_segment_revenue(assumptions)
    for year, row in projection.by_segment.iterrows():
        rows[year] = {label: row[label] for label in SEGMENT_LABELS.values()}
        period[year] = "Projected"

    frame = pd.DataFrame.from_dict(rows, orient="index").sort_index()
    frame.index.name = "Year"
    frame = frame[[SEGMENT_LABELS[k] for k in SEGMENT_KEYS]]  # enforce order
    frame["Total"] = frame.sum(axis=1)
    frame["Period"] = pd.Series(period)
    return frame


def to_long_format(by_segment: pd.DataFrame) -> pd.DataFrame:
    """Melt a wide segment table to long ``Year, Segment, Revenue`` rows.

    Useful for plotly/seaborn which prefer tidy long data. Drops helper columns
    (``Total``, ``Period``) if present.
    """
    value_columns = [c for c in by_segment.columns if c not in ("Total", "Period")]
    long_df = (
        by_segment[value_columns]
        .reset_index()
        .melt(id_vars="Year", var_name="Segment", value_name="Revenue")
    )
    return long_df


if __name__ == "__main__":
    projection = project_segment_revenue(A.base_case())
    print("Projected revenue by segment (USD billions):")
    with pd.option_context("display.float_format", lambda v: f"{v:,.1f}"):
        print(projection.by_segment)
        print("\nTotal revenue per year:")
        print(projection.total)
