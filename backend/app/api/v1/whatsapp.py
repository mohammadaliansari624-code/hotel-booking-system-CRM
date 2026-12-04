import hashlib
import hmac
import logging
from datetime import datetime, timezone, date, timedelta
from decimal import Decimal
from zoneinfo import ZoneInfo
import re

from fastapi import APIRouter, Depends, Header, HTTPException, Query, Request
from fastapi.responses import PlainTextResponse
from sqlalchemy import select, func, and_, or_
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session
import httpx

from app.core.config import settings
from app.core.database import get_db
from app.models import HotelIntegration, WhatsAppConversation, WhatsAppInboundMessage, Hotel, RoomType, Room, Reservation, Guest, ReservationRoom, RoomRate, DiningMenuItem, NotificationOutbox
from app.services.secrets import decrypt_secret

router = APIRouter(tags=["WhatsApp webhooks"])
logger = logging.getLogger(__name__)


def extract_text_message(message: dict) -> tuple[str, str]:
    message_type = str(message.get("type") or "unknown")
    if message_type == "text":
        return message_type, str(message.get("text", {}).get("body", ""))[:4000]
    if message_type == "button":
        return message_type, str(message.get("button", {}).get("text", ""))[:4000]
    if message_type == "interactive":
        interactive = message.get("interactive", {})
        reply = interactive.get("button_reply") or interactive.get("list_reply") or {}
        return message_type, str(reply.get("title") or reply.get("id") or "")[:4000]
    return message_type, ""


def build_booking_guidance(text: str) -> str:
    normalized = text.strip().lower()
    if any(word in normalized for word in ("book", "booking", "room", "reserve", "reservation")):
        return (
            "I can help start your room enquiry. Please send check-in date (YYYY-MM-DD), "
            "check-out date (YYYY-MM-DD), adults, children and preferred room category. "
            "A hotel team member will confirm availability."
        )
    if normalized in {"hi", "hello", "hey", "namaste"}:
        return "Hello! Welcome. Reply BOOK to start a room enquiry or send your booking reference for help."
    return "Thanks for messaging. Reply BOOK to start a room enquiry or send your booking reference for help."



def build_hotel_context(db: Session, hotel_id, sender: str, text: str) -> tuple[str, bool]:
    """Build grounded context from live hotel records. Never create bookings from an LLM reply."""
    hotel = db.get(Hotel, hotel_id)
    if not hotel:
        return "Hotel details are temporarily unavailable.", False
    context = {
        "hotel_name": hotel.name,
        "address": hotel.address,
        "phone": hotel.phone,
        "description": hotel.description,
        "amenities": hotel.amenities or [],
        "gst_rate_percent": str(hotel.gst_rate),
        "website": f"{settings.PUBLIC_WEBSITE_URL.rstrip('/')}/",
    }
    room_types = db.scalars(select(RoomType).where(RoomType.hotel_id == hotel_id, RoomType.is_active.is_(True))).all()
    context["room_categories"] = [{"name": r.name, "base_price_per_night_inr": str(r.base_price), "max_adults": r.max_adults, "max_children": r.max_children, "amenities": r.amenities or [], "image_url": r.image_url} for r in room_types]
    menu = db.scalars(select(DiningMenuItem).where(DiningMenuItem.hotel_id == hotel_id, DiningMenuItem.is_available.is_(True)).limit(20)).all()
    context["dining_menu"] = [{"name": m.name, "category": m.category, "price_inr": str(m.price), "vegetarian": m.is_vegetarian} for m in menu]

    # If the guest supplied two ISO dates, calculate actual inventory using the same
    # room allocations and rate calendar that the website booking engine uses.
    dates = re.findall(r"\b(20\d{2}-\d{2}-\d{2})\b", text)
    availability = []
    has_availability_query = False
    if len(dates) >= 2:
        try:
            check_in, check_out = date.fromisoformat(dates[0]), date.fromisoformat(dates[1])
            if check_out > check_in and check_in >= datetime.now(ZoneInfo(hotel.timezone or "Asia/Kolkata")).date():
                has_availability_query = True
                nights = (check_out - check_in).days
                for rt in room_types:
                    rates = db.scalars(select(RoomRate).where(RoomRate.hotel_id == hotel_id, RoomRate.room_type_id == rt.id, RoomRate.rate_date >= check_in, RoomRate.rate_date < check_out)).all()
                    rate_map = {r.rate_date: r for r in rates}
                    daily = [rate_map.get(check_in + timedelta(days=i)).nightly_rate if rate_map.get(check_in + timedelta(days=i)) else rt.base_price for i in range(nights)]
                    if any(rate_map.get(check_in + timedelta(days=i)) and rate_map[check_in + timedelta(days=i)].stop_sell for i in range(nights)):
                        continue
                    min_stay = max([rate_map[d].min_stay for d in rate_map] or [1])
                    if nights < min_stay:
                        continue
                    now = datetime.now(timezone.utc)
                    active_allocations = or_(
                        ReservationRoom.allocation_status.in_(["confirmed", "checked_in"]),
                        and_(ReservationRoom.allocation_status == "held", Reservation.hold_expires_at > now),
                    )
                    occupied = db.scalar(select(func.count(ReservationRoom.id)).join(Reservation, Reservation.id == ReservationRoom.reservation_id).join(Room, Room.id == ReservationRoom.room_id).where(ReservationRoom.hotel_id == hotel_id, Room.room_type_id == rt.id, Room.status == "available", Room.cleaning_status.in_(["clean", "inspected"]), ReservationRoom.check_in < check_out, ReservationRoom.check_out > check_in, active_allocations)) or 0
                    total = db.scalar(select(func.count(Room.id)).where(Room.hotel_id == hotel_id, Room.room_type_id == rt.id, Room.status == "available", Room.cleaning_status.in_(["clean", "inspected"]))) or 0
                    available = max(total - occupied, 0)
                    if available:
                        availability.append({"room_type": rt.name, "available_rooms": available, "nightly_rates_inr": [str(x) for x in daily], "stay_subtotal_inr": str(sum(daily, Decimal("0.00")))})
                context["live_availability"] = {"check_in": str(check_in), "check_out": str(check_out), "results": availability}
        except ValueError:
            pass

    booking = re.search(r"\b(BF[A-Z0-9]{8,})\b", text.upper())
    if booking:
        reservation = db.scalar(select(Reservation).join(Guest, Guest.id == Reservation.guest_id).where(Reservation.hotel_id == hotel_id, Reservation.booking_reference == booking.group(1), Guest.phone.in_([sender, "+" + sender])))
        if reservation:
            context["guest_booking_status"] = {"reference": reservation.booking_reference, "status": reservation.status, "check_in": str(reservation.check_in), "check_out": str(reservation.check_out), "total_inr": str(reservation.total_amount)}
    return __import__('json').dumps(context, ensure_ascii=False), has_availability_query


