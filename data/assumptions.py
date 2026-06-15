"""
DCF Assumptions
===============

Every modelling assumption used by the SpaceX DCF, with the *reasoning* behind
each value documented inline. The goal is that a reader with no finance
background can understand not just *what* we assumed but *why*.

Structure
---------
1. Named ``_LOW`` / ``_BASE`` / ``_HIGH`` constants document each assumption and
   its plausible range. These feed the one-variable sensitivity (tornado) chart.
2. The :class:`Assumptions` dataclass bundles a *complete, internally consistent*
   set of assumptions that the DCF engine consumes.
3. :func:`base_case`, :func:`bull_case` and :func:`bear_case` return ready-made
   :class:`Assumptions` instances for scenario analysis.

All growth rates, margins and rates are expressed as **decimals** (0.10 = 10%).
"""

from __future__ import annotations

from dataclasses import dataclass, field, replace
from typing import Dict, List, Tuple

from data import spacex_financials as fin

# ---------------------------------------------------------------------------
# Projection horizon
# ---------------------------------------------------------------------------

# We explicitly project 10 years of cash flows (2026-2035) and then capture
# everything beyond that in a single "terminal value". Ten years is the
# convention for a high-growth company: long enough to reach a steady state,
# short enough that the forecasts remain meaningful.
PROJECTION_YEARS: int = 10
FIRST_PROJECTION_YEAR: int = fin.BASE_YEAR + 1  # 2026
LAST_PROJECTION_YEAR: int = FIRST_PROJECTION_YEAR + PROJECTION_YEARS - 1  # 2035

# Each segment grows in three "phases" that mirror a typical S-curve:
#   Phase 1 (years 1-3): hypergrowth
#   Phase 2 (years 4-6): deceleration
#   Phase 3 (years 7-10): maturing
# (years are 1-indexed relative to FIRST_PROJECTION_YEAR)
PHASE_1_LAST_YEAR: int = 3
PHASE_2_LAST_YEAR: int = 6

# ---------------------------------------------------------------------------
# Segment revenue growth (per phase) — see revenue_projections.py
# ---------------------------------------------------------------------------
# Each entry is (phase1, phase2, phase3) growth. Ranges come from the segment
# growth theses in the project brief.

# Starlink: the bull case for SpaceX. Hypergrowth now (aviation, maritime,
# enterprise, underserved markets) decelerating as the subscriber base scales.
STARLINK_GROWTH_BASE: Tuple[float, float, float] = (0.375, 0.225, 0.125)
STARLINK_GROWTH_LOW: Tuple[float, float, float] = (0.35, 0.20, 0.10)
STARLINK_GROWTH_HIGH: Tuple[float, float, float] = (0.40, 0.25, 0.15)

# Launch: already dominant (~65% share), so this is the most *mature* segment.
# Growth from launch cadence + government work, eventually Starship commercial.
LAUNCH_GROWTH_BASE: Tuple[float, float, float] = (0.175, 0.125, 0.065)
LAUNCH_GROWTH_LOW: Tuple[float, float, float] = (0.15, 0.10, 0.05)
LAUNCH_GROWTH_HIGH: Tuple[float, float, float] = (0.20, 0.15, 0.08)

# Starship: the wild card. Could explode (constellation deployment, Moon/Mars,
# point-to-point) or stall on development timeline. Highest variance.
STARSHIP_GROWTH_BASE: Tuple[float, float, float] = (0.65, 0.50, 0.25)
STARSHIP_GROWTH_LOW: Tuple[float, float, float] = (0.50, 0.40, 0.20)
STARSHIP_GROWTH_HIGH: Tuple[float, float, float] = (0.80, 0.60, 0.30)

# xAI: newest segment (Grok, Colossus compute leasing). Real but uncertain.
XAI_GROWTH_BASE: Tuple[float, float, float] = (0.70, 0.35, 0.175)
XAI_GROWTH_LOW: Tuple[float, float, float] = (0.60, 0.30, 0.15)
XAI_GROWTH_HIGH: Tuple[float, float, float] = (0.80, 0.40, 0.20)

