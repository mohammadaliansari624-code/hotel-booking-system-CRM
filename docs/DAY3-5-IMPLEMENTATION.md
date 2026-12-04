# BookFlow AI — Days 3, 4 and 5

## Day 3 — Hotel inventory
- Room type create/list/update/deactivate endpoints.
- Physical room create/list/update/deactivate endpoints.
- Hotel membership enforced on all staff inventory endpoints.
- Owner/admin/manager can mutate inventory; staff can read.
- All reads and writes filter by the selected hotel ID.
- Room number uniqueness is per hotel.
- Deactivation preserves records instead of deleting history.

## Day 4 — Availability and booking engine foundation
- Public availability endpoint by hotel slug and date range.
- Customer selects a room category; backend selects an actual physical room.
- Uses `[check_in, check_out)` date overlap semantics.
- Physical room allocation stored in reservation_rooms.
- Database exclusion constraint remains the final overlap guard.
- Reservation and allocation are written in one transaction.

## Day 5 — Reservation operations and payment records
- Public reservation creation and booking lookup.
- Pay-at-hotel creates a confirmed reservation with a pending manual payment record.
- Online payment selection creates a pending reservation/payment record only.
- Hotel dashboard reservation list.
- Hotel staff with owner/admin/manager roles can cancel reservations.
- Cancellation releases the room allocation.

## APIs
- `POST /api/v1/room-types`
- `GET /api/v1/room-types`
- `PATCH /api/v1/room-types/{room_type_id}`
- `DELETE /api/v1/room-types/{room_type_id}`
- `POST /api/v1/rooms`
- `GET /api/v1/rooms`
- `PATCH /api/v1/rooms/{room_id}`
- `DELETE /api/v1/rooms/{room_id}`
- `GET /api/v1/public/hotels/{hotel_slug}/availability`
- `POST /api/v1/public/hotels/{hotel_slug}/reservations`
- `GET /api/v1/public/hotels/{hotel_slug}/reservations/{booking_reference}`
- `GET /api/v1/reservations`
- `POST /api/v1/reservations/{reservation_id}/cancel`

Staff endpoints require `Authorization: Bearer <token>` and `X-Hotel-ID: <uuid>`.

## Important unfinished work — do not treat as production-ready
- Online payments are NOT integrated. `payment_method=online` only creates pending records.
  No Razorpay order, signature verification, webhook, refunds or reconciliation exists.
- Public booking endpoints currently have no idempotency key, bot protection, rate limiting,
  email/WhatsApp confirmation, booking expiry worker or customer authentication.
- A stale `held` allocation currently remains blocking until an explicit cleanup process
  releases it. Build a scheduled expiry worker before enabling online payment.
- Availability is a search result, not a guaranteed hold. A room can be taken between
  search and booking; booking creation rechecks and returns HTTP 409 if it loses the race.
- Hotel-level PostgreSQL RLS policies are not implemented. Application filters are not a
  replacement for RLS.
- Pricing is a simple base-price × nights calculation. Taxes, fees, discounts, seasonal
  rates, occupancy pricing, currency and rounding policy are not implemented.
- Cancellation policy, refund rules, check-in/out workflow and audit logs are incomplete.
- Public booking lookup by booking reference alone is not a sufficient guest privacy design;
  add an authenticated or verified lookup flow before real customer use.
- Run migrations, automated tests, concurrency tests and a security review before deployment.
