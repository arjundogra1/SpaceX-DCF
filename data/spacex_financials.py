"""
SpaceX Financial Data
=====================

Single source of truth for all *historical* and *as-reported* SpaceX financials
used by the DCF model. Every figure is sourced from SpaceX's S-1 registration
statement (filed ahead of the June 12, 2026 IPO) and related public reporting.

Design philosophy
-----------------
- Nothing in the modelling code (``src/``) should hardcode a financial figure.
  Everything flows from this module, so swapping in a new company (or updating a
  single number after a fresh filing) means editing *only* this file.
- All monetary values are expressed in **USD billions** unless the attribute
  name says otherwise (e.g. ``*_per_share`` is in dollars, ``shares_*`` is in
  billions of shares).

Sources
-------
- SpaceX Form S-1 Registration Statement, June 2026 ("S-1")
- IPO pricing press release, June 12, 2026
"""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Dict, List

# Currency unit used throughout this module, surfaced for labelling in charts.
CURRENCY_UNIT: str = "USD billions"

# ---------------------------------------------------------------------------
# Company / IPO facts
# ---------------------------------------------------------------------------

COMPANY_NAME: str = "Space Exploration Technologies Corp. (SpaceX)"
TICKER: str = "SPCX"  # Nasdaq
IPO_DATE: str = "2026-06-12"
IPO_PRICE_PER_SHARE: float = 135.0          # USD, Class A offer price
IPO_IMPLIED_MARKET_CAP: float = 1_770.0     # ~$1.77T implied equity market cap
IPO_GROSS_PROCEEDS: float = 75.0            # ~$75B raised in the offering
IPO_SHARES_OFFERED: float = 0.5566          # 556.6M Class A shares (in billions)
IPO_GREENSHOE_SHARES: float = 0.08333       # 83.33M underwriters' option (billions)
MUSK_VOTING_CONTROL: float = 0.82           # ~82% voting power post-IPO

# ---------------------------------------------------------------------------
# Historical revenue
# ---------------------------------------------------------------------------

# Total company revenue by fiscal year (USD billions).
# Source: S-1 (2022-2025 reported); 2021 is an S-1 prior-period estimate.
REVENUE_BY_YEAR: Dict[int, float] = {
    2021: 2.0,    # estimated, pre-Starlink scale
    2022: 4.6,
    2023: 8.7,
    2024: 13.9,
    2025: 18.7,   # full year, per S-1
}

# Most recent *actual* fiscal year. The projection model builds forward from here.
BASE_YEAR: int = 2025
BASE_YEAR_REVENUE: float = REVENUE_BY_YEAR[BASE_YEAR]

# ---------------------------------------------------------------------------
# Revenue by segment (2025)
# ---------------------------------------------------------------------------


@dataclass(frozen=True)
class Segment:
    """A SpaceX operating segment and its base-year (2025) revenue.

    Attributes
    ----------
    name:
        Human-readable segment name used in tables and chart legends.
    revenue_2025:
        Segment revenue for FY2025 in USD billions.
    share_of_revenue:
        Approximate fraction of total 2025 revenue (0-1), for reference.
    description:
        Short business description / growth thesis summary.
    """

    name: str
    revenue_2025: float
    share_of_revenue: float
    description: str


# Approximate 2025 segment split per the S-1. Shares are approximate and need
# not sum to exactly 1.0 due to rounding in the filing.
SEGMENTS: Dict[str, Segment] = {
    "starlink": Segment(
        name="Starlink",
        revenue_2025=11.5,
        share_of_revenue=0.61,
        description=(
            "Satellite internet. 5M+ subscribers globally; expanding into "
            "aviation, maritime, enterprise and underserved markets."
        ),
    ),
    "launch": Segment(
        name="Launch Services",
        revenue_2025=4.5,
        share_of_revenue=0.24,
        description=(
            "Falcon 9 / Falcon Heavy launch. ~65% of global launches; "
            "government (NASA/DOD) and commercial contracts."
        ),
    ),
    "starship": Segment(
        name="Starship Program",
        revenue_2025=1.2,
        share_of_revenue=0.07,
        description=(
            "Next-gen fully reusable launch system. Early revenue largely from "
            "NASA HLS ($2.89B contract); future Moon/Mars and constellation work."
        ),
    ),
    "xai": Segment(
        name="xAI / AI Division",
        revenue_2025=1.5,
        share_of_revenue=0.08,
        description=(
            "Merged into SpaceX Feb 2026. Colossus data center, compute leasing "
            "(including to Anthropic) and the Grok AI product."
        ),
    ),
}

# Convenience: {segment_key: 2025 revenue} for the projection engine.
REVENUE_BY_SEGMENT_2025: Dict[str, float] = {
    key: seg.revenue_2025 for key, seg in SEGMENTS.items()
}

# ---------------------------------------------------------------------------
# Operating performance (historical)
# ---------------------------------------------------------------------------

# Total operating expenses by year (USD billions). Source: S-1.
OPERATING_EXPENSES_BY_YEAR: Dict[int, float] = {
    2025: 22.9,
}

# Operating income/(loss) by year (USD billions). Negative = operating loss.
# Source: S-1. SpaceX is still operating at a loss as it scales R&D / CapEx.
OPERATING_INCOME_BY_YEAR: Dict[int, float] = {
    2023: -1.8,
    2024: -3.1,
    2025: -4.2,
}

