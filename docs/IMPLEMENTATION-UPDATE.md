# Implementation update — Single-hotel Hotel Management & Booking Automation

## Architecture decision

- One independent project, database and deployment per hotel client.
- No hotel switcher in the dashboard.
- API hotel context is resolved server-side from the authenticated staff account; clients no longer select an `X-Hotel-ID`.
- First registration is installation bootstrap only. Additional accounts are hotel staff and retain owner/admin/manager/staff role checks.
- Existing booking, inventory, rates, payments, refunds, WhatsApp inbox, notifications and staff access modules are retained.

## Implemented in this update

### Customer website
- Reworked the public hotel page into the root customer website (`/`) and `/hotel/{slug}` alias, with navigation, hero, direct booking search, room availability cards, room details, about, amenities, dining, offers, gallery, testimonials, nearby attractions, FAQs, My Bookings lookup and contact/directions.
- Website content is editable from Hotel Settings and stored on the Hotel record.
- Room categories now support image URL, bed type, room size and amenities.
- Booking lookup requires booking reference plus the original guest phone number.

### Unified admin
- Removed multi-hotel selection and workspace language.
- Added Guest Directory API and page.
- Added Reports Summary API and page (room occupancy today, booking counts, collected revenue, pending payments and guest count).
- Added Housekeeping Task API and task board.
- Added room cleaning status (`clean`, `dirty`, `inspected`).
- Checking out a reservation marks its allocated room dirty and creates a pending housekeeping task. Completing the task marks the room clean.
- Existing staff access remains because the requested hotel management system needs staff roles and permissions; it is an internal hotel feature, not SaaS tenant administration.

### Existing systems preserved
- Room inventory and room type creation.
- Date-wise rates and stop-sell/minimum-stay controls.
- Availability and transactional room allocation.
- Reservation lifecycle and check-in/check-out/no-show.
- Razorpay payment and webhook/refund components.
- WhatsApp webhook, inbox, staff reply and notification outbox.
- Email/n8n outbox worker.

## Migrations added

- `0011_housekeeping_tasks`
- `0012_hotel_website_content`
- `0013_room_category_details`
- `0014_room_cleaning_status`

Apply with `alembic upgrade head` after backing up the database.

## Not implemented as complete workflows

- Dining menu management and table reservation.
- GST/tax line calculation and coupon/discount engine.
- Customer self-service cancellation and automated refund request journey.
- AI/LLM-powered WhatsApp hotel assistant with live function calling.
- Automated abandoned-booking recovery and consent-based marketing campaign manager.
- Scheduled pre-arrival/check-in/check-out/during-stay/post-stay lifecycle scheduler beyond existing booking/payment outbox events.
- Automated WhatsApp/push staff notifications for housekeeping task assignments.
- Dynamic pricing, OTA channel manager synchronization, self check-in, voice assistant and loyalty program.
- Dedicated file/image upload and media library; website and room images currently use HTTPS URLs configured by the hotel.

Do not present these gaps as implemented. Live WhatsApp and Razorpay behavior depends on valid provider credentials, approved templates, webhook setup, public HTTPS callback URLs and end-to-end verification.

## Validation performed in this update

- Python source AST parsing: passed for all backend `.py` files.
- Backend tests: 4 passed in the available validation environment using SQLite and temporary pure-Python dependencies. PostgreSQL-specific migrations and booking concurrency were not exercised.
- Frontend JS/JSX parsing: 21 source files passed Babel parser syntax validation.
- Frontend production build: not verified. The uploaded `node_modules` contains Windows Rollup binaries, while this environment is Linux; Vite could not load `@rollup/rollup-linux-x64-gnu`. Run `npm install` and `npm run build` on Windows.
- PostgreSQL migration execution: not run here.
- Live WhatsApp and Razorpay tests: not run here.

## Follow-up implementation batch (2026-11-29)

The earlier "Not implemented as complete workflows" list above was accurate for the prior archive and is superseded by `PENDING-FEATURES-IMPLEMENTED.md`. This follow-up adds those workflows at API and UI level, with limitations and configuration requirements documented there. Validation results are in `VALIDATION-2026-11-29.md`.
