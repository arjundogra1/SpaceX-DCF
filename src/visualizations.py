"""
Visualizations
==============

All charts for the project, in one consistent house style, saved as
high-resolution PNGs to ``outputs/``. Each function builds one chart and can be
used either standalone (it saves a PNG) or inside the notebook / Streamlit app
(it returns the Matplotlib ``Figure``).

Run ``python -m src.visualizations`` to regenerate every chart.

Charts
------
1. Revenue by segment (stacked area, 2021-2035)        -> revenue_stacked_area
2. FCF bridge for one year (waterfall)                 -> fcf_waterfall
3. FCF over time (bar, red/green, crossover marker)    -> fcf_over_time
4. Valuation build: PV(FCF) vs PV(TV) (waterfall)      -> valuation_breakdown
5. WACC x terminal growth sensitivity (heatmap)        -> sensitivity_heatmap
6. Tornado (one-variable sensitivity)                  -> tornado_chart
7. Scenario comparison (grouped bars vs $135)          -> scenario_comparison
8. Operating margin trajectory (line + comp overlay)   -> margin_trajectory
9. Football field (valuation ranges vs $135)           -> football_field
"""

from __future__ import annotations

from pathlib import Path
from typing import Dict

import matplotlib.pyplot as plt
import numpy as np
import pandas as pd
from matplotlib.lines import Line2D
from matplotlib.patches import Patch
from matplotlib.ticker import FuncFormatter

from data import assumptions as A
from data import spacex_financials as fin
from src import dcf_model as dcf
from src import revenue_projections as rev
from src import sensitivity as sens
from src.utils import format_billions

# ---------------------------------------------------------------------------
# House style
# ---------------------------------------------------------------------------

OUTPUT_DIR: Path = Path(__file__).resolve().parents[1] / "outputs"

COLORS: Dict[str, str] = {
    "primary": "#0B3D91",     # NASA blue
    "secondary": "#1B98E0",
    "positive": "#16A34A",    # green (cash in)
    "negative": "#DC2626",    # red (cash out)
    "neutral": "#64748B",
    "accent": "#F59E0B",
    "ipo": "#111827",         # near-black reference line for the IPO price
    "grid": "#E2E8F0",
}

SEGMENT_COLORS: Dict[str, str] = {
    "Starlink": "#2563EB",
    "Launch Services": "#0D9488",
    "Starship Program": "#EA580C",
    "xAI / AI Division": "#7C3AED",
}

IPO_PRICE = fin.IPO_PRICE_PER_SHARE


def apply_house_style() -> None:
    """Apply a clean, modern finance aesthetic to all Matplotlib charts."""
    plt.rcParams.update(
        {
            "figure.facecolor": "white",
            "axes.facecolor": "white",
            "axes.edgecolor": COLORS["neutral"],
            "axes.linewidth": 0.8,
            "axes.grid": True,
            "axes.axisbelow": True,
            "grid.color": COLORS["grid"],
            "grid.linewidth": 0.8,
            "axes.spines.top": False,
            "axes.spines.right": False,
            "font.family": "DejaVu Sans",
            "font.size": 11,
            "axes.titlesize": 14,
            "axes.titleweight": "bold",
            "axes.titlecolor": COLORS["primary"],
            "axes.labelsize": 11,
            "axes.labelcolor": "#1F2937",
            "xtick.color": "#1F2937",
            "ytick.color": "#1F2937",
            "legend.frameon": False,
            "figure.dpi": 110,
        }
    )


def _save(fig: plt.Figure, name: str, output_dir: Path | None = None) -> Path:
    """Save ``fig`` to ``output_dir`` as a tight, high-resolution PNG."""
    output_dir = output_dir or OUTPUT_DIR
    output_dir.mkdir(parents=True, exist_ok=True)
    path = output_dir / f"{name}.png"
    fig.savefig(path, dpi=200, bbox_inches="tight", facecolor="white")
    return path


def _billions_formatter(_value, _pos) -> str:
    if _value < 0:
        return f"-${abs(_value):,.0f}B"
    return f"${_value:,.0f}B"