def assistant_reply(db: Session, hotel_id, sender: str, text: str) -> tuple[str, bool]:
    normalized = text.strip().lower()
    if any(term in normalized for term in ("human", "agent", "reception", "staff", "person", "call me")):
        return "I have passed your request to the hotel team. A staff member will follow up shortly.", True
    context, has_availability = build_hotel_context(db, hotel_id, sender, text)
    system = (
        "You are the hotel's WhatsApp guest assistant. Answer concisely and politely using ONLY the supplied hotel context. "
        "Never invent room availability, prices, amenities, policies, payment status, or booking confirmations. "
        "If exact dates are missing, ask for check-in and check-out in YYYY-MM-DD format. "
        "If availability data is present, explain it exactly and link the guest to the website to complete a secure reservation. "
        "Do not create, modify, cancel, or take payment for bookings in chat. Direct guests to the website or offer human handoff. "
        "If the context does not contain the answer, say the hotel team can confirm. Keep the reply under 700 characters."
    )
    try:
        response = httpx.post(
            f"{settings.OLLAMA_BASE_URL.rstrip('/')}/api/chat",
            json={"model": settings.OLLAMA_MODEL, "stream": False, "messages": [
                {"role": "system", "content": system},
                {"role": "user", "content": f"Hotel context JSON: {context}\nGuest message: {text}"},
            ], "options": {"temperature": 0.2}}, timeout=8,
        )
        response.raise_for_status()
        answer = response.json().get("message", {}).get("content", "").strip()
        if answer:
            return answer[:4000], False
    except Exception:
        logger.info("Local Ollama assistant unavailable; using deterministic fallback")
    if has_availability:
        try:
            grounded = __import__('json').loads(context).get("live_availability", {}).get("results", [])
        except Exception:
            grounded = []
        if not grounded:
            return f"I could not find an available room for those dates in the current inventory. Please verify dates or contact the hotel team: {settings.PUBLIC_WEBSITE_URL}", False
        return f"I checked the dates against our room inventory. Available categories and rates are shown on the website. Please complete your booking securely at {settings.PUBLIC_WEBSITE_URL}. A booking is not confirmed in WhatsApp chat.", False
    if any(word in normalized for word in ("book", "booking", "room", "reserve", "reservation", "availability", "available")):
        return f"I can help with your room enquiry. Please share check-in and check-out dates in YYYY-MM-DD format, adults and children. You can complete a confirmed booking at {settings.PUBLIC_WEBSITE_URL}.", False
    return f"Welcome! I can answer questions about rooms, amenities and dining. For exact availability or a secure booking, visit {settings.PUBLIC_WEBSITE_URL}. Reply HUMAN to speak with the hotel team.", False

