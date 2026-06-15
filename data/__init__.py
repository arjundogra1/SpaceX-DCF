"""Data layer for the SpaceX DCF model.

Contains the single source of truth for SpaceX financials
(:mod:`data.spacex_financials`) and all modelling assumptions
(:mod:`data.assumptions`). Modelling code never hardcodes a financial figure;
everything flows from here so the model can be re-pointed at fresh data by
editing only this package.
"""
