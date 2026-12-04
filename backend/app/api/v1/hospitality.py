from datetime import date, datetime, timezone
from urllib.parse import quote
from zoneinfo import ZoneInfo
from decimal import Decimal, ROUND_HALF_UP
from pathlib import Path
from uuid import UUID, uuid4
import re

from fastapi import APIRouter, Depends, HTTPException, UploadFile, File, Query
from pydantic import BaseModel, Field, EmailStr
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.api.deps import get_current_membership, require_roles
from app.core.config import settings
from app.core.database import get_db
from app.models import (
    Hotel, HotelMembership, Coupon, CancellationRequest, Reservation,
    ReservationRoom, Payment, Guest, NotificationOutbox, DiningMenuItem,
    DiningTableReservation, AuditLog,
)

router = APIRouter(tags=["Hotel commerce and dining"])
from app.services.pricing import money, coupon_discount, coupon_is_valid


class CouponCreate(BaseModel):
    code: str = Field(min_length=3, max_length=40, pattern=r"^[A-Za-z0-9_-]+$")
    discount_type: str = "percent"
    discount_value: Decimal = Field(gt=0, le=100000)
    min_booking_amount: Decimal = Field(default=0, ge=0)
    max_discount: Decimal | None = Field(default=None, gt=0)
    starts_at: datetime | None = None
    ends_at: datetime | None = None
    usage_limit: int | None = Field(default=None, ge=1)
    is_active: bool = True


class MenuCreate(BaseModel):
    name: str = Field(min_length=2, max_length=140)
    description: str | None = Field(default=None, max_length=2000)
    category: str = Field(default="Main course", max_length=80)
    price: Decimal = Field(ge=0, max_digits=10, decimal_places=2)
    image_url: str | None = Field(default=None, max_length=2000)
    is_vegetarian: bool = False
    is_available: bool = True


class DiningBookingCreate(BaseModel):
    guest_name: str = Field(min_length=2, max_length=150)
    guest_phone: str = Field(min_length=7, max_length=25)
    guest_email: EmailStr | None = None
    reservation_date: date
    reservation_time: str = Field(pattern=r"^(?:[01]\d|2[0-3]):[0-5]\d$")
    party_size: int = Field(ge=1, le=30)
    special_request: str | None = Field(default=None, max_length=1000)
    whatsapp_opt_in: bool = False


class CancellationCreate(BaseModel):
    phone: str = Field(min_length=7, max_length=25)
    reason: str | None = Field(default=None, max_length=1000)


class CancellationResolve(BaseModel):
    status: str
    resolution_note: str | None = Field(default=None, max_length=1000)


@router.get("/public/hotels/{hotel_slug}/dining/menu")
def public_dining_menu(hotel_slug: str, db: Session = Depends(get_db)):
    hotel = db.scalar(select(Hotel).where(Hotel.slug == hotel_slug, Hotel.status == "active"))
    if not hotel:
        raise HTTPException(404, "Hotel not found")
    items = db.scalars(select(DiningMenuItem).where(
        DiningMenuItem.hotel_id == hotel.id, DiningMenuItem.is_available.is_(True)
    ).order_by(DiningMenuItem.category, DiningMenuItem.name)).all()
    return [{"id": str(i.id), "name": i.name, "description": i.description,
             "category": i.category, "price": i.price, "image_url": i.image_url,
             "is_vegetarian": i.is_vegetarian} for i in items]


