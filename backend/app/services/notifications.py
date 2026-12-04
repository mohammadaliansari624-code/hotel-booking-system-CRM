import logging
import smtplib
from email.message import EmailMessage
import httpx
from app.core.config import settings

logger = logging.getLogger(__name__)

def send_email(to_email: str | None, subject: str, body: str) -> bool:
    if not to_email or not settings.SMTP_HOST or not settings.SMTP_FROM_EMAIL:
        return False
    msg = EmailMessage()
    msg["Subject"], msg["From"], msg["To"] = subject, settings.SMTP_FROM_EMAIL, to_email
    msg.set_content(body)
    try:
        with smtplib.SMTP(settings.SMTP_HOST, settings.SMTP_PORT, timeout=12) as smtp:
            if settings.SMTP_USE_TLS:
                smtp.starttls()
            if settings.SMTP_USERNAME:
                smtp.login(settings.SMTP_USERNAME, settings.SMTP_PASSWORD)
            smtp.send_message(msg)
        return True
    except Exception:
        logger.exception("Email delivery failed")
        return False

def send_whatsapp(to_phone: str | None, body: str) -> bool:
    if not to_phone or not settings.WHATSAPP_ACCESS_TOKEN or not settings.WHATSAPP_PHONE_NUMBER_ID:
        return False
    url = f"https://graph.facebook.com/{settings.WHATSAPP_API_VERSION}/{settings.WHATSAPP_PHONE_NUMBER_ID}/messages"
    try:
        response = httpx.post(url, headers={"Authorization": f"Bearer {settings.WHATSAPP_ACCESS_TOKEN}"},
            json={"messaging_product":"whatsapp","recipient_type":"individual","to":to_phone,
                  "type":"text","text":{"preview_url":False,"body":body[:4096]}}, timeout=15)
        response.raise_for_status()
        return True
    except Exception:
        logger.exception("WhatsApp delivery failed")
        return False

def send_n8n_event(event_type: str, payload: dict) -> bool:
    if not settings.N8N_BOOKING_WEBHOOK_URL:
        return False
    headers = {"Content-Type":"application/json"}
    if settings.N8N_WEBHOOK_SECRET:
        headers["X-BookFlow-Webhook-Secret"] = settings.N8N_WEBHOOK_SECRET
    try:
        response = httpx.post(settings.N8N_BOOKING_WEBHOOK_URL,
            headers=headers, json={"event":event_type,"data":payload}, timeout=12)
        response.raise_for_status()
        return True
    except Exception:
        logger.exception("n8n webhook delivery failed")
        return False

def notify_booking_created(payload: dict):
    ref = payload.get("booking_reference", "your booking")
    body = (f"Your reservation {ref} has been created. Stay: "
            f"{payload.get('check_in')} to {payload.get('check_out')}. "
            f"Status: {payload.get('status')}.")
    send_email(payload.get("guest_email"), f"Booking {ref}", body)
    send_whatsapp(payload.get("guest_phone"), body)
    send_n8n_event("booking.created", payload)


def send_whatsapp_template(to_phone: str, template_name: str, language_code: str = "en",
                           body_parameters: list[str] | None = None) -> bool:
    """Send an approved WhatsApp template. Template must exist in the connected WABA."""
    if not settings.WHATSAPP_ACCESS_TOKEN or not settings.WHATSAPP_PHONE_NUMBER_ID:
        return False
    components = []
    if body_parameters:
        components.append({
            "type": "body",
            "parameters": [{"type": "text", "text": str(value)[:1024]} for value in body_parameters],
        })
    url = f"https://graph.facebook.com/{settings.WHATSAPP_API_VERSION}/{settings.WHATSAPP_PHONE_NUMBER_ID}/messages"
    payload = {
        "messaging_product": "whatsapp",
        "to": to_phone,
        "type": "template",
        "template": {
            "name": template_name,
            "language": {"code": language_code},
            **({"components": components} if components else {}),
        },
    }
    try:
        response = httpx.post(
            url,
            headers={"Authorization": f"Bearer {settings.WHATSAPP_ACCESS_TOKEN}"},
            json=payload,
            timeout=15,
        )
        response.raise_for_status()
        return True
    except Exception:
        logger.exception("WhatsApp template delivery failed")
        return False