# Assemble the per-scenario growth maps keyed by the segment keys in
# spacex_financials.SEGMENTS.
_SEGMENT_GROWTH_BASE: Dict[str, Tuple[float, float, float]] = {
    "starlink": STARLINK_GROWTH_BASE,
    "launch": LAUNCH_GROWTH_BASE,
    "starship": STARSHIP_GROWTH_BASE,
    "xai": XAI_GROWTH_BASE,
}
_SEGMENT_GROWTH_BULL: Dict[str, Tuple[float, float, float]] = {
    "starlink": STARLINK_GROWTH_HIGH,
    "launch": LAUNCH_GROWTH_HIGH,
    "starship": STARSHIP_GROWTH_HIGH,
    "xai": XAI_GROWTH_HIGH,
}
_SEGMENT_GROWTH_BEAR: Dict[str, Tuple[float, float, float]] = {
    "starlink": STARLINK_GROWTH_LOW,
    "launch": LAUNCH_GROWTH_LOW,
    "starship": STARSHIP_GROWTH_LOW,
    "xai": XAI_GROWTH_LOW,
}

# ---------------------------------------------------------------------------
# Operating margin trajectory
# ---------------------------------------------------------------------------
# SpaceX is deeply unprofitable today (~-22.5% operating margin) but the thesis
# is that margins scale into the high teens/low twenties as Starlink subscribers
# grow (high incremental margin) and Starship reusability collapses launch cost.
# We specify the margin at "anchor" years and linearly interpolate in between.

OPERATING_MARGIN_ANCHORS_BASE: Dict[int, float] = {
    2025: -0.225,   # actual (operating loss / revenue)
    2027: -0.10,
    2029: 0.05,     # crosses into operating profit
    2031: 0.15,
    2033: 0.20,
    2035: 0.22,     # mature, software-weighted margin
}
# Bull: profitability arrives sooner and settles higher.
OPERATING_MARGIN_ANCHORS_BULL: Dict[int, float] = {
    2025: -0.225,
    2027: -0.05,
    2029: 0.10,
    2031: 0.20,
    2033: 0.25,
    2035: 0.27,
}
# Bear: margin expansion is slow and tops out lower.
OPERATING_MARGIN_ANCHORS_BEAR: Dict[int, float] = {
    2025: -0.225,
    2027: -0.15,
    2029: -0.02,
    2031: 0.08,
    2033: 0.14,
    2035: 0.17,
}

# Terminal (mature) operating margin — used as the _LOW/_BASE/_HIGH lever for the
# tornado chart (it shifts the whole back half of the trajectory).
TARGET_OPERATING_MARGIN_BASE: float = 0.22
TARGET_OPERATING_MARGIN_LOW: float = 0.17
TARGET_OPERATING_MARGIN_HIGH: float = 0.27

# ---------------------------------------------------------------------------
# Capital intensity
# ---------------------------------------------------------------------------
# CapEx is huge today (~45% of revenue: satellites, launch sites, data centers)
# and falls as the core infrastructure is built out. This is the single biggest
# drag on near-term free cash flow.
CAPEX_INTENSITY_ANCHORS_BASE: Dict[int, float] = {
    2025: 0.45,
    2027: 0.35,
    2029: 0.25,
    2031: 0.20,
    2033: 0.175,
    2035: 0.15,
}
# Bull: reusability + manufacturing scale drive capital intensity down faster.
CAPEX_INTENSITY_ANCHORS_BULL: Dict[int, float] = {
    2025: 0.45,
    2027: 0.32,
    2029: 0.22,
    2031: 0.17,
    2033: 0.14,
    2035: 0.12,
}
# Bear: SpaceX keeps spending heavily to defend share / fund Starship.
CAPEX_INTENSITY_ANCHORS_BEAR: Dict[int, float] = {
    2025: 0.45,
    2027: 0.38,
    2029: 0.30,
    2031: 0.25,
    2033: 0.22,
    2035: 0.20,
}