@router.post("/public/hotels/{hotel_slug}/dining/reservations", status_code=201)
def create_dining_reservation(hotel_slug: str, payload: DiningBookingCreate, db: Session = Depends(get_db)):
    hotel = db.scalar(select(Hotel).where(Hotel.slug == hotel_slug, Hotel.status == "active"))
    if not hotel:
        raise HTTPException(404, "Hotel not found")
    if payload.reservation_date < datetime.now(ZoneInfo(hotel.timezone or "Asia/Kolkata")).date():
        raise HTTPException(422, "Dining reservation date cannot be in the past")
    values = payload.model_dump()
    values["whatsapp_opt_in_at"] = datetime.now(timezone.utc) if payload.whatsapp_opt_in else None
    item = DiningTableReservation(hotel_id=hotel.id, **values)
    db.add(item)
    db.flush()
    body = f"Dining table request received for {item.reservation_date} at {item.reservation_time}, party of {item.party_size}. The hotel will confirm shortly."
    if payload.guest_email and settings.SMTP_HOST and settings.SMTP_FROM_EMAIL:
        db.add(NotificationOutbox(hotel_id=hotel.id, event_type="dining.requested", channel="email", recipient=str(payload.guest_email), payload={"subject": f"Dining request at {hotel.name}", "body": body}))
    if settings.N8N_BOOKING_WEBHOOK_URL:
        db.add(NotificationOutbox(hotel_id=hotel.id, event_type="dining.requested", channel="n8n", payload={"event": "dining.requested", "data": {"hotel": hotel.name, "guest": payload.guest_name, "phone": payload.guest_phone, "date": str(payload.reservation_date), "time": payload.reservation_time, "party_size": payload.party_size}}))
    db.commit()
    return {"id": str(item.id), "status": item.status, "message": "Dining request received. The hotel will confirm availability."}


@router.get("/dining/menu")
def list_menu(membership: HotelMembership = Depends(get_current_membership), db: Session = Depends(get_db)):
    rows = db.scalars(select(DiningMenuItem).where(DiningMenuItem.hotel_id == membership.hotel_id).order_by(DiningMenuItem.category, DiningMenuItem.name)).all()
    return [{"id": str(i.id), "name": i.name, "description": i.description, "category": i.category, "price": i.price, "image_url": i.image_url, "is_vegetarian": i.is_vegetarian, "is_available": i.is_available} for i in rows]


@router.post("/dining/menu", status_code=201)
def create_menu_item(payload: MenuCreate, membership: HotelMembership = Depends(require_roles("owner", "admin", "manager")), db: Session = Depends(get_db)):
    item = DiningMenuItem(hotel_id=membership.hotel_id, **payload.model_dump())
    db.add(item); db.commit(); db.refresh(item)
    return {"id": str(item.id), "name": item.name, "category": item.category, "price": item.price, "is_available": item.is_available}


@router.patch("/dining/menu/{item_id}")
def update_menu_item(item_id: UUID, payload: MenuCreate, membership: HotelMembership = Depends(require_roles("owner", "admin", "manager")), db: Session = Depends(get_db)):
    item = db.scalar(select(DiningMenuItem).where(DiningMenuItem.id == item_id, DiningMenuItem.hotel_id == membership.hotel_id))
    if not item: raise HTTPException(404, "Menu item not found")
    for key, value in payload.model_dump().items(): setattr(item, key, value)
    db.commit()
    return {"updated": True, "id": str(item.id)}


@router.delete("/dining/menu/{item_id}")
def delete_menu_item(item_id: UUID, membership: HotelMembership = Depends(require_roles("owner", "admin")), db: Session = Depends(get_db)):
    item = db.scalar(select(DiningMenuItem).where(DiningMenuItem.id == item_id, DiningMenuItem.hotel_id == membership.hotel_id))
    if not item: raise HTTPException(404, "Menu item not found")
    db.delete(item); db.commit()
    return {"deleted": True}


@router.get("/dining/reservations")
def list_dining_reservations(membership: HotelMembership = Depends(get_current_membership), db: Session = Depends(get_db)):
    rows = db.scalars(select(DiningTableReservation).where(DiningTableReservation.hotel_id == membership.hotel_id).order_by(DiningTableReservation.reservation_date.desc(), DiningTableReservation.reservation_time)).all()
    return [{"id": str(r.id), "guest_name": r.guest_name, "guest_phone": r.guest_phone, "guest_email": r.guest_email, "reservation_date": r.reservation_date, "reservation_time": r.reservation_time, "party_size": r.party_size, "special_request": r.special_request, "status": r.status} for r in rows]