def _send_image(phone_number_id: str, token: str, to_phone: str, image_url: str, caption: str) -> str | None:
    # Meta requires a publicly reachable HTTPS image URL; never send local filesystem paths.
    if not image_url.startswith("https://"):
        return None
    url = f"https://graph.facebook.com/{settings.WHATSAPP_API_VERSION}/{phone_number_id}/messages"
    response = httpx.post(
        url, headers={"Authorization": f"Bearer {token}"},
        json={"messaging_product": "whatsapp", "to": to_phone, "type": "image",
              "image": {"link": image_url, "caption": caption[:1024]}}, timeout=15,
    )
    response.raise_for_status()
    messages = response.json().get("messages", [])
    return messages[0].get("id") if messages else None


def send_matching_room_photos(db: Session, hotel_id, phone_number_id: str, token: str, sender: str, text: str):
    """Share real configured room photos on explicit room/photo/recommendation enquiries."""
    normalized = text.lower()
    triggers = ("room", "rooms", "photo", "photos", "picture", "pictures", "show me", "suggest", "recommend")
    if not any(term in normalized for term in triggers):
        return
    room_types = db.scalars(select(RoomType).where(
        RoomType.hotel_id == hotel_id, RoomType.is_active.is_(True), RoomType.image_url.is_not(None)
    ).order_by(RoomType.base_price.asc()).limit(3)).all()
    budget_match = re.search(r"(?:under|below|budget|upto|up to|around|₹|rs\.?\s*)(\d{3,6})", normalized)
    budget = Decimal(budget_match.group(1)) if budget_match else None
    for room in room_types:
        if budget is not None and room.base_price > budget:
            continue
        caption = f"{room.name} | From ₹{room.base_price}/night. {room.description or ''}".strip()
        try:
            _send_image(phone_number_id, token, sender, room.image_url, caption)
        except Exception:
            logger.exception("Could not send configured room photo for room type %s", room.id)


def _send_reply(phone_number_id: str, token: str, to_phone: str, body: str) -> str | None:
    url = f"https://graph.facebook.com/{settings.WHATSAPP_API_VERSION}/{phone_number_id}/messages"
    response = httpx.post(
        url, headers={"Authorization": f"Bearer {token}"},
        json={"messaging_product": "whatsapp", "to": to_phone, "type": "text",
              "text": {"preview_url": False, "body": body[:4096]}},
        timeout=15,
    )
    response.raise_for_status()
    messages = response.json().get("messages", [])
    return messages[0].get("id") if messages else None


@router.get("/webhooks/whatsapp")
def verify_whatsapp_webhook(
    mode: str | None = Query(default=None, alias="hub.mode"),
    token: str | None = Query(default=None, alias="hub.verify_token"),
    challenge: str | None = Query(default=None, alias="hub.challenge"),
    db: Session = Depends(get_db),
):
    if mode != "subscribe" or not token:
        raise HTTPException(403, "WhatsApp webhook verification failed")
    # Each hotel can use its own verify token. The shared platform token remains
    # available for development and platform-managed test numbers.
    if settings.WHATSAPP_VERIFY_TOKEN and hmac.compare_digest(token, settings.WHATSAPP_VERIFY_TOKEN):
        return PlainTextResponse(challenge or "")
    for integration in db.scalars(select(HotelIntegration).where(
        HotelIntegration.whatsapp_verify_token_encrypted.is_not(None)
    )).all():
        stored = decrypt_secret(integration.whatsapp_verify_token_encrypted)
        if stored and hmac.compare_digest(token, stored):
            return PlainTextResponse(challenge or "")
    raise HTTPException(403, "WhatsApp webhook verification failed")


