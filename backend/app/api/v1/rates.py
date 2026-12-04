from datetime import date, timedelta
from decimal import Decimal
from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, Field
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.api.deps import get_current_membership, require_roles
from app.core.database import get_db
from app.models import HotelMembership, RoomRate, RoomType

router = APIRouter(prefix="/rates", tags=["Rate calendar"])


class RateRangeUpdate(BaseModel):
    room_type_id: UUID
    start_date: date
    end_date: date
    nightly_rate: Decimal = Field(gt=0, le=10000000, max_digits=12, decimal_places=2)
    stop_sell: bool = False
    min_stay: int = Field(default=1, ge=1, le=90)


@router.get("")
def list_rates(
    room_type_id: UUID,
    start_date: date,
    end_date: date,
    membership: HotelMembership = Depends(get_current_membership),
    db: Session = Depends(get_db),
):
    if end_date < start_date or (end_date - start_date).days > 366:
        raise HTTPException(422, "Date range must be valid and no longer than 366 days")
    room_type = db.scalar(select(RoomType).where(
        RoomType.id == room_type_id, RoomType.hotel_id == membership.hotel_id
    ))
    if not room_type:
        raise HTTPException(404, "Room category not found")
    rows = db.scalars(select(RoomRate).where(
        RoomRate.hotel_id == membership.hotel_id,
        RoomRate.room_type_id == room_type_id,
        RoomRate.rate_date >= start_date,
        RoomRate.rate_date <= end_date,
    ).order_by(RoomRate.rate_date)).all()
    return [{
        "id": str(row.id), "rate_date": row.rate_date,
        "nightly_rate": row.nightly_rate, "stop_sell": row.stop_sell,
        "min_stay": row.min_stay,
    } for row in rows]


@router.put("/range")
def update_rate_range(
    payload: RateRangeUpdate,
    membership: HotelMembership = Depends(require_roles("owner", "admin", "manager")),
    db: Session = Depends(get_db),
):
    days = (payload.end_date - payload.start_date).days
    if days < 0 or days > 366:
        raise HTTPException(422, "Date range must be valid and no longer than 366 days")
    room_type = db.scalar(select(RoomType).where(
        RoomType.id == payload.room_type_id, RoomType.hotel_id == membership.hotel_id
    ))
    if not room_type:
        raise HTTPException(404, "Room category not found")
    for offset in range(days + 1):
        target_date = payload.start_date + timedelta(days=offset)
        item = db.scalar(select(RoomRate).where(
            RoomRate.hotel_id == membership.hotel_id,
            RoomRate.room_type_id == payload.room_type_id,
            RoomRate.rate_date == target_date,
        ))
        if not item:
            item = RoomRate(
                hotel_id=membership.hotel_id, room_type_id=payload.room_type_id,
                rate_date=target_date, nightly_rate=payload.nightly_rate,
                stop_sell=payload.stop_sell, min_stay=payload.min_stay,
            )
            db.add(item)
        else:
            item.nightly_rate = payload.nightly_rate
            item.stop_sell = payload.stop_sell
            item.min_stay = payload.min_stay
    db.commit()
    return {"updated_days": days + 1}
