from uuid import UUID

from fastapi import Depends, HTTPException
from fastapi.security import HTTPBearer, HTTPAuthorizationCredentials
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.database import get_db
from app.core.security import decode_access_token
from app.models import User, Hotel, HotelMembership

bearer_scheme = HTTPBearer(auto_error=False)


def get_current_user(
    credentials: HTTPAuthorizationCredentials | None = Depends(bearer_scheme),
    db: Session = Depends(get_db),
):
    if credentials is None:
        raise HTTPException(
            status_code=401,
            detail="Authentication required",
            headers={"WWW-Authenticate": "Bearer"},
        )

    try:
        payload = decode_access_token(credentials.credentials)
        user_id = UUID(payload["sub"])
    except (ValueError, KeyError, TypeError):
        raise HTTPException(
            status_code=401,
            detail="Invalid authentication credentials",
            headers={"WWW-Authenticate": "Bearer"},
        )

    user = db.scalar(
        select(User).where(User.id == user_id, User.is_active.is_(True))
    )
    if not user:
        raise HTTPException(status_code=401, detail="User not found or inactive")
    return user


def get_current_membership(
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    # Each installation belongs to exactly one hotel. Hotel context is resolved
    # server-side from the signed-in staff member, never selected by the browser.
    memberships = db.scalars(
        select(HotelMembership).where(HotelMembership.user_id == current_user.id)
    ).all()
    if not memberships:
        raise HTTPException(status_code=403, detail="Your account is not linked to this hotel")
    if len(memberships) != 1:
        raise HTTPException(
            status_code=409,
            detail="This installation has multiple hotel memberships. Migrate it to a single-hotel database before continuing.",
        )
    membership = memberships[0]
    hotel = db.scalar(
        select(Hotel).where(Hotel.id == membership.hotel_id, Hotel.status == "active")
    )
    if not hotel:
        raise HTTPException(status_code=404, detail="Hotel not found or inactive")
    return membership


def require_roles(*allowed_roles: str):
    def role_checker(
        membership: HotelMembership = Depends(get_current_membership),
    ):
        if membership.role not in allowed_roles:
            raise HTTPException(status_code=403, detail="Insufficient permissions")
        return membership
    return role_checker
