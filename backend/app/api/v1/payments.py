import hashlib
import hmac
import json
from datetime import datetime, timezone
from decimal import Decimal
from uuid import UUID

import httpx
from fastapi import APIRouter, Depends, Header, HTTPException, Request
from pydantic import BaseModel, Field
from sqlalchemy import select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.api.deps import get_current_membership, require_roles
from app.core.config import settings
from app.core.database import get_db
from app.models import (
    Hotel, HotelIntegration, HotelMembership, Reservation, Payment,
    ReservationRoom, WebhookEvent, AuditLog, PaymentRefund, NotificationOutbox, Guest, Room,
)
from app.services.secrets import decrypt_secret

router = APIRouter(tags=["Payments"])


def _razorpay_credentials(db: Session, hotel_id) -> tuple[str, str, str]:
    integration = db.scalar(select(HotelIntegration).where(HotelIntegration.hotel_id == hotel_id))
    if integration and integration.razorpay_key_id and integration.razorpay_key_secret_encrypted:
        return (
            integration.razorpay_key_id,
            decrypt_secret(integration.razorpay_key_secret_encrypted) or "",
            decrypt_secret(integration.razorpay_webhook_secret_encrypted) or "",
        )
    return settings.RAZORPAY_KEY_ID, settings.RAZORPAY_KEY_SECRET, settings.RAZORPAY_WEBHOOK_SECRET


@router.post("/public/hotels/{hotel_slug}/reservations/{booking_reference}/payment-order")
def create_payment_order(hotel_slug: str, booking_reference: str, db: Session = Depends(get_db)):
    hotel = db.scalar(select(Hotel).where(Hotel.slug == hotel_slug, Hotel.status == "active"))
    if not hotel:
        raise HTTPException(404, "Hotel not found")
    reservation = db.scalar(select(Reservation).where(
        Reservation.hotel_id == hotel.id, Reservation.booking_reference == booking_reference
    ))
    if not reservation:
        raise HTTPException(404, "Reservation not found")
    if reservation.payment_method != "online" or reservation.status != "pending_payment":
        raise HTTPException(409, "Reservation is not awaiting online payment")
    if reservation.hold_expires_at and reservation.hold_expires_at <= datetime.now(timezone.utc):
        raise HTTPException(409, "Booking hold expired. Search availability and create a new reservation.")
    key_id, key_secret, _ = _razorpay_credentials(db, hotel.id)
    if not key_id or not key_secret:
        raise HTTPException(503, "Online payments are not configured for this hotel")
    payment = db.scalar(select(Payment).where(
        Payment.hotel_id == hotel.id, Payment.reservation_id == reservation.id
    ).order_by(Payment.created_at.desc()).with_for_update())
    if not payment:
        raise HTTPException(404, "Payment record not found")
    if payment.status == "success":
        raise HTTPException(409, "Payment already completed")
    if payment.provider == "razorpay" and payment.provider_reference:
        return {"key_id": key_id, "order_id": payment.provider_reference,
                "amount": int(payment.amount * 100), "currency": "INR",
                "booking_reference": reservation.booking_reference}
    paise = int(payment.amount * 100)
    if paise <= 0:
        raise HTTPException(422, "Invalid payment amount")
    try:
        response = httpx.post(
            f"{settings.RAZORPAY_API_BASE}/orders",
            auth=(key_id, key_secret),
            json={"amount": paise, "currency": "INR", "receipt": reservation.booking_reference,
                  "notes": {"hotel_id": str(hotel.id), "reservation_id": str(reservation.id),
                            "booking_reference": reservation.booking_reference}},
            timeout=20,
        )
        response.raise_for_status()
        order = response.json()
    except httpx.HTTPError:
        raise HTTPException(502, "Payment provider could not create order")
    payment.provider = "razorpay"
    payment.provider_reference = order["id"]
    db.commit()
    return {"key_id": key_id, "order_id": order["id"], "amount": order["amount"],
            "currency": order["currency"], "booking_reference": reservation.booking_reference}


@router.get("/public/hotels/{hotel_slug}/reservations/{booking_reference}/payment-status")
def get_payment_status(hotel_slug: str, booking_reference: str, db: Session = Depends(get_db)):
    hotel = db.scalar(select(Hotel).where(Hotel.slug == hotel_slug, Hotel.status == "active"))
    if not hotel:
        raise HTTPException(404, "Hotel not found")
    reservation = db.scalar(select(Reservation).where(
        Reservation.hotel_id == hotel.id, Reservation.booking_reference == booking_reference
    ))
    if not reservation:
        raise HTTPException(404, "Reservation not found")
    payment = db.scalar(select(Payment).where(
        Payment.hotel_id == hotel.id, Payment.reservation_id == reservation.id
    ).order_by(Payment.created_at.desc()))
    return {
        "booking_reference": reservation.booking_reference,
        "status": reservation.status,
        "payment_status": payment.status if payment else "not_found",
        "refunded_amount": payment.refunded_amount if payment else 0,
        "hold_expires_at": reservation.hold_expires_at,
    }


