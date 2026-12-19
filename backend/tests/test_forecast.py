from datetime import date, timedelta
from decimal import Decimal

from app.models import BillingRecord
from app.services import forecast


def add_billing(db, account_id: int, months: int = 5) -> None:
    start = date.today() - timedelta(days=months * 30)
    for day in range(months * 30):
        usage_date = start + timedelta(days=day)
        amount = Decimal("300.00") + Decimal(day) * Decimal("2.50")
        db.add(
            BillingRecord(
                account_id=account_id,
                usage_date=usage_date,
                service="Amazon Elastic Compute Cloud - Compute",
                amount=amount,
                usage_units=0.0,
                synthetic=True,
            )
        )
    db.commit()


def test_forecast_returns_horizon_points(db, account):
    add_billing(db, account.id)
    result = forecast.forecast_account(db, account.id, horizon=12)
    assert len(result["forecast"]) == 12
    assert result["annual_total"] > 0
    assert result["monthly_average"] > 0
    assert result["trend"] in {"rising", "falling", "flat"}
    assert 0.0 <= result["r2"] <= 1.0
    for point in result["forecast"]:
        assert point["lower"] <= point["forecast"] <= point["upper"]


def test_least_squares_fallback_fits_a_line():
    slope, intercept = forecast.least_squares([(0, 10.0), (1, 20.0), (2, 30.0)])
    assert round(slope) == 10
    assert round(intercept) == 10


def test_forecast_without_billing_is_empty(db, account):
    db.query(BillingRecord).delete()
    db.commit()
    result = forecast.forecast_account(db, account.id)
    assert result["forecast"] == []
    assert result["annual_total"] == 0.0