def _dollars_formatter(_value, _pos) -> str:
    if _value < 0:
        return f"-${abs(_value):,.0f}"
    return f"${_value:,.0f}"


# ---------------------------------------------------------------------------
# 1. Revenue by segment (stacked area)
# ---------------------------------------------------------------------------


def revenue_stacked_area(
    assumptions: A.Assumptions | None = None, save: bool = True
) -> plt.Figure:
    """Signature chart: stacked-area revenue by segment, 2021-2035.

    Historical/estimated years are drawn solid; the projected years are lighter,
    with a dashed line marking where the forecast begins.
    """
    assumptions = assumptions or A.base_case()
    table = rev.build_history_and_projection(assumptions)
    segment_labels = list(SEGMENT_COLORS.keys())
    years = table.index.to_numpy()

    fig, ax = plt.subplots(figsize=(11, 6))
    ax.stackplot(
        years,
        *[table[label].to_numpy() for label in segment_labels],
        labels=segment_labels,
        colors=[SEGMENT_COLORS[label] for label in segment_labels],
        alpha=0.9,
    )

    # Mark where projections begin (after the 2025 actuals).
    projection_start = fin.BASE_YEAR + 0.5
    ax.axvline(projection_start, color=COLORS["ipo"], linestyle="--", linewidth=1.3)
    ax.text(
        projection_start + 0.1,
        table["Total"].max() * 0.96,
        "Projection →",
        fontsize=10,
        color=COLORS["ipo"],
        fontweight="bold",
    )
    # Shade the projected region lightly.
    ax.axvspan(projection_start, years.max(), color=COLORS["grid"], alpha=0.25)

    ax.set_title("SpaceX Revenue by Segment, 2021-2035 (Base Case)")
    ax.set_xlabel("Year")
    ax.set_ylabel("Revenue")
    ax.yaxis.set_major_formatter(FuncFormatter(_billions_formatter))
    ax.set_xlim(years.min(), years.max())
    ax.set_ylim(0, table["Total"].max() * 1.08)
    ax.legend(loc="upper left", ncol=2, fontsize=10)

    # Annotate the final-year total.
    final_total = table["Total"].iloc[-1]
    ax.annotate(
        f"${final_total:,.0f}B",
        xy=(years.max(), final_total),
        xytext=(-4, 6),
        textcoords="offset points",
        ha="right",
        fontweight="bold",
        color=COLORS["primary"],
    )

    fig.tight_layout()
    if save:
        _save(fig, "01_revenue_by_segment")
    return fig


# ---------------------------------------------------------------------------
# 2. FCF bridge (waterfall) for one year
# ---------------------------------------------------------------------------