# Terminal CapEx intensity lever for the tornado chart.
TERMINAL_CAPEX_INTENSITY_BASE: float = 0.15
TERMINAL_CAPEX_INTENSITY_LOW: float = 0.12     # capital-light (favourable)
TERMINAL_CAPEX_INTENSITY_HIGH: float = 0.20    # capital-heavy (unfavourable)

# ---------------------------------------------------------------------------
# Depreciation & amortization (non-cash; added back to FCF)
# ---------------------------------------------------------------------------
# D&A trails the heavy CapEx. We model it as a % of revenue that drifts down
# from ~12% to ~8% over the projection as the asset base matures.
DA_PCT_OF_REVENUE_START: float = 0.12
DA_PCT_OF_REVENUE_END: float = 0.08

# ---------------------------------------------------------------------------
# Working capital
# ---------------------------------------------------------------------------
# Change in net working capital modelled as a % of the *change* in revenue.
# SpaceX collects deposits (Starlink subscriptions, launch prepayments), so its
# working capital needs are modest. A small positive number = mild cash drag.
NWC_PCT_OF_REVENUE_CHANGE_BASE: float = 0.025
NWC_PCT_OF_REVENUE_CHANGE_LOW: float = 0.02
NWC_PCT_OF_REVENUE_CHANGE_HIGH: float = 0.03

# ---------------------------------------------------------------------------
# Tax
# ---------------------------------------------------------------------------
# US federal corporate rate. We apply it only to *positive* EBIT and respect a
# net operating loss (NOL) carry-forward (see dcf_model.py) — a company doesn't
# pay tax while it is losing money, and prior losses shelter early profits.
TAX_RATE_BASE: float = 0.21
TAX_RATE_LOW: float = 0.18
TAX_RATE_HIGH: float = 0.25

# ---------------------------------------------------------------------------
# WACC components (see wacc.py for the full calculation & explanation)
# ---------------------------------------------------------------------------
# Risk-free rate: ~current 10-year US Treasury yield. The "time value of money" —
# the guaranteed return available with no risk.
RISK_FREE_RATE: float = 0.043

# Equity risk premium: extra return investors demand for holding stocks over
# risk-free bonds (Damodaran's current US estimate).
EQUITY_RISK_PREMIUM: float = 0.055

# Beta: SpaceX has ~3 days of trading history, so we can't measure it directly.
# We proxy it from comparable unlevered betas (aerospace/defense ~0.85,
# telecom/satellite ~0.95, high-growth tech ~1.3) re-levered for SpaceX's almost
# all-equity capital structure. 1.3 reflects a high-growth, multi-business risk
# profile. Bull = lower (execution de-risks); Bear = higher.
BETA_BASE: float = 1.3
BETA_LOW: float = 1.1
BETA_HIGH: float = 1.5

# Cost of debt: the interest rate SpaceX pays on its ~$8.5B of borrowings.
COST_OF_DEBT: float = 0.055

# Capital structure weights are derived from market values in wacc.py:
#   E = IPO implied market cap (~$1.77T), D = total debt (~$8.5B).
# SpaceX is ~99.5% equity-financed, so WACC is essentially the cost of equity.

# Resulting WACC lever for the sensitivity grid / tornado (computed values are
# ~10.3% bull, ~11.4% base, ~12.5% bear).
WACC_LOW: float = 0.095
WACC_BASE: float = 0.114
WACC_HIGH: float = 0.140

# Discrete WACC axis used by the two-variable sensitivity data table.
WACC_GRID: List[float] = [0.09, 0.10, 0.105, 0.11, 0.115, 0.12, 0.13, 0.14]

