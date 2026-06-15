"""Core valuation engine for the SpaceX DCF model.

Modules
-------
- :mod:`src.revenue_projections` — segment-by-segment revenue forecasting.
- :mod:`src.wacc` — weighted average cost of capital (CAPM + cost of debt).
- :mod:`src.dcf_model` — the DCF engine (FCF build, terminal value, equity bridge).
- :mod:`src.sensitivity` — data tables, tornado and scenario analysis.
- :mod:`src.visualizations` — all charts, saved to ``outputs/``.
- :mod:`src.utils` — formatting and interpolation helpers.
"""
