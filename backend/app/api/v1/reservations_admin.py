from uuid import UUID
from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy import select
from sqlalchemy.orm import Session, joinedload

from app.core.database import get_db
from app.api.deps import get_current_membership, require_roles
from app.models import HotelMembership, Reservation, ReservationRoom, Room, Guest, AuditLog, Payment, HousekeepingTask, Coupon, NotificationOutbox

router = APIRouter(prefix="/reservations", tags=["Hotel reservations"])


@router.get("")
def list_reservations(
    status: str | None = None,
    membership: HotelMembership = Depends(get_current_membership),
    db: Session = Depends(get_db),
):
    query = select(Reservation).where(Reservation.hotel_id == membership.hotel_id)
    if status:
        query = query.where(Reservation.status == status)
    rows = db.scalars(query.order_by(Reservation.created_at.desc()).limit(250)).all()
    output = []
    for item in rows:
        guest = db.get(Guest, item.guest_id)
        allocation = db.scalar(select(ReservationRoom).where(
            ReservationRoom.hotel_id == membership.hotel_id,
            ReservationRoom.reservation_id == item.id,
        ))
        room = db.get(Room, allocation.room_id) if allocation else None
        payment = db.scalar(select(Payment).where(
            Payment.hotel_id == membership.hotel_id,
            Payment.reservation_id == item.id,
        ).order_by(Payment.created_at.desc()))
        output.append({
            "id": str(item.id),
            "booking_reference": item.booking_reference,
            "guest_name": guest.name if guest else None,
            "guest_phone": guest.phone if guest else None,
            "check_in": item.check_in,
            "check_out": item.check_out,
            "status": item.status,
            "total_amount": item.total_amount,
            "room_number": room.room_number if room else None,
            "payment_status": payment.status if payment else "not_found",
            "payment_id": str(payment.id) if payment else None,
        })
    return output


@router.post("/{reservation_id}/cancel")
def cancel_reservation(
    reservation_id: UUID,
    membership: HotelMembership = Depends(require_roles("owner", "admin", "manager")),
    db: Session = Depends(get_db),
):
    item = db.scalar(select(Reservation).where(
        Reservation.id == reservation_id,
        Reservation.hotel_id == membership.hotel_id,
    ))
    if not item:
        raise HTTPException(404, "Reservation not found")
    if item.status in {"cancelled", "checked_out", "no_show"}:
        raise HTTPException(409, "Reservation cannot be cancelled in its current state")
    item.status = "cancelled"
    if item.coupon_code:
        coupon = db.scalar(select(Coupon).where(Coupon.hotel_id == membership.hotel_id, Coupon.code == item.coupon_code).with_for_update())
        if coupon and coupon.usage_count > 0:
            coupon.usage_count -= 1
    payment = db.scalar(select(Payment).where(
        Payment.hotel_id == membership.hotel_id,
        Payment.reservation_id == item.id,
    ).order_by(Payment.created_at.desc()))
    refund_required = bool(payment and payment.status == "success" and payment.refunded_amount < payment.amount)
    db.add(AuditLog(
        hotel_id=membership.hotel_id, actor_user_id=membership.user_id,
        action="reservation.cancelled", entity_type="reservation", entity_id=str(item.id),
        details="refund_required" if refund_required else None,
    ))
    allocations = db.scalars(select(ReservationRoom).where(
        ReservationRoom.hotel_id == membership.hotel_id,
        ReservationRoom.reservation_id == item.id,
    )).all()
    for allocation in allocations:
        allocation.allocation_status = "released"
    guest = db.get(Guest, item.guest_id)
    if guest:
        body = f"Your reservation {item.booking_reference} has been cancelled by the hotel."
        if guest.email:
            db.add(NotificationOutbox(hotel_id=membership.hotel_id, event_type="booking.cancelled", channel="email", recipient=guest.email, payload={"subject": f"Booking {item.booking_reference} cancelled", "body": body}))
        if guest.whatsapp_opt_in and guest.phone:
            db.add(NotificationOutbox(hotel_id=membership.hotel_id, event_type="booking.cancelled", channel="whatsapp", recipient=guest.phone, payload={"body": body, "event": {"guest_name": guest.name, "booking_reference": item.booking_reference}}))
    db.commit()
    return {
        "status": "cancelled",
        "booking_reference": item.booking_reference,
        "refund_required": refund_required,
        "payment_id": str(payment.id) if payment else None,
    }


