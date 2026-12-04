# BookFlow AI — Days 6, 7 and 8 UI implementation

## Day 6 — Hotel owner dashboard
- React Router application routes.
- Login and hotel owner registration forms connected to FastAPI.
- Auth context loads `/auth/me` and `/hotels/my-hotels`.
- Protected dashboard routes.
- Hotel selector sends `X-Hotel-ID` through the API client.
- Dashboard overview with room, category and reservation counts.
- Sign out clears local access token.

## Day 7 — Inventory dashboard
- Room category listing and creation.
- Physical room listing and creation.
- Room category deactivation.
- Physical room status changes (available / maintenance).
- Reservation listing, status filter and cancellation action.
- All dashboard calls use the authenticated API client.

## Day 8 — Public hotel booking page
- Public route: `/hotel/:slug`
- Availability search by dates and occupancy.
- Room category selection.
- Guest details form.
- Booking creation and confirmation display.
- Pay at hotel option.
- Online option is visibly marked as not active; backend only creates pending records.

## Frontend setup
From `frontend/`:
```powershell
Copy-Item .env.example .env
npm install
npm run dev
```
The backend must run at `http://127.0.0.1:8000` unless `VITE_API_BASE_URL` is changed.

## Important security notes
- Access token is stored in localStorage in this development build. For production, move to
  secure HttpOnly, Secure, SameSite cookies with CSRF protection or a carefully designed
  token strategy. Do not assume localStorage is the final security design.
- The dashboard's hotel selector reloads the page to ensure all future requests use the new
  hotel header. Backend membership validation remains mandatory.
- CORS must be configured for the exact production frontend origin before deployment.
- Public booking status lookup currently uses a booking reference and is not a complete
  guest identity verification flow.
- No payment gateway, WhatsApp, email notifications, password reset or staff invitation UI.
- These screens are implementation work only and have not been browser-tested against a live
  PostgreSQL backend in this build.
