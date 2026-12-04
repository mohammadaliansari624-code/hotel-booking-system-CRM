from datetime import date, datetime, timedelta, timezone
from decimal import Decimal
from zoneinfo import ZoneInfo, ZoneInfoNotFoundError
from uuid import UUID
import secrets
import string

from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy import select, func, and_, or_
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session, joinedload

from app.core.database import get_db
from app.models import (
    Hotel, RoomType, Room, Guest, Reservation, ReservationRoom, Payment, NotificationOutbox, RoomRate, HotelIntegration, Coupon
)
from app.schemas.booking import AvailabilityOut, PublicBookingCreate, ReservationOut
from app.core.config import settings
from app.services.pricing import coupon_discount, coupon_is_valid, money

router = APIRouter(tags=["Public booking"])


def _reference():
    alphabet = string.ascii_uppercase + string.digits
    return "BF" + "".join(secrets.choice(alphabet) for _ in range(10))


@router.get("/public/hotels/{hotel_slug}/availability", response_model=list[AvailabilityOut])
def check_availability(
    hotel_slug: str,
    check_in: date = Query(...),
    check_out: date = Query(...),
    adults: int = Query(1, ge=1, le=20),
    children: int = Query(0, ge=0, le=20),
    db: Session = Depends(get_db),
):
    if check_out <= check_in:
        raise HTTPException(422, "check_out must be after check_in")
    hotel = db.scalar(select(Hotel).where(
        Hotel.slug == hotel_slug, Hotel.status == "active"
    ))
    if not hotel:
        raise HTTPException(404, "Hotel not found")
    try:
        local_today = datetime.now(ZoneInfo(hotel.timezone)).date()
    except ZoneInfoNotFoundError:
        raise HTTPException(500, "Hotel timezone configuration is invalid")
    if check_in < local_today:
        raise HTTPException(422, "check_in cannot be in the past")

    room_types = db.scalars(select(RoomType).where(
        RoomType.hotel_id == hotel.id,
        RoomType.is_active.is_(True),
        RoomType.max_adults >= adults,
        RoomType.max_children >= children,
    )).all()

    results = []
    nights = (check_out - check_in).days
    for rt in room_types:
        rate_rows = db.scalars(select(RoomRate).where(
            RoomRate.hotel_id == hotel.id,
            RoomRate.room_type_id == rt.id,
            RoomRate.rate_date >= check_in,
            RoomRate.rate_date < check_out,
        )).all()
        rate_by_date = {row.rate_date: row for row in rate_rows}
        daily_rates = []
        stop_sold = False
        min_stay = 1
        for offset in range(nights):
            day = check_in + timedelta(days=offset)
            row = rate_by_date.get(day)
            if row and row.stop_sell:
                stop_sold = True
                break
            if row:
                min_stay = max(min_stay, row.min_stay)
                daily_rates.append(row.nightly_rate)
            else:
                daily_rates.append(rt.base_price)
        if stop_sold or nights < min_stay:
            continue
        average_rate = sum(daily_rates) / Decimal(nights)
        occupied = db.scalar(
            select(func.count(ReservationRoom.id))
            .join(Room, Room.id == ReservationRoom.room_id)
            .join(Reservation, Reservation.id == ReservationRoom.reservation_id)
            .where(
                ReservationRoom.hotel_id == hotel.id,
                Room.room_type_id == rt.id,
                Room.status == "available",
                or_(
                    ReservationRoom.allocation_status.in_(["confirmed", "checked_in"]),
                    and_(
                        ReservationRoom.allocation_status == "held",
                        Reservation.hold_expires_at > datetime.now(timezone.utc),
                    ),
                ),
                ReservationRoom.check_in < check_out,
                ReservationRoom.check_out > check_in,
            )
        ) or 0
        total = db.scalar(select(func.count(Room.id)).where(
            Room.hotel_id == hotel.id,
            Room.room_type_id == rt.id,
            Room.status == "available",
            Room.cleaning_status.in_(["clean", "inspected"]),
        )) or 0
        available = max(total - occupied, 0)
        if available:
            results.append(AvailabilityOut(
                room_type_id=str(rt.id), room_type_name=rt.name,
                description=rt.description, image_url=rt.image_url,
                bed_type=rt.bed_type, room_size_sqft=rt.room_size_sqft,
                amenities=rt.amenities or [],
                available_rooms=available, price_per_night=average_rate,
                max_adults=rt.max_adults, max_children=rt.max_children,
            ))
    return results


