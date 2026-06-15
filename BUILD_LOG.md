# Build Log — SpaceX DCF Valuation Project

> A complete, honest record of how this project was built: the process, the
> discoveries, the design decisions, and every wall we ran into (and how we got
> past it). Written so a future reader — or future me — can understand not just
> *what* the code does but *why* it is the way it is.
>
> **Build session:** June 15, 2026 · **Platform:** Windows 11, Python 3.10.11
> **Final verdict produced by the model:** SpaceX at $135 (~$1.77T) is
> **significantly overvalued** on fundamentals (base-case fair value ≈ $11–$47/share).

---

## 0. TL;DR

- Built the full project (data layer → model → sensitivity → charts → notebook →
  Streamlit app → docs) exactly per the master prompt, in dependency order.
- **Biggest discovery:** a faithful implementation of the prompt's *own*
  assumptions produces a base-case DCF value of **~$11 (Gordon) to ~$47 (exit
  multiple)** — far below the $135 IPO price, and below the "$50–300 sanity range"
  the prompt expected. We hand-verified this is **not a bug**: it's the
  mathematically correct consequence of a ~95× price/sales IPO, heavy CapEx, and
  13.1B shares. We chose to **keep the honest finding**.
- Hit and cleared ~10 technical walls (environment, a Streamlit/altair version
  clash, matplotlib quirks, chart polish, notebook tooling).
- Everything is verified: notebook executes 18/18 cells with 0 errors; Streamlit
  app passes Streamlit's `AppTest`; all 9 charts render; all modules self-check.

---

## 1. Objective

Answer one question with a from-scratch DCF: **is the $1.77T / $135-per-share
SpaceX IPO fairly valued?** Deliver it as a clean, modular, portfolio-grade repo
(data layer, model, sensitivity, 9 charts, a teaching notebook, a Streamlit
dashboard, and docs) that someone could clone, run, and learn from.

---

## 2. Build process (chronological)

### Phase 1 — Environment & recon
- Confirmed Python 3.10.11. Found the working dir was **not** a git repo and
  contained only the master prompt.
- Decided to build **directly in the working directory** as the repo root (rather
  than nest a `spacex-dcf-valuation/` folder inside it) — the natural reading.
- Checked packages: `numpy`, `pandas`, `matplotlib`, `plotly`, `seaborn` present;
  `openpyxl`, `streamlit`, and notebook tooling missing. Kicked off installs.

### Phase 2 — Data layer (`data/`)
- `spacex_financials.py`: every figure from the brief as typed dataclasses/dicts
  with source comments, plus derived helpers (CAGR, price/sales). One source of
  truth; nothing financial is hardcoded downstream.
- `assumptions.py`: every assumption with `LOW/BASE/HIGH` variants, an
  `Assumptions` dataclass, and `base_case()/bull_case()/bear_case()` bundles.
- **First discovery, immediately:** the self-check printed **price/sales = 94.7×**.
  That single number foreshadowed the entire conclusion (Tesla trades ~16×).