def fcf_waterfall(
    year: int = 2033, assumptions: A.Assumptions | None = None, save: bool = True
) -> plt.Figure:
    """Waterfall bridge from Revenue to Free Cash Flow for a single year.

    Shows how operating costs, tax, the D&A add-back, CapEx and working-capital
    investment turn revenue into free cash flow. Green = adds to cash, red =
    subtracts. ``year`` defaults to 2033 (a representative profitable year).
    """
    assumptions = assumptions or A.base_case()
    result = dcf.run_dcf(assumptions)
    if year not in result.schedule.index:
        raise ValueError(f"Year {year} is outside the projection horizon.")
    row = result.schedule.loc[year]

    revenue = row[dcf.COL_REVENUE]
    ebit = row[dcf.COL_EBIT]
    operating_costs = revenue - ebit  # COGS + OpEx (modelled via margin)
    taxes = row[dcf.COL_TAX]
    nopat = row[dcf.COL_NOPAT]
    depreciation = row[dcf.COL_DA]
    capex = row[dcf.COL_CAPEX]
    nwc = row[dcf.COL_NWC]
    fcf = row[dcf.COL_FCF]

    # (label, delta, is_total). Totals are drawn as solid bars from zero.
    steps = [
        ("Revenue", revenue, True),
        ("Operating\ncosts", -operating_costs, False),
        ("EBIT", ebit, True),
        ("Taxes", -taxes, False),
        ("NOPAT", nopat, True),
        ("+ D&A", depreciation, False),
        ("- CapEx", -capex, False),
        ("- ΔNWC", -nwc, False),
        ("Free Cash\nFlow", fcf, True),
    ]

    fig, ax = plt.subplots(figsize=(11, 6))
    running = 0.0
    for index, (label, amount, is_total) in enumerate(steps):
        if is_total:
            bottom, height, color = 0.0, amount, COLORS["primary"]
            running = amount
        else:
            start = running
            running = running + amount
            bottom = min(start, running)
            height = abs(amount)
            color = COLORS["positive"] if amount >= 0 else COLORS["negative"]
        ax.bar(index, height, bottom=bottom, color=color, width=0.62, edgecolor="white")
        # Value label above/below the bar (sign-aware: "-$5.7B" not "$-5.7B").
        top = bottom + height
        ax.annotate(
            format_billions(amount, 1, signed=not is_total),
            xy=(index, top),
            xytext=(0, 4),
            textcoords="offset points",
            ha="center",
            fontsize=9,
            fontweight="bold",
            color="#1F2937",
        )

    ax.set_xticks(range(len(steps)))
    ax.set_xticklabels([s[0] for s in steps], fontsize=9)
    ax.axhline(0, color=COLORS["neutral"], linewidth=1.0)
    ax.set_title(f"Free Cash Flow Bridge — {year} (Base Case)")
    ax.set_ylabel("USD billions")
    ax.yaxis.set_major_formatter(FuncFormatter(_billions_formatter))
    legend_handles = [
        Patch(color=COLORS["primary"], label="Subtotal"),
        Patch(color=COLORS["positive"], label="Adds to cash"),
        Patch(color=COLORS["negative"], label="Uses cash"),
    ]
    ax.legend(handles=legend_handles, loc="upper right")
    fig.tight_layout()
    if save:
        _save(fig, "02_fcf_waterfall")
    return fig


# ---------------------------------------------------------------------------
# 3. FCF over time
# ---------------------------------------------------------------------------


def fcf_over_time(assumptions: A.Assumptions | None = None, save: bool = True) -> plt.Figure:
    """Bar chart of projected FCF per year; red when negative, green when positive.

    Marks the 'profitability crossover' — the first year FCF turns positive.
    """
    assumptions = assumptions or A.base_case()
    result = dcf.run_dcf(assumptions)
    fcf = result.schedule[dcf.COL_FCF]
    years = fcf.index.to_numpy()
    colors = [COLORS["positive"] if v >= 0 else COLORS["negative"] for v in fcf]

    fig, ax = plt.subplots(figsize=(11, 6))
    ax.bar(years, fcf.to_numpy(), color=colors, width=0.6, edgecolor="white")
    ax.axhline(0, color=COLORS["neutral"], linewidth=1.0)

    # First FCF-positive year.
    positive_years = fcf[fcf > 0]
    if not positive_years.empty:
        crossover = int(positive_years.index[0])
        ax.axvline(crossover, color=COLORS["accent"], linestyle="--", linewidth=1.4)
        ax.annotate(
            f"FCF turns positive\n{crossover}",
            xy=(crossover, fcf.max() * 0.5),
            xytext=(crossover + 0.2, fcf.max() * 0.55),
            fontsize=10,
            fontweight="bold",
            color=COLORS["accent"],
        )

    ax.set_title("Projected Free Cash Flow by Year (Base Case)")
    ax.set_xlabel("Year")
    ax.set_ylabel("Free Cash Flow")
    ax.yaxis.set_major_formatter(FuncFormatter(_billions_formatter))
    ax.set_xticks(years)
    ax.set_xticklabels(years, rotation=0)
    fig.tight_layout()
    if save:
        _save(fig, "03_fcf_over_time")
    return fig


# ---------------------------------------------------------------------------
# 4. Valuation build-up: PV(explicit FCF) vs PV(terminal value)
# ---------------------------------------------------------------------------