@router.patch("/dining/reservations/{reservation_id}")
def update_dining_reservation(reservation_id: UUID, status: str, membership: HotelMembership = Depends(require_roles("owner", "admin", "manager", "staff")), db: Session = Depends(get_db)):
    if status not in {"confirmed", "cancelled"}: raise HTTPException(422, "Invalid dining reservation status")
    row = db.scalar(select(DiningTableReservation).where(DiningTableReservation.id == reservation_id, DiningTableReservation.hotel_id == membership.hotel_id))
    if not row: raise HTTPException(404, "Dining reservation not found")
    row.status = status
    body = f"Your dining table request for {row.reservation_date} at {row.reservation_time} is {status}."
    if row.guest_email and settings.SMTP_HOST and settings.SMTP_FROM_EMAIL:
        db.add(NotificationOutbox(hotel_id=membership.hotel_id, event_type=f"dining.{status}", channel="email", recipient=row.guest_email, payload={"subject": "Dining reservation update", "body": body}))
    if row.whatsapp_opt_in:
        db.add(NotificationOutbox(hotel_id=membership.hotel_id, event_type=f"dining.{status}", channel="whatsapp", recipient=row.guest_phone, payload={"body": body, "event": {"guest_name": row.guest_name}}))
    db.commit()
    return {"id": str(row.id), "status": row.status}


@router.get("/coupons")
def list_coupons(membership: HotelMembership = Depends(get_current_membership), db: Session = Depends(get_db)):
    rows = db.scalars(select(Coupon).where(Coupon.hotel_id == membership.hotel_id).order_by(Coupon.created_at.desc())).all()
    return [{"id": str(c.id), "code": c.code, "discount_type": c.discount_type, "discount_value": c.discount_value, "min_booking_amount": c.min_booking_amount, "max_discount": c.max_discount, "starts_at": c.starts_at, "ends_at": c.ends_at, "usage_limit": c.usage_limit, "usage_count": c.usage_count, "is_active": c.is_active} for c in rows]


@router.post("/coupons", status_code=201)
def create_coupon(payload: CouponCreate, membership: HotelMembership = Depends(require_roles("owner", "admin")), db: Session = Depends(get_db)):
    if payload.discount_type not in {"percent", "fixed"}: raise HTTPException(422, "discount_type must be percent or fixed")
    if payload.discount_type == "percent" and payload.discount_value > 100: raise HTTPException(422, "Percentage discount cannot exceed 100")
    if payload.starts_at and payload.ends_at and payload.ends_at <= payload.starts_at: raise HTTPException(422, "Coupon end must be after start")
    if payload.starts_at and payload.starts_at.tzinfo is None: payload.starts_at = payload.starts_at.replace(tzinfo=timezone.utc)
    if payload.ends_at and payload.ends_at.tzinfo is None: payload.ends_at = payload.ends_at.replace(tzinfo=timezone.utc)
    coupon = Coupon(hotel_id=membership.hotel_id, code=payload.code.upper(), **payload.model_dump(exclude={"code"}))
    db.add(coupon)
    try: db.commit()
    except Exception:
        db.rollback(); raise HTTPException(409, "Coupon code already exists")
    return {"id": str(coupon.id), "code": coupon.code}


@router.patch("/coupons/{coupon_id}")
def toggle_coupon(coupon_id: UUID, is_active: bool, membership: HotelMembership = Depends(require_roles("owner", "admin")), db: Session = Depends(get_db)):
    coupon = db.scalar(select(Coupon).where(Coupon.id == coupon_id, Coupon.hotel_id == membership.hotel_id))
    if not coupon: raise HTTPException(404, "Coupon not found")
    coupon.is_active = is_active; db.commit()
    return {"id": str(coupon.id), "is_active": coupon.is_active}