@router.post("/{reservation_id}/check-in")
def check_in_reservation(
    reservation_id: UUID,
    membership: HotelMembership = Depends(require_roles("owner", "admin", "manager", "staff")),
    db: Session = Depends(get_db),
):
    item = db.scalar(select(Reservation).where(
        Reservation.id == reservation_id, Reservation.hotel_id == membership.hotel_id
    ).with_for_update())
    if not item:
        raise HTTPException(404, "Reservation not found")
    if item.status != "confirmed":
        raise HTTPException(409, "Only confirmed reservations can be checked in")
    item.status = "checked_in"
    allocations = db.scalars(select(ReservationRoom).where(
        ReservationRoom.hotel_id == membership.hotel_id,
        ReservationRoom.reservation_id == item.id,
        ReservationRoom.allocation_status == "confirmed",
    )).all()
    for allocation in allocations:
        allocation.allocation_status = "checked_in"
    db.add(AuditLog(hotel_id=membership.hotel_id, actor_user_id=membership.user_id,
                    action="reservation.check_in", entity_type="reservation", entity_id=str(item.id)))
    db.commit()
    return {"status": item.status}


@router.post("/{reservation_id}/check-out")
def check_out_reservation(
    reservation_id: UUID,
    membership: HotelMembership = Depends(require_roles("owner", "admin", "manager", "staff")),
    db: Session = Depends(get_db),
):
    item = db.scalar(select(Reservation).where(
        Reservation.id == reservation_id, Reservation.hotel_id == membership.hotel_id
    ).with_for_update())
    if not item:
        raise HTTPException(404, "Reservation not found")
    if item.status != "checked_in":
        raise HTTPException(409, "Only checked-in reservations can be checked out")
    item.status = "checked_out"
    allocations = db.scalars(select(ReservationRoom).where(
        ReservationRoom.hotel_id == membership.hotel_id,
        ReservationRoom.reservation_id == item.id,
        ReservationRoom.allocation_status == "checked_in",
    )).all()
    for allocation in allocations:
        allocation.allocation_status = "released"
        room = db.scalar(select(Room).where(Room.id == allocation.room_id, Room.hotel_id == membership.hotel_id))
        if room:
            room.cleaning_status = "dirty"
            db.add(HousekeepingTask(
                hotel_id=membership.hotel_id,
                room_id=room.id,
                title=f"Clean room {room.room_number} after checkout",
                description=f"Created automatically after reservation {item.booking_reference} checked out.",
                priority="normal",
                status="pending",
            ))
    db.add(AuditLog(hotel_id=membership.hotel_id, actor_user_id=membership.user_id,
                    action="reservation.check_out", entity_type="reservation", entity_id=str(item.id)))
    db.commit()
    return {"status": item.status}


@router.post("/{reservation_id}/no-show")
def mark_no_show(
    reservation_id: UUID,
    membership: HotelMembership = Depends(require_roles("owner", "admin", "manager")),
    db: Session = Depends(get_db),
):
    item = db.scalar(select(Reservation).where(
        Reservation.id == reservation_id, Reservation.hotel_id == membership.hotel_id
    ).with_for_update())
    if not item:
        raise HTTPException(404, "Reservation not found")
    if item.status != "confirmed":
        raise HTTPException(409, "Only confirmed reservations can be marked no-show")
    item.status = "no_show"
    allocations = db.scalars(select(ReservationRoom).where(
        ReservationRoom.hotel_id == membership.hotel_id,
        ReservationRoom.reservation_id == item.id,
    )).all()
    for allocation in allocations:
        allocation.allocation_status = "released"
    db.add(AuditLog(hotel_id=membership.hotel_id, actor_user_id=membership.user_id,
                    action="reservation.no_show", entity_type="reservation", entity_id=str(item.id)))
    db.commit()
    return {"status": item.status}
