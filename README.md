# BookFlow AI — Single-Hotel Management & Booking Automation

BookFlow AI is a dedicated hotel installation built with React + Vite, FastAPI, PostgreSQL, SQLAlchemy and Alembic. Each hotel client receives a separate project, database and deployment. This repository is not a shared SaaS: the browser cannot switch between hotels, and the API resolves the signed-in staff member's hotel on the server.

The first registration initializes the single hotel owner. Additional owner-authorized staff accounts use the hotel's internal staff invitation and role system.

## Windows local setup

1. Install Python 3.12, Node.js 22 and PostgreSQL 18.
2. From the project root, create the virtual environment if needed and install backend requirements:

   ```powershell
   py -3.12 -m venv .venv
   .\.venv\Scripts\python.exe -m pip install -r backend\requirements.txt
   Copy-Item backend\.env.example backend\.env
   ```

3. Configure `backend/.env`. Set `DATABASE_URL`, `SECRET_KEY`, `INTEGRATION_ENCRYPTION_KEY`, `CORS_ORIGINS` and provider settings. Never commit or share `.env`.
4. Apply database migrations and start the API:

   ```powershell
   Set-Location backend
   ..\.venv\Scripts\python.exe -m alembic upgrade head
   ..\.venv\Scripts\python.exe -m uvicorn app.main:app --reload --host 127.0.0.1 --port 8000
   ```

5. In a second PowerShell window:

   ```powershell
   Set-Location frontend
   npm install
   npm run dev
   ```

Open `http://localhost:5173`. API docs are at `http://127.0.0.1:8000/docs`.

## Main product areas

### Customer website
- Public hotel website: `/` (root) or `/hotel/{hotel-slug}`
- Hotel-controlled tagline, description, hero image URL, about text, dining details, amenities, offers, gallery URLs, testimonials, nearby attractions, FAQs and map link.
- Live room availability, category details, date-specific rates and guest booking.
- Razorpay checkout when configured; pay-at-hotel remains available.
- Booking lookup requires both the booking reference and the phone number used at booking.

### Unified hotel admin
- Overview, room inventory, room category details, rate calendar, reservations, check-in/check-out, payments.
- Guest directory, business reports, housekeeping task board and room cleaning status.
- Staff roles and permissions.
- WhatsApp inbox, hotel website content and provider settings.

### Automation and integrations
- Booking/payment notifications use the transactional outbox and configured email/WhatsApp/n8n workers.
- WhatsApp Cloud API inbox and basic inbound booking guidance are included. The bot does not create reservations from unverified free-form text; live availability and booking remain controlled by FastAPI.
- Razorpay payment orders/webhooks and refund records are included.
- n8n is for external notifications/workflows, not as the source of truth for inventory or reservations.

## Background workers

Run from the `backend` directory. Schedule these with Windows Task Scheduler or another process supervisor:

```powershell
..\.venv\Scripts\python.exe -m scripts.expire_booking_holds
..\.venv\Scripts\python.exe -m scripts.process_outbox
```

The outbox worker must be running for queued email, WhatsApp and n8n notifications to be delivered.

## Database migrations

The migration chain now ends at `0014_room_cleaning_status`. Always back up PostgreSQL before applying migrations:

```powershell
Set-Location backend
..\.venv\Scripts\python.exe -m alembic upgrade head
```

## Validation

Backend tests:

```powershell
Set-Location backend
..\.venv\Scripts\python.exe -m pytest -v
```

Frontend build:

```powershell
Set-Location frontend
npm run build
```

This ZIP intentionally excludes `.env`, `.venv`, `node_modules`, `dist`, caches and local database files. Use `.env.example`, `requirements.txt` and `package-lock.json` to recreate the runtime.

## Known scope gaps

This build adds a single-hotel installation model, customer website content, guest/reporting screens, housekeeping task management and room category details. It is not a completed PMS feature-for-feature equivalent. Dining table reservations, GST/tax and coupon calculations, customer self-service cancellation/refund execution, AI/LLM-backed WhatsApp responses, abandoned booking recovery, marketing campaign management, dynamic pricing, OTA channel manager, self check-in and voice AI are not implemented as complete workflows. Provider credentials and live webhook/payment delivery must be configured and tested separately.

See `docs/IMPLEMENTATION-UPDATE.md` for the changes and validation performed in this update.