# ---------------------------------------------------------------------------
# Terminal value
# ---------------------------------------------------------------------------
# Method A — Gordon (perpetuity) growth: the rate at which FCF grows forever
# after year 10. Must be <= long-run GDP growth; no company outgrows the economy
# in perpetuity.
TERMINAL_GROWTH_RATE_BASE: float = 0.030
TERMINAL_GROWTH_RATE_LOW: float = 0.025
TERMINAL_GROWTH_RATE_HIGH: float = 0.035

# Discrete terminal-growth axis for the sensitivity data table.
TERMINAL_GROWTH_GRID: List[float] = [0.020, 0.025, 0.030, 0.035, 0.040]

# Method B — exit multiple: EV/EBITDA applied to year-10 EBITDA.
# 20x aerospace-like, 30x high-growth tech, 40x premium platform.
EXIT_EV_EBITDA_MULTIPLE_BASE: float = 30.0
EXIT_EV_EBITDA_MULTIPLE_LOW: float = 20.0
EXIT_EV_EBITDA_MULTIPLE_HIGH: float = 40.0

# Which terminal method drives the headline number. We report BOTH everywhere,
# but the Gordon Growth model is the "purest" DCF and is our primary.
TERMINAL_METHOD_DEFAULT: str = "gordon"  # {"gordon", "exit_multiple"}


# ---------------------------------------------------------------------------
# Assumption bundle consumed by the DCF engine
# ---------------------------------------------------------------------------


@dataclass
class Assumptions:
    """A complete, internally consistent set of DCF assumptions.

    The DCF engine (:mod:`src.dcf_model`) takes one of these and produces a full
    valuation. Scenario analysis swaps the whole bundle; sensitivity analysis
    uses :meth:`with_overrides` to tweak one field at a time.
    """

    label: str = "Base"

    # Horizon
    projection_years: int = PROJECTION_YEARS
    first_year: int = FIRST_PROJECTION_YEAR
    base_year: int = fin.BASE_YEAR

    # Revenue growth by segment (phase1, phase2, phase3)
    segment_growth: Dict[str, Tuple[float, float, float]] = field(
        default_factory=lambda: dict(_SEGMENT_GROWTH_BASE)
    )

    # Margin & cash-flow drivers
    operating_margin_anchors: Dict[int, float] = field(
        default_factory=lambda: dict(OPERATING_MARGIN_ANCHORS_BASE)
    )
    capex_intensity_anchors: Dict[int, float] = field(
        default_factory=lambda: dict(CAPEX_INTENSITY_ANCHORS_BASE)
    )
    da_pct_start: float = DA_PCT_OF_REVENUE_START
    da_pct_end: float = DA_PCT_OF_REVENUE_END
    nwc_pct_of_revenue_change: float = NWC_PCT_OF_REVENUE_CHANGE_BASE
    tax_rate: float = TAX_RATE_BASE

    # WACC inputs
    risk_free_rate: float = RISK_FREE_RATE
    equity_risk_premium: float = EQUITY_RISK_PREMIUM
    beta: float = BETA_BASE
    cost_of_debt: float = COST_OF_DEBT
    # If set, this WACC is used directly (used by the sensitivity data table).
    # If None, WACC is computed from the components above via wacc.py.
    wacc_override: float | None = None

    # Terminal value
    terminal_growth_rate: float = TERMINAL_GROWTH_RATE_BASE
    exit_ev_ebitda_multiple: float = EXIT_EV_EBITDA_MULTIPLE_BASE
    terminal_method: str = TERMINAL_METHOD_DEFAULT

    def with_overrides(self, **changes) -> "Assumptions":
        """Return a copy of these assumptions with ``changes`` applied.

        Mutable dict/tuple fields are deep-ish copied so the original bundle is
        never mutated — important when running many sensitivity permutations.
        """
        clone = replace(self)
        clone.segment_growth = dict(self.segment_growth)
        clone.operating_margin_anchors = dict(self.operating_margin_anchors)
        clone.capex_intensity_anchors = dict(self.capex_intensity_anchors)
        for key, value in changes.items():
            if not hasattr(clone, key):
                raise AttributeError(f"Unknown assumption field: {key!r}")
            setattr(clone, key, value)
        return clone

    @property
    def last_year(self) -> int:
        """Final explicit projection year (e.g. 2035)."""
        return self.first_year + self.projection_years - 1


