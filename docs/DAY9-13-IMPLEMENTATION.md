# BookFlow AI — Days 9 to 13

## Day 9 — Razorpay integration foundation
- Server-side Razorpay order creation from the reservation amount.
- Existing pending order is reused to reduce duplicate orders.
- Webhook verifies `X-Razorpay-Signature` against the raw request body using HMAC SHA-256.
- Handles `payment.captured` and `payment.failed`.
- Checks captured amount and INR currency before confirming reservation.
- Provider event IDs are stored for idempotency.

Endpoints:
- `POST /api/v1/public/hotels/{slug}/reservations/{booking_reference}/payment-order`
- `POST /api/v1/webhooks/razorpay`

## Day 10 — WhatsApp Cloud API
- Booking-created notification helper uses Meta Graph API when credentials are configured.
- Credentials remain server-side.
- Approved template messaging is not implemented; production-initiated messaging may require
  approved templates and valid opt-in under Meta policy.

## Day 11 — Email notifications
- SMTP helper supports TLS and authenticated SMTP.
- Booking-created confirmation is sent when SMTP is configured.
- Delivery failures are logged; durable retry queue is not included.

## Day 12 — n8n + booking hold expiry
- Booking-created event posts to configured n8n webhook.
- Optional shared secret is sent in `X-BookFlow-Webhook-Secret`.
- `backend/scripts/expire_booking_holds.py` cancels expired pending online bookings and
  releases their room allocations.
- Schedule this script externally every minute using Task Scheduler or cron.

## Day 13 — Operations and security foundation
- `webhook_events` table provides provider event idempotency.
- `audit_logs` table is created for future audit writes.
- `/api/v1/integrations/status` reveals configured/not-configured state only.
- Integration credentials are environment variables; do not commit secrets.

## Setup
1. Copy `backend/.env.example` to `.env` and set values.
2. Install backend requirements.
3. Run `alembic upgrade head`.
4. Configure Razorpay webhook at `/api/v1/webhooks/razorpay`, subscribe to
   `payment.captured` and `payment.failed`, and set the webhook secret.
5. Configure Meta WhatsApp Cloud API, SMTP and n8n.
6. Schedule the expiry script from the backend directory.

## Known gaps — not production-ready
- Razorpay frontend Checkout widget and full sandbox end-to-end verification are not included.
- Refunds, reconciliation, payment dispute handling and robust webhook retry/monitoring remain.
- Booking expiry depends on an external scheduler actually running.
- WhatsApp template messaging and opt-in management remain.
- SMTP and n8n sends are best-effort background tasks, not a durable outbox with retries.
- Audit table exists but not every sensitive action writes audit rows yet.
- PostgreSQL RLS, rate limiting, CAPTCHA, secure guest identity verification, backups,
  alerting, secret rotation and security review remain mandatory before production.