@router.get("/public/hotels/{hotel_slug}/coupons/{code}/validate")
def validate_coupon(hotel_slug: str, code: str, subtotal: Decimal = Query(gt=0), db: Session = Depends(get_db)):
    hotel = db.scalar(select(Hotel).where(Hotel.slug == hotel_slug, Hotel.status == "active"))
    if not hotel: raise HTTPException(404, "Hotel not found")
    coupon = db.scalar(select(Coupon).where(Coupon.hotel_id == hotel.id, Coupon.code == code.upper()))
    if not coupon: raise HTTPException(404, "Coupon not found")
    reason = coupon_is_valid(coupon, subtotal, datetime.now(timezone.utc))
    if reason: raise HTTPException(422, reason)
    discount = coupon_discount(coupon, subtotal)
    tax = money((subtotal - discount) * hotel.gst_rate / Decimal("100"))
    return {"valid": True, "discount_amount": discount, "tax_amount": tax, "total_amount": money(subtotal - discount + tax), "gst_rate": hotel.gst_rate}


@router.post("/public/hotels/{hotel_slug}/reservations/{booking_reference}/cancellation-requests", status_code=201)
def request_cancellation(hotel_slug: str, booking_reference: str, payload: CancellationCreate, db: Session = Depends(get_db)):
    hotel = db.scalar(select(Hotel).where(Hotel.slug == hotel_slug, Hotel.status == "active"))
    if not hotel: raise HTTPException(404, "Hotel not found")
    reservation = db.scalar(select(Reservation).where(Reservation.hotel_id == hotel.id, Reservation.booking_reference == booking_reference))
    if not reservation: raise HTTPException(404, "Booking not found")
    guest = db.get(Guest, reservation.guest_id)
    if not guest or guest.phone.strip() != payload.phone.strip(): raise HTTPException(404, "Booking not found")
    if reservation.status not in {"confirmed", "pending_payment"}: raise HTTPException(409, "This booking cannot be cancelled in its current status")
    if reservation.check_in <= datetime.now(ZoneInfo(hotel.timezone or "Asia/Kolkata")).date(): raise HTTPException(409, "Bookings on or after check-in date require direct hotel assistance")
    existing = db.scalar(select(CancellationRequest).where(CancellationRequest.reservation_id == reservation.id, CancellationRequest.status == "pending"))
    if existing: return {"request_id": str(existing.id), "status": existing.status, "message": "A cancellation request is already under review."}
    item = CancellationRequest(hotel_id=hotel.id, reservation_id=reservation.id, reason=payload.reason)
    db.add(item); db.commit()
    payment = db.scalar(select(Payment).where(Payment.hotel_id == hotel.id, Payment.reservation_id == reservation.id).order_by(Payment.created_at.desc()))
    return {"request_id": str(item.id), "status": item.status, "refund_review_required": bool(payment and payment.status == "success"), "message": "Cancellation and refund review request submitted. The hotel team will review it."}


@router.get("/cancellation-requests")
def list_cancellation_requests(membership: HotelMembership = Depends(get_current_membership), db: Session = Depends(get_db)):
    rows = db.scalars(select(CancellationRequest).where(CancellationRequest.hotel_id == membership.hotel_id).order_by(CancellationRequest.created_at.desc())).all()
    result=[]
    for r in rows:
        booking=db.get(Reservation,r.reservation_id); guest=db.get(Guest,booking.guest_id) if booking else None
        payment=db.scalar(select(Payment).where(Payment.hotel_id == membership.hotel_id, Payment.reservation_id == booking.id).order_by(Payment.created_at.desc())) if booking else None
        result.append({"id":str(r.id),"booking_reference":booking.booking_reference if booking else None,"guest_name":guest.name if guest else None,"guest_phone":guest.phone if guest else None,"reason":r.reason,"status":r.status,"created_at":r.created_at,"resolution_note":r.resolution_note,"payment_status":payment.status if payment else "not_found","refund_amount":payment.refunded_amount if payment else Decimal("0.00")})
    return result


