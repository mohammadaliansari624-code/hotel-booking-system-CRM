from uuid import UUID, uuid4
import httpx
from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, Field
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.api.deps import get_current_membership, require_roles
from app.core.config import settings
from app.core.database import get_db
from app.models import HotelIntegration, HotelMembership, WhatsAppConversation, WhatsAppInboundMessage
from app.services.secrets import decrypt_secret

router = APIRouter(prefix="/whatsapp-inbox", tags=["WhatsApp inbox"])


class ReplyRequest(BaseModel):
    text: str = Field(min_length=1, max_length=4000)


class TemplateReplyRequest(BaseModel):
    template_name: str = Field(min_length=1, max_length=120)
    language_code: str = Field(default="en", min_length=2, max_length=20)
    body_parameters: list[str] = Field(default_factory=list, max_length=20)


@router.get("/conversations")
def list_conversations(
    status: str | None = None,
    membership: HotelMembership = Depends(get_current_membership),
    db: Session = Depends(get_db),
):
    query = select(WhatsAppConversation).where(WhatsAppConversation.hotel_id == membership.hotel_id)
    if status:
        if status not in {"open", "pending", "closed"}:
            raise HTTPException(422, "Invalid conversation status")
        query = query.where(WhatsAppConversation.status == status)
    rows = db.scalars(query.order_by(WhatsAppConversation.last_message_at.desc()).limit(200)).all()
    return [{
        "id": str(row.id), "customer_phone": row.customer_phone,
        "customer_name": row.customer_name, "status": row.status,
        "assigned_user_id": str(row.assigned_user_id) if row.assigned_user_id else None,
        "last_message_at": row.last_message_at,
    } for row in rows]


@router.get("/conversations/{conversation_id}/messages")
def list_messages(
    conversation_id: UUID,
    membership: HotelMembership = Depends(get_current_membership),
    db: Session = Depends(get_db),
):
    conversation = db.scalar(select(WhatsAppConversation).where(
        WhatsAppConversation.id == conversation_id,
        WhatsAppConversation.hotel_id == membership.hotel_id,
    ))
    if not conversation:
        raise HTTPException(404, "Conversation not found")
    rows = db.scalars(select(WhatsAppInboundMessage).where(
        WhatsAppInboundMessage.conversation_id == conversation.id,
        WhatsAppInboundMessage.hotel_id == membership.hotel_id,
    ).order_by(WhatsAppInboundMessage.received_at.asc()).limit(500)).all()
    return [{
        "id": str(row.id), "direction": row.direction, "type": row.message_type,
        "text": row.message_text, "received_at": row.received_at,
        "processing_status": row.processing_status,
    } for row in rows]


@router.patch("/conversations/{conversation_id}")
def update_conversation(
    conversation_id: UUID,
    status: str,
    membership: HotelMembership = Depends(require_roles("owner", "admin", "manager", "staff")),
    db: Session = Depends(get_db),
):
    if status not in {"open", "pending", "closed"}:
        raise HTTPException(422, "Invalid conversation status")
    row = db.scalar(select(WhatsAppConversation).where(
        WhatsAppConversation.id == conversation_id,
        WhatsAppConversation.hotel_id == membership.hotel_id,
    ))
    if not row:
        raise HTTPException(404, "Conversation not found")
    row.status = status
    db.commit()
    return {"updated": True, "status": status}


@router.post("/conversations/{conversation_id}/reply")
def reply_to_conversation(
    conversation_id: UUID,
    payload: ReplyRequest,
    membership: HotelMembership = Depends(require_roles("owner", "admin", "manager", "staff")),
    db: Session = Depends(get_db),
):
    conversation = db.scalar(select(WhatsAppConversation).where(
        WhatsAppConversation.id == conversation_id,
        WhatsAppConversation.hotel_id == membership.hotel_id,
    ))
    if not conversation:
        raise HTTPException(404, "Conversation not found")
    integration = db.scalar(select(HotelIntegration).where(HotelIntegration.hotel_id == membership.hotel_id))
    if not integration or not integration.whatsapp_phone_number_id or not integration.whatsapp_access_token_encrypted:
        raise HTTPException(409, "This hotel's WhatsApp integration is not configured")
    token = decrypt_secret(integration.whatsapp_access_token_encrypted)
    url = f"https://graph.facebook.com/{settings.WHATSAPP_API_VERSION}/{integration.whatsapp_phone_number_id}/messages"
    try:
        response = httpx.post(
            url, headers={"Authorization": f"Bearer {token}"},
            json={"messaging_product": "whatsapp", "to": conversation.customer_phone,
                  "type": "text", "text": {"preview_url": False, "body": payload.text}},
            timeout=15,
        )
        response.raise_for_status()
        provider_message_id = response.json().get("messages", [{}])[0].get("id", "out-" + str(uuid4()))
    except httpx.HTTPError:
        raise HTTPException(502, "WhatsApp provider could not send the message")
    db.add(WhatsAppInboundMessage(
        message_id=provider_message_id,
        phone_number_id=integration.whatsapp_phone_number_id,
        from_phone=conversation.customer_phone,
        message_type="text",
        message_text=payload.text,
        processing_status="replied",
        hotel_id=membership.hotel_id,
        conversation_id=conversation.id,
        direction="outbound",
    ))
    conversation.status = "open"
    db.commit()
    return {"sent": True}


@router.post("/conversations/{conversation_id}/template")
def send_template_to_conversation(
    conversation_id: UUID,
    payload: TemplateReplyRequest,
    membership: HotelMembership = Depends(require_roles("owner", "admin", "manager", "staff")),
    db: Session = Depends(get_db),
):
    conversation = db.scalar(select(WhatsAppConversation).where(
        WhatsAppConversation.id == conversation_id,
        WhatsAppConversation.hotel_id == membership.hotel_id,
    ))
    if not conversation:
        raise HTTPException(404, "Conversation not found")
    integration = db.scalar(select(HotelIntegration).where(HotelIntegration.hotel_id == membership.hotel_id))
    if not integration or not integration.whatsapp_phone_number_id or not integration.whatsapp_access_token_encrypted:
        raise HTTPException(409, "This hotel's WhatsApp integration is not configured")
    token = decrypt_secret(integration.whatsapp_access_token_encrypted)
    url = f"https://graph.facebook.com/{settings.WHATSAPP_API_VERSION}/{integration.whatsapp_phone_number_id}/messages"
    body = {
        "messaging_product": "whatsapp", "to": conversation.customer_phone, "type": "template",
        "template": {
            "name": payload.template_name,
            "language": {"code": payload.language_code},
            **({"components": [{
                "type": "body",
                "parameters": [{"type": "text", "text": value[:1024]} for value in payload.body_parameters],
            }]} if payload.body_parameters else {}),
        },
    }
    try:
        response = httpx.post(
            url, headers={"Authorization": f"Bearer {token}"},
            json=body, timeout=15,
        )
        response.raise_for_status()
        provider_message_id = response.json().get("messages", [{}])[0].get("id")
    except httpx.HTTPError:
        raise HTTPException(502, "WhatsApp provider could not send the template")
    if provider_message_id:
        db.add(WhatsAppInboundMessage(
            message_id=provider_message_id, phone_number_id=integration.whatsapp_phone_number_id,
            from_phone=conversation.customer_phone, message_type="template",
            message_text=f"[Template: {payload.template_name}]",
            processing_status="replied", hotel_id=membership.hotel_id,
            conversation_id=conversation.id, direction="outbound",
        ))
    conversation.status = "open"
    db.commit()
    return {"sent": True, "provider_message_id": provider_message_id}
