from pydantic import BaseModel, EmailStr, Field


class RegisterRequest(BaseModel):
    name: str = Field(min_length=2, max_length=150)
    email: EmailStr
    password: str = Field(min_length=12, max_length=128)
    hotel_name: str = Field(min_length=2, max_length=180)
    hotel_slug: str = Field(min_length=3, max_length=120)


class LoginRequest(BaseModel):
    email: EmailStr
    password: str


class TokenResponse(BaseModel):
    access_token: str
    token_type: str = "bearer"


class UserResponse(BaseModel):
    id: str
    name: str
    email: str


class HotelResponse(BaseModel):
    id: str
    name: str
    slug: str
    role: str


class RegisterResponse(BaseModel):
    user: UserResponse
    hotel: HotelResponse
    access_token: str
    token_type: str = "bearer"
