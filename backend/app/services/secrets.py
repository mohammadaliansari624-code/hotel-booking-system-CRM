from cryptography.fernet import Fernet, InvalidToken
from fastapi import HTTPException
from app.core.config import settings


def _fernet():
    if not settings.INTEGRATION_ENCRYPTION_KEY:
        raise HTTPException(503, "Integration encryption is not configured")
    try:
        return Fernet(settings.INTEGRATION_ENCRYPTION_KEY.encode())
    except Exception:
        raise HTTPException(503, "Integration encryption key is invalid")


def encrypt_secret(value: str | None) -> str | None:
    if value is None or value == "":
        return None
    return _fernet().encrypt(value.encode()).decode()


def decrypt_secret(value: str | None) -> str | None:
    if not value:
        return None
    try:
        return _fernet().decrypt(value.encode()).decode()
    except InvalidToken:
        raise HTTPException(503, "Stored integration secret cannot be decrypted")