@router.post("/public/hotels/{hotel_slug}/reservations", response_model=ReservationOut, status_code=201)
def create_public_reservation(
    hotel_slug: str,
    payload: PublicBookingCreate,
    db: Session = Depends(get_db),
):
    hotel = db.scalar(select(Hotel).where(
        Hotel.slug == hotel_slug, Hotel.status == "active"
    ))
    if not hotel:
        raise HTTPException(404, "Hotel not found")
    try:
        local_today = datetime.now(ZoneInfo(hotel.timezone)).date()
    except ZoneInfoNotFoundError:
        raise HTTPException(500, "Hotel timezone configuration is invalid")
    if payload.check_in < local_today:
        raise HTTPException(422, "check_in cannot be in the past")
    room_type = db.scalar(select(RoomType).where(
        RoomType.id == UUID(payload.room_type_id),
        RoomType.hotel_id == hotel.id,
        RoomType.is_active.is_(True),
    ))
    if not room_type:
        raise HTTPException(404, "Room category not found")
    if payload.adults > room_type.max_adults or payload.children > room_type.max_children:
        raise HTTPException(422, "Guest count exceeds this room category's capacity")

    # Release expired holds inside this booking transaction. The scheduled worker is
    # still required operationally, but a delayed worker must not block new reservations.
    now_utc = datetime.now(timezone.utc)
    expired_reservations = db.scalars(select(Reservation).where(
        Reservation.hotel_id == hotel.id,
        Reservation.status == "pending_payment",
        Reservation.hold_expires_at <= now_utc,
    ).with_for_update(skip_locked=True)).all()
    for expired in expired_reservations:
        expired.status = "cancelled"
        if expired.coupon_code:
            expired_coupon = db.scalar(select(Coupon).where(Coupon.hotel_id == hotel.id, Coupon.code == expired.coupon_code).with_for_update())
            if expired_coupon and expired_coupon.usage_count > 0:
                expired_coupon.usage_count -= 1
        expired_allocations = db.scalars(select(ReservationRoom).where(
            ReservationRoom.hotel_id == hotel.id,
            ReservationRoom.reservation_id == expired.id,
            ReservationRoom.allocation_status == "held",
        )).all()
        for expired_allocation in expired_allocations:
            expired_allocation.allocation_status = "released"

    # Lock one eligible physical room and allocate it within the same transaction.
    occupied_ids = select(ReservationRoom.room_id).join(
        Reservation, Reservation.id == ReservationRoom.reservation_id
    ).where(
        ReservationRoom.hotel_id == hotel.id,
        or_(
            ReservationRoom.allocation_status.in_(["confirmed", "checked_in"]),
            and_(
                ReservationRoom.allocation_status == "held",
                Reservation.hold_expires_at > datetime.now(timezone.utc),
            ),
        ),
        ReservationRoom.check_in < payload.check_out,
        ReservationRoom.check_out > payload.check_in,
    )
    room = db.scalar(
        select(Room)
        .where(
            Room.hotel_id == hotel.id,
            Room.room_type_id == room_type.id,
            Room.status == "available",
            Room.cleaning_status.in_(["clean", "inspected"]),
            Room.id.not_in(occupied_ids),
        )
        .order_by(Room.room_number)
        .with_for_update(skip_locked=True)
        .limit(1)
    )
    if not room:
        raise HTTPException(409, "No room available for these dates")

    nights = (payload.check_out - payload.check_in).days
    rate_rows = db.scalars(select(RoomRate).where(
        RoomRate.hotel_id == hotel.id,
        RoomRate.room_type_id == room_type.id,
        RoomRate.rate_date >= payload.check_in,
        RoomRate.rate_date < payload.check_out,
    )).all()
    rate_by_date = {row.rate_date: row for row in rate_rows}
    daily_rates = []
    min_stay = 1
    for offset in range(nights):
        day = payload.check_in + timedelta(days=offset)
        rate = rate_by_date.get(day)
        if rate and rate.stop_sell:
            raise HTTPException(409, f"Room category is closed for sale on {day}")
        if rate:
            min_stay = max(min_stay, rate.min_stay)
            daily_rates.append(rate.nightly_rate)
        else:
            daily_rates.append(room_type.base_price)
    if nights < min_stay:
        raise HTTPException(409, f"Minimum stay for this date range is {min_stay} nights")
    subtotal = money(sum(daily_rates, Decimal("0.00")))
    coupon = None
    discount = Decimal("0.00")
    if payload.coupon_code:
        coupon = db.scalar(select(Coupon).where(
            Coupon.hotel_id == hotel.id,
            Coupon.code == payload.coupon_code.strip().upper(),
        ).with_for_update())
        if not coupon:
            raise HTTPException(422, "Coupon code is invalid")
        reason = coupon_is_valid(coupon, subtotal, datetime.now(timezone.utc))
        if reason:
            raise HTTPException(422, reason)
        discount = coupon_discount(coupon, subtotal)
    taxable_amount = money(subtotal - discount)
    tax = money(taxable_amount * hotel.gst_rate / Decimal("100"))
    total = money(taxable_amount + tax)

    guest = Guest(
        hotel_id=hotel.id,
        name=payload.guest_name.strip(),
        email=str(payload.guest_email).lower() if payload.guest_email else None,
        phone=payload.guest_phone.strip(),
        whatsapp_opt_in=payload.whatsapp_opt_in,
        whatsapp_opt_in_at=datetime.now(timezone.utc) if payload.whatsapp_opt_in else None,
        marketing_opt_in=payload.marketing_opt_in,
        marketing_opt_in_at=datetime.now(timezone.utc) if payload.marketing_opt_in else None,
    )
    db.add(guest)
    db.flush()

    reservation = Reservation(
        hotel_id=hotel.id,
        guest_id=guest.id,
        booking_reference=_reference(),
        check_in=payload.check_in,
        check_out=payload.check_out,
        adults=payload.adults,
        children=payload.children,
        status="confirmed" if payload.payment_method == "pay_at_hotel" else "pending_payment",
        payment_method=payload.payment_method,
        total_amount=total,
        subtotal_amount=subtotal,
        tax_amount=tax,
        discount_amount=discount,
        coupon_code=coupon.code if coupon else None,
        hold_expires_at=(
            datetime.now(timezone.utc) + timedelta(minutes=settings.BOOKING_HOLD_MINUTES)
            if payload.payment_method == "online" else None
        ),
    )
    db.add(reservation)
    db.flush()

    allocation = ReservationRoom(
        hotel_id=hotel.id,
        reservation_id=reservation.id,
        room_id=room.id,
        check_in=payload.check_in,
        check_out=payload.check_out,
        allocation_status="confirmed" if payload.payment_method == "pay_at_hotel" else "held",
    )
    db.add(allocation)
    if coupon:
        coupon.usage_count += 1
    db.add(Payment(
        hotel_id=hotel.id,
        reservation_id=reservation.id,
        amount=total,
        provider="manual" if payload.payment_method == "pay_at_hotel" else "not_configured",
        status="pending",
    ))
    event_payload = {
        "hotel_id": str(hotel.id), "hotel_name": hotel.name,
        "booking_reference": reservation.booking_reference,
        "guest_name": guest.name, "guest_email": guest.email, "guest_phone": guest.phone,
        "check_in": str(reservation.check_in), "check_out": str(reservation.check_out),
        "status": reservation.status, "subtotal_amount": str(subtotal), "tax_amount": str(tax), "discount_amount": str(discount), "coupon_code": coupon.code if coupon else None, "total_amount": str(reservation.total_amount),
        "room_number": room.room_number,
    }
    body = (
        f"Your reservation {reservation.booking_reference} has been created. "
        f"Stay: {reservation.check_in} to {reservation.check_out}. "
        f"Status: {reservation.status}. Amount: INR {reservation.total_amount}."
    )
    if reservation.status == 'confirmed' and guest.email and settings.SMTP_HOST and settings.SMTP_FROM_EMAIL:
        db.add(NotificationOutbox(
            hotel_id=hotel.id, event_type="booking.created", channel="email",
            recipient=guest.email, payload={"subject": f"Booking {reservation.booking_reference}", "body": body, "event": event_payload},
        ))
    whatsapp_integration = db.scalar(select(HotelIntegration).where(
        HotelIntegration.hotel_id == hotel.id
    ))
    if reservation.status == 'confirmed' and guest.whatsapp_opt_in and guest.phone and whatsapp_integration and whatsapp_integration.whatsapp_access_token_encrypted and whatsapp_integration.whatsapp_phone_number_id and whatsapp_integration.whatsapp_booking_template_name:
        db.add(NotificationOutbox(
            hotel_id=hotel.id, event_type="booking.created", channel="whatsapp",
            recipient=guest.phone, payload={"body": body, "event": event_payload},
        ))
    if settings.N8N_BOOKING_WEBHOOK_URL:
        db.add(NotificationOutbox(
            hotel_id=hotel.id, event_type="booking.created", channel="n8n",
            recipient=None, payload={"event": "booking.created", "data": event_payload},
        ))

    try:
        db.commit()
    except IntegrityError:
        db.rollback()
        raise HTTPException(409, "Room was just booked by another guest. Please search again.")
    db.refresh(reservation)
    return ReservationOut(
        id=str(reservation.id),
        booking_reference=reservation.booking_reference,
        hotel_id=str(hotel.id),
        guest_name=guest.name,
        check_in=reservation.check_in,
        check_out=reservation.check_out,
        adults=reservation.adults,
        children=reservation.children,
        status=reservation.status,
        payment_method=reservation.payment_method,
        total_amount=reservation.total_amount,
        subtotal_amount=reservation.subtotal_amount, tax_amount=reservation.tax_amount,
        discount_amount=reservation.discount_amount, coupon_code=reservation.coupon_code,
        assigned_room_number=room.room_number,
        created_at=reservation.created_at,
    )


