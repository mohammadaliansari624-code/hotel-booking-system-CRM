from datetime import datetime
from decimal import Decimal

from fastapi import APIRouter, Depends
from sqlalchemy import select, func, distinct
from sqlalchemy.orm import Session
from zoneinfo import ZoneInfo

from app.api.deps import get_current_membership
from app.core.database import get_db
from app.models import HotelMembership, Room, Reservation, ReservationRoom, Payment, Guest, Hotel

router = APIRouter(prefix="/reports", tags=["Hotel reports"])


@router.get("/summary")
def summary(
    membership: HotelMembership = Depends(get_current_membership),
    db: Session = Depends(get_db),
):
    hotel_id = membership.hotel_id
    hotel = db.get(Hotel, hotel_id)
    today = datetime.now(ZoneInfo(hotel.timezone if hotel else 'Asia/Kolkata')).date()
    total_rooms = db.scalar(
        select(func.count(Room.id)).where(
            Room.hotel_id == hotel_id, Room.status == "available",
            Room.cleaning_status.in_(["clean", "inspected"]),
        )
    ) or 0
    occupied_rooms = db.scalar(
        select(func.count(distinct(ReservationRoom.room_id)))
        .join(Reservation, Reservation.id == ReservationRoom.reservation_id)
        .where(
            ReservationRoom.hotel_id == hotel_id,
            ReservationRoom.check_in <= today,
            ReservationRoom.check_out > today,
            ReservationRoom.allocation_status.in_(["confirmed", "checked_in"]),
            Reservation.status.in_(["confirmed", "checked_in"]),
        )
    ) or 0
    total_bookings = db.scalar(
        select(func.count(Reservation.id)).where(Reservation.hotel_id == hotel_id)
    ) or 0
    active_bookings = db.scalar(
        select(func.count(Reservation.id)).where(
            Reservation.hotel_id == hotel_id,
            Reservation.status.in_(["confirmed", "checked_in"]),
        )
    ) or 0
    revenue = db.scalar(
        select(func.coalesce(func.sum(Payment.amount - Payment.refunded_amount), 0)).where(
            Payment.hotel_id == hotel_id, Payment.status == "success"
        )
    ) or Decimal("0")
    pending = db.scalar(
        select(func.coalesce(func.sum(Payment.amount), 0)).where(
            Payment.hotel_id == hotel_id, Payment.status == "pending"
        )
    ) or Decimal("0")
    guests = db.scalar(
        select(func.count(Guest.id)).where(Guest.hotel_id == hotel_id)
    ) or 0
    return {
        "total_rooms": total_rooms,
        "occupied_rooms": occupied_rooms,
        "occupancy_rate": round((occupied_rooms / total_rooms) * 100, 1) if total_rooms else 0,
        "total_bookings": total_bookings,
        "active_bookings": active_bookings,
        "revenue_collected": float(revenue),
        "pending_payments": float(pending),
        "total_guests": guests,
    }
