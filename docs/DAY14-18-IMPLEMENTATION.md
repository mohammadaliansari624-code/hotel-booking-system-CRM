# BookFlow AI — Days 14–18

This batch extends the Day 1–13 project. It does not make the application production-ready.

## Day 14 — Razorpay Checkout on the public booking page
- The public booking page now creates an online reservation and requests a Razorpay order from FastAPI.
- Razorpay Checkout is loaded by the browser only after the guest chooses online payment.
- Amount and currency come from the server-created order. The browser never calculates or submits the payable amount.
- Razorpay success callback is not treated as proof of payment; the UI waits for the server-side webhook to update payment and reservation status.

## Day 15 — Payment status and retry UX
- Public payment-status endpoint: `GET /api/v1/public/hotels/{slug}/reservations/{reference}/payment-status`.
- UI polls the endpoint after checkout and displays confirmed, pending, failed, or expired messaging.
- A retry button reopens checkout while the booking hold is still live.
- Do not tell a guest to pay again when the provider says success but the webhook has not yet updated the booking.

## Day 16 — Payment state hardening
- Payment-order endpoint rejects expired holds.
- A late captured payment does not resurrect a cancelled/expired reservation. The payment is recorded as successful and must be manually reconciled/refunded.
- A later `payment.failed` event does not downgrade an already successful payment.
- Provider webhook remains the source of truth for reservation confirmation.

## Day 17 — Incoming WhatsApp webhook
- `GET /api/v1/webhooks/whatsapp` handles Meta webhook verification.
- `POST /api/v1/webhooks/whatsapp` receives incoming messages, deduplicates by WhatsApp message ID, and stores text messages in `whatsapp_inbound_messages`.
- Configure `WHATSAPP_VERIFY_TOKEN` and `META_APP_SECRET`.
- In production, the POST endpoint refuses to operate without `META_APP_SECRET` and validates `X-Hub-Signature-256`.

## Day 18 — WhatsApp enquiry flow and templates
- Basic reply guidance recognises greetings and booking-intent words, then asks the guest to send dates, guest counts and room preference.
- `send_whatsapp_template()` sends a pre-approved WhatsApp template by name and language code.
- Template delivery requires a template approved in the connected WhatsApp Business Account.
- The inbound flow does **not** create a reservation automatically. The guest must complete the website booking flow; this avoids inventing dates, room categories, prices or availability from unstructured chat text.

## Environment variables
Add these values to `backend/.env` (never commit real secrets):
- `WHATSAPP_VERIFY_TOKEN`: a long random string used for Meta webhook verification.
- `META_APP_SECRET`: Meta App Secret used to validate inbound webhook signatures.
- Existing Razorpay and WhatsApp access token / phone number ID values remain required for live provider calls.

## Migration
Run from the `backend` directory after setting `DATABASE_URL`:

```powershell
alembic upgrade head
```

This adds `whatsapp_inbound_messages`. The migration chain is:
`0001_initial` → `0002_audit_webhooks` → `0003_whatsapp_inbound`.

## Meta webhook setup
- Callback URL: `https://YOUR_API_HOST/api/v1/webhooks/whatsapp`
- Verify token: exact value of `WHATSAPP_VERIFY_TOKEN`
- Subscribe to the `messages` webhook field.
- Set `META_APP_SECRET` from the Meta app settings.
- Use a publicly reachable HTTPS API URL; localhost will not receive Meta callbacks without a secure tunnel.

## Important limitations — do not sell these as finished features
1. WhatsApp credentials are currently platform-global, not per-hotel. This supports a shared platform number, not independent hotel-owned WhatsApp numbers.
2. Inbound messages are stored, but there is no staff inbox UI, assignment workflow, conversation state machine, or tenant routing.
3. Booking chat is guided enquiry only. It does not create or confirm reservations.
4. Template sending helper exists, but no admin UI or template approval workflow exists.
5. Razorpay checkout requires real test credentials and a browser-based sandbox test. Webhook confirmation must be tested through Razorpay test events.
6. No automated refund flow exists for late captured payments after a booking hold expires.
7. Background notifications are still best-effort and do not have a durable retry/outbox worker.

## Verification status
The archive was checked for ZIP integrity and the backend Python files were syntax-compiled. These checks do not prove database migration success, API correctness, Meta webhook delivery, or Razorpay sandbox success. Complete the test checklist before taking real bookings.


## Consolidated implementation additions
The later consolidated release adds per-hotel WhatsApp credentials and a configured approved booking template. Booking notification outbox sends the approved template (not free-form business-initiated text). Configure a Meta-approved template with six body variables in this exact order: guest name, booking reference, check-in, check-out, room number, total amount. See `FULL-IMPLEMENTATION-STATUS.md`.
