from fastapi import APIRouter, Depends
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.api.deps import get_current_membership
from app.core.config import settings
from app.core.database import get_db
from app.models import HotelIntegration, HotelMembership

router = APIRouter(prefix="/integrations", tags=["Integrations"])


@router.get("/status")
def integration_status(
    membership: HotelMembership = Depends(get_current_membership),
    db: Session = Depends(get_db),
):
    item = db.scalar(select(HotelIntegration).where(HotelIntegration.hotel_id == membership.hotel_id))
    return {
        "razorpay": bool(
            (item and item.razorpay_key_id and item.razorpay_key_secret_encrypted and item.razorpay_webhook_secret_encrypted)
            or (settings.RAZORPAY_KEY_ID and settings.RAZORPAY_KEY_SECRET and settings.RAZORPAY_WEBHOOK_SECRET)
        ),
        "whatsapp": bool(
            (item and item.whatsapp_access_token_encrypted and item.whatsapp_phone_number_id)
            or (settings.WHATSAPP_ACCESS_TOKEN and settings.WHATSAPP_PHONE_NUMBER_ID)
        ),
        "email": bool(settings.SMTP_HOST and settings.SMTP_FROM_EMAIL),
        "n8n": bool(settings.N8N_BOOKING_WEBHOOK_URL),
        "whatsapp_inbox": bool(item and item.whatsapp_access_token_encrypted and item.whatsapp_phone_number_id),
        "hotel_specific_credentials": bool(item),
    }