@router.post("/webhooks/whatsapp")
async def receive_whatsapp_webhook(
    request: Request,
    db: Session = Depends(get_db),
    signature: str | None = Header(default=None, alias="X-Hub-Signature-256"),
):
    raw = await request.body()
    # Meta's app secret is platform-level for the app receiving webhook deliveries.
    if not settings.META_APP_SECRET and settings.APP_ENV == "production":
        raise HTTPException(503, "Platform Meta app secret is not configured")
    if settings.META_APP_SECRET:
        expected = "sha256=" + hmac.new(settings.META_APP_SECRET.encode(), raw, hashlib.sha256).hexdigest()
        if not signature or not hmac.compare_digest(expected, signature):
            raise HTTPException(401, "Invalid WhatsApp webhook signature")
    try:
        payload = await request.json()
    except Exception:
        raise HTTPException(400, "Invalid webhook JSON")

    for entry in payload.get("entry", []):
        for change in entry.get("changes", []):
            value = change.get("value", {})
            metadata = value.get("metadata", {})
            phone_number_id = metadata.get("phone_number_id")
            integration = db.scalar(select(HotelIntegration).where(
                HotelIntegration.whatsapp_phone_number_id == phone_number_id
            )) if phone_number_id else None
            if not integration:
                logger.warning("Ignoring WhatsApp event for an unconfigured phone number ID")
                continue
            token = decrypt_secret(integration.whatsapp_access_token_encrypted)
            contacts = {c.get("wa_id"): c.get("profile", {}).get("name") for c in value.get("contacts", [])}
            for message in value.get("messages", []):
                message_id, sender = message.get("id"), message.get("from")
                if not message_id or not sender:
                    continue
                existing = db.scalar(select(WhatsAppInboundMessage).where(
                    WhatsAppInboundMessage.message_id == message_id
                ))
                if existing:
                    continue
                message_type, text = extract_text_message(message)
                conversation = db.scalar(select(WhatsAppConversation).where(
                    WhatsAppConversation.hotel_id == integration.hotel_id,
                    WhatsAppConversation.customer_phone == sender,
                ))
                if not conversation:
                    conversation = WhatsAppConversation(
                        hotel_id=integration.hotel_id,
                        customer_phone=sender,
                        customer_name=contacts.get(sender),
                        status="open",
                    )
                    db.add(conversation)
                    db.flush()
                else:
                    conversation.last_message_at = datetime.now(timezone.utc)
                    if contacts.get(sender):
                        conversation.customer_name = contacts[sender]
                    if conversation.status == "closed":
                        conversation.status = "open"
                record = WhatsAppInboundMessage(
                    message_id=message_id, phone_number_id=phone_number_id,
                    from_phone=sender, message_type=message_type,
                    message_text=text or None, processing_status="received",
                    hotel_id=integration.hotel_id, conversation_id=conversation.id,
                    direction="inbound",
                )
                db.add(record)
                try:
                    db.flush()
                except IntegrityError:
                    db.rollback()
                    continue
                # LLM answers are grounded in live hotel records. It cannot create or
                # confirm reservations; secure booking remains in the FastAPI booking flow.
                if text and token:
                    try:
                        if text.strip().upper() in {"STOP", "UNSUBSCRIBE", "STOP ALL"}:
                            guest = db.scalar(select(Guest).where(Guest.hotel_id == integration.hotel_id, Guest.phone.in_([sender, "+" + sender])))
                            if guest:
                                guest.marketing_opt_in = False
                                guest.marketing_opt_in_at = None
                            reply, needs_human = "You have been unsubscribed from hotel marketing messages. Transactional booking updates may still be sent if you opted in.", False
                        else:
                            reply, needs_human = assistant_reply(db, integration.hotel_id, sender, text)
                        if needs_human:
                            conversation.status = "pending"
                            db.add(NotificationOutbox(
                                hotel_id=integration.hotel_id, event_type="whatsapp.human_handoff",
                                channel="n8n", payload={"event": "whatsapp.human_handoff", "data": {
                                    "hotel_id": str(integration.hotel_id), "customer_phone": sender,
                                    "customer_name": conversation.customer_name, "message": text,
                                }},
                            ))
                        outbound_id = _send_reply(phone_number_id, token, sender, reply)
                        send_matching_room_photos(db, integration.hotel_id, phone_number_id, token, sender, text)
                        if outbound_id:
                            db.add(WhatsAppInboundMessage(
                                message_id=outbound_id, phone_number_id=phone_number_id,
                                from_phone=sender, message_type="text", message_text=reply,
                                processing_status="replied", hotel_id=integration.hotel_id,
                                conversation_id=conversation.id, direction="outbound",
                            ))
                        record.processing_status = "replied"
                    except Exception:
                        logger.exception("WhatsApp AI auto-reply failed")
                        record.processing_status = "failed"
                else:
                    record.processing_status = "ignored"
    db.commit()
    return {"received": True}