def valuation_breakdown(
    assumptions: A.Assumptions | None = None,
    method: str = "gordon",
    save: bool = True,
) -> plt.Figure:
    """Show how enterprise value splits between explicit FCFs and terminal value.

    A pie chart can't represent the base case (the explicit FCFs have *negative*
    present value because SpaceX burns cash for years), so we use a small
    waterfall: PV(explicit FCF) + PV(terminal value) = Enterprise Value. The
    terminal value's share of EV is annotated — a key teaching point about how
    much of a DCF rests on the far future.
    """
    assumptions = assumptions or A.base_case()
    result = dcf.run_dcf(assumptions, terminal_method=method)
    pv_fcf = result.pv_of_fcf
    pv_tv = result.terminal_values[method].present_value
    enterprise_value = result.enterprise_value_by_method[method]

    fig, ax = plt.subplots(figsize=(9, 6))
    # Waterfall: start at PV(FCF), add PV(TV), arrive at EV.
    ax.bar(0, pv_fcf, color=COLORS["secondary"], width=0.6, edgecolor="white")
    ax.bar(1, pv_tv, bottom=max(pv_fcf, 0), color=COLORS["accent"], width=0.6, edgecolor="white")
    ax.bar(2, enterprise_value, color=COLORS["primary"], width=0.6, edgecolor="white")

    for x, value in [(0, pv_fcf), (1, pv_tv), (2, enterprise_value)]:
        offset = 6 if value >= 0 else -14
        base = max(pv_fcf, 0) if x == 1 else 0
        ax.annotate(
            format_billions(value, 0),
            xy=(x, (base + value) if x == 1 else value),
            xytext=(0, offset),
            textcoords="offset points",
            ha="center",
            fontweight="bold",
        )

    ax.set_xticks([0, 1, 2])
    ax.set_xticklabels(
        ["PV of explicit\nFCFs (2026-2035)", "PV of\nterminal value", "Enterprise\nvalue"]
    )
    ax.axhline(0, color=COLORS["neutral"], linewidth=1.0)
    tv_share = result.terminal_value_pct_of_ev
    ax.set_title(
        f"What Drives the Valuation? ({method.replace('_', ' ').title()} method)\n"
        f"Terminal value = {tv_share:.0%} of enterprise value"
    )
    ax.set_ylabel("USD billions")
    ax.yaxis.set_major_formatter(FuncFormatter(_billions_formatter))
    fig.tight_layout()
    if save:
        _save(fig, "04_valuation_breakdown")
    return fig


# ---------------------------------------------------------------------------
# 5. Sensitivity heatmap (WACC x terminal growth)
# ---------------------------------------------------------------------------


def sensitivity_heatmap(save: bool = True) -> plt.Figure:
    """Heatmap of implied price across WACC x terminal growth (Gordon method).

    Cells are colored relative to the $135 IPO price: green where the DCF implies
    a price above $135 (undervalued at IPO), red where below (overvalued). The
    base-case cell is outlined.
    """
    table = sens.wacc_growth_data_table()
    data = table.to_numpy()

    fig, ax = plt.subplots(figsize=(10, 7))
    # Diverging color scale centered on the IPO price.
    span = max(abs(data.max() - IPO_PRICE), abs(IPO_PRICE - data.min()), 1.0)
    mesh = ax.imshow(
        data,
        cmap="RdYlGn",
        aspect="auto",
        vmin=IPO_PRICE - span,
        vmax=IPO_PRICE + span,
    )

    ax.set_xticks(range(len(table.columns)))
    ax.set_xticklabels([f"{g:.1%}" for g in table.columns])
    ax.set_yticks(range(len(table.index)))
    ax.set_yticklabels([f"{w:.2%}" for w in table.index])
    ax.set_xlabel("Terminal growth rate")
    ax.set_ylabel("WACC")
    # Escape '$' so Matplotlib doesn't treat the pair as math-mode (italics).
    ax.set_title("Implied Share Price: WACC × Terminal Growth (Gordon)\n"
                 "Green > \\$135 IPO (undervalued) • Red < \\$135 (overvalued)")

    for i in range(data.shape[0]):
        for j in range(data.shape[1]):
            ax.text(
                j, i, f"${data[i, j]:,.0f}",
                ha="center", va="center", fontsize=9, color="#111827",
            )

    # Outline the base-case cell (closest grid point to base WACC & growth).
    base_w = min(range(len(table.index)), key=lambda i: abs(table.index[i] - A.WACC_BASE))
    base_g = min(
        range(len(table.columns)),
        key=lambda j: abs(table.columns[j] - A.TERMINAL_GROWTH_RATE_BASE),
    )
    ax.add_patch(
        plt.Rectangle((base_g - 0.5, base_w - 0.5), 1, 1, fill=False,
                      edgecolor=COLORS["ipo"], linewidth=2.5)
    )

    cbar = fig.colorbar(mesh, ax=ax, fraction=0.046, pad=0.04)
    cbar.set_label("Implied price ($/share)")
    fig.tight_layout()
    if save:
        _save(fig, "05_sensitivity_heatmap")
    return fig


