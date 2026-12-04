"""Schedule and enqueue hotel guest lifecycle messages. Run every minute via cron/Task Scheduler."""
from datetime import datetime, timedelta, timezone, time
from zoneinfo import ZoneInfo
from sqlalchemy import select
from sqlalchemy.exc import IntegrityError

from app.core.database import SessionLocal
from app.models import (
    Reservation, Guest, Hotel, Payment, AutomationRun, NotificationOutbox, CancellationRequest,
)


def event_schedule(reservation, hotel):
    tz = ZoneInfo(hotel.timezone or "Asia/Kolkata")
    checkin = datetime.combine(reservation.check_in, time(9, 0), tzinfo=tz)
    checkout = datetime.combine(reservation.check_out, time(8, 0), tzinfo=tz)
    events = [
        ("pre_arrival_24h", checkin - timedelta(hours=24)),
        ("checkin_day", checkin),
        ("checkout_day", checkout),
        ("post_stay_review", checkout + timedelta(days=1)),
    ]
    if reservation.check_out > reservation.check_in + timedelta(days=1):
        events.append(("during_stay", checkin + timedelta(days=1)))
    return events


def message_for(event_type, reservation, hotel):
    ref = reservation.booking_reference
    if event_type == "pre_arrival_24h":
        return f"Your stay at {hotel.name} is tomorrow. Booking {ref}: check-in {reservation.check_in}, check-out {reservation.check_out}. Please contact reception for arrival assistance."
    if event_type == "checkin_day":
        return f"Welcome to {hotel.name}. We look forward to your arrival today for booking {ref}. Please contact reception if you need directions or assistance."
    if event_type == "during_stay":
        return f"We hope you are enjoying your stay at {hotel.name}. Reply to this message if you need housekeeping or guest assistance."
    if event_type == "checkout_day":
        return f"A reminder from {hotel.name}: checkout for booking {ref} is scheduled today. Please contact reception if you need assistance."
    if event_type == "post_stay_review":
        return f"Thank you for staying at {hotel.name}. We value your feedback. Please share your experience with our team."
    if event_type == "payment_reminder":
        return f"Your booking {ref} at {hotel.name} is awaiting payment. Complete payment through the secure booking page before your room hold expires."
    return f"You recently started a booking at {hotel.name}. You can check current availability and book directly on the hotel's website."


def enqueue_for_guest(db, reservation, guest, hotel, event_type, body):
    is_marketing = event_type == "abandoned_booking_recovery"
    if guest.email and (not is_marketing or guest.marketing_opt_in):
        db.add(NotificationOutbox(hotel_id=hotel.id, event_type=f"guest.{event_type}", channel="email", recipient=guest.email, payload={"subject": f"{hotel.name} — stay update", "body": body}))
    if guest.whatsapp_opt_in and guest.phone and (not is_marketing or guest.marketing_opt_in):
        db.add(NotificationOutbox(hotel_id=hotel.id, event_type=f"guest.{event_type}", channel="whatsapp", recipient=guest.phone, payload={"body": body, "event": {"guest_name": guest.name, "booking_reference": reservation.booking_reference, "check_in": str(reservation.check_in), "check_out": str(reservation.check_out), "total_amount": str(reservation.total_amount)}}))
    if event_type in {"pre_arrival_24h", "checkin_day", "checkout_day"}:
        db.add(NotificationOutbox(hotel_id=hotel.id, event_type=f"staff.{event_type}", channel="n8n", payload={"event": f"staff.{event_type}", "data": {"hotel_id": str(hotel.id), "booking_reference": reservation.booking_reference, "guest_name": guest.name, "guest_phone": guest.phone, "check_in": str(reservation.check_in), "check_out": str(reservation.check_out), "room_operation": event_type}}))


def run():
    now = datetime.now(timezone.utc)
    with SessionLocal() as db:
        reservations = db.scalars(select(Reservation).where(Reservation.status.in_(["confirmed", "checked_in", "pending_payment", "cancelled"]))).all()
        for reservation in reservations:
            hotel = db.get(Hotel, reservation.hotel_id)
            guest = db.get(Guest, reservation.guest_id)
            if not hotel or not guest:
                continue
            schedules = []
            if reservation.status in {"confirmed", "checked_in"}:
                schedules.extend(event_schedule(reservation, hotel))
            elif reservation.status == "pending_payment" and reservation.hold_expires_at:
                schedules.append(("payment_reminder", reservation.created_at + timedelta(minutes=5)))
            elif reservation.status == "cancelled" and reservation.hold_expires_at and reservation.hold_expires_at <= now:
                payment = db.scalar(select(Payment).where(Payment.reservation_id == reservation.id, Payment.status == "success"))
                cancellation = db.scalar(select(CancellationRequest.id).where(CancellationRequest.reservation_id == reservation.id, CancellationRequest.status == "approved"))
                if not payment and not cancellation:
                    schedules.append(("abandoned_booking_recovery", reservation.created_at + timedelta(hours=2)))
            for event_type, local_time in schedules:
                scheduled = local_time.astimezone(timezone.utc)
                if scheduled < now - timedelta(days=3):
                    continue
                exists = db.scalar(select(AutomationRun.id).where(AutomationRun.reservation_id == reservation.id, AutomationRun.event_type == event_type))
                if not exists:
                    db.add(AutomationRun(hotel_id=hotel.id, reservation_id=reservation.id, event_type=event_type, scheduled_for=scheduled))
        db.commit()

        due = db.scalars(select(AutomationRun).where(AutomationRun.processed_at.is_(None), AutomationRun.scheduled_for <= now).order_by(AutomationRun.scheduled_for).with_for_update(skip_locked=True).limit(100)).all()
        processed = 0
        for run in due:
            reservation = db.get(Reservation, run.reservation_id)
            hotel = db.get(Hotel, run.hotel_id)
            guest = db.get(Guest, reservation.guest_id) if reservation else None
            if reservation and hotel and guest:
                # Do not send stay lifecycle messages after a guest-initiated cancellation.
                if run.event_type not in {"payment_reminder", "abandoned_booking_recovery"} and reservation.status not in {"confirmed", "checked_in", "checked_out"}:
                    run.processed_at = now
                    continue
                body = message_for(run.event_type, reservation, hotel)
                enqueue_for_guest(db, reservation, guest, hotel, run.event_type, body)
            run.processed_at = now
            processed += 1
        db.commit()
        print({"scheduled_or_processed": processed, "due": len(due)})


if __name__ == "__main__":
    run()
