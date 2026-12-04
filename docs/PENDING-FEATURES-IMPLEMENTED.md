# Pending Features Implementation — 2026-11-29

This update extends the single-hotel installation. Existing inventory, room rates, reservation allocation, Razorpay, WhatsApp inbox and housekeeping flows are retained.

## Implemented in this batch

### GST and coupon engine
- Hotel profile now stores a GST percentage and optional GSTIN.
- Booking totals are calculated server-side as: `subtotal - discount + GST`.
- GST is calculated on the discounted taxable subtotal and rounded to paise.
- Coupons support percentage or fixed discounts, minimum booking amount, maximum discount, start/end time, usage limit and active/inactive status.
- Coupon usage is locked and incremented inside the reservation transaction; expired online holds release the coupon usage count.
- Customer booking form accepts a coupon code; the public validation endpoint can preview a coupon against a subtotal.
- This is a configurable tax calculation, not a tax advisory, GST return filing or full tax invoice system. Hotel owner/accountant must configure the correct rate and verify applicable Indian tax rules.

### Dining
- Public menu endpoint and menu section on the hotel website.
- Admin can create, publish/hide and delete menu items with price, category, description, image URL and vegetarian flag.
- Guests can request a table with date, time, party size and special request.
- Admin can confirm or cancel requests; guests can receive email and optional WhatsApp updates.
- Table requests are requests, not a capacity-aware restaurant seating engine. The hotel still confirms seating availability.

### Cancellation and refunds
- Customer can look up a booking using booking reference and the booking phone number, then submit a cancellation request for future confirmed/pending-payment bookings.
- Admin/manager can approve or reject requests. Approval releases room allocations and notifies the guest.
- If a payment was captured, the response explicitly flags that a refund must be initiated/reviewed from the existing Payments → Refund workflow. Refund is never marked successful just because cancellation was approved.
- Same-day, past and checked-in bookings require direct hotel assistance.

### WhatsApp AI assistant
- Inbound WhatsApp messages are answered by an optional local Ollama model (`OLLAMA_BASE_URL`, `OLLAMA_MODEL`, default `qwen3:4b`).
- Context is assembled from hotel profile, amenities, dining menu, room categories, current date-specific rates and inventory when the guest supplies two ISO dates (`YYYY-MM-DD`).
- The assistant is explicitly prohibited from creating/confirming/cancelling bookings or taking payments. Guests are sent to the website's secure booking engine.
- If Ollama is unavailable, a deterministic fallback reply is used.
- `HUMAN` / `agent` / `reception` requests mark the conversation pending and enqueue a human-handoff event to n8n.
- `STOP` / `UNSUBSCRIBE` opts the guest out of marketing messages. Transactional messages remain governed by the separate WhatsApp booking-update consent.

### Guest lifecycle automations
- Added idempotent `automation_runs` scheduling for pre-arrival (24h), check-in day, during stay (when stay is longer than one night), checkout day and post-stay follow-up.
- Pending online bookings get a payment reminder while the hold is active.
- Expired unpaid booking holds can get one abandoned-booking recovery message after two hours, but only when marketing consent is recorded.
- Email messages are transactional; WhatsApp messages require WhatsApp opt-in and an approved general notification template. Abandoned-booking and campaign messages additionally require marketing opt-in and an approved marketing template.
- Jobs are queued to the existing notification outbox; delivery/retries are handled by the existing outbox worker.

### Staff notifications
- Staff phone number can be entered during invitation or updated from Hotel Staff.
- Housekeeping assignment/reassignment queues a WhatsApp alert to the assigned staff member when a phone number and approved general notification template are configured; n8n receives a parallel event for external staff routing.

### Media uploads
- Added authenticated image upload endpoint for JPG, PNG, WEBP and GIF with file signature validation and a configurable size limit.
- Images are stored under `UPLOAD_DIR/<hotel_id>/` and served from `/uploads/...`.
- Use the returned absolute URL in room and website settings.
- Storage is local filesystem storage; production deployments must attach persistent storage or replace it with object storage/CDN. Do not rely on ephemeral container disks.

## New API groups

- `/api/v1/dining/menu`, `/api/v1/dining/reservations`
- `/api/v1/public/hotels/{slug}/dining/menu`, `/api/v1/public/hotels/{slug}/dining/reservations`
- `/api/v1/coupons`, `/api/v1/public/hotels/{slug}/coupons/{code}/validate`
- `/api/v1/cancellation-requests`, `/api/v1/public/hotels/{slug}/reservations/{reference}/cancellation-requests`
- `/api/v1/marketing/campaigns`, `/api/v1/public/hotels/{slug}/marketing/unsubscribe`
- `/api/v1/media/upload`, `/uploads/...`
- `/api/v1/team/{membership_id}/contact`

## New migration

`0015_hospitality_commerce` follows `0014_room_cleaning_status` and adds tax/consent/staff contact columns plus coupons, dining, cancellation and automation tables.

Apply from `backend`:

```powershell
..\.venv\Scripts\python.exe -m alembic upgrade head
```

Back up PostgreSQL before applying migrations.

## Required configuration and scheduled jobs

- `OLLAMA_BASE_URL=http://127.0.0.1:11434`
- `OLLAMA_MODEL=qwen3:4b`
- `PUBLIC_WEBSITE_URL=https://your-hotel-domain.example`
- `PUBLIC_API_URL=https://your-api-domain.example`
- `UPLOAD_DIR=uploads` (use persistent storage in production)
- `MAX_UPLOAD_MB=5`

Install/run Ollama and pull the model (`ollama pull qwen3:4b`) if local AI replies are required. The backend must be able to reach `OLLAMA_BASE_URL` (a remote backend container cannot use its own `127.0.0.1` to reach Ollama running on your Windows PC). If the model is not running, webhook replies use the deterministic fallback.

Run these two backend jobs every minute using Windows Task Scheduler / cron / a worker service:

```powershell
..\.venv\Scripts\python.exe -m scripts.schedule_guest_automations
..\.venv\Scripts\python.exe -m scripts.process_outbox
```

Run the booking-hold expiry worker at least every minute too:

```powershell
..\.venv\Scripts\python.exe -m scripts.expire_booking_holds
```

## WhatsApp template setup

Templates must be approved in the connected WhatsApp Business Account. Configure in Dashboard → Settings:
- Booking template: existing six body placeholders used by booking notifications.
- General notification template: one body variable `{{1}}` for guest lifecycle, dining, cancellation and staff messages.
- Marketing template: one body variable `{{1}}`, approved as a marketing template, used only for opted-in marketing/abandoned-booking messages.

Staff WhatsApp alerts require a staff phone number on their user record (international format with country code, e.g. `919876543210`, without `+`) and the general notification template. n8n handoff events are still queued for human routing.

## Still not included / not certified

- OTA channel manager / Booking.com / MakeMyTrip / Agoda synchronization.
- Demand-based dynamic pricing, self check-in, voice assistant, loyalty points.
- Full GST invoice generation, e-invoicing, tax return/accounting export.
- Restaurant table capacity/seat map and kitchen POS/order management.
- Cloud object storage/CDN; uploads are local filesystem.
- Automated provider refunds on cancellation; owner/admin must review and initiate refund in Payments.
- Live Meta, Razorpay, SMTP, Ollama, n8n and PostgreSQL integration tests. These require the client's credentials and public webhook URLs.

No real external message/payment has been sent or verified in this artifact build.
