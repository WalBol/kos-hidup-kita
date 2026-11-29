"""Simple, transparent forecasting for the basic basket series.

Model: log-linear trend fitted by ordinary least squares.

    log(cost_t) = a + g * t + e_t

Forecast h months ahead:  cost = cost_T * exp(g * h)
80% band:                 exp(+/- 1.2816 * sigma * sqrt(1 + h / n))

The same method is used for the 12-month backtest so the page can show how
the model would have performed against actual data.
"""
from __future__ import annotations

import math
from dataclasses import dataclass

import numpy as np

MIN_POINTS = 12
MIN_MONTHLY_GROWTH = -0.005
MAX_MONTHLY_GROWTH = 0.02
Z80 = 1.2816


def add_months(ym: str, k: int) -> str:
    year, month = (int(part) for part in ym[:7].split("-"))
    index = year * 12 + (month - 1) + k
    return f"{index // 12:04d}-{index % 12 + 1:02d}"


def _fit(x: np.ndarray, y: np.ndarray) -> tuple[float, float, float]:
    design = np.vstack([np.ones_like(x), x]).T
    coef, *_ = np.linalg.lstsq(design, y, rcond=None)
    resid = y - design @ coef
    dof = max(1, len(x) - 2)
    sigma = float(math.sqrt(float(np.sum(resid**2)) / dof))
    return float(coef[0]), float(coef[1]), sigma


@dataclass
class Projection:
    months: list[str]
    actual: list[float]
    forecast_months: list[str]
    base: list[float]
    low: list[float]
    high: list[float]
    backtest_months: list[str]
    backtest_actual: list[float]
    backtest_pred: list[float]
    mape: float
    monthly_growth: float
    cagr: float
    sigma: float
    points: int
    table: list[dict]
    anchor: float | None = None
    local_growth: float | None = None


def index_growth(values: list[float]) -> float | None:
    """Monthly log growth of an index series (oldest first)."""
    series = np.array([float(v) for v in values if v], dtype=float)
    if len(series) < 24:
        return None
    x = np.arange(len(series), dtype=float)
    slope, _ = np.polyfit(x, np.log(series), 1)
    return float(slope)


def _blend(g_local: float, anchor: float | None) -> float:
    """Two-thirds CPI-food anchor, one-third local trend (avoids deflation bias)."""
    g = g_local if anchor is None else (2 * anchor + g_local) / 3
    return min(MAX_MONTHLY_GROWTH, max(MIN_MONTHLY_GROWTH, g))


def project(
    rows: list[tuple[str, float]],
    horizon: int = 60,
    holdout: int = 12,
    anchor: float | None = None,
) -> Projection | None:
    """rows: [(YYYY-MM, cost)] sorted ascending."""
    rows = [(str(m)[:7], float(v)) for m, v in rows if v is not None and float(v) > 0]
    if len(rows) < MIN_POINTS:
        return None

    months = [r[0] for r in rows]
    values = np.array([r[1] for r in rows], dtype=float)
    n = len(values)
    x = np.arange(n, dtype=float)
    logy = np.log(values)

    train_n = max(8, n - holdout)
    _, g_bt_local, _ = _fit(x[:train_n], logy[:train_n])
    g_bt = _blend(g_bt_local, anchor)

    backtest_months: list[str] = []
    backtest_actual: list[float] = []
    backtest_pred: list[float] = []
    for h in range(1, n - train_n + 1):
        idx = train_n - 1 + h
        if idx >= n:
            break
        backtest_months.append(months[idx])
        backtest_actual.append(float(values[idx]))
        backtest_pred.append(float(values[train_n - 1] * math.exp(g_bt * h)))

    mape = 0.0
    if backtest_actual:
        mape = sum(
            abs(pred - act) / act for act, pred in zip(backtest_actual, backtest_pred)
        ) / len(backtest_actual)

    _, g_local, sigma = _fit(x, logy)
    g = _blend(g_local, anchor)

    last_month = months[-1]
    last_value = float(values[-1])
    forecast_months, base, low, high = [], [], [], []
    for h in range(1, horizon + 1):
        level = last_value * math.exp(g * h)
        se = sigma * math.sqrt(1 + h / n)
        forecast_months.append(add_months(last_month, h))
        base.append(level)
        low.append(level * math.exp(-Z80 * se))
        high.append(level * math.exp(Z80 * se))

    # Year-end values for the summary table.
    table: list[dict] = []
    by_month = dict(zip(forecast_months, zip(base, low, high)))
    start_year = int(last_month[:4])
    for year in range(start_year, start_year + 6):
        key = f"{year:04d}-12"
        if key in by_month:
            b, lo, hi = by_month[key]
        else:
            b, lo, hi = base[-1], low[-1], high[-1]
        table.append(
            {
                "year": year,
                "base": b,
                "low": lo,
                "high": hi,
                "change": b / last_value - 1,
            }
        )

    return Projection(
        months=months,
        actual=[float(v) for v in values],
        forecast_months=forecast_months,
        base=base,
        low=low,
        high=high,
        backtest_months=backtest_months,
        backtest_actual=backtest_actual,
        backtest_pred=backtest_pred,
        mape=mape,
        monthly_growth=g,
        cagr=math.exp(g * 12) - 1,
        sigma=sigma,
        points=n,
        table=table,
        anchor=anchor,
        local_growth=g_local,
    )