@router.get("/payments")
def list_payments(
    membership: HotelMembership = Depends(get_current_membership),
    db: Session = Depends(get_db),
):
    rows = db.scalars(select(Payment).where(
        Payment.hotel_id == membership.hotel_id
    ).order_by(Payment.created_at.desc()).limit(300)).all()
    return [{
        "id": str(row.id), "reservation_id": str(row.reservation_id),
        "amount": row.amount, "provider": row.provider,
        "provider_reference": row.provider_reference,
        "provider_payment_id": row.provider_payment_id,
        "status": row.status, "refunded_amount": row.refunded_amount,
        "created_at": row.created_at,
    } for row in rows]


@router.post("/payments/{payment_id}/mark-collected")
def mark_manual_payment_collected(
    payment_id: UUID,
    membership: HotelMembership = Depends(require_roles("owner", "admin", "manager", "staff")),
    db: Session = Depends(get_db),
):
    payment = db.scalar(select(Payment).where(
        Payment.id == payment_id, Payment.hotel_id == membership.hotel_id
    ).with_for_update())
    if not payment:
        raise HTTPException(404, "Payment not found")
    if payment.provider != "manual" or payment.status != "pending":
        raise HTTPException(409, "Only pending pay-at-hotel payments can be marked collected")
    reservation = db.scalar(select(Reservation).where(
        Reservation.id == payment.reservation_id,
        Reservation.hotel_id == payment.hotel_id,
    ))
    if not reservation or reservation.status in {"cancelled", "no_show"}:
        raise HTTPException(409, "Cancelled or no-show reservations cannot be collected")
    payment.status = "success"
    db.add(AuditLog(
        hotel_id=membership.hotel_id, actor_user_id=membership.user_id,
        action="payment.manual_collected", entity_type="payment", entity_id=str(payment.id),
    ))
    db.commit()
    return {"status": "success", "payment_id": str(payment.id)}


@router.post("/payments/{payment_id}/mark-manual-refunded")
def mark_manual_payment_refunded(
    payment_id: UUID,
    membership: HotelMembership = Depends(require_roles("owner", "admin", "manager")),
    db: Session = Depends(get_db),
):
    payment = db.scalar(select(Payment).where(
        Payment.id == payment_id, Payment.hotel_id == membership.hotel_id
    ).with_for_update())
    if not payment:
        raise HTTPException(404, "Payment not found")
    if payment.provider != "manual" or payment.status != "success":
        raise HTTPException(409, "Only collected manual payments can be marked refunded")
    payment.status = "refunded"
    payment.refunded_amount = payment.amount
    db.add(AuditLog(
        hotel_id=membership.hotel_id, actor_user_id=membership.user_id,
        action="payment.manual_refunded", entity_type="payment", entity_id=str(payment.id),
    ))
    db.commit()
    return {"status": "refunded", "payment_id": str(payment.id)}


class RefundRequest(BaseModel):
    amount: Decimal | None = Field(default=None, gt=0, max_digits=12, decimal_places=2)
    reason: str | None = Field(default=None, max_length=250)