def base_case() -> Assumptions:
    """The central scenario: SpaceX executes well but faces normal challenges."""
    return Assumptions(label="Base")


def bull_case() -> Assumptions:
    """Optimistic scenario.

    Starlink reaches 15M+ subscribers, Starship achieves full reusability on
    schedule, xAI becomes a top-3 lab, and the launch market expands. Higher
    growth, faster margin expansion, lower WACC (execution risk falls), higher
    terminal growth and exit multiple.
    """
    return Assumptions(
        label="Bull",
        segment_growth=dict(_SEGMENT_GROWTH_BULL),
        operating_margin_anchors=dict(OPERATING_MARGIN_ANCHORS_BULL),
        capex_intensity_anchors=dict(CAPEX_INTENSITY_ANCHORS_BULL),
        nwc_pct_of_revenue_change=NWC_PCT_OF_REVENUE_CHANGE_LOW,
        beta=BETA_LOW,
        terminal_growth_rate=TERMINAL_GROWTH_RATE_HIGH,
        exit_ev_ebitda_multiple=EXIT_EV_EBITDA_MULTIPLE_HIGH,
    )


def bear_case() -> Assumptions:
    """Pessimistic scenario.

    Starlink growth slows (Kuiper competition, regulation), Starship faces big
    delays/cost overruns, AI commoditizes, macro deteriorates. Lower growth,
    slower margin gains, higher WACC, lower terminal growth and exit multiple.
    """
    return Assumptions(
        label="Bear",
        segment_growth=dict(_SEGMENT_GROWTH_BEAR),
        operating_margin_anchors=dict(OPERATING_MARGIN_ANCHORS_BEAR),
        capex_intensity_anchors=dict(CAPEX_INTENSITY_ANCHORS_BEAR),
        nwc_pct_of_revenue_change=NWC_PCT_OF_REVENUE_CHANGE_HIGH,
        beta=BETA_HIGH,
        terminal_growth_rate=TERMINAL_GROWTH_RATE_LOW,
        exit_ev_ebitda_multiple=EXIT_EV_EBITDA_MULTIPLE_LOW,
    )


# Tornado chart definition: (label, field/override, low value, high value).
# The DCF engine knows how to apply each override key. We keep this here so the
# "what matters most" list lives alongside the assumptions it references.
TORNADO_VARIABLES: List[Tuple[str, str, float, float]] = [
    ("Revenue growth (all segments)", "growth_multiplier", 0.80, 1.20),
    ("Target operating margin", "target_operating_margin", TARGET_OPERATING_MARGIN_LOW, TARGET_OPERATING_MARGIN_HIGH),
    ("WACC", "wacc_override", WACC_HIGH, WACC_LOW),  # note: high WACC -> low price
    ("Terminal growth rate", "terminal_growth_rate", TERMINAL_GROWTH_RATE_LOW, TERMINAL_GROWTH_RATE_HIGH),
    ("CapEx intensity (terminal)", "terminal_capex_intensity", TERMINAL_CAPEX_INTENSITY_HIGH, TERMINAL_CAPEX_INTENSITY_LOW),
    ("Tax rate", "tax_rate", TAX_RATE_HIGH, TAX_RATE_LOW),
]


if __name__ == "__main__":
    base = base_case()
    print(f"Projection: {base.first_year}-{base.last_year} "
          f"({base.projection_years}y)")
    print(f"Base segment growth: {base.segment_growth}")
    print(f"Base terminal growth: {base.terminal_growth_rate:.1%}, "
          f"exit multiple: {base.exit_ev_ebitda_multiple:.0f}x")
