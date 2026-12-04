from uuid import UUID
from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy import select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.core.database import get_db
from app.api.deps import get_current_membership, require_roles
from app.models import HotelMembership, RoomType, Room
from app.schemas.inventory import (
    RoomTypeCreate, RoomTypeUpdate, RoomTypeOut,
    RoomCreate, RoomUpdate, RoomOut,
)

router = APIRouter(tags=["Hotel inventory"])


def _room_type_out(item: RoomType):
    return RoomTypeOut(
        id=str(item.id), name=item.name, description=item.description,
        image_url=item.image_url, bed_type=item.bed_type,
        room_size_sqft=item.room_size_sqft, amenities=item.amenities or [],
        max_adults=item.max_adults, max_children=item.max_children,
        base_price=item.base_price, is_active=item.is_active,
    )


def _room_out(item: Room):
    return RoomOut(
        id=str(item.id), room_type_id=str(item.room_type_id),
        room_type_name=item.room_type.name, room_number=item.room_number,
        floor=item.floor, status=item.status, cleaning_status=item.cleaning_status,
    )


@router.post("/room-types", response_model=RoomTypeOut, status_code=201)
def create_room_type(
    payload: RoomTypeCreate,
    membership: HotelMembership = Depends(require_roles("owner", "admin", "manager")),
    db: Session = Depends(get_db),
):
    item = RoomType(hotel_id=membership.hotel_id, **payload.model_dump())
    db.add(item)
    db.commit()
    db.refresh(item)
    return _room_type_out(item)


@router.get("/room-types", response_model=list[RoomTypeOut])
def list_room_types(
    include_inactive: bool = False,
    membership: HotelMembership = Depends(get_current_membership),
    db: Session = Depends(get_db),
):
    query = select(RoomType).where(RoomType.hotel_id == membership.hotel_id)
    if not include_inactive:
        query = query.where(RoomType.is_active.is_(True))
    return [_room_type_out(x) for x in db.scalars(query.order_by(RoomType.name)).all()]


@router.patch("/room-types/{room_type_id}", response_model=RoomTypeOut)
def update_room_type(
    room_type_id: UUID,
    payload: RoomTypeUpdate,
    membership: HotelMembership = Depends(require_roles("owner", "admin", "manager")),
    db: Session = Depends(get_db),
):
    item = db.scalar(select(RoomType).where(
        RoomType.id == room_type_id, RoomType.hotel_id == membership.hotel_id
    ))
    if not item:
        raise HTTPException(404, "Room type not found")
    for key, value in payload.model_dump(exclude_unset=True).items():
        setattr(item, key, value)
    db.commit()
    db.refresh(item)
    return _room_type_out(item)


@router.delete("/room-types/{room_type_id}", status_code=204)
def deactivate_room_type(
    room_type_id: UUID,
    membership: HotelMembership = Depends(require_roles("owner", "admin")),
    db: Session = Depends(get_db),
):
    item = db.scalar(select(RoomType).where(
        RoomType.id == room_type_id, RoomType.hotel_id == membership.hotel_id
    ))
    if not item:
        raise HTTPException(404, "Room type not found")
    item.is_active = False
    db.commit()


@router.post("/rooms", response_model=RoomOut, status_code=201)
def create_room(
    payload: RoomCreate,
    membership: HotelMembership = Depends(require_roles("owner", "admin", "manager")),
    db: Session = Depends(get_db),
):
    room_type_id = UUID(payload.room_type_id)
    room_type = db.scalar(select(RoomType).where(
        RoomType.id == room_type_id,
        RoomType.hotel_id == membership.hotel_id,
        RoomType.is_active.is_(True),
    ))
    if not room_type:
        raise HTTPException(404, "Active room type not found in this hotel")
    item = Room(
        hotel_id=membership.hotel_id,
        room_type_id=room_type.id,
        room_number=payload.room_number.strip(),
        floor=payload.floor,
    )
    db.add(item)
    try:
        db.commit()
    except IntegrityError:
        db.rollback()
        raise HTTPException(409, "Room number already exists in this hotel")
    db.refresh(item)
    return _room_out(item)


@router.get("/rooms", response_model=list[RoomOut])
def list_rooms(
    room_type_id: UUID | None = None,
    room_status: str | None = None,
    membership: HotelMembership = Depends(get_current_membership),
    db: Session = Depends(get_db),
):
    query = select(Room).where(Room.hotel_id == membership.hotel_id)
    if room_type_id:
        query = query.where(Room.room_type_id == room_type_id)
    if room_status:
        if room_status not in {"available", "maintenance", "inactive"}:
            raise HTTPException(422, "Invalid room_status")
        query = query.where(Room.status == room_status)
    items = db.scalars(query.order_by(Room.room_number)).all()
    return [_room_out(x) for x in items]


@router.patch("/rooms/{room_id}", response_model=RoomOut)
def update_room(
    room_id: UUID,
    payload: RoomUpdate,
    membership: HotelMembership = Depends(require_roles("owner", "admin", "manager")),
    db: Session = Depends(get_db),
):
    item = db.scalar(select(Room).where(
        Room.id == room_id, Room.hotel_id == membership.hotel_id
    ))
    if not item:
        raise HTTPException(404, "Room not found")
    values = payload.model_dump(exclude_unset=True)
    if "status" in values and values["status"] not in {"available", "maintenance", "inactive"}:
        raise HTTPException(422, "Invalid room status")
    if "cleaning_status" in values and values["cleaning_status"] not in {"clean", "dirty", "inspected"}:
        raise HTTPException(422, "Invalid cleaning status")
    if values.get("room_type_id") is not None:
        type_id = UUID(values["room_type_id"])
        room_type = db.scalar(select(RoomType).where(
            RoomType.id == type_id,
            RoomType.hotel_id == membership.hotel_id,
            RoomType.is_active.is_(True),
        ))
        if not room_type:
            raise HTTPException(404, "Active room type not found in this hotel")
        values["room_type_id"] = type_id
    if "room_number" in values and values["room_number"] is not None:
        values["room_number"] = values["room_number"].strip()
    for key, value in values.items():
        setattr(item, key, value)
    try:
        db.commit()
    except IntegrityError:
        db.rollback()
        raise HTTPException(409, "Room number already exists in this hotel")
    db.refresh(item)
    return _room_out(item)


@router.delete("/rooms/{room_id}", status_code=204)
def deactivate_room(
    room_id: UUID,
    membership: HotelMembership = Depends(require_roles("owner", "admin")),
    db: Session = Depends(get_db),
):
    item = db.scalar(select(Room).where(
        Room.id == room_id, Room.hotel_id == membership.hotel_id
    ))
    if not item:
        raise HTTPException(404, "Room not found")
    item.status = "inactive"
    db.commit()
