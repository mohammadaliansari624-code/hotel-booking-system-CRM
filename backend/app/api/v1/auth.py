import re

from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy import select, func, text
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.core.database import get_db
from app.core.security import hash_password, verify_password, create_access_token
from app.models import User, Hotel, HotelMembership
from app.schemas.auth import (
    RegisterRequest, RegisterResponse, LoginRequest, TokenResponse,
    UserResponse, HotelResponse,
)
from app.api.deps import get_current_user

router = APIRouter(prefix="/auth", tags=["Authentication"])


@router.post("/register", response_model=RegisterResponse, status_code=201)
def register(payload: RegisterRequest, db: Session = Depends(get_db)):
    # Serialize first-run registration so two simultaneous setup requests cannot
    # initialize two hotels with different slugs in the same database.
    db.execute(text("SELECT pg_advisory_xact_lock(481516, 2342)"))
    if db.scalar(select(func.count(Hotel.id))) > 0:
        raise HTTPException(
            status_code=409,
            detail="This hotel installation is already initialized. Ask the hotel owner to invite you as staff.",
        )
    slug = payload.hotel_slug.strip().lower()
    email = str(payload.email).strip().lower()

    if not re.fullmatch(r"[a-z0-9]+(?:-[a-z0-9]+)*", slug):
        raise HTTPException(
            status_code=422,
            detail="Hotel slug can contain lowercase letters, numbers and hyphens",
        )

    user = User(
        name=payload.name.strip(),
        email=email,
        password_hash=hash_password(payload.password),
    )
    hotel = Hotel(name=payload.hotel_name.strip(), slug=slug)

    try:
        db.add_all([user, hotel])
        db.flush()
        db.add(HotelMembership(user_id=user.id, hotel_id=hotel.id, role="owner"))
        db.commit()
        db.refresh(user)
        db.refresh(hotel)
    except IntegrityError:
        db.rollback()
        raise HTTPException(status_code=409, detail="Email or hotel slug already exists")

    return RegisterResponse(
        user=UserResponse(id=str(user.id), name=user.name, email=user.email),
        hotel=HotelResponse(
            id=str(hotel.id), name=hotel.name, slug=hotel.slug, role="owner"
        ),
        access_token=create_access_token(str(user.id)),
    )


@router.post("/login", response_model=TokenResponse)
def login(payload: LoginRequest, db: Session = Depends(get_db)):
    email = str(payload.email).strip().lower()
    user = db.scalar(select(User).where(User.email == email))

    if not user or not verify_password(payload.password, user.password_hash):
        raise HTTPException(status_code=401, detail="Invalid email or password")
    if not user.is_active:
        raise HTTPException(status_code=403, detail="Account is inactive")

    return TokenResponse(access_token=create_access_token(str(user.id)))


@router.get("/me", response_model=UserResponse)
def get_me(current_user: User = Depends(get_current_user)):
    return UserResponse(
        id=str(current_user.id),
        name=current_user.name,
        email=current_user.email,
    )
