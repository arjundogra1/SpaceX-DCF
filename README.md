# SpaceX DCF Valuation: Analyzing the Largest IPO in History

![Python](https://img.shields.io/badge/Python-3.10%2B-blue?logo=python&logoColor=white)
![License](https://img.shields.io/badge/License-MIT-green)
![Streamlit](https://img.shields.io/badge/dashboard-Streamlit-FF4B4B?logo=streamlit&logoColor=white)
![Last updated](https://img.shields.io/badge/updated-June%202026-lightgrey)

A from-scratch **Discounted Cash Flow (DCF)** model that asks one question:

> On **June 12, 2026**, SpaceX (Nasdaq: **SPCX**) IPO'd at **$135/share** — a
> **~$1.77 trillion** valuation, the largest IPO in history. **Based on
> fundamentals, is that a fair price?**

The whole model is modular and documented so you can clone it, change a single
assumption, and watch the valuation update — in a notebook, a script, or an
interactive Streamlit dashboard.

> ⚠️ **Educational project.** The SpaceX IPO is a hypothetical near-future scenario;
> the financials are illustrative (drawn from an illustrative S-1). **Not investment
> advice.**

---

## Table of Contents
- [Key Findings](#key-findings)
- [Overview](#overview)
- [Methodology](#methodology)
- [Project Structure](#project-structure)
- [Quick Start](#quick-start)
- [Interactive Dashboard](#interactive-dashboard)
- [Key Visualizations](#key-visualizations)
- [Assumptions & Data Sources](#assumptions--data-sources)
- [Limitations](#limitations)
- [References](#references)
- [License](#license)

---

## Key Findings

**Our base-case DCF implies a fair value of roughly `$11–$47` per share** (Gordon
growth ≈ $11; exit multiple ≈ $47; average ≈ **$29**), versus the **$135** IPO price.
In other words, at $135 SpaceX appears **significantly overvalued on a pure
fundamentals basis — the price embeds expectations beyond even our bull case.**

| Scenario | Gordon growth | Exit multiple | Average | vs $135 IPO |
|---|--:|--:|--:|---|
| 🐂 **Bull** | $27 | $111 | **$69** | overvalued |
| ⚖️ **Base** | $11 | $47 | **$29** | overvalued |
| 🐻 **Bear** | $2 | $17 | **$10** | overvalued |

Why so far below the IPO price? Three structural reasons the model makes explicit:

1. **~95× price/sales at IPO** ($1.77T on $18.7B revenue) — ~6× richer than Tesla.
2. **SpaceX burns cash until ~2031** — the present value of the entire 10-year
   forecast is *negative*, so **>100% of enterprise value sits in the terminal
   value** (a bet on the 2030s, not the 2020s).
3. **Extreme capital intensity** (CapEx ~45% of revenue today) is the single
   biggest swing factor — the bull case is really a bet on Starship reusability
   slashing cost and Starlink's operating leverage.

This isn't a prediction that the stock will fall — markets pay for scarcity,
narrative, and optionality (Mars, point-to-point transport) that a DCF ignores.
It's a precise statement of **how much optimism the price requires.**

---

## Overview

SpaceX is really **four businesses** with very different growth/risk profiles, so we
forecast each separately rather than applying one blended rate:

| Segment | 2025 revenue | Role |
|---|--:|---|
| **Starlink** (satellite internet) | $11.5B | Cash engine / bull case |
| **Launch** (Falcon 9 / Heavy) | $4.5B | Dominant but mature |
| **Starship** (reusable super-heavy) | $1.2B | High-variance wild card |
| **xAI** (Grok + Colossus compute) | $1.5B | Newest, fastest, most uncertain |

The model projects 10 years (2026–2035), builds free cash flow, discounts at WACC,
adds a terminal value, and bridges to an implied share price — then stress-tests
that answer with sensitivity and scenario analysis.

---

## Methodology

A DCF values a company as **the cash it will generate in the future, discounted into
today's dollars**. Three inputs:

1. **Cash flows** — segment revenue → EBIT → NOPAT → **free cash flow** (with a net
   operating loss carry-forward, so no tax is paid while SpaceX is loss-making).
2. **Discount rate (WACC)** — cost of equity via CAPM (`Rf + β·ERP`) blended with
   after-tax cost of debt. SpaceX is ~99.5% equity, so **WACC ≈ 11.4%**.
3. **Terminal value** — computed **two ways** (Gordon perpetuity growth *and*
   EV/EBITDA exit multiple) and compared.

```
Enterprise value = Σ PV(FCF 2026–2035) + PV(terminal value)
Equity value     = Enterprise value + cash − debt
Implied price    = Equity value ÷ shares outstanding
```

---

## Project Structure

```
spacex-dcf-valuation/
├── README.md                       # You are here
├── BUILD_LOG.md                    # Full build journal: process, findings, walls hit
├── requirements.txt                # Pinned dependencies (tested on Python 3.10)
├── LICENSE                         # MIT
├── .gitignore
│
├── data/
│   ├── spacex_financials.py        # Single source of truth for all financials
│   └── assumptions.py              # Every assumption + LOW/BASE/HIGH + scenarios
│
├── src/
│   ├── revenue_projections.py      # Segment-by-segment revenue forecast
│   ├── wacc.py                     # WACC (CAPM + cost of debt)
│   ├── dcf_model.py                # The DCF engine (FCF, terminal value, bridge)
│   ├── sensitivity.py              # Data table, tornado, scenarios, comps
│   ├── visualizations.py           # All 9 charts -> outputs/
│   └── utils.py                    # Formatting & interpolation helpers
│
├── notebooks/
│   └── spacex_dcf_analysis.ipynb   # Narrated, teaching-style walkthrough
│
├── outputs/                        # Generated charts (.png)
│
└── app/
    └── streamlit_app.py            # Interactive dashboard
```

Want to value a different company? In most cases you only edit **`data/`**.

---

## Quick Start

```bash
git clone https://github.com/<your-username>/spacex-dcf-valuation.git
cd spacex-dcf-valuation
pip install -r requirements.txt

# Run the full valuation from the command line:
python -m src.dcf_model

# Regenerate every chart into outputs/:
python -m src.visualizations

# Open the narrated analysis:
jupyter lab notebooks/spacex_dcf_analysis.ipynb
```

> **Note on imports:** the modules use package imports (`from data import ...`), so
> run them from the project root with `python -m src.<module>` (not
> `python src/<module>.py`).

---

## Interactive Dashboard

```bash
streamlit run app/streamlit_app.py
```

Adjust revenue growth, operating margin, CapEx intensity, WACC, terminal growth and
the exit multiple in the sidebar — or flip the **Bull / Base / Bear** preset — and the
entire model (FCF schedule, terminal value, implied price, charts, sensitivity table)
recomputes in real time.

---

## Key Visualizations

**Revenue by segment, 2021–2035** — the signature chart. Starlink scales from ~60% of
revenue to the clear majority.

![Revenue by segment](outputs/01_revenue_by_segment.png)

**Football field** — the punchline. The $135 IPO price sits to the *right* of every DCF
scenario and every comparable-company range.

![Football field](outputs/09_football_field.png)

**What drives the value** — the present value of the 10-year forecast is *negative*, so
the terminal value is >100% of enterprise value.

![Valuation breakdown](outputs/04_valuation_breakdown.png)

<details>
<summary>More charts (click to expand)</summary>

| | |
|---|---|
| ![FCF over time](outputs/03_fcf_over_time.png) | ![FCF bridge](outputs/02_fcf_waterfall.png) |
| ![Margin trajectory](outputs/08_margin_trajectory.png) | ![Scenarios](outputs/07_scenario_comparison.png) |
| ![Sensitivity heatmap](outputs/05_sensitivity_heatmap.png) | ![Tornado](outputs/06_tornado.png) |

</details>

---

## Assumptions & Data Sources

All assumptions live in [`data/assumptions.py`](data/assumptions.py) with inline
reasoning, each with `LOW` / `BASE` / `HIGH` variants.

| Assumption | Base value | Notes |
|---|--:|---|
| Projection horizon | 10 yrs (2026–2035) | Then a terminal value |
| Starlink growth | 37% → 22% → 12% | By phase (yrs 1–3 / 4–6 / 7–10) |
| Launch growth | 17% → 12% → 6% | Mature segment |
| Starship growth | 65% → 50% → 25% | High variance |
| xAI growth | 70% → 35% → 17% | Newest segment |
| Operating margin | −22.5% → **22%** | Scales into profitability by 2035 |
| CapEx / revenue | 45% → **15%** | Declines as infrastructure matures |
| D&A / revenue | 12% → 8% | Drifts down with the asset base |
| Tax rate | 21% | US federal; NOL carry-forward applied |
| Risk-free rate | 4.3% | ~10-yr US Treasury |
| Equity risk premium | 5.5% | Damodaran (US) |
| Beta (β) | 1.3 | Proxied from comparables (no trading history) |
| **WACC** | **≈ 11.4%** | ~99.5% equity-financed |
| Terminal growth | 3.0% | ≤ long-run GDP growth |
| Exit EV/EBITDA | 30× | 20× / 30× / 40× range |
| Shares outstanding | 13.1B | Post-IPO, all classes |

**Sources:** illustrative SpaceX S-1 (June 2026) figures per the project brief;
equity-risk-premium and beta methodology after **Aswath Damodaran**.

---

## Limitations

- **Garbage in, garbage out** — the output is only as good as the assumptions, and a
  3-day-old public company has *very* uncertain ones.
- **No measured beta** — we proxy it; the discount rate is an estimate.
- **Starship & xAI are nearly unforecastable** and dominate the tails.
- **Optionality is ignored** — Mars, point-to-point Earth transport, a Starlink
  spin-out, mega defense contracts: real value the market pays for that a DCF can't model.
- **Concentration & geopolitical risk** (Musk control, spectrum/regulation, China)
  aren't in the cash flows.
- **A DCF estimates intrinsic value, not the stock price.** Markets can stay above
  intrinsic value for a long time.

---

## References

- Aswath Damodaran — [valuation resources & data](https://pages.stern.nyu.edu/~adamodar/)
  (equity risk premium, beta, terminal value).
- McKinsey & Co., Koller, Goedhart, Wessels — *Valuation: Measuring and Managing the
  Value of Companies*.
- SpaceX Form S-1 (illustrative, June 2026) — per the project brief.

---

## License

[MIT](LICENSE) © 2026 Arjun Dogra. Educational use; not investment advice.
