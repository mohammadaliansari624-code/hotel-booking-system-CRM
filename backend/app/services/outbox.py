import logging
from datetime import datetime, timedelta, timezone
import httpx
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.config import settings
from app.models import HotelIntegration, NotificationOutbox
from app.services.notifications import send_email
from app.services.secrets import decrypt_secret

logger = logging.getLogger(__name__)


def deliver(item: NotificationOutbox, db: Session) -> None:
    payload = item.payload or {}
    if item.channel == "email":
        ok = send_email(item.recipient, payload.get("subject", "Hotel booking update"), payload.get("body", ""))
        if not ok:
            raise RuntimeError("Email delivery was not successful or SMTP is not configured")
        return
    if item.channel == "whatsapp":
        integration = db.scalar(select(HotelIntegration).where(HotelIntegration.hotel_id == item.hotel_id))
        if not integration or not integration.whatsapp_phone_number_id or not integration.whatsapp_access_token_encrypted:
            raise RuntimeError("Hotel WhatsApp integration is not configured")
        token = decrypt_secret(integration.whatsapp_access_token_encrypted)
        event = payload.get("event", {})
        if payload.get("body") and (item.event_type == "marketing.campaign" or "abandoned_booking_recovery" in item.event_type):
            template_name = integration.whatsapp_marketing_template_name
            if not template_name:
                raise RuntimeError("Configure an approved WhatsApp marketing template for this hotel")
            parameters = [str(payload.get("body", "Hotel offer"))]
        elif payload.get("body") and integration.whatsapp_notification_template_name:
            # General notification template must be approved in Meta with one {{1}} body parameter.
            template_name = integration.whatsapp_notification_template_name
            parameters = [str(payload.get("body", "Hotel update"))]
        else:
            template_name = integration.whatsapp_booking_template_name
            if payload.get("body"):
                raise RuntimeError("Configure an approved one-parameter WhatsApp notification template for lifecycle messages")
            if not template_name:
                raise RuntimeError("Configure an approved WhatsApp booking template for this hotel")
            parameters = [
                str(event.get("guest_name", "Guest")),
                str(event.get("booking_reference", "")),
                str(event.get("check_in", "")),
                str(event.get("check_out", "")),
                str(event.get("room_number", "")),
                str(event.get("total_amount", "")),
            ]
        url = f"https://graph.facebook.com/{settings.WHATSAPP_API_VERSION}/{integration.whatsapp_phone_number_id}/messages"
        response = httpx.post(
            url, headers={"Authorization": f"Bearer {token}"},
            json={
                "messaging_product": "whatsapp", "to": item.recipient, "type": "template",
                "template": {
                    "name": template_name,
                    "language": {"code": integration.whatsapp_template_language or "en"},
                    "components": [{
                        "type": "body",
                        "parameters": [{"type": "text", "text": value[:1024]} for value in parameters],
                    }],
                },
            },
            timeout=15,
        )
        response.raise_for_status()
        return
    if item.channel == "n8n":
        if not settings.N8N_BOOKING_WEBHOOK_URL:
            raise RuntimeError("n8n webhook is not configured")
        headers = {"Content-Type": "application/json"}
        if settings.N8N_WEBHOOK_SECRET:
            headers["X-BookFlow-Webhook-Secret"] = settings.N8N_WEBHOOK_SECRET
        response = httpx.post(settings.N8N_BOOKING_WEBHOOK_URL, headers=headers, json=payload, timeout=15)
        response.raise_for_status()
        return
    raise RuntimeError("Unsupported outbox channel")


def process_outbox_batch(db: Session, limit: int = 50) -> dict:
    now = datetime.now(timezone.utc)
    rows = db.scalars(
        select(NotificationOutbox)
        .where(NotificationOutbox.status == "pending", NotificationOutbox.next_attempt_at <= now)
        .order_by(NotificationOutbox.created_at)
        .with_for_update(skip_locked=True)
        .limit(limit)
    ).all()
    sent = failed = 0
    for item in rows:
        item.status = "processing"
        db.flush()
        try:
            deliver(item, db)
            item.status = "sent"
            item.sent_at = datetime.now(timezone.utc)
            item.last_error = None
            sent += 1
        except Exception as exc:
            item.attempts += 1
            item.last_error = str(exc)[:1000]
            if item.attempts >= settings.OUTBOX_MAX_ATTEMPTS:
                item.status = "failed"
            else:
                item.status = "pending"
                delay = min(3600, 30 * (2 ** min(item.attempts, 7)))
                item.next_attempt_at = datetime.now(timezone.utc) + timedelta(seconds=delay)
            failed += 1
            logger.exception("Outbox delivery failed: %s", item.id)
    db.commit()
    return {"processed": len(rows), "sent": sent, "failed": failed}
