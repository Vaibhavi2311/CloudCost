"""Monthly cost forecasting.

Uses scikit-learn linear regression when it is installed, otherwise a small
least-squares fallback. The model is deliberately simple and testable: trend plus
a confidence band from residual spread.
"""

from __future__ import annotations

import math
from calendar import monthrange
from datetime import date
from typing import Any

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.models import BillingRecord


def _month_index(month: str) -> int:
    year, month_part = month.split("-")
    return int(year) * 12 + int(month_part)


def _month_name(index: int) -> str:
    year, month = divmod(index, 12)
    month = month or 12
    if month == 12:
        year -= 1
    return f"{year:04d}-{month:02d}"


def least_squares(points: list[tuple[float, float]]) -> tuple[float, float]:
    n = len(points)
    if n == 0:
        return 0.0, 0.0
    if n == 1:
        return 0.0, points[0][1]
    mean_x = sum(x for x, _ in points) / n
    mean_y = sum(y for _, y in points) / n
    denom = sum((x - mean_x) ** 2 for x, _ in points)
    if denom == 0:
        return 0.0, mean_y
    slope = sum((x - mean_x) * (y - mean_y) for x, y in points) / denom
    intercept = mean_y - slope * mean_x
    return slope, intercept


def fit(points: list[tuple[float, float]]) -> tuple[float, float]:
    try:
        from sklearn.linear_model import LinearRegression  # type: ignore

        model = LinearRegression()
        model.fit([[x] for x, _ in points], [y for _, y in points])
        return float(model.coef_[0]), float(model.intercept_)
    except Exception:  # pragma: no cover - only when sklearn is missing
        return least_squares(points)


def forecast_account(db: Session, account_id: int, horizon: int = 12) -> dict[str, Any]:
    rows = db.execute(
        select(BillingRecord.usage_date, BillingRecord.amount).where(BillingRecord.account_id == account_id)
    ).all()
    totals: dict[str, float] = {}
    for usage_date, amount in rows:
        key = usage_date.strftime("%Y-%m")
        totals[key] = totals.get(key, 0.0) + float(amount or 0)
    months = sorted(totals)

    if not months:
        return {"history": [], "forecast": [], "annual_total": 0.0, "monthly_average": 0.0, "trend": "flat", "r2": 0.0, "model": "none"}

    base_index = _month_index(months[0])
    # A partial current month pulls the trend down. Scale it to a full-month run
    # rate before fitting; the history list keeps the real collected amounts.
    fit_totals = dict(totals)
    today = date.today()
    current = today.strftime("%Y-%m")
    if months[-1] == current and today.day < 28:
        days_in_month = monthrange(today.year, today.month)[1]
        fit_totals[current] = totals[current] * days_in_month / max(today.day, 1)
    points = [(_month_index(m) - base_index, fit_totals[m]) for m in months]
    slope, intercept = fit(points)
    fitted = [slope * x + intercept for x, _ in points]
    mean_y = sum(y for _, y in points) / len(points)
    ss_tot = sum((y - mean_y) ** 2 for _, y in points)
    ss_res = sum((y - f) ** 2 for (_, y), f in zip(points, fitted))
    r2 = 1 - ss_res / ss_tot if ss_tot > 0 else 0.0
    residual = math.sqrt(sum((y - f) ** 2 for (_, y), f in zip(points, fitted)) / max(1, len(points)))

    # Extrapolating a raw linear slope for a year overstates growth. Cap the
    # monthly slope at 3% of recent spend and damp it over the horizon.
    recent_level = sum(fit_totals[m] for m in months[-3:]) / min(3, len(months))
    max_slope = recent_level * 0.03
    slope = max(-max_slope, min(max_slope, slope))
    damping = 0.72
    level = fit_totals[months[-1]]
    last_index = _month_index(months[-1])
    forecast = []
    growth = 0.0
    for step in range(1, horizon + 1):
        growth += slope * (damping ** (step - 1))
        value = max(0.0, level + growth)
        band = max(residual, value * 0.06)
        forecast.append(
            {
                "month": _month_name(last_index + step),
                "forecast": round(value, 2),
                "lower": round(max(0.0, value - band), 2),
                "upper": round(value + band, 2),
            }
        )

    annual = sum(item["forecast"] for item in forecast)
    trend = "rising" if slope > 5 else "falling" if slope < -5 else "flat"
    return {
        "history": [{"month": m, "amount": round(totals[m], 2)} for m in months],
        "forecast": forecast,
        "annual_total": round(annual, 2),
        "monthly_average": round(sum(item["forecast"] for item in forecast) / horizon, 2),
        "trend": trend,
        "slope_per_month": round(slope, 2),
        "r2": round(max(0.0, r2), 3),
        "model": "sklearn.linear_model.LinearRegression"
        if _sklearn_available()
        else "least_squares",
        "horizon_months": horizon,
        "generated_on": str(date.today()),
    }


def _sklearn_available() -> bool:
    try:
        import sklearn  # noqa: F401

        return True
    except ImportError:  # pragma: no cover
        return False
