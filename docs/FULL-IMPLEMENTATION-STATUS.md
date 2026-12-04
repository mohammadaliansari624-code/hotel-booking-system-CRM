# BookFlow AI — Consolidated Implementation Status

This guide covers the complete implementation currently present in this project ZIP. It is an implementation handoff, **not a production certification**.

## Product scope implemented

BookFlow AI is a single-hotel installation. Each hotel client receives a separate project, database and deployment. The public website uses `/hotel/{slug}`; the dashboard has no hotel switcher. Staff memberships and roles remain as internal hotel access control.

### Hotel operations
- Hotel profile and timezone settings.
- Physical room inventory and room categories.
- Daily rate calendar with date-range pricing, stop-sell and minimum-stay rules. Public availability and reservation totals use the date-specific rates when configured.
- Availability search and transactional allocation of one physical room per reservation.
- Reservation list, cancellation, check-in, check-out and no-show transitions.
- Hotel team memberships, one-time invitations and role changes.
- Roles: owner, admin, manager and staff.

### Payments
- Per-hotel Razorpay key ID, secret and webhook secret, encrypted at rest.
- Razorpay order creation and public checkout.
- Server-side webhook signature validation and payment state transitions.
- Duplicate webhook event protection.
- Refund request endpoint and provider refund event tracking.
- Partial and full refund accounting.
- Late-capture detection: a payment captured after a booking hold expires does not silently revive the booking; manual reconciliation/refund is required.

### WhatsApp
- Per-hotel WhatsApp phone number ID, WABA ID, access token, verify token and approved booking-confirmation template settings.
- Encrypted storage for WhatsApp access and verify tokens.
- Meta webhook signature validation using the platform-level `META_APP_SECRET`.
- Transactional WhatsApp notifications are queued only when the guest explicitly opts in to WhatsApp booking updates.
- Inbound messages routed to the hotel using `phone_number_id`.
- Conversation storage, status changes and a dashboard inbox.
- Staff replies use that hotel's WhatsApp credentials; free-form replies are subject to Meta's 24-hour customer-service window, with an approved-template endpoint for outside-window messages.
- Basic greeting / booking-enquiry guidance.
- Booking enquiries do not create a reservation from free-form text. Guests must finish the website booking flow or staff must confirm availability through the dashboard.

### Notifications and automation
- Transactional notification outbox created in the booking transaction; online payment capture enqueues a separate booking-confirmed notification.
- Separate email, WhatsApp and n8n delivery jobs.
- Exponential retry delay and terminal failure after configured attempts.
- Booking-hold expiry worker.
- Audit log records for selected sensitive operations.

### Security baseline
- Argon2 password hashing and JWT authentication.
- Hotel membership checks and role-based endpoint access.
- Hotel-scoped queries inside the dedicated single-hotel database.
- Write-only encrypted integration secrets.
- Basic process-local request throttling for login, registration, booking creation, payment-order and webhook endpoints.
- Basic security response headers.

## New migrations

Run the full chain from the backend folder:

`0001_initial` → `0002_audit_webhooks` → `0003_whatsapp_inbound` → `0004_saas_operations` → `0005_payment_refunds` → `0006_team_invitations` → `0007_payment_refund_records` → `0008_room_rate_calendar` → `0009_whatsapp_templates` → `0010_guest_whatsapp_consent` → `0011_housekeeping_tasks` → `0012_hotel_website_content` → `0013_room_category_details` → `0014_room_cleaning_status`

Command:

```powershell
alembic upgrade head
```

Do not manually create the tables when using Alembic.

## Environment setup

Copy `backend/.env.example` to `backend/.env` and configure:
- `DATABASE_URL`
- `SECRET_KEY`
- `CORS_ORIGINS`
- `INTEGRATION_ENCRYPTION_KEY`
- `META_APP_SECRET`
- `WHATSAPP_API_VERSION`
- `SMTP_HOST`, `SMTP_PORT`, `SMTP_USERNAME`, `SMTP_PASSWORD`, `SMTP_FROM_EMAIL`
- `N8N_BOOKING_WEBHOOK_URL`, `N8N_WEBHOOK_SECRET`
- `BOOKING_HOLD_MINUTES`, `OUTBOX_MAX_ATTEMPTS`

Generate an encryption key once and keep it backed up:

```powershell
python -c "from cryptography.fernet import Fernet; print(Fernet.generate_key().decode())"
```

Put the result in `INTEGRATION_ENCRYPTION_KEY`. **Do not rotate or lose this key casually**: existing encrypted hotel credentials cannot be decrypted without it.

Hotel owners configure Razorpay and WhatsApp credentials plus an approved booking template name/language in Dashboard → Settings. Secrets are write-only and the API never returns their plaintext values. Configure the approved template with six body placeholders in this order: guest name, booking reference, check-in, check-out, room number, total amount.

`META_APP_SECRET` is platform-level because the Meta webhook signature belongs to the Meta app that receives the callback. The per-hotel `WHATSAPP_VERIFY_TOKEN` is configured in the hotel settings and is used for webhook verification. If you operate one Meta app for multiple connected hotel phone numbers, configure the callback and subscription for that app.

## Background workers

Run both workers on a schedule (e.g. every minute). They are separate processes; the API does not automatically start them.

From the `backend` directory:

```powershell
python -m scripts.expire_booking_holds
python -m scripts.process_outbox
```

For a production deployment, use a scheduler/worker service rather than relying on a developer terminal. Monitor failed outbox rows and late-captured payments.