# ---------------------------------------------------------------------------
# 6. Tornado chart
# ---------------------------------------------------------------------------


def tornado_chart(
    base_assumptions: A.Assumptions | None = None,
    method: str = "gordon",
    save: bool = True,
) -> plt.Figure:
    """Horizontal tornado: price swing from flexing each assumption in isolation."""
    rows = sens.tornado_analysis(base_assumptions, method)
    base_price = rows[0].base_price
    # Plot smallest at top so the largest 'bar' is at the bottom-up tornado tip.
    rows = list(reversed(rows))
    labels = [r.label for r in rows]
    y = np.arange(len(rows))

    fig, ax = plt.subplots(figsize=(11, 6))
    for i, r in enumerate(rows):
        low = min(r.low_price, r.high_price)
        high = max(r.low_price, r.high_price)
        ax.barh(i, high - low, left=low, color=COLORS["secondary"], edgecolor="white", height=0.6)
        ax.annotate(f"${r.low_price:,.0f}", xy=(low, i), xytext=(-4, 0),
                    textcoords="offset points", ha="right", va="center", fontsize=9)
        ax.annotate(f"${r.high_price:,.0f}", xy=(high, i), xytext=(4, 0),
                    textcoords="offset points", ha="left", va="center", fontsize=9)

    ax.axvline(base_price, color=COLORS["ipo"], linestyle="--", linewidth=1.4)
    ax.annotate(f"Base ${base_price:,.0f}", xy=(base_price, len(rows) - 0.4),
                ha="center", fontsize=9, fontweight="bold", color=COLORS["ipo"])
    # Pad the x-axis so the left-most "$low" labels clear the y-axis tick labels.
    all_prices = [base_price] + [r.low_price for r in rows] + [r.high_price for r in rows]
    low_price, high_price = min(all_prices), max(all_prices)
    pad = (high_price - low_price) * 0.15
    ax.set_xlim(low_price - pad, high_price + pad)

    ax.set_yticks(y)
    ax.set_yticklabels(labels)
    ax.set_xlabel("Implied share price")
    ax.xaxis.set_major_formatter(FuncFormatter(_dollars_formatter))
    ax.set_title(f"Tornado — Sensitivity of Implied Price ({method.replace('_', ' ').title()})\n"
                 "Each bar flexes one assumption to its low/high (others at base)")
    fig.tight_layout()
    if save:
        _save(fig, "06_tornado")
    return fig


# ---------------------------------------------------------------------------
# 7. Scenario comparison
# ---------------------------------------------------------------------------


