import os
import uuid
from pathlib import Path
from urllib.parse import urlparse

from fastapi import APIRouter, Depends, File, HTTPException, UploadFile
from fastapi.responses import JSONResponse
from sqlalchemy.orm import Session

from app.api.deps import get_current_membership
from app.core.config import settings
from app.core.database import get_db
from app.models import HotelMembership

router = APIRouter(prefix="/media", tags=["Media Library"])
ALLOWED = {"image/jpeg": ".jpg", "image/png": ".png", "image/webp": ".webp", "image/avif": ".avif"}
MAX_BYTES = 8 * 1024 * 1024
UPLOAD_DIR = Path(os.getenv("MEDIA_UPLOAD_DIR", settings.UPLOAD_DIR)).resolve()

def _public_url(filename: str) -> str:
    base = os.getenv("MEDIA_PUBLIC_BASE_URL", "").rstrip("/")
    if base:
        return f"{base}/uploads/{filename}"
    return f"{settings.PUBLIC_WEBSITE_URL.rstrip('/')}/uploads/{filename}"

@router.get("")
def list_media(membership: HotelMembership = Depends(get_current_membership)):
    folder = UPLOAD_DIR / str(membership.hotel_id)
    if not folder.exists():
        return []
    result = []
    for p in sorted(folder.iterdir(), key=lambda x: x.stat().st_mtime, reverse=True):
        if p.is_file() and p.suffix.lower() in set(ALLOWED.values()):
            result.append({"name": p.name, "url": _public_url(f"{membership.hotel_id}/{p.name}"), "size": p.stat().st_size})
    return result

@router.post("/upload")
async def upload_media(
    file: UploadFile = File(...),
    category: str = "gallery",
    membership: HotelMembership = Depends(get_current_membership),
):
    if file.content_type not in ALLOWED:
        raise HTTPException(415, "Only JPG, PNG, WEBP and AVIF images are supported.")
    content = await file.read(MAX_BYTES + 1)
    if len(content) > MAX_BYTES:
        raise HTTPException(413, "Image must be 8 MB or smaller.")
    # Verify actual image signature rather than trusting the browser MIME type.
    signatures = {
        "image/jpeg": content.startswith(b"\xff\xd8\xff"),
        "image/png": content.startswith(b"\x89PNG\r\n\x1a\n"),
        "image/webp": content.startswith(b"RIFF") and content[8:12] == b"WEBP",
        "image/avif": b"ftypavif" in content[:32] or b"ftypavis" in content[:32],
    }
    if not signatures.get(file.content_type, False):
        raise HTTPException(415, "Uploaded file does not match its image type.")
    category = (category or "gallery").lower().replace(" ", "-")[:40]
    folder = UPLOAD_DIR / str(membership.hotel_id)
    folder.mkdir(parents=True, exist_ok=True)
    filename = f"{category}-{uuid.uuid4().hex}{ALLOWED[file.content_type]}"
    target = folder / filename
    target.write_bytes(content)
    return {"name": filename, "category": category, "url": _public_url(f"{membership.hotel_id}/{filename}"), "size": len(content)}

@router.delete("/{filename}")
def delete_media(filename: str, membership: HotelMembership = Depends(get_current_membership)):
    # Filename is intentionally restricted to a basename; hotel folder is server-selected.
    if Path(filename).name != filename or "/" in filename or "\\" in filename:
        raise HTTPException(400, "Invalid filename")
    target = UPLOAD_DIR / str(membership.hotel_id) / filename
    if not target.is_file():
        raise HTTPException(404, "Image not found")
    target.unlink()
    return {"deleted": True}