@router.post("/payments/{payment_id}/refund")
def create_refund(
    payment_id: UUID,
    payload: RefundRequest,
    membership: HotelMembership = Depends(require_roles("owner", "admin")),
    db: Session = Depends(get_db),
):
    payment = db.scalar(select(Payment).where(
        Payment.id == payment_id, Payment.hotel_id == membership.hotel_id
    ).with_for_update())
    if not payment:
        raise HTTPException(404, "Payment not found")
    if payment.status not in {"success", "refunded"} or not payment.provider_payment_id:
        raise HTTPException(409, "This payment is not eligible for a Razorpay refund")
    pending_refunds = db.scalars(select(PaymentRefund).where(
        PaymentRefund.payment_id == payment.id,
        PaymentRefund.status == "pending",
    )).all()
    pending_total = sum((row.amount for row in pending_refunds), Decimal("0.00"))
    refundable_balance = payment.amount - payment.refunded_amount - pending_total
    amount = payload.amount if payload.amount is not None else refundable_balance
    if amount <= 0 or amount > refundable_balance:
        raise HTTPException(422, "Refund amount exceeds the remaining refundable balance")
    key_id, key_secret, _ = _razorpay_credentials(db, payment.hotel_id)
    if not key_id or not key_secret:
        raise HTTPException(503, "Payment provider credentials are not configured")
    try:
        response = httpx.post(
            f"{settings.RAZORPAY_API_BASE}/payments/{payment.provider_payment_id}/refund",
            auth=(key_id, key_secret),
            json={"amount": int(amount * 100), "notes": {"reason": payload.reason or "Hotel initiated refund"}},
            timeout=20,
        )
        response.raise_for_status()
        refund = response.json()
    except httpx.HTTPError:
        raise HTTPException(502, "Payment provider could not create refund")
    if not refund.get("id"):
        raise HTTPException(502, "Payment provider returned no refund reference")
    existing_refund = db.scalar(select(PaymentRefund).where(
        PaymentRefund.provider_refund_id == refund["id"]
    ))
    if not existing_refund:
        db.add(PaymentRefund(
            payment_id=payment.id, provider_refund_id=refund["id"],
            amount=amount, status="pending",
        ))
    db.add(AuditLog(
        hotel_id=membership.hotel_id, actor_user_id=membership.user_id,
        action="payment.refund_requested", entity_type="payment", entity_id=str(payment.id),
        details=json.dumps({"refund_id": refund.get("id"), "amount": str(amount)}),
    ))
    db.commit()
    return {"refund_id": refund.get("id"), "status": refund.get("status"), "amount": amount,
            "message": "Refund requested. Final refunded status is updated from the provider webhook."}


