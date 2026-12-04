# BookFlow AI → n8n webhook

Set `N8N_BOOKING_WEBHOOK_URL` to an activated n8n production Webhook URL.
BookFlow sends `{"event":"booking.created","data":{...booking details...}}`.
If `N8N_WEBHOOK_SECRET` is set, it is sent in `X-BookFlow-Webhook-Secret`.
Add an IF node in n8n to compare the header before executing downstream actions.
Do not expose the webhook URL publicly.