@router.get("/public/hotels/{hotel_slug}/reservations/{booking_reference}")
def get_booking_status(
    hotel_slug: str,
    booking_reference: str,
    phone: str = Query(..., min_length=7, max_length=25),
    db: Session = Depends(get_db),
):
    hotel = db.scalar(select(Hotel).where(Hotel.slug == hotel_slug, Hotel.status == "active"))
    if not hotel:
        raise HTTPException(404, "Hotel not found")
    reservation = db.scalar(select(Reservation).where(
        Reservation.hotel_id == hotel.id,
        Reservation.booking_reference == booking_reference,
    ))
    if not reservation:
        raise HTTPException(404, "Booking not found")
    guest = db.get(Guest, reservation.guest_id)
    # Do not expose booking information based on a reference number alone.
    if not guest or guest.phone.strip() != phone.strip():
        raise HTTPException(404, "Booking not found")
    payment = db.scalar(select(Payment).where(Payment.hotel_id == hotel.id, Payment.reservation_id == reservation.id).order_by(Payment.created_at.desc()))
    return {
        "booking_reference": reservation.booking_reference,
        "check_in": reservation.check_in,
        "check_out": reservation.check_out,
        "status": reservation.status,
        "subtotal_amount": reservation.subtotal_amount,
        "tax_amount": reservation.tax_amount,
        "discount_amount": reservation.discount_amount,
        "coupon_code": reservation.coupon_code,
        "total_amount": reservation.total_amount,
        "payment_status": payment.status if payment else "not_found",
        "refund_amount": payment.refunded_amount if payment else Decimal("0.00"),
    }
