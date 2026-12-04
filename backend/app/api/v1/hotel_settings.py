from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, Field
from zoneinfo import ZoneInfo, ZoneInfoNotFoundError
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.api.deps import get_current_membership, require_roles
from app.core.database import get_db
from app.models import Hotel, HotelIntegration, HotelMembership, AuditLog
from app.services.secrets import encrypt_secret

router = APIRouter(prefix="/hotel-settings", tags=["Hotel settings"])


class HotelProfileUpdate(BaseModel):
    name: str = Field(min_length=2, max_length=180)
    email: str | None = Field(default=None, max_length=255)
    phone: str | None = Field(default=None, max_length=25)
    address: str | None = Field(default=None, max_length=2000)
    tagline: str | None = Field(default=None, max_length=220)
    description: str | None = None
    hero_image_url: str | None = None
    about_text: str | None = None
    dining_description: str | None = None
    amenities: list[str] = Field(default_factory=list, max_length=40)
    gallery_images: list[str] = Field(default_factory=list, max_length=30)
    offers: list[str] = Field(default_factory=list, max_length=30)
    testimonials: list[str] = Field(default_factory=list, max_length=30)
    faq_items: list[dict[str, str]] = Field(default_factory=list, max_length=30)
    nearby_attractions: list[str] = Field(default_factory=list, max_length=30)
    map_url: str | None = None
    timezone: str = Field(default="Asia/Kolkata", max_length=60)
    gst_rate: float = Field(default=0, ge=0, le=28)
    gstin: str | None = Field(default=None, max_length=20)


class IntegrationUpdate(BaseModel):
    razorpay_key_id: str | None = None
    razorpay_key_secret: str | None = None
    razorpay_webhook_secret: str | None = None


@router.get("/profile")
def get_profile(membership: HotelMembership = Depends(get_current_membership), db: Session = Depends(get_db)):
    hotel = db.get(Hotel, membership.hotel_id)
    return {
        "id": str(hotel.id), "name": hotel.name, "slug": hotel.slug,
        "email": hotel.email, "phone": hotel.phone, "address": hotel.address,
        "timezone": hotel.timezone, "status": hotel.status,
        "tagline": hotel.tagline, "description": hotel.description,
        "hero_image_url": hotel.hero_image_url, "about_text": hotel.about_text,
        "dining_description": hotel.dining_description,
        "amenities": hotel.amenities or [], "gallery_images": hotel.gallery_images or [],
        "offers": hotel.offers or [], "testimonials": hotel.testimonials or [],
        "faq_items": hotel.faq_items or [], "nearby_attractions": hotel.nearby_attractions or [],
        "map_url": hotel.map_url, "gst_rate": hotel.gst_rate, "gstin": hotel.gstin,
    }


@router.patch("/profile")
def update_profile(
    payload: HotelProfileUpdate,
    membership: HotelMembership = Depends(require_roles("owner", "admin")),
    db: Session = Depends(get_db),
):
    try:
        ZoneInfo(payload.timezone)
    except ZoneInfoNotFoundError:
        raise HTTPException(422, "Unknown timezone identifier")
    hotel = db.get(Hotel, membership.hotel_id)
    hotel.name = payload.name.strip()
    hotel.email = str(payload.email).strip().lower() if payload.email else None
    hotel.phone = payload.phone.strip() if payload.phone else None
    hotel.address = payload.address.strip() if payload.address else None
    hotel.tagline = payload.tagline.strip() if payload.tagline else None
    hotel.description = payload.description
    hotel.hero_image_url = payload.hero_image_url
    hotel.about_text = payload.about_text
    hotel.dining_description = payload.dining_description
    hotel.amenities = payload.amenities
    hotel.gallery_images = payload.gallery_images
    hotel.offers = payload.offers
    hotel.testimonials = payload.testimonials
    hotel.faq_items = payload.faq_items
    hotel.nearby_attractions = payload.nearby_attractions
    hotel.map_url = payload.map_url
    hotel.gst_rate = payload.gst_rate
    hotel.gstin = payload.gstin
    hotel.timezone = payload.timezone
    db.add(AuditLog(
        hotel_id=membership.hotel_id, actor_user_id=membership.user_id,
        action="hotel.profile_updated", entity_type="hotel", entity_id=str(hotel.id),
    ))
    db.commit()
    return {"updated": True}


@router.get("/integrations")
def get_integrations(membership: HotelMembership = Depends(get_current_membership), db: Session = Depends(get_db)):
    item = db.scalar(select(HotelIntegration).where(HotelIntegration.hotel_id == membership.hotel_id))
    return {
        "whatsapp_configured": bool(item and item.whatsapp_access_token_encrypted and item.whatsapp_verify_token_encrypted),
        "razorpay_key_id": item.razorpay_key_id if item else None,
        "razorpay_configured": bool(item and item.razorpay_key_id and item.razorpay_key_secret_encrypted and item.razorpay_webhook_secret_encrypted),
    }


@router.put("/integrations")
def update_integrations(
    payload: IntegrationUpdate,
    membership: HotelMembership = Depends(require_roles("owner", "admin")),
    db: Session = Depends(get_db),
):
    item = db.scalar(select(HotelIntegration).where(HotelIntegration.hotel_id == membership.hotel_id))
    if not item:
        item = HotelIntegration(hotel_id=membership.hotel_id)
        db.add(item)
    item.razorpay_key_id = payload.razorpay_key_id
    if payload.razorpay_key_secret:
        item.razorpay_key_secret_encrypted = encrypt_secret(payload.razorpay_key_secret)
    if payload.razorpay_webhook_secret:
        item.razorpay_webhook_secret_encrypted = encrypt_secret(payload.razorpay_webhook_secret)
    db.add(AuditLog(
        hotel_id=membership.hotel_id, actor_user_id=membership.user_id,
        action="hotel.integrations_updated", entity_type="hotel_integration", entity_id=str(item.id),
    ))
    db.commit()
    return {"updated": True, "message": "Secrets are encrypted at rest and are never returned by the API."}


@router.get("/audit-logs")
def list_audit_logs(
    membership: HotelMembership = Depends(require_roles("owner", "admin")),
    db: Session = Depends(get_db),
):
    rows = db.scalars(select(AuditLog).where(
        AuditLog.hotel_id == membership.hotel_id
    ).order_by(AuditLog.created_at.desc()).limit(250)).all()
    return [{
        "id": str(row.id), "actor_user_id": str(row.actor_user_id) if row.actor_user_id else None,
        "action": row.action, "entity_type": row.entity_type,
        "entity_id": row.entity_id, "details": row.details,
        "created_at": row.created_at,
    } for row in rows]
