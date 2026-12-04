from fastapi import APIRouter, Depends
from sqlalchemy import select, func
from sqlalchemy.orm import Session

from app.api.deps import get_current_membership
from app.core.database import get_db
from app.models import Guest, Reservation, HotelMembership

router = APIRouter(prefix="/guests", tags=["Guest management"])


@router.get("")
def list_guests(
    search: str | None = None,
    membership: HotelMembership = Depends(get_current_membership),
    db: Session = Depends(get_db),
):
    query = select(Guest).where(Guest.hotel_id == membership.hotel_id)
    if search:
        term = f"%{search.strip()}%"
        query = query.where(
            Guest.name.ilike(term) | Guest.phone.ilike(term) | Guest.email.ilike(term)
        )
    guests = db.scalars(query.order_by(Guest.created_at.desc()).limit(500)).all()
    result = []
    for guest in guests:
        booking_count = db.scalar(
            select(func.count(Reservation.id)).where(
                Reservation.hotel_id == membership.hotel_id,
                Reservation.guest_id == guest.id,
            )
        ) or 0
        result.append({
            "id": str(guest.id),
            "name": guest.name,
            "email": guest.email,
            "phone": guest.phone,
            "whatsapp_opt_in": guest.whatsapp_opt_in,
            "created_at": guest.created_at,
            "booking_count": booking_count,
        })
    return result
