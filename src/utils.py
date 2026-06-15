"""
Utility helpers
===============

Small, dependency-light functions shared across the modelling code:

- **Formatting** of currency / percentages / multiples for tables and charts.
- **Interpolation** of "anchor year" assumptions (e.g. operating margin at
  2025/2027/2029/...) into a smooth per-year series.
- **Phase expansion** of segment growth rates (3 phases -> one rate per year).

Keeping these here means the financial modules stay focused on finance.
"""

from __future__ import annotations

from typing import Dict, List, Tuple

# ---------------------------------------------------------------------------
# Formatting
# ---------------------------------------------------------------------------


def format_billions(value: float, decimals: int = 1, signed: bool = False) -> str:
    """Format a USD-billions figure, e.g. ``12.3`` -> ``"$12.3B"``.

    Parameters
    ----------
    value:
        The amount in billions of dollars.
    decimals:
        Decimal places to show.
    signed:
        If True, always show a leading ``+`` for positive numbers (handy for
        waterfall bridges where direction matters).
    """
    sign = "+" if signed and value >= 0 else ""
    if value < 0:
        # Render negatives as -$X.XB rather than $-X.XB.
        return f"-${abs(value):,.{decimals}f}B"
    return f"{sign}${value:,.{decimals}f}B"


def format_trillions(value_in_billions: float, decimals: int = 2) -> str:
    """Format a USD-billions figure as trillions, e.g. ``1770`` -> ``"$1.77T"``."""
    return f"${value_in_billions / 1_000:,.{decimals}f}T"


def format_dollars(value: float, decimals: int = 2) -> str:
    """Format a plain dollar amount (e.g. a per-share price): ``"$135.00"``."""
    if value < 0:
        return f"-${abs(value):,.{decimals}f}"
    return f"${value:,.{decimals}f}"


def format_percent(value: float, decimals: int = 1, signed: bool = False) -> str:
    """Format a decimal as a percentage, e.g. ``0.114`` -> ``"11.4%"``."""
    sign = "+" if signed and value >= 0 else ""
    return f"{sign}{value * 100:,.{decimals}f}%"


def format_multiple(value: float, decimals: int = 1) -> str:
    """Format a valuation multiple, e.g. ``30`` -> ``"30.0x"``."""
    return f"{value:,.{decimals}f}x"


# ---------------------------------------------------------------------------
# Interpolation
# ---------------------------------------------------------------------------


def interpolate_anchors(anchors: Dict[int, float], years: List[int]) -> Dict[int, float]:
    """Linearly interpolate anchor-year values across a list of years.

    Several assumptions are specified only at a handful of "anchor" years (e.g.
    operating margin is given for 2025, 2027, 2029, ...). This expands them into
    a value for *every* requested year by drawing straight lines between anchors.
    Years before the first anchor take the first value; years after the last take
    the last value (flat extrapolation).

    Parameters
    ----------
    anchors:
        Mapping of ``year -> value`` (e.g. ``{2025: -0.225, 2027: -0.10, ...}``).
    years:
        The years to produce values for (e.g. ``[2026, ..., 2035]``).

    Returns
    -------
    Dict[int, float]
        ``year -> interpolated value`` for every year in ``years``.
    """
    if not anchors:
        raise ValueError("anchors must not be empty")

    anchor_years = sorted(anchors)
    first_year, last_year = anchor_years[0], anchor_years[-1]
    result: Dict[int, float] = {}

    for year in years:
        if year <= first_year:
            result[year] = anchors[first_year]
            continue
        if year >= last_year:
            result[year] = anchors[last_year]
            continue
        # Find the bracketing anchors and interpolate linearly between them.
        lower = max(a for a in anchor_years if a <= year)
        upper = min(a for a in anchor_years if a >= year)
        if lower == upper:
            result[year] = anchors[lower]
        else:
            weight = (year - lower) / (upper - lower)
            result[year] = anchors[lower] + weight * (anchors[upper] - anchors[lower])
    return result


def linear_series(start_value: float, end_value: float, years: List[int]) -> Dict[int, float]:
    """Create a straight-line series from ``start_value`` to ``end_value``.

    Used for assumptions that simply drift linearly across the projection (e.g.
    D&A as a % of revenue falling from 12% to 8%).
    """
    if not years:
        return {}
    if len(years) == 1:
        return {years[0]: start_value}
    span = len(years) - 1
    return {
        year: start_value + (end_value - start_value) * (i / span)
        for i, year in enumerate(years)
    }


# ---------------------------------------------------------------------------
# Segment growth expansion
# ---------------------------------------------------------------------------


def expand_phase_growth(
    phase_growth: Tuple[float, float, float],
    projection_years: int,
    phase1_last: int,
    phase2_last: int,
) -> List[float]:
    """Expand a 3-phase growth tuple into one growth rate per projection year.

    Parameters
    ----------
    phase_growth:
        ``(phase1, phase2, phase3)`` growth rates as decimals.
    projection_years:
        Number of years to produce (e.g. 10).
    phase1_last:
        Last 1-indexed year of phase 1 (e.g. 3 -> years 1-3 use phase1).
    phase2_last:
        Last 1-indexed year of phase 2 (e.g. 6 -> years 4-6 use phase2).

    Returns
    -------
    List[float]
        ``projection_years`` growth rates, ordered earliest to latest.
    """
    phase1, phase2, phase3 = phase_growth
    rates: List[float] = []
    for year_index in range(1, projection_years + 1):
        if year_index <= phase1_last:
            rates.append(phase1)
        elif year_index <= phase2_last:
            rates.append(phase2)
        else:
            rates.append(phase3)
    return rates


def projection_years_list(first_year: int, projection_years: int) -> List[int]:
    """Return the list of calendar years in the projection, e.g. 2026..2035."""
    return list(range(first_year, first_year + projection_years))