# Implied 2025 operating margin (operating income / revenue) ~ -22.5%.
BASE_YEAR_OPERATING_MARGIN: float = OPERATING_INCOME_BY_YEAR[2025] / BASE_YEAR_REVENUE

# Selected 2025 line items (USD billions). Source: S-1.
RND_SPEND_2025: float = 6.8     # heavy Starship + xAI investment
CAPEX_2025: float = 8.5         # satellite manufacturing, launch infra, data centers

# Implied 2025 CapEx intensity (CapEx / revenue) ~ 45%.
BASE_YEAR_CAPEX_INTENSITY: float = CAPEX_2025 / BASE_YEAR_REVENUE

# ---------------------------------------------------------------------------
# Balance sheet (approximate, end of 2025, pre-IPO)
# ---------------------------------------------------------------------------

CASH_AND_EQUIVALENTS_PRE_IPO: float = 12.3   # USD billions, pre-IPO
TOTAL_DEBT: float = 8.5                       # USD billions
TOTAL_EQUITY_BOOK_VALUE: float = 45.0        # USD billions, post funding rounds

# Cash available to the DCF equity bridge = pre-IPO cash + net IPO proceeds.
# The IPO adds ~$75B of fresh cash to the balance sheet.
CASH_AND_EQUIVALENTS_POST_IPO: float = CASH_AND_EQUIVALENTS_PRE_IPO + IPO_GROSS_PROCEEDS

# ---------------------------------------------------------------------------
# Share structure (post-IPO)
# ---------------------------------------------------------------------------

# Total shares outstanding across all classes, in *billions* of shares.
SHARES_OUTSTANDING: float = 13.1

# ---------------------------------------------------------------------------
# Comparable companies (for sanity-checking / football field)
# ---------------------------------------------------------------------------


@dataclass(frozen=True)
class Comparable:
    """A public comparable used to sanity-check the SpaceX valuation."""

    name: str
    ticker: str
    market_cap: float          # USD billions
    revenue: float             # USD billions (approx, latest FY)
    note: str
    net_margin: float = field(default=float("nan"))  # 0-1, where known

    @property
    def price_to_sales(self) -> float:
        """Market cap / revenue (a quick richness gauge)."""
        return self.market_cap / self.revenue


COMPARABLES: Dict[str, Comparable] = {
    "tesla": Comparable(
        name="Tesla",
        ticker="TSLA",
        market_cap=1_600.0,
        revenue=100.0,
        net_margin=0.04,
        note="Musk-led, high-multiple hardware + software + autonomy story.",
    ),
    "lockheed": Comparable(
        name="Lockheed Martin",
        ticker="LMT",
        market_cap=130.0,
        revenue=70.0,
        note="Mature aerospace/defense prime; profitable, slow-growth comp.",
    ),
    "boeing": Comparable(
        name="Boeing",
        ticker="BA",
        market_cap=150.0,
        revenue=80.0,
        note="Aerospace comp; cyclical, capital-intensive.",
    ),
}

# Narrative comparables that don't map cleanly to a single multiple but inform
# the thesis that platform businesses can be deeply unprofitable at IPO then
# scale into strong margins (referenced in the notebook / README).
NARRATIVE_COMPARABLES: List[str] = [
    "Amazon: years of thin/again negative margins before scaling into profit.",
    "Uber / Airbnb: unprofitable at IPO, later expanded margins materially.",
]


def revenue_cagr(start_year: int, end_year: int) -> float:
    """Compound annual growth rate of total revenue between two fiscal years.

    Parameters
    ----------
    start_year, end_year:
        Fiscal years present in :data:`REVENUE_BY_YEAR`. ``end_year`` must be
        strictly greater than ``start_year``.

    Returns
    -------
    float
        The CAGR as a decimal (e.g. ``0.74`` for 74%).
    """
    if end_year <= start_year:
        raise ValueError("end_year must be greater than start_year")
    if start_year not in REVENUE_BY_YEAR or end_year not in REVENUE_BY_YEAR:
        raise KeyError("Both years must exist in REVENUE_BY_YEAR")

    begin = REVENUE_BY_YEAR[start_year]
    finish = REVENUE_BY_YEAR[end_year]
    years = end_year - start_year
    return (finish / begin) ** (1 / years) - 1


if __name__ == "__main__":
    # Quick self-check / human-readable dump when run directly.
    print(f"{COMPANY_NAME} ({TICKER})")
    print(f"IPO {IPO_DATE}: ${IPO_PRICE_PER_SHARE:.0f}/sh -> "
          f"${IPO_IMPLIED_MARKET_CAP:,.0f}B implied market cap")
    print(f"2025 revenue: ${BASE_YEAR_REVENUE:.1f}B "
          f"({revenue_cagr(2021, 2025) * 100:.0f}% CAGR 2021-25)")
    print(f"2025 operating margin: {BASE_YEAR_OPERATING_MARGIN * 100:.1f}%")
    print(f"Implied IPO price/sales: "
          f"{IPO_IMPLIED_MARKET_CAP / BASE_YEAR_REVENUE:.1f}x")
    seg_total = sum(REVENUE_BY_SEGMENT_2025.values())
    print(f"Segment revenue sum: ${seg_total:.1f}B (vs ${BASE_YEAR_REVENUE:.1f}B total)")