### Phase 3 — Core engine (`src/`)
- `utils.py` — formatting + anchor interpolation + phase-growth expansion.
- `wacc.py` — CAPM cost of equity + after-tax cost of debt, weighted by market
  values. Result: **WACC ≈ 11.42%** (right in the brief's 11.3–11.5% range). ✅
- `revenue_projections.py` — segment-by-segment, three-phase growth. 2035 total
  ≈ $180B. Added clearly-labelled *estimated* historical segment splits for
  2021–2024 (the S-1 only discloses a 2025 split) so the signature chart can span
  2021–2035 without misrepresenting reported data.
- `dcf_model.py` — the heart: full Revenue→FCF waterfall with an **NOL
  carry-forward**, both terminal-value methods (Gordon + exit multiple) + their
  average, and the equity bridge.

### Phase 4 — Sensitivity (`src/sensitivity.py`)
- Two-variable WACC × terminal-growth data table, a tornado (with "meta" overrides
  that reshape several fields coherently for a one-variable flex), Bull/Base/Bear
  scenarios, a comparables cross-check, and football-field data.

### Phase 5 — Visualizations (`src/visualizations.py`)
- A consistent "house style" (NASA-blue palette, clean white theme) and all 9
  charts, saved as 200-DPI PNGs to `outputs/`. Visually inspected each one.

### Phase 6 — Notebook (`notebooks/spacex_dcf_analysis.ipynb`)
- Assembled programmatically with `nbformat` (a temporary builder script, deleted
  afterward), then **executed with `nbconvert`** so every cell is guaranteed to run
  and outputs/charts are embedded. 36 cells, teaching-style narrative.

### Phase 7 — Streamlit app (`app/streamlit_app.py`)
- Sidebar controls + Bull/Base/Bear preset, four tabs, live recompute. Verified
  with Streamlit's `AppTest` harness (no browser needed).

### Phase 8 — Docs & config
- `README.md`, `requirements.txt` (pinned to tested versions), `.gitignore`,
  `LICENSE` (MIT + educational disclaimer), and this build log.

---

## 3. What we discovered (the analysis)

1. **The IPO is priced at ~95× sales** — about 6× richer than Tesla. The valuation
   question was effectively answered before the DCF even ran; the model just
   quantified *how much* optimism is embedded.
2. **The base-case DCF is dramatically below the IPO price:**

   | Scenario | Gordon | Exit multiple | Average |
   |---|--:|--:|--:|
   | Bull | $27.31 | $110.73 | $69.02 |
   | Base | $10.54 | $46.85 | $28.70 |
   | Bear | $2.47 | $17.31 | $9.89 |

   **The $135 IPO price sits above every scenario and every comparable** — even the
   bull case (exit multiple) tops out ~$111.
3. **The PV of the entire 10-year forecast is *negative* (−$15.9B).** SpaceX burns
   cash until ~2031, so **terminal value is >100% of enterprise value** — the whole
   thing is a bet on the 2030s.
4. **CapEx intensity and operating margin are the dominant swing factors** (per the
   tornado) — i.e. the bull thesis is specifically a bet on Starship reusability
   cutting cost and Starlink's operating leverage.
5. **The two terminal methods disagree by ~4×** (Gordon $11 vs exit multiple $47),
   which is itself informative: near-term FCF is weak because reinvestment eats the
   EBITDA that the exit multiple values directly.

---

## 4. Walls we ran into (and how we cleared them)

### Wall #1 — The Bash tool is Git Bash, not PowerShell
The first `Get-ChildItem ...` command failed with `command not found`. The Bash
tool runs POSIX/Git-Bash on this machine. **Fix:** used POSIX commands (`ls`, `for`
loops) for shell work thereafter.

### Wall #2 — Missing packages
`openpyxl`, `streamlit`, and notebook tooling (`nbformat/nbconvert/ipykernel`)
weren't installed. **Fix:** `pip install` them. Built the data/code layers in
parallel while installs ran in the background.

### Wall #3 — Streamlit ↔ altair version clash (the gnarly one)
After install, `import streamlit` crashed with
`ModuleNotFoundError: No module named 'altair.vegalite.v4'`. Pip had resolved an
**old streamlit (1.17.0)** that expects altair v4, but the environment had
**altair 5.3.0** (which removed the v4 API). **Fix:** upgraded to
`streamlit>=1.30,<1.40` → landed on **1.39.1**, which supports altair 5 *and* still
works with the existing `pandas 1.5.3` / `numpy 1.24.1` (so we didn't have to
disturb the rest of the stack). Re-verified `import streamlit` cleanly.

### Wall #4 — Pre-existing protobuf conflict (benign)
pip warned that `tensorflow/tensorboard` (already on the machine, unrelated to this
project) want `protobuf<4` but `protobuf 5.29.6` is installed. **Decision:** left it
alone — it doesn't affect any package this project uses. Noted, not "fixed."

### Wall #5 — The valuation didn't match the brief's expected range ⭐
The master prompt's note #6 said the result "should be in the broad range of
$50–$300" and that ~$5 means "something is wrong." Our base case came out at
**$10.54 (Gordon)**. This was the most important wall — was it a bug?
**Investigation:** hand-derived the chain independently — PV of explicit FCFs
≈ −$15.9B, Gordon TV PV ≈ $75B → EV ≈ $59B → equity ≈ $138B → ÷13.1B shares ≈
$10.5. It **matched the code exactly.** Root cause is **structural, not a bug**:
- ~95× price/sales starting point,
- CapEx at 45%→15% of revenue keeps FCF negative until ~2031,
- terminal-year FCF (~$18B) can't support $1.77T (you'd need ~$150B+),
- 13.1B shares spread equity value thin.

