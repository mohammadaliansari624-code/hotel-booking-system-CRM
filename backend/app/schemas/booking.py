from datetime import date, datetime
from decimal import Decimal
from pydantic import BaseModel, EmailStr, Field, model_validator


class AvailabilityOut(BaseModel):
    room_type_id: str
    room_type_name: str
    description: str | None = None
    image_url: str | None = None
    bed_type: str | None = None
    room_size_sqft: int | None = None
    amenities: list[str] = Field(default_factory=list)
    available_rooms: int
    price_per_night: Decimal
    max_adults: int
    max_children: int


class PublicBookingCreate(BaseModel):
    guest_name: str = Field(min_length=2, max_length=150)
    guest_email: EmailStr | None = None
    guest_phone: str = Field(min_length=7, max_length=25)
    whatsapp_opt_in: bool = False
    marketing_opt_in: bool = False
    room_type_id: str
    check_in: date
    check_out: date
    adults: int = Field(default=1, ge=1, le=20)
    children: int = Field(default=0, ge=0, le=20)
    payment_method: str = "pay_at_hotel"
    coupon_code: str | None = Field(default=None, max_length=40)

    @model_validator(mode="after")
    def validate_dates_and_payment(self):
        if self.check_out <= self.check_in:
            raise ValueError("check_out must be after check_in")
        if self.payment_method not in {"pay_at_hotel", "online"}:
            raise ValueError("payment_method must be pay_at_hotel or online")
        return self


class ReservationOut(BaseModel):
    id: str
    booking_reference: str
    hotel_id: str
    guest_name: str
    check_in: date
    check_out: date
    adults: int
    children: int
    status: str
    payment_method: str
    total_amount: Decimal
    subtotal_amount: Decimal = Decimal("0.00")
    tax_amount: Decimal = Decimal("0.00")
    discount_amount: Decimal = Decimal("0.00")
    coupon_code: str | None = None
    assigned_room_number: str
    created_at: datetime | None