@router.post("/webhooks/razorpay")
async def razorpay_webhook(
    request: Request, db: Session = Depends(get_db),
    signature: str | None = Header(default=None, alias="X-Razorpay-Signature"),
    event_id: str | None = Header(default=None, alias="X-Razorpay-Event-Id"),
):
    raw = await request.body()
    try:
        payload = json.loads(raw)
    except json.JSONDecodeError:
        raise HTTPException(400, "Invalid webhook JSON")
    event_type = payload.get("event", "unknown")
    entity = (
        payload.get("payload", {}).get("payment", {}).get("entity", {})
        or payload.get("payload", {}).get("refund", {}).get("entity", {})
    )
    order_id = entity.get("order_id")
    provider_payment_id = entity.get("payment_id") or entity.get("id")
    payment = None
    if order_id:
        payment = db.scalar(select(Payment).where(
            Payment.provider == "razorpay", Payment.provider_reference == order_id
        ))
    if not payment and provider_payment_id:
        payment = db.scalar(select(Payment).where(Payment.provider_payment_id == provider_payment_id))
    if not payment:
        raise HTTPException(404, "Payment order not found")
    _, _, webhook_secret = _razorpay_credentials(db, payment.hotel_id)
    if not webhook_secret:
        raise HTTPException(503, "Payment webhook secret is not configured for this hotel")
    expected = hmac.new(webhook_secret.encode(), raw, hashlib.sha256).hexdigest()
    if not signature or not hmac.compare_digest(expected, signature):
        raise HTTPException(400, "Invalid webhook signature")
    event_id = event_id or hashlib.sha256(raw).hexdigest()
    duplicate = db.scalar(select(WebhookEvent).where(
        WebhookEvent.provider == "razorpay", WebhookEvent.event_id == event_id
    ))
    if duplicate:
        return {"received": True, "duplicate": True}

    if event_type == "payment.captured":
        if int(entity.get("amount", -1)) != int(payment.amount * 100) or entity.get("currency") != "INR":
            raise HTTPException(400, "Payment amount or currency mismatch")
        payment.status = "success"
        payment.provider_payment_id = entity.get("id") or payment.provider_payment_id
        reservation = db.scalar(select(Reservation).where(
            Reservation.id == payment.reservation_id, Reservation.hotel_id == payment.hotel_id
        ).with_for_update())
        if reservation and reservation.status == "pending_payment":
            hold_live = reservation.hold_expires_at is None or reservation.hold_expires_at > datetime.now(timezone.utc)
            if hold_live:
                reservation.status = "confirmed"
                allocations = db.scalars(select(ReservationRoom).where(
                    ReservationRoom.reservation_id == reservation.id,
                    ReservationRoom.hotel_id == reservation.hotel_id,
                    ReservationRoom.allocation_status == "held",
                )).all()
                for allocation in allocations:
                    allocation.allocation_status = "confirmed"
                guest = db.get(Guest, reservation.guest_id)
                allocation = allocations[0] if allocations else None
                room = db.get(Room, allocation.room_id) if allocation else None
                hotel = db.get(Hotel, payment.hotel_id)
                event_payload = {
                    "hotel_id": str(payment.hotel_id),
                    "hotel_name": hotel.name if hotel else "",
                    "booking_reference": reservation.booking_reference,
                    "guest_name": guest.name if guest else "Guest",
                    "guest_email": guest.email if guest else None,
                    "guest_phone": guest.phone if guest else None,
                    "check_in": str(reservation.check_in),
                    "check_out": str(reservation.check_out),
                    "status": "confirmed",
                    "total_amount": str(reservation.total_amount),
                    "room_number": room.room_number if room else "",
                }
                body = (
                    f"Your reservation {reservation.booking_reference} is confirmed. "
                    f"Stay: {reservation.check_in} to {reservation.check_out}. "
                    f"Amount: INR {reservation.total_amount}."
                )
                if guest and guest.email and settings.SMTP_HOST and settings.SMTP_FROM_EMAIL:
                    db.add(NotificationOutbox(
                        hotel_id=payment.hotel_id, event_type="booking.confirmed", channel="email",
                        recipient=guest.email,
                        payload={"subject": f"Booking confirmed {reservation.booking_reference}", "body": body, "event": event_payload},
                    ))
                integration = db.scalar(select(HotelIntegration).where(HotelIntegration.hotel_id == payment.hotel_id))
                if guest and guest.whatsapp_opt_in and guest.phone and integration and integration.whatsapp_access_token_encrypted and integration.whatsapp_phone_number_id and integration.whatsapp_booking_template_name:
                    db.add(NotificationOutbox(
                        hotel_id=payment.hotel_id, event_type="booking.confirmed", channel="whatsapp",
                        recipient=guest.phone, payload={"body": body, "event": event_payload},
                    ))
                if settings.N8N_BOOKING_WEBHOOK_URL:
                    db.add(NotificationOutbox(
                        hotel_id=payment.hotel_id, event_type="booking.confirmed", channel="n8n",
                        payload={"event": "booking.confirmed", "data": event_payload},
                    ))
            else:
                reservation.status = "cancelled"
                allocations = db.scalars(select(ReservationRoom).where(
                    ReservationRoom.reservation_id == reservation.id,
                    ReservationRoom.hotel_id == reservation.hotel_id,
                    ReservationRoom.allocation_status == "held",
                )).all()
                for allocation in allocations:
                    allocation.allocation_status = "released"
                db.add(AuditLog(
                    hotel_id=payment.hotel_id, action="payment.late_capture",
                    entity_type="payment", entity_id=str(payment.id),
                    details="Payment captured after booking hold expiry; booking cancelled and manual refund/reconciliation required.",
                ))
    elif event_type == "payment.failed":
        if payment.status != "success":
            payment.status = "failed"
    elif event_type in {"refund.processed", "refund.failed"}:
        refund_id = entity.get("id")
        refund_row = db.scalar(select(PaymentRefund).where(
            PaymentRefund.provider_refund_id == refund_id,
            PaymentRefund.payment_id == payment.id,
        ).with_for_update()) if refund_id else None
        if not refund_row and refund_id:
            refund_amount = Decimal(int(entity.get("amount", 0))) / Decimal(100)
            if refund_amount > 0:
                refund_row = PaymentRefund(
                    payment_id=payment.id,
                    provider_refund_id=refund_id,
                    amount=refund_amount,
                    status="processed" if event_type == "refund.processed" else "failed",
                    processed_at=datetime.now(timezone.utc) if event_type == "refund.processed" else None,
                )
                db.add(refund_row)
                db.flush()
        if refund_row:
            if event_type == "refund.processed":
                refund_row.status = "processed"
                refund_row.processed_at = datetime.now(timezone.utc)
            else:
                refund_row.status = "failed"
            processed_refunds = db.scalars(select(PaymentRefund).where(
                PaymentRefund.payment_id == payment.id,
                PaymentRefund.status == "processed",
            )).all()
            payment.refunded_amount = min(
                payment.amount, sum((row.amount for row in processed_refunds), Decimal("0.00"))
            )
            if payment.refunded_amount >= payment.amount:
                payment.status = "refunded"
    else:
        db.add(WebhookEvent(provider="razorpay", event_id=event_id, event_type=event_type))
        db.commit()
        return {"received": True, "ignored": True}

    db.add(WebhookEvent(provider="razorpay", event_id=event_id, event_type=event_type))
    try:
        db.commit()
    except IntegrityError:
        db.rollback()
        return {"received": True, "duplicate": True}
    return {"received": True, "processed": True}
