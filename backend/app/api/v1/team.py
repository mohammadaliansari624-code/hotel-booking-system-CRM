import hashlib
import secrets
from datetime import datetime, timedelta, timezone
from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, EmailStr, Field
from sqlalchemy import select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.api.deps import get_current_membership, require_roles
from app.core.database import get_db
from app.core.security import create_access_token, hash_password, verify_password
from app.models import HotelInvitation, HotelMembership, User, AuditLog

router = APIRouter(prefix="/team", tags=["Hotel team"])


class InviteRequest(BaseModel):
    email: EmailStr
    role: str = Field(pattern="^(admin|manager|staff)$")
    phone: str | None = Field(default=None, min_length=7, max_length=25)


class AcceptInviteRequest(BaseModel):
    token: str = Field(min_length=20, max_length=200)
    name: str = Field(min_length=2, max_length=150)
    password: str = Field(min_length=12, max_length=128)
    phone: str | None = Field(default=None, min_length=7, max_length=25)


class RoleUpdate(BaseModel):
    role: str = Field(pattern="^(admin|manager|staff)$")


@router.get("")
def list_team(
    membership: HotelMembership = Depends(get_current_membership),
    db: Session = Depends(get_db),
):
    rows = db.scalars(select(HotelMembership).where(
        HotelMembership.hotel_id == membership.hotel_id
    )).all()
    result = []
    for item in rows:
        user = db.get(User, item.user_id)
        result.append({
            "membership_id": str(item.id), "user_id": str(item.user_id),
            "name": user.name if user else None, "email": user.email if user else None,
            "phone": user.phone if user else None,
            "role": item.role, "is_active": user.is_active if user else False,
        })
    return result


@router.post("/invitations", status_code=201)
def create_invitation(
    payload: InviteRequest,
    membership: HotelMembership = Depends(require_roles("owner", "admin")),
    db: Session = Depends(get_db),
):
    email = str(payload.email).lower()
    existing = db.scalar(select(User).where(User.email == email))
    if existing and db.scalar(select(HotelMembership).where(
        HotelMembership.hotel_id == membership.hotel_id, HotelMembership.user_id == existing.id
    )):
        raise HTTPException(409, "This user is already a member of the hotel")
    raw_token = secrets.token_urlsafe(36)
    invitation = HotelInvitation(
        hotel_id=membership.hotel_id, email=email, phone=payload.phone, role=payload.role,
        token_hash=hashlib.sha256(raw_token.encode()).hexdigest(),
        invited_by_user_id=membership.user_id,
        expires_at=datetime.now(timezone.utc) + timedelta(days=7),
    )
    db.add(invitation)
    db.add(AuditLog(
        hotel_id=membership.hotel_id, actor_user_id=membership.user_id,
        action="team.invitation_created", entity_type="hotel_invitation",
        entity_id=str(invitation.id), details=f"email={email};role={payload.role}",
    ))
    db.commit()
    return {
        "invitation_id": str(invitation.id),
        "email": email, "role": payload.role,
        "token": raw_token,
        "expires_at": invitation.expires_at,
        "delivery": "Copy this one-time invitation token and send it securely to the team member.",
    }


@router.post("/invitations/accept")
def accept_invitation(payload: AcceptInviteRequest, db: Session = Depends(get_db)):
    token_hash = hashlib.sha256(payload.token.encode()).hexdigest()
    invitation = db.scalar(select(HotelInvitation).where(
        HotelInvitation.token_hash == token_hash
    ).with_for_update())
    now = datetime.now(timezone.utc)
    if not invitation or invitation.accepted_at or invitation.expires_at <= now:
        raise HTTPException(400, "Invitation is invalid, expired or already used")
    user = db.scalar(select(User).where(User.email == invitation.email))
    if not user:
        user = User(
            name=payload.name.strip(), email=invitation.email,
            password_hash=hash_password(payload.password),
            phone=payload.phone or invitation.phone,
        )
        db.add(user)
        db.flush()
    else:
        if payload.phone and not user.phone:
            user.phone = payload.phone
        if not user.is_active:
            raise HTTPException(403, "This account is inactive")
        if not verify_password(payload.password, user.password_hash):
            raise HTTPException(401, "For an existing account, enter your current password")
    if db.scalar(select(HotelMembership).where(
        HotelMembership.hotel_id == invitation.hotel_id,
        HotelMembership.user_id == user.id,
    )):
        raise HTTPException(409, "User is already a member of this hotel")
    db.add(HotelMembership(
        hotel_id=invitation.hotel_id, user_id=user.id, role=invitation.role
    ))
    invitation.accepted_at = now
    db.commit()
    return {
        "access_token": create_access_token(str(user.id)),
        "token_type": "bearer",
        "hotel_id": str(invitation.hotel_id),
        "role": invitation.role,
    }


@router.patch("/{membership_id}")
def change_member_role(
    membership_id: UUID,
    payload: RoleUpdate,
    actor: HotelMembership = Depends(require_roles("owner")),
    db: Session = Depends(get_db),
):
    target = db.scalar(select(HotelMembership).where(
        HotelMembership.id == membership_id,
        HotelMembership.hotel_id == actor.hotel_id,
    ))
    if not target:
        raise HTTPException(404, "Team member not found")
    if target.role == "owner":
        raise HTTPException(409, "The hotel owner role cannot be changed")
    target.role = payload.role
    db.add(AuditLog(
        hotel_id=actor.hotel_id, actor_user_id=actor.user_id,
        action="team.role_changed", entity_type="hotel_membership",
        entity_id=str(target.id), details=f"role={payload.role}",
    ))
    db.commit()
    return {"updated": True, "role": target.role}


@router.delete("/{membership_id}")
def remove_member(
    membership_id: UUID,
    actor: HotelMembership = Depends(require_roles("owner", "admin")),
    db: Session = Depends(get_db),
):
    target = db.scalar(select(HotelMembership).where(
        HotelMembership.id == membership_id,
        HotelMembership.hotel_id == actor.hotel_id,
    ))
    if not target:
        raise HTTPException(404, "Team member not found")
    if target.role == "owner":
        raise HTTPException(409, "The hotel owner cannot be removed")
    db.add(AuditLog(
        hotel_id=actor.hotel_id, actor_user_id=actor.user_id,
        action="team.member_removed", entity_type="hotel_membership", entity_id=str(target.id),
    ))
    db.delete(target)
    db.commit()
    return {"removed": True}


class ContactUpdate(BaseModel):
    phone: str | None = Field(default=None, min_length=7, max_length=25)


@router.patch("/{membership_id}/contact")
def update_member_contact(
    membership_id: UUID,
    payload: ContactUpdate,
    actor: HotelMembership = Depends(require_roles("owner", "admin")),
    db: Session = Depends(get_db),
):
    target = db.scalar(select(HotelMembership).where(HotelMembership.id == membership_id, HotelMembership.hotel_id == actor.hotel_id))
    if not target:
        raise HTTPException(404, "Team member not found")
    user = db.get(User, target.user_id)
    if not user:
        raise HTTPException(404, "User not found")
    user.phone = payload.phone
    db.commit()
    return {"updated": True, "phone": user.phone}
