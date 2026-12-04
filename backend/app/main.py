from fastapi import FastAPI, HTTPException
from fastapi.staticfiles import StaticFiles
from pathlib import Path
import os
from fastapi.middleware.cors import CORSMiddleware
from app.core.middleware import BasicRateLimitMiddleware
from sqlalchemy import text
from sqlalchemy.exc import SQLAlchemyError

from app.core.config import settings
from app.core.database import engine
from app.api.v1.auth import router as auth_router
from app.api.v1.hotels import router as hotels_router
from app.api.v1.inventory import router as inventory_router
from app.api.v1.bookings import router as bookings_router
from app.api.v1.reservations_admin import router as reservations_admin_router
from app.api.v1.payments import router as payments_router
from app.api.v1.integrations import router as integrations_router
from app.api.v1.whatsapp import router as whatsapp_router
from app.api.v1.hotel_settings import router as hotel_settings_router
from app.api.v1.whatsapp_inbox import router as whatsapp_inbox_router
from app.api.v1.team import router as team_router
from app.api.v1.rates import router as rates_router
from app.api.v1.guests import router as guests_router
from app.api.v1.reports import router as reports_router
from app.api.v1.housekeeping import router as housekeeping_router
from app.api.v1.hospitality import router as hospitality_router
from app.api.v1.media import router as media_router

app = FastAPI(
    title=settings.APP_NAME,
    version="0.3.0",
    description="Single-hotel management, direct booking and automation system",
)

app.add_middleware(BasicRateLimitMiddleware)
# Persistent media directory. Configure MEDIA_UPLOAD_DIR on production hosts.
_media_dir = Path(os.getenv("MEDIA_UPLOAD_DIR", settings.UPLOAD_DIR)).resolve()
_media_dir.mkdir(parents=True, exist_ok=True)
app.mount("/uploads", StaticFiles(directory=str(_media_dir)), name="uploads")


app.add_middleware(
    CORSMiddleware,
    allow_origins=[origin.strip() for origin in settings.CORS_ORIGINS.split(",") if origin.strip()],
    allow_credentials=True,
    allow_methods=["GET", "POST", "PUT", "PATCH", "DELETE", "OPTIONS"],
    allow_headers=["Authorization", "Content-Type", "X-Hub-Signature-256"],
)

app.include_router(auth_router, prefix="/api/v1")
app.include_router(hotels_router, prefix="/api/v1")
app.include_router(inventory_router, prefix="/api/v1")
app.include_router(bookings_router, prefix="/api/v1")
app.include_router(reservations_admin_router, prefix="/api/v1")
app.include_router(payments_router, prefix="/api/v1")
app.include_router(integrations_router, prefix="/api/v1")
app.include_router(whatsapp_router, prefix="/api/v1")
app.include_router(hotel_settings_router, prefix="/api/v1")
app.include_router(whatsapp_inbox_router, prefix="/api/v1")
app.include_router(team_router, prefix="/api/v1")
app.include_router(rates_router, prefix="/api/v1")
app.include_router(guests_router, prefix="/api/v1")
app.include_router(reports_router, prefix="/api/v1")
app.include_router(housekeeping_router, prefix="/api/v1")
app.include_router(hospitality_router, prefix="/api/v1")
app.include_router(media_router, prefix="/api/v1")



@app.get("/")
def root():
    return {"message": "Welcome to BookFlow AI", "version": "0.3.0"}


@app.get("/api/health")
def health():
    try:
        with engine.connect() as connection:
            connection.execute(text("SELECT 1"))
        return {"status": "ok", "database": "connected"}
    except SQLAlchemyError:
        raise HTTPException(status_code=503, detail="Database unavailable")
