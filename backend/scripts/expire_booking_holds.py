from datetime import datetime, timezone
from sqlalchemy import select
from app.core.database import SessionLocal
from app.models import Reservation, ReservationRoom, Coupon

def expire_booking_holds() -> int:
    now = datetime.now(timezone.utc)
    count = 0
    with SessionLocal() as db:
        rows = db.scalars(select(Reservation).where(
            Reservation.status=="pending_payment",
            Reservation.payment_method=="online",
            Reservation.hold_expires_at.is_not(None),
            Reservation.hold_expires_at<=now,
        ).with_for_update(skip_locked=True)).all()
        for reservation in rows:
            reservation.status = "cancelled"
            if reservation.coupon_code:
                coupon = db.scalar(select(Coupon).where(Coupon.hotel_id == reservation.hotel_id, Coupon.code == reservation.coupon_code).with_for_update())
                if coupon and coupon.usage_count > 0:
                    coupon.usage_count -= 1
            allocations = db.scalars(select(ReservationRoom).where(
                ReservationRoom.hotel_id==reservation.hotel_id,
                ReservationRoom.reservation_id==reservation.id,
                ReservationRoom.allocation_status=="held")).all()
            for allocation in allocations:
                allocation.allocation_status = "released"
            count += 1
        db.commit()
    return count

if __name__ == "__main__":
    print(f"Expired and released {expire_booking_holds()} booking hold(s).")
