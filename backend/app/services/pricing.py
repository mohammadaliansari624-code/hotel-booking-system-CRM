from datetime import datetime
from decimal import Decimal, ROUND_HALF_UP

CENT = Decimal("0.01")


def money(value: Decimal) -> Decimal:
    return Decimal(value).quantize(CENT, rounding=ROUND_HALF_UP)


def coupon_discount(coupon, subtotal: Decimal) -> Decimal:
    if coupon.discount_type == "percent":
        amount = subtotal * coupon.discount_value / Decimal("100")
    else:
        amount = coupon.discount_value
    if coupon.max_discount is not None:
        amount = min(amount, coupon.max_discount)
    return min(money(amount), subtotal)


def coupon_is_valid(coupon, subtotal: Decimal, now: datetime) -> str | None:
    if not coupon.is_active:
        return "Coupon is inactive"
    if coupon.starts_at and coupon.starts_at > now:
        return "Coupon is not active yet"
    if coupon.ends_at and coupon.ends_at < now:
        return "Coupon has expired"
    if coupon.usage_limit is not None and coupon.usage_count >= coupon.usage_limit:
        return "Coupon usage limit has been reached"
    if subtotal < coupon.min_booking_amount:
        return f"Minimum booking amount is INR {coupon.min_booking_amount}"
    return None
