from datetime import datetime, timezone, timedelta
from decimal import Decimal
from types import SimpleNamespace

from app.services.pricing import coupon_discount, coupon_is_valid, money


def coupon(**overrides):
    values = {
        "discount_type": "percent", "discount_value": Decimal("10"),
        "max_discount": Decimal("500"), "is_active": True,
        "starts_at": None, "ends_at": None, "usage_limit": 100,
        "usage_count": 0, "min_booking_amount": Decimal("0"),
    }
    values.update(overrides)
    return SimpleNamespace(**values)


def test_percentage_coupon_respects_max_discount():
    assert coupon_discount(coupon(), Decimal("10000")) == Decimal("500.00")


def test_fixed_coupon_cannot_exceed_subtotal():
    c = coupon(discount_type="fixed", discount_value=Decimal("900"), max_discount=None)
    assert coupon_discount(c, Decimal("400")) == Decimal("400.00")


def test_coupon_expiry_and_usage_limit():
    now = datetime.now(timezone.utc)
    assert coupon_is_valid(coupon(ends_at=now - timedelta(seconds=1)), Decimal("100"), now) == "Coupon has expired"
    assert coupon_is_valid(coupon(usage_count=100), Decimal("100"), now) == "Coupon usage limit has been reached"


def test_money_rounds_to_paise():
    assert money(Decimal("10.555")) == Decimal("10.56")
