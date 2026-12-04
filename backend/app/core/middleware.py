from collections import defaultdict, deque
from threading import Lock
from time import monotonic

from starlette.middleware.base import BaseHTTPMiddleware
from starlette.responses import JSONResponse


class BasicRateLimitMiddleware(BaseHTTPMiddleware):
    """Single-process baseline limiter. Use a shared Redis/WAF limiter for multi-instance production."""
    def __init__(self, app):
        super().__init__(app)
        self.events = defaultdict(deque)
        self.lock = Lock()
        self.window_seconds = 60

    async def dispatch(self, request, call_next):
        path = request.url.path
        method = request.method.upper()
        limits = None
        if path.endswith("/auth/login") or path.endswith("/auth/register"):
            limits = 10
        elif path.endswith("/team/invitations/accept"):
            limits = 8
        elif method == "POST" and "/public/hotels/" in path and path.endswith("/reservations"):
            limits = 12
        elif method == "GET" and "/public/hotels/" in path and path.endswith("/availability"):
            limits = 60
        elif path.endswith("/payment-order"):
            limits = 10
        elif path.endswith("/webhooks/razorpay") or path.endswith("/webhooks/whatsapp"):
            limits = 120
        if limits:
            client = request.client.host if request.client else "unknown"
            key = f"{client}:{method}:{path}"
            now = monotonic()
            with self.lock:
                bucket = self.events[key]
                while bucket and now - bucket[0] >= self.window_seconds:
                    bucket.popleft()
                if len(bucket) >= limits:
                    return JSONResponse(
                        status_code=429,
                        content={"detail": "Too many requests. Please retry shortly."},
                        headers={"Retry-After": "60"},
                    )
                bucket.append(now)
                # Prevent abandoned client keys from growing forever.
                if len(self.events) > 10000:
                    stale = [k for k, q in self.events.items() if not q or now - q[-1] > self.window_seconds]
                    for stale_key in stale[:5000]:
                        self.events.pop(stale_key, None)
        response = await call_next(request)
        response.headers.setdefault("X-Content-Type-Options", "nosniff")
        response.headers.setdefault("Referrer-Policy", "strict-origin-when-cross-origin")
        response.headers.setdefault("X-Frame-Options", "DENY")
        response.headers.setdefault("Permissions-Policy", "camera=(), microphone=(), geolocation=()")
        return response