def scenario_comparison(save: bool = True) -> plt.Figure:
    """Grouped bars of Bull/Base/Bear implied price by terminal method vs $135."""
    results = sens.scenario_results()
    scenarios = ["Bear", "Base", "Bull"]
    methods = ["gordon", "exit_multiple", "average"]
    method_labels = {"gordon": "Gordon growth", "exit_multiple": "Exit multiple", "average": "Average"}
    method_colors = {"gordon": COLORS["secondary"], "exit_multiple": COLORS["accent"], "average": COLORS["primary"]}

    x = np.arange(len(scenarios))
    width = 0.26
    fig, ax = plt.subplots(figsize=(11, 6))
    for k, method in enumerate(methods):
        values = [results[s].per_share_by_method[method] for s in scenarios]
        bars = ax.bar(x + (k - 1) * width, values, width, label=method_labels[method],
                      color=method_colors[method], edgecolor="white")
        for bar, value in zip(bars, values):
            ax.annotate(f"${value:,.0f}", xy=(bar.get_x() + bar.get_width() / 2, value),
                        xytext=(0, 3), textcoords="offset points", ha="center", fontsize=9)

    ax.axhline(IPO_PRICE, color=COLORS["ipo"], linestyle="--", linewidth=1.6)
    ax.annotate(f"IPO price ${IPO_PRICE:,.0f}", xy=(len(scenarios) - 0.5, IPO_PRICE),
                xytext=(0, 4), textcoords="offset points", ha="right",
                fontweight="bold", color=COLORS["ipo"])
    ax.set_xticks(x)
    ax.set_xticklabels(scenarios)
    ax.set_ylabel("Implied share price")
    ax.yaxis.set_major_formatter(FuncFormatter(_dollars_formatter))
    ax.set_title("Scenario Analysis — Implied Price by Terminal Method")
    # 'center left' keeps the legend clear of the IPO reference line at the top.
    ax.legend(loc="center left")
    fig.tight_layout()
    if save:
        _save(fig, "07_scenario_comparison")
    return fig


# ---------------------------------------------------------------------------
# 8. Operating margin trajectory
# ---------------------------------------------------------------------------


def margin_trajectory(assumptions: A.Assumptions | None = None, save: bool = True) -> plt.Figure:
    """Line chart of the assumed operating-margin path, with an Amazon-like overlay.

    The overlay is an *illustrative* stylized path showing how a high-growth
    platform (Amazon) climbed from negative to positive operating margins over a
    decade — context for why SpaceX's assumed ramp is plausible.
    """
    assumptions = assumptions or A.base_case()
    from src.utils import interpolate_anchors, projection_years_list

    years = [fin.BASE_YEAR] + projection_years_list(assumptions.first_year, assumptions.projection_years)
    margins = interpolate_anchors(assumptions.operating_margin_anchors, years)
    margin_series = [margins[y] for y in years]

    # Illustrative Amazon-like operating margin ramp, aligned to the same x-axis.
    amazon_like = [-0.06, -0.03, -0.01, 0.01, 0.02, 0.03, 0.037, 0.043, 0.05, 0.058, 0.066]
    amazon_like = amazon_like[: len(years)]

    fig, ax = plt.subplots(figsize=(11, 6))
    ax.plot(years, margin_series, marker="o", color=COLORS["primary"], linewidth=2.4,
            label="SpaceX (assumed)")
    ax.plot(years, amazon_like, marker="s", color=COLORS["neutral"], linewidth=1.8,
            linestyle="--", label="Amazon-like ramp (illustrative)")
    ax.axhline(0, color=COLORS["neutral"], linewidth=1.0)
    ax.fill_between(years, margin_series, 0,
                    where=[m < 0 for m in margin_series], color=COLORS["negative"], alpha=0.08)
    ax.fill_between(years, margin_series, 0,
                    where=[m >= 0 for m in margin_series], color=COLORS["positive"], alpha=0.08)

    ax.yaxis.set_major_formatter(FuncFormatter(lambda v, _p: f"{v:.0%}"))
    ax.set_title("Operating Margin Trajectory: -22.5% → 22% (Base Case)")
    ax.set_xlabel("Year")
    ax.set_ylabel("Operating margin")
    ax.set_xticks(years)
    ax.legend(loc="lower right")
    fig.tight_layout()
    if save:
        _save(fig, "08_margin_trajectory")
    return fig


# ---------------------------------------------------------------------------
# 9. Football field
# ---------------------------------------------------------------------------