@router.patch("/cancellation-requests/{request_id}")
def resolve_cancellation(request_id: UUID, payload: CancellationResolve, membership: HotelMembership = Depends(require_roles("owner", "admin", "manager")), db: Session = Depends(get_db)):
    if payload.status not in {"approved", "rejected"}: raise HTTPException(422, "Status must be approved or rejected")
    item = db.scalar(select(CancellationRequest).where(CancellationRequest.id == request_id, CancellationRequest.hotel_id == membership.hotel_id).with_for_update())
    if not item: raise HTTPException(404, "Cancellation request not found")
    if item.status != "pending": raise HTTPException(409, "Cancellation request has already been resolved")
    booking = db.scalar(select(Reservation).where(Reservation.id == item.reservation_id, Reservation.hotel_id == membership.hotel_id).with_for_update())
    if not booking: raise HTTPException(404, "Booking not found")
    item.status = payload.status; item.resolution_note = payload.resolution_note; item.resolved_at = datetime.now(timezone.utc)
    if payload.status == "approved":
        booking.status = "cancelled"
        allocations = db.scalars(select(ReservationRoom).where(ReservationRoom.reservation_id == booking.id, ReservationRoom.hotel_id == membership.hotel_id)).all()
        for allocation in allocations: allocation.allocation_status = "released"
        payment = db.scalar(select(Payment).where(Payment.reservation_id == booking.id, Payment.hotel_id == membership.hotel_id))
        if payment and payment.status == "success":
            # Refunds are never silently marked complete; staff must initiate a provider refund.
            note = "Cancellation approved. Payment was collected; initiate a refund from Payments if eligible."
        else:
            if booking.coupon_code:
                coupon = db.scalar(select(Coupon).where(Coupon.hotel_id == membership.hotel_id, Coupon.code == booking.coupon_code).with_for_update())
                if coupon and coupon.usage_count > 0:
                    coupon.usage_count -= 1
            note = "Cancellation approved."
    else: note = "Cancellation request rejected."
    guest = db.get(Guest, booking.guest_id)
    body = f"Update for booking {booking.booking_reference}: {note} {payload.resolution_note or ''}".strip()
    if guest and guest.email and settings.SMTP_HOST and settings.SMTP_FROM_EMAIL:
        db.add(NotificationOutbox(hotel_id=membership.hotel_id,event_type=f"booking.cancellation_{payload.status}",channel="email",recipient=guest.email,payload={"subject":f"Booking {booking.booking_reference} update","body":body}))
    if guest and guest.whatsapp_opt_in and guest.phone:
        db.add(NotificationOutbox(hotel_id=membership.hotel_id,event_type=f"booking.cancellation_{payload.status}",channel="whatsapp",recipient=guest.phone,payload={"body":body,"event":{"guest_name":guest.name,"booking_reference":booking.booking_reference}}))
    db.add(AuditLog(hotel_id=membership.hotel_id,actor_user_id=membership.user_id,action=f"booking.cancellation_{payload.status}",entity_type="reservation",entity_id=str(booking.id)))
    db.commit()
    return {"request_id":str(item.id),"status":item.status,"booking_status":booking.status,"message":note}