## Pending feature batch (2026-11-29)

See [`docs/PENDING-FEATURES-IMPLEMENTED.md`](docs/PENDING-FEATURES-IMPLEMENTED.md) for GST/coupons, dining menu and table requests, cancellation/refund review, Ollama-backed WhatsApp assistant, guest lifecycle scheduling, consent-based marketing, staff WhatsApp alerts and image upload setup. Apply migration `0015_hospitality_commerce` before using these APIs.


## Media Library and WhatsApp room photos

- Admin: open **Media Library** to upload JPG, PNG, WEBP or AVIF images (max 8 MB each).
- Uploaded files are stored under `MEDIA_UPLOAD_DIR/<hotel-id>/` and served at `/uploads/...`.
- Set `MEDIA_UPLOAD_DIR` to a persistent disk/volume path in production. Ephemeral app filesystems will lose uploads on redeploy.
- Set `MEDIA_PUBLIC_BASE_URL` to the public HTTPS origin of the backend that serves `/uploads`; Meta WhatsApp Cloud API must be able to fetch the image URL.
- To make a room photo eligible for WhatsApp sharing, set the room category's `image_url` to its uploaded public image URL in room category settings. The WhatsApp assistant can then send up to three configured room photos for room/photo/recommendation enquiries. Images are only shared when configured as public HTTPS URLs.
- The admin **Go to Website** link opens the public site root in a new tab.


## Public hotel website visual refresh

- The public website now uses a warm ivory, charcoal and brushed-brass editorial palette instead of the previous green-heavy skin.
- The hero uses the hotel's configured `hero_image_url`; if none is configured, it falls back to a sample Unsplash hotel exterior image.
- Room cards use each room's configured image URL; missing room photos show a sample hotel bedroom fallback.
- Gallery uses hotel-configured gallery URLs when present; otherwise it displays sample hospitality photography.
- Replace all sample fallback photography with the hotel's own licensed property, room, restaurant and amenity photographs before launch. Remote Unsplash fallbacks require internet access and are illustrative, not photographs of the actual property.


## Public website SEO and interactions

- Public hotel pages set a page title, meta description, canonical URL, robots directive, Open Graph and Twitter preview tags from the loaded hotel profile.
- Hotel structured data (`Hotel`) and FAQ structured data (`FAQPage`) are added as JSON-LD.
- A visible FAQ section is shown even when no custom FAQs have been entered; hotel-provided FAQs take precedence.
- `public/robots.txt` allows public pages and disallows admin/auth routes. `public/sitemap.xml` contains the public root route; before production, replace its `<loc>` with the final absolute canonical HTTPS URL. For hotels published at `/hotel/<slug>`, add that absolute URL to the sitemap as well.
- SEO metadata is updated client-side after the hotel profile loads. For best search-engine coverage, production should add server-side rendering or prerendering and generate a per-hotel sitemap on the backend; this Vite SPA change does not implement SSR.
- Button press states, hover/focus feedback, form focus styling, hero entrance, section reveal and expandable FAQ motion have been added. Reduced-motion preferences are respected.
- FAQ answers are generic guidance unless the hotel admin has supplied its own FAQ entries. Confirm every answer against the actual property's booking, payment and cancellation policies before publishing.


## Admin usability update
- Hotel hero, gallery, room-category and restaurant-dish photos are uploaded from their relevant admin forms; admins no longer need to paste image URLs for these flows.
- Uploaded media uses the shared `MEDIA_UPLOAD_DIR` for both file storage and `/uploads` serving. Configure a persistent volume and `MEDIA_PUBLIC_BASE_URL` on production hosting so WhatsApp/Meta can fetch public HTTPS image URLs.
- Hotel location entry now generates its Google Maps directions/search URL from the entered address. The Maps link opens Google Maps for verification; this build does not include Google Places Autocomplete because that requires a configured Google Maps API key.
- The public-site admin login is in the footer. Hero pause/play control has been removed.
- Hotel admins cannot edit WhatsApp API credentials or templates. WhatsApp setup is managed by the BookFlow AI operator; the admin settings page only shows a configured/pending status. Existing WhatsApp credentials remain in the database and are not overwritten by Razorpay settings updates.
- The WhatsApp integration settings API now returns only connection status, not phone-number IDs or template metadata.
