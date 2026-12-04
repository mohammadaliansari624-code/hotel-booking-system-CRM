from decimal import Decimal
from pydantic import BaseModel, Field, ConfigDict


class RoomTypeCreate(BaseModel):
    name: str = Field(min_length=2, max_length=120)
    description: str | None = Field(default=None, max_length=2000)
    image_url: str | None = None
    bed_type: str | None = Field(default=None, max_length=80)
    room_size_sqft: int | None = Field(default=None, ge=1, le=100000)
    amenities: list[str] = Field(default_factory=list, max_length=40)
    max_adults: int = Field(default=2, ge=1, le=20)
    max_children: int = Field(default=0, ge=0, le=20)
    base_price: Decimal = Field(gt=0, max_digits=12, decimal_places=2)


class RoomTypeUpdate(BaseModel):
    name: str | None = Field(default=None, min_length=2, max_length=120)
    description: str | None = Field(default=None, max_length=2000)
    image_url: str | None = None
    bed_type: str | None = Field(default=None, max_length=80)
    room_size_sqft: int | None = Field(default=None, ge=1, le=100000)
    amenities: list[str] | None = Field(default=None, max_length=40)
    max_adults: int | None = Field(default=None, ge=1, le=20)
    max_children: int | None = Field(default=None, ge=0, le=20)
    base_price: Decimal | None = Field(default=None, gt=0, max_digits=12, decimal_places=2)
    is_active: bool | None = None


class RoomTypeOut(BaseModel):
    id: str
    name: str
    description: str | None
    image_url: str | None = None
    bed_type: str | None = None
    room_size_sqft: int | None = None
    amenities: list[str] = Field(default_factory=list)
    max_adults: int
    max_children: int
    base_price: Decimal
    is_active: bool


class RoomCreate(BaseModel):
    room_type_id: str
    room_number: str = Field(min_length=1, max_length=30)
    floor: str | None = Field(default=None, max_length=30)


class RoomUpdate(BaseModel):
    room_type_id: str | None = None
    room_number: str | None = Field(default=None, min_length=1, max_length=30)
    floor: str | None = Field(default=None, max_length=30)
    status: str | None = None
    cleaning_status: str | None = None


class RoomOut(BaseModel):
    id: str
    room_type_id: str
    room_type_name: str
    room_number: str
    floor: str | None
    status: str
    cleaning_status: str = "clean"