@router.post("/media/upload")
async def upload_media(file: UploadFile = File(...), membership: HotelMembership = Depends(require_roles("owner", "admin", "manager"))):
    allowed = {"image/jpeg": ".jpg", "image/png": ".png", "image/webp": ".webp", "image/gif": ".gif"}
    if file.content_type not in allowed: raise HTTPException(415, "Only JPG, PNG, WEBP and GIF images are allowed")
    content = await file.read(settings.MAX_UPLOAD_MB * 1024 * 1024 + 1)
    if not content or len(content) > settings.MAX_UPLOAD_MB * 1024 * 1024: raise HTTPException(413, f"Image must be smaller than {settings.MAX_UPLOAD_MB} MB")
    # Validate file signatures; never trust the browser-supplied content type alone.
    signatures = {"image/jpeg": content.startswith(b"\xff\xd8\xff"), "image/png": content.startswith(b"\x89PNG\r\n\x1a\n"), "image/gif": content.startswith((b"GIF87a", b"GIF89a")), "image/webp": len(content) > 12 and content[:4] == b"RIFF" and content[8:12] == b"WEBP"}
    if not signatures.get(file.content_type): raise HTTPException(415, "Image file signature does not match its type")
    upload_dir = Path(settings.UPLOAD_DIR) / str(membership.hotel_id)
    upload_dir.mkdir(parents=True, exist_ok=True)
    name = f"{uuid4().hex}{allowed[file.content_type]}"
    path = upload_dir / name
    path.write_bytes(content)
    return {"url": f"{settings.PUBLIC_API_URL.rstrip('/')}/uploads/{membership.hotel_id}/{name}", "filename": name, "size": len(content)}


class MarketingCampaign(BaseModel):
    subject: str = Field(min_length=3, max_length=160)
    message: str = Field(min_length=10, max_length=3000)
    channel: str = "email"


@router.post("/marketing/campaigns")
def send_marketing_campaign(payload: MarketingCampaign, membership: HotelMembership = Depends(require_roles("owner", "admin")), db: Session = Depends(get_db)):
    if payload.channel not in {"email", "whatsapp", "both"}:
        raise HTTPException(422, "channel must be email, whatsapp or both")
    hotel = db.get(Hotel, membership.hotel_id)
    guests = db.scalars(select(Guest).where(Guest.hotel_id == membership.hotel_id, Guest.marketing_opt_in.is_(True))).all()
    queued = 0
    for guest in guests:
        if payload.channel in {"email", "both"} and guest.email:
            unsubscribe = f"{settings.PUBLIC_API_URL.rstrip('/')}/api/v1/public/hotels/{hotel.slug}/marketing/unsubscribe?phone={quote(guest.phone)}"
            email_body = f"{payload.message}\n\nTo stop promotional emails, unsubscribe here: {unsubscribe}"
            db.add(NotificationOutbox(hotel_id=hotel.id, event_type="marketing.campaign", channel="email", recipient=guest.email, payload={"subject": payload.subject, "body": email_body}))
            queued += 1
        if payload.channel in {"whatsapp", "both"} and guest.whatsapp_opt_in and guest.phone:
            wa_body = f"{payload.message}\n\nReply STOP to opt out of marketing messages."
            db.add(NotificationOutbox(hotel_id=hotel.id, event_type="marketing.campaign", channel="whatsapp", recipient=guest.phone, payload={"body": wa_body, "event": {"guest_name": guest.name}}))
            queued += 1
    db.add(AuditLog(hotel_id=hotel.id, actor_user_id=membership.user_id, action="marketing.campaign_queued", entity_type="marketing_campaign", details=f"queued={queued}; channel={payload.channel}"))
    db.commit()
    return {"queued_messages": queued, "consented_guests": len(guests), "message": "Campaign queued only for guests with recorded marketing consent. WhatsApp delivery requires an approved marketing template."}


@router.get("/public/hotels/{hotel_slug}/marketing/unsubscribe")
@router.post("/public/hotels/{hotel_slug}/marketing/unsubscribe")
def unsubscribe_marketing(hotel_slug: str, phone: str = Query(min_length=7, max_length=25), db: Session = Depends(get_db)):
    hotel = db.scalar(select(Hotel).where(Hotel.slug == hotel_slug, Hotel.status == "active"))
    if not hotel: raise HTTPException(404, "Hotel not found")
    guest = db.scalar(select(Guest).where(Guest.hotel_id == hotel.id, Guest.phone == phone))
    if guest:
        guest.marketing_opt_in = False
        guest.marketing_opt_in_at = None
        db.commit()
    return {"unsubscribed": True, "message": "Marketing preferences updated. Transactional booking messages may still be sent."}