def football_field(save: bool = True) -> plt.Figure:
    """Football-field range chart of valuation methods vs the $135 IPO price."""
    data = sens.football_field_data()
    labels = data["Method"].tolist()
    y = np.arange(len(labels))

    fig, ax = plt.subplots(figsize=(11, 6))
    palette = [COLORS["negative"], COLORS["secondary"], COLORS["positive"], COLORS["neutral"]]
    for i, (_, row) in enumerate(data.iterrows()):
        low, high, mid = row["Low"], row["High"], row["Mid"]
        ax.barh(i, high - low, left=low, height=0.5, color=palette[i % len(palette)],
                alpha=0.85, edgecolor="white")
        ax.plot(mid, i, "D", color=COLORS["ipo"], markersize=7)
        # Low label sits *inside* the bar (white) so it never collides with the
        # method labels on the y-axis; high label sits just past the bar end.
        ax.annotate(f"${low:,.0f}", xy=(low, i), xytext=(6, 0), textcoords="offset points",
                    ha="left", va="center", fontsize=9, color="white", fontweight="bold")
        ax.annotate(f"${high:,.0f}", xy=(high, i), xytext=(6, 0), textcoords="offset points",
                    ha="left", va="center", fontsize=9, color="#1F2937")

    ax.axvline(IPO_PRICE, color=COLORS["ipo"], linestyle="--", linewidth=1.8)
    ax.annotate(f"IPO price ${IPO_PRICE:,.0f}", xy=(IPO_PRICE, len(labels) - 0.3),
                xytext=(6, 0), textcoords="offset points", ha="left",
                fontweight="bold", color=COLORS["ipo"])

    ax.set_yticks(y)
    ax.set_yticklabels(labels)
    ax.set_xlabel("Implied share price")
    ax.xaxis.set_major_formatter(FuncFormatter(_dollars_formatter))
    ax.set_title("Football Field — Valuation Range vs $135 IPO Price")
    legend_handles = [
        Line2D([0], [0], marker="D", color="w", markerfacecolor=COLORS["ipo"],
               markersize=8, label="Scenario midpoint"),
    ]
    ax.legend(handles=legend_handles, loc="lower right")
    ax.set_xlim(0, max(IPO_PRICE * 1.15, data["High"].max() * 1.1))
    fig.tight_layout()
    if save:
        _save(fig, "09_football_field")
    return fig


# ---------------------------------------------------------------------------
# Generate everything
# ---------------------------------------------------------------------------


def generate_all(output_dir: Path | None = None) -> Dict[str, Path]:
    """Regenerate every chart and return ``{name: path}`` for the saved PNGs."""
    apply_house_style()
    output_dir = output_dir or OUTPUT_DIR
    builders = [
        ("revenue_by_segment", lambda: revenue_stacked_area(save=False)),
        ("fcf_waterfall", lambda: fcf_waterfall(save=False)),
        ("fcf_over_time", lambda: fcf_over_time(save=False)),
        ("valuation_breakdown", lambda: valuation_breakdown(save=False)),
        ("sensitivity_heatmap", lambda: sensitivity_heatmap(save=False)),
        ("tornado", lambda: tornado_chart(save=False)),
        ("scenario_comparison", lambda: scenario_comparison(save=False)),
        ("margin_trajectory", lambda: margin_trajectory(save=False)),
        ("football_field", lambda: football_field(save=False)),
    ]
    # Stable numeric prefixes so files sort in narrative order.
    prefixes = {
        "revenue_by_segment": "01", "fcf_waterfall": "02", "fcf_over_time": "03",
        "valuation_breakdown": "04", "sensitivity_heatmap": "05", "tornado": "06",
        "scenario_comparison": "07", "margin_trajectory": "08", "football_field": "09",
    }
    paths: Dict[str, Path] = {}
    for name, builder in builders:
        fig = builder()
        paths[name] = _save(fig, f"{prefixes[name]}_{name}", output_dir)
        plt.close(fig)
    return paths


if __name__ == "__main__":
    saved = generate_all()
    for chart_name, chart_path in saved.items():
        print(f"saved {chart_name:24} -> {chart_path}")
