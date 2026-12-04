from fastapi import APIRouter, Depends
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.database import get_db
from app.models import Hotel, HotelMembership
from app.schemas.auth import HotelResponse
from app.api.deps import get_current_membership

router = APIRouter(prefix="/hotels", tags=["Hotels"])


@router.get("/current", response_model=HotelResponse)
def current_hotel(
    membership: HotelMembership = Depends(get_current_membership),
    db: Session = Depends(get_db),
):
    hotel = db.get(Hotel, membership.hotel_id)
    return HotelResponse(
        id=str(hotel.id),
        name=hotel.name,
        slug=hotel.slug,
        role=membership.role,
    )




def _public_profile(hotel: Hotel):
    return {
        "id": str(hotel.id), "name": hotel.name, "slug": hotel.slug,
        "email": hotel.email, "phone": hotel.phone, "address": hotel.address,
        "tagline": hotel.tagline, "description": hotel.description,
        "hero_image_url": hotel.hero_image_url, "about_text": hotel.about_text,
        "dining_description": hotel.dining_description,
        "amenities": hotel.amenities or [], "gallery_images": hotel.gallery_images or [],
        "offers": hotel.offers or [], "testimonials": hotel.testimonials or [],
        "faq_items": hotel.faq_items or [], "nearby_attractions": hotel.nearby_attractions or [],
        "map_url": hotel.map_url, "timezone": hotel.timezone, "gst_rate": hotel.gst_rate,
    }


@router.get("/public")
def public_current_hotel(db: Session = Depends(get_db)):
    hotels = db.scalars(select(Hotel).where(Hotel.status == "active").order_by(Hotel.created_at.asc()).limit(2)).all()
    if not hotels:
        from fastapi import HTTPException
        raise HTTPException(404, "Hotel website is not initialized")
    if len(hotels) > 1:
        from fastapi import HTTPException
        raise HTTPException(409, "This deployment contains more than one hotel. Configure a dedicated single-hotel database.")
    return _public_profile(hotels[0])


@router.get("/public/{hotel_slug}")
def public_hotel_profile(hotel_slug: str, db: Session = Depends(get_db)):
    hotel = db.scalar(select(Hotel).where(Hotel.slug == hotel_slug, Hotel.status == "active"))
    if not hotel:
        from fastapi import HTTPException
        raise HTTPException(404, "Hotel not found")
    return _public_profile(hotel)