**Decision:** do **not** rig the assumptions to hit the expected range — that would
defeat the purpose of a valuation. Kept the honest "overvalued" finding (the user
confirmed this choice), and documented *why* the number is what it is so it can't be
mistaken for an error. A rigorous contrarian call is a stronger portfolio piece than
a manufactured "fairly valued."

### Wall #6 — matplotlib treated `$135` as math-mode
The heatmap title `"... > $135 ... < $135 ..."` rendered as italic gibberish:
matplotlib interprets a pair of `$` as LaTeX math mode. **Fix:** escaped them as
`\$135`. (Single `$` per string, e.g. in axis ticks, renders fine — only *pairs*
trigger it.)

### Wall #7 — Negative currency formatted as `$-107.8B`
Several labels/axes showed `$-107.8B` instead of `-$107.8B`. **Fix:** routed
annotations through a sign-aware `format_billions(...)` helper and made the axis
tick formatters sign-aware.

### Wall #8 — Chart label collisions
On the **tornado** and **football field**, the left/low value labels overlapped the
y-axis category labels; on the **scenario** chart the legend overlapped the IPO
reference line. **Fixes:** padded the tornado x-limits; moved football-field "low"
labels *inside* the bars (white text); moved the scenario legend to `center left`.

### Wall #9 — Notebook builder crashed on a missing import
The `nbformat` builder script referenced `os` without importing it →
`NameError`. **Fix:** added `import os`. (Then it wrote 36 cells cleanly.)

### Wall #10 — `'average'` terminal method could `KeyError`
The Streamlit app and notebook let users pick an "average" terminal method, but
`terminal_values` only had `gordon`/`exit_multiple`, so `terminal_value_pct_of_ev`
would have crashed. **Fix:** added an `"average"` entry to `terminal_values` in
`run_dcf` (mean of the two PVs), so every consumer is safe.

### Minor — notebook double-display
To avoid charts rendering twice under the inline backend, chart cells use
`display(fig); plt.close(fig)` rather than relying on auto-display.

---

## 5. Key design decisions

- **Everything flows from `data/`.** No financial figure is hardcoded in `src/`,
  so re-pointing the model at a new company means editing only the data layer.
- **Both terminal methods, always.** Gordon is the academic primary; the exit
  multiple is the market cross-check; we report both + the average everywhere
  rather than hiding the disagreement.
- **NOL carry-forward starts at zero.** A conservative simplification — it ignores
  SpaceX's *pre-2026* accumulated losses, which would only *reduce* taxes and
  slightly *raise* value. Stated explicitly in the code.
- **Estimated historical segment splits are labelled as estimates.** The reported
  totals are authoritative; the 2021–2024 split is illustrative for the chart only.
- **Honesty over hitting a target number.** See Wall #5.

---

## 6. Verification (final state)

| Check | Result |
|---|---|
| Module self-checks (`python -m ...`) | 6/6 pass |
| Charts generated in `outputs/` | 9/9 PNGs |
| Notebook execution (`nbconvert`) | 18/18 code cells, **0 errors**, 9 charts embedded |
| Streamlit app (`AppTest`) | runs; scenario toggle reproduces $27 / $11 / $2 |
| Base-case headline | WACC 11.42%; Gordon $10.54 / Exit $46.85 / Avg $28.70 |

---

## 7. How to reproduce

```bash
pip install -r requirements.txt
python -m src.dcf_model          # prints the base-case valuation summary
python -m src.sensitivity        # scenario table, tornado, comps, data table
python -m src.visualizations     # regenerates all 9 charts into outputs/
python -m nbconvert --to notebook --execute --inplace \
    notebooks/spacex_dcf_analysis.ipynb
streamlit run app/streamlit_app.py
```

---

## 8. If you want to push the base case toward the IPO price later

(Not done — we kept it honest — but for the record, the levers that would raise the
central estimate, in rough order of impact per the tornado:)
1. Lower **terminal CapEx intensity** (e.g. 15% → 10%) — reusability thesis.
2. Higher **terminal operating margin** (22% → 27%+) — software/Starlink mix.
3. Higher **exit multiple** / use exit-multiple or average as the headline.
4. Faster/longer **hypergrowth** (especially Starlink & Starship).
5. Lower **WACC** (lower beta as execution de-risks).

Each is a *belief* about the future; stacking the optimistic end of all of them is
essentially the bull case (~$69 avg, ~$111 exit) — still shy of $135, which is the
whole point of the finding.