## Frontend routes

- `/login`, `/register`, `/accept-invitation`
- `/hotel/{slug}` public booking page
- `/app` overview
- `/app/inventory` room inventory
- `/app/rates` daily rate calendar
- `/app/reservations` reservation operations
- `/app/payments` payments and refunds
- `/app/whatsapp` WhatsApp inbox
- `/app/team` team access
- `/app/settings` hotel profile and integrations

## API groups

- `/api/v1/auth/*`
- `/api/v1/hotels/*`
- `/api/v1/hotel-settings/*` (including audit-log reads for owners/admins)
- `/api/v1/team/*`
- `/api/v1/room-types`, `/api/v1/rooms`
- `/api/v1/rates/*`
- `/api/v1/public/hotels/*`
- `/api/v1/reservations/*`
- `/api/v1/payments*`
- `/api/v1/whatsapp-inbox/*`
- `/api/v1/webhooks/whatsapp`
- `/api/v1/webhooks/razorpay`
- `/api/v1/integrations/status`

## Deliberate limitations and remaining production gates

These are not hidden or considered complete:
1. Rate limiting is process-local. It is not shared across multiple API instances; use Redis-backed throttling or a WAF at the edge before scaling.
2. JWT is stored in browser localStorage in this frontend. An HttpOnly secure-cookie session design and refresh-token rotation are still needed for a hardened public SaaS.
3. Email verification, password reset, account recovery and invitation email delivery are not implemented. Invitations return a one-time token/link for the owner to share securely; existing users must also authenticate with their current password when accepting.
4. No PostgreSQL Row-Level Security policies are installed. Application-level tenant scoping is present, but RLS should be added before treating tenant isolation as a strong security boundary.
5. WhatsApp templates can be sent only after approved templates are configured in Meta. The UI does not manage template approval. The booking outbox uses the configured approved booking template; business-initiated messages outside the customer-service window require approved templates.
6. WhatsApp chat does not complete or confirm bookings automatically. No AI booking agent, conversation assignment UI or staff notification rules exist yet.
7. SMTP and n8n are platform-level integrations in this version; WhatsApp and Razorpay are hotel-specific.
8. No OTA/channel-manager sync, multi-room single reservation, tax/fee engine, discount/coupon engine, invoicing/GST workflow, accounting export or subscription billing is included.
9. Refunds are requested through Razorpay and reconciled through provider webhooks. A late payment capture after a hold expires requires staff review; no automatic refund policy engine exists.
10. Outbox is at-least-once delivery. A process crash after a provider accepts a message but before the database commits can cause a duplicate send. Add provider idempotency where available and monitor retries.
11. No external provider credentials, live Meta webhook, Razorpay sandbox, PostgreSQL migration or frontend production build has been validated in this artifact session.

## Deployment baseline

- Deploy frontend and backend separately.
- Use HTTPS for both.
- Use managed PostgreSQL with automated backups and point-in-time recovery where available.
- Set exact production CORS origins; do not use `*` with credentials.
- Store secrets in the hosting provider's secret manager, never in Git.
- Run migrations as a release step, not on every web worker boot.
- Run the expiry and outbox workers on a schedule and alert on failures.
- Configure Meta and Razorpay webhooks to the public HTTPS backend URLs.
- Use Razorpay test mode and Meta test assets first.
- Configure monitoring, log retention, backups and an incident/refund process before accepting real guests.

## Testing phase (intentionally deferred)

The user requested that implementation be completed before beginning the systematic test phase. Therefore, this batch has not been represented as fully tested. The next phase should cover migration on a clean database, auth/RBAC, tenant boundary tests, room-overlap concurrency, rate-calendar pricing, hold expiry, Razorpay order/webhook/refund events, WhatsApp signature/routing/inbox, outbox retries, frontend production build and end-to-end booking journeys.


## Single-hotel update additions (2026-11-28)

The installation now enforces a single hotel context server-side, removes the browser hotel switcher, makes the root URL the customer website, and makes first registration a one-time installation bootstrap. Internal staff roles and invitations remain because they are required for hotel operations.

Additional modules:
- Editable public website content in Hotel Settings.
- Guest directory and business summary reports.
- Housekeeping task management and room cleaning status.
- Checkout automatically creates a housekeeping task and marks the room dirty; completing the task marks it clean.
- Dirty rooms are excluded from online availability and new allocations.
- Room categories support an image URL, bed type, room size and amenities.
- Public booking lookup requires both booking reference and guest phone.

The update report in `docs/IMPLEMENTATION-UPDATE.md` records what is still missing and what was not tested. This is not a production certification.

## Pending feature completion batch (2026-11-29)

The previous pending-feature list is superseded by [`PENDING-FEATURES-IMPLEMENTED.md`](PENDING-FEATURES-IMPLEMENTED.md). This batch adds configurable GST and coupon calculations, dining menu/table requests, customer cancellation/refund-review requests, Ollama-grounded WhatsApp assistant with human handoff, guest lifecycle scheduling, consent-based marketing opt-in/out, direct staff WhatsApp housekeeping alerts, and authenticated image uploads. Migration head is now `0015_hospitality_commerce`.

The remaining limitations are OTA/channel-manager sync, dynamic pricing, self-check-in, restaurant seating capacity management, full GST invoicing/accounting, cloud media storage, and automated provider refunds. Live external integrations and PostgreSQL migrations still require the hotel's credentials and local/staging environment verification.
