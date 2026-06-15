"""
Weighted Average Cost of Capital (WACC)
=======================================

The WACC is the discount rate in our DCF — the **minimum return SpaceX must
generate to satisfy everyone who funds it** (shareholders and lenders), blended
by how much of the company each group finances.

.. math::

    WACC = \\frac{E}{V} R_e + \\frac{D}{V} R_d (1 - T)

where:

- :math:`E/V`, :math:`D/V` — share of financing from equity and debt
  (at *market* values).
- :math:`R_e` — cost of equity, from CAPM: :math:`R_f + \\beta \\times ERP`.
- :math:`R_d` — cost of debt (interest rate on borrowings).
- :math:`T` — tax rate (interest is tax-deductible, so debt is cheaper after tax).

Because SpaceX is ~99.5% equity-financed, its WACC is essentially its cost of
equity — the debt term barely moves the needle.
"""

from __future__ import annotations

from dataclasses import dataclass

from data import assumptions as A
from data import spacex_financials as fin
from src.utils import format_billions, format_percent


@dataclass(frozen=True)
class WaccResult:
    """The WACC and every component that went into it (for transparent display)."""

    risk_free_rate: float
    equity_risk_premium: float
    beta: float
    cost_of_equity: float
    cost_of_debt: float
    after_tax_cost_of_debt: float
    tax_rate: float
    equity_weight: float
    debt_weight: float
    market_value_equity: float   # USD billions
    market_value_debt: float     # USD billions
    wacc: float

    def summary_lines(self) -> list[str]:
        """Human-readable, aligned breakdown of the WACC calculation."""
        total_value = self.market_value_equity + self.market_value_debt
        return [
            "WACC BUILD-UP",
            "-" * 52,
            "Cost of equity (CAPM): Re = Rf + beta x ERP",
            f"  Risk-free rate (Rf)        {format_percent(self.risk_free_rate, 2):>10}",
            f"  Beta (b)                   {self.beta:>10.2f}",
            f"  Equity risk premium (ERP)  {format_percent(self.equity_risk_premium, 2):>10}",
            f"  => Cost of equity (Re)     {format_percent(self.cost_of_equity, 2):>10}",
            "",
            "Cost of debt:",
            f"  Pre-tax cost of debt (Rd)  {format_percent(self.cost_of_debt, 2):>10}",
            f"  Tax rate (T)               {format_percent(self.tax_rate, 2):>10}",
            f"  => After-tax cost of debt  {format_percent(self.after_tax_cost_of_debt, 2):>10}",
            "",
            "Capital structure (market values):",
            f"  Equity (E)                 {format_billions(self.market_value_equity, 0):>10}",
            f"  Debt (D)                   {format_billions(self.market_value_debt, 1):>10}",
            f"  Total (V = E + D)          {format_billions(total_value, 1):>10}",
            f"  Equity weight (E/V)        {format_percent(self.equity_weight, 1):>10}",
            f"  Debt weight (D/V)          {format_percent(self.debt_weight, 1):>10}",
            "-" * 52,
            f"  WACC                       {format_percent(self.wacc, 2):>10}",
        ]

    def print_breakdown(self) -> None:
        """Print the WACC build-up to stdout."""
        print("\n".join(self.summary_lines()))


def cost_of_equity(risk_free_rate: float, beta: float, equity_risk_premium: float) -> float:
    """Cost of equity via the Capital Asset Pricing Model (CAPM).

    ``Re = Rf + beta * ERP``. Intuition: start from the risk-free return, then
    add compensation for the stock's market risk (beta) scaled by how much extra
    return the market demands for risk (the equity risk premium).
    """
    return risk_free_rate + beta * equity_risk_premium


def compute_wacc(
    assumptions: A.Assumptions,
    market_value_equity: float = fin.IPO_IMPLIED_MARKET_CAP,
    market_value_debt: float = fin.TOTAL_DEBT,
) -> WaccResult:
    """Compute WACC from assumption components and the capital structure.

    The capital-structure *weights* are taken at market value: equity at the IPO
    implied market cap (~$1.77T) and debt at book (~$8.5B, a fair proxy for the
    market value of investment-grade-ish corporate debt). Because equity dwarfs
    debt, ``E/V`` is ~99.5% and WACC ≈ cost of equity.

    Parameters
    ----------
    assumptions:
        Supplies ``risk_free_rate``, ``beta``, ``equity_risk_premium``,
        ``cost_of_debt`` and ``tax_rate``.
    market_value_equity, market_value_debt:
        Capital-structure inputs in USD billions. Defaulted from the data module
        but overridable (e.g. to test a different structure).

    Returns
    -------
    WaccResult
        The blended rate plus every input, ready to display.
    """
    total_value = market_value_equity + market_value_debt
    equity_weight = market_value_equity / total_value
    debt_weight = market_value_debt / total_value

    re = cost_of_equity(
        assumptions.risk_free_rate, assumptions.beta, assumptions.equity_risk_premium
    )
    after_tax_rd = assumptions.cost_of_debt * (1 - assumptions.tax_rate)
    wacc = equity_weight * re + debt_weight * after_tax_rd

    return WaccResult(
        risk_free_rate=assumptions.risk_free_rate,
        equity_risk_premium=assumptions.equity_risk_premium,
        beta=assumptions.beta,
        cost_of_equity=re,
        cost_of_debt=assumptions.cost_of_debt,
        after_tax_cost_of_debt=after_tax_rd,
        tax_rate=assumptions.tax_rate,
        equity_weight=equity_weight,
        debt_weight=debt_weight,
        market_value_equity=market_value_equity,
        market_value_debt=market_value_debt,
        wacc=wacc,
    )


def resolve_wacc(assumptions: A.Assumptions) -> float:
    """Return the discount rate the DCF should use for these assumptions.

    Honours ``assumptions.wacc_override`` when set (used by the sensitivity data
    table, which sweeps WACC directly); otherwise computes WACC from components.
    """
    if assumptions.wacc_override is not None:
        return assumptions.wacc_override
    return compute_wacc(assumptions).wacc


if __name__ == "__main__":
    result = compute_wacc(A.base_case())
    result.print_breakdown()
