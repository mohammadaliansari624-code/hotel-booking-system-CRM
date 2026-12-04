import uuid
from datetime import date, datetime
from decimal import Decimal

from sqlalchemy import (
    String, Text, Integer, Boolean, Date, DateTime, Numeric,
    ForeignKey, ForeignKeyConstraint, UniqueConstraint,
    CheckConstraint, Index, func, text,
)
from sqlalchemy.dialects.postgresql import UUID, ExcludeConstraint, JSONB
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.core.database import Base


def new_uuid() -> uuid.UUID:
    return uuid.uuid4()


class Hotel(Base):
    __tablename__ = "hotels"

    id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), primary_key=True, default=new_uuid)
    name: Mapped[str] = mapped_column(String(180), nullable=False)
    slug: Mapped[str] = mapped_column(String(120), unique=True, nullable=False, index=True)
    email: Mapped[str | None] = mapped_column(String(255))
    phone: Mapped[str | None] = mapped_column(String(25))
    address: Mapped[str | None] = mapped_column(Text)
    tagline: Mapped[str | None] = mapped_column(String(220))
    description: Mapped[str | None] = mapped_column(Text)
    hero_image_url: Mapped[str | None] = mapped_column(Text)
    about_text: Mapped[str | None] = mapped_column(Text)
    dining_description: Mapped[str | None] = mapped_column(Text)
    amenities: Mapped[list] = mapped_column(JSONB, default=list, nullable=False)
    gallery_images: Mapped[list] = mapped_column(JSONB, default=list, nullable=False)
    offers: Mapped[list] = mapped_column(JSONB, default=list, nullable=False)
    testimonials: Mapped[list] = mapped_column(JSONB, default=list, nullable=False)
    faq_items: Mapped[list] = mapped_column(JSONB, default=list, nullable=False)
    nearby_attractions: Mapped[list] = mapped_column(JSONB, default=list, nullable=False)
    map_url: Mapped[str | None] = mapped_column(Text)
    gst_rate: Mapped[Decimal] = mapped_column(Numeric(5, 2), default=0, nullable=False)
    gstin: Mapped[str | None] = mapped_column(String(20))
    timezone: Mapped[str] = mapped_column(String(60), default="Asia/Kolkata", nullable=False)
    status: Mapped[str] = mapped_column(String(20), default="active", nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())

    __table_args__ = (
        CheckConstraint("status IN ('active', 'suspended', 'inactive')", name="ck_hotel_status"),
    )

    memberships: Mapped[list["HotelMembership"]] = relationship(back_populates="hotel")
    room_types: Mapped[list["RoomType"]] = relationship(back_populates="hotel")
    rooms: Mapped[list["Room"]] = relationship(back_populates="hotel")


class User(Base):
    __tablename__ = "users"

    id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), primary_key=True, default=new_uuid)
    name: Mapped[str] = mapped_column(String(150), nullable=False)
    email: Mapped[str] = mapped_column(String(255), unique=True, nullable=False, index=True)
    phone: Mapped[str | None] = mapped_column(String(25))
    password_hash: Mapped[str] = mapped_column(Text, nullable=False)
    is_active: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())

    memberships: Mapped[list["HotelMembership"]] = relationship(back_populates="user")


class HotelMembership(Base):
    __tablename__ = "hotel_memberships"

    id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), primary_key=True, default=new_uuid)
    hotel_id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), ForeignKey("hotels.id"), nullable=False)
    user_id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), ForeignKey("users.id"), nullable=False)
    role: Mapped[str] = mapped_column(String(30), default="staff", nullable=False)

    __table_args__ = (
        UniqueConstraint("hotel_id", "user_id", name="uq_hotel_membership_user"),
        CheckConstraint("role IN ('owner', 'admin', 'manager', 'staff')", name="ck_membership_role"),
    )

    hotel: Mapped["Hotel"] = relationship(back_populates="memberships")
    user: Mapped["User"] = relationship(back_populates="memberships")


class RoomType(Base):
    __tablename__ = "room_types"

    id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), primary_key=True, default=new_uuid)
    hotel_id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), ForeignKey("hotels.id"), nullable=False)
    name: Mapped[str] = mapped_column(String(120), nullable=False)
    description: Mapped[str | None] = mapped_column(Text)
    image_url: Mapped[str | None] = mapped_column(Text)
    bed_type: Mapped[str | None] = mapped_column(String(80))
    room_size_sqft: Mapped[int | None] = mapped_column(Integer)
    amenities: Mapped[list] = mapped_column(JSONB, default=list, nullable=False)
    max_adults: Mapped[int] = mapped_column(Integer, default=2, nullable=False)
    max_children: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    base_price: Mapped[Decimal] = mapped_column(Numeric(12, 2), nullable=False)
    is_active: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)

    __table_args__ = (
        UniqueConstraint("hotel_id", "id", name="uq_room_types_hotel_id"),
        CheckConstraint("max_adults > 0", name="ck_room_type_max_adults"),
        CheckConstraint("max_children >= 0", name="ck_room_type_max_children"),
        CheckConstraint("base_price >= 0", name="ck_room_type_base_price"),
    )

    hotel: Mapped["Hotel"] = relationship(back_populates="room_types")
    rooms: Mapped[list["Room"]] = relationship(back_populates="room_type")


class Room(Base):
    __tablename__ = "rooms"

    id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), primary_key=True, default=new_uuid)
    hotel_id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), nullable=False)
    room_type_id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), nullable=False)
    room_number: Mapped[str] = mapped_column(String(30), nullable=False)
    floor: Mapped[str | None] = mapped_column(String(30))
    status: Mapped[str] = mapped_column(String(20), default="available", nullable=False)
    cleaning_status: Mapped[str] = mapped_column(String(20), default="clean", nullable=False)

    __table_args__ = (
        ForeignKeyConstraint(["hotel_id"], ["hotels.id"], name="fk_rooms_hotel"),
        ForeignKeyConstraint(
            ["hotel_id", "room_type_id"],
            ["room_types.hotel_id", "room_types.id"],
            name="fk_rooms_room_type_same_hotel",
        ),
        UniqueConstraint("hotel_id", "room_number", name="uq_room_number_per_hotel"),
        UniqueConstraint("hotel_id", "id", name="uq_rooms_hotel_id"),
        CheckConstraint(
            "status IN ('available', 'maintenance', 'inactive')",
            name="ck_room_status",
        ),
        CheckConstraint(
            "cleaning_status IN ('clean', 'dirty', 'inspected')",
            name="ck_room_cleaning_status",
        ),
    )

    hotel: Mapped["Hotel"] = relationship(back_populates="rooms")
    room_type: Mapped["RoomType"] = relationship(back_populates="rooms")
    allocations: Mapped[list["ReservationRoom"]] = relationship(back_populates="room")


class Guest(Base):
    __tablename__ = "guests"

    id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), primary_key=True, default=new_uuid)
    hotel_id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), ForeignKey("hotels.id"), nullable=False)
    name: Mapped[str] = mapped_column(String(150), nullable=False)
    email: Mapped[str | None] = mapped_column(String(255))
    phone: Mapped[str] = mapped_column(String(25), nullable=False)
    whatsapp_opt_in: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    whatsapp_opt_in_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    marketing_opt_in: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    marketing_opt_in_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())

    __table_args__ = (
        UniqueConstraint("hotel_id", "id", name="uq_guests_hotel_id"),
        Index("ix_guests_hotel_phone", "hotel_id", "phone"),
    )


class Reservation(Base):
    __tablename__ = "reservations"

    id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), primary_key=True, default=new_uuid)
    hotel_id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), nullable=False)
    guest_id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), nullable=False)
    booking_reference: Mapped[str] = mapped_column(String(30), unique=True, nullable=False)
    check_in: Mapped[date] = mapped_column(Date, nullable=False)
    check_out: Mapped[date] = mapped_column(Date, nullable=False)
    adults: Mapped[int] = mapped_column(Integer, default=1, nullable=False)
    children: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    status: Mapped[str] = mapped_column(String(30), default="pending_payment", nullable=False)
    payment_method: Mapped[str] = mapped_column(String(30), nullable=False)
    total_amount: Mapped[Decimal] = mapped_column(Numeric(12, 2), nullable=False)
    subtotal_amount: Mapped[Decimal] = mapped_column(Numeric(12, 2), default=0, nullable=False)
    tax_amount: Mapped[Decimal] = mapped_column(Numeric(12, 2), default=0, nullable=False)
    discount_amount: Mapped[Decimal] = mapped_column(Numeric(12, 2), default=0, nullable=False)
    coupon_code: Mapped[str | None] = mapped_column(String(40))
    hold_expires_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())

    __table_args__ = (
        ForeignKeyConstraint(
            ["hotel_id", "guest_id"],
            ["guests.hotel_id", "guests.id"],
            name="fk_reservation_guest_same_hotel",
        ),
        UniqueConstraint("hotel_id", "id", name="uq_reservations_hotel_id"),
        CheckConstraint("check_out > check_in", name="ck_reservation_dates"),
        CheckConstraint("adults > 0", name="ck_reservation_adults"),
        CheckConstraint("children >= 0", name="ck_reservation_children"),
        CheckConstraint("total_amount >= 0", name="ck_reservation_total"),
        CheckConstraint(
            "status IN ('pending_payment', 'confirmed', 'cancelled', 'checked_in', 'checked_out', 'no_show')",
            name="ck_reservation_status",
        ),
        CheckConstraint(
            "payment_method IN ('online', 'pay_at_hotel')",
            name="ck_reservation_payment_method",
        ),
        Index("ix_reservations_hotel_checkin", "hotel_id", "check_in"),
    )

    guest: Mapped["Guest"] = relationship()
    room_allocations: Mapped[list["ReservationRoom"]] = relationship(back_populates="reservation")


class ReservationRoom(Base):
    __tablename__ = "reservation_rooms"

    id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), primary_key=True, default=new_uuid)
    hotel_id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), nullable=False)
    reservation_id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), nullable=False)
    room_id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), nullable=False)
    check_in: Mapped[date] = mapped_column(Date, nullable=False)
    check_out: Mapped[date] = mapped_column(Date, nullable=False)
    allocation_status: Mapped[str] = mapped_column(String(20), default="held", nullable=False)

    __table_args__ = (
        ForeignKeyConstraint(
            ["hotel_id", "reservation_id"],
            ["reservations.hotel_id", "reservations.id"],
            name="fk_allocation_reservation_same_hotel",
        ),
        ForeignKeyConstraint(
            ["hotel_id", "room_id"],
            ["rooms.hotel_id", "rooms.id"],
            name="fk_allocation_room_same_hotel",
        ),
        CheckConstraint("check_out > check_in", name="ck_allocation_dates"),
        CheckConstraint(
            "allocation_status IN ('held', 'confirmed', 'checked_in', 'released')",
            name="ck_allocation_status",
        ),
        ExcludeConstraint(
            ("room_id", "="),
            (func.daterange(check_in, check_out, "[)"), "&&"),
            where=text("allocation_status IN ('held', 'confirmed', 'checked_in')"),
            using="gist",
            name="ex_room_allocation_overlap",
        ),
        Index("ix_allocations_hotel_dates", "hotel_id", "check_in", "check_out"),
    )

    room: Mapped["Room"] = relationship(back_populates="allocations")
    reservation: Mapped["Reservation"] = relationship(back_populates="room_allocations")


class Payment(Base):
    __tablename__ = "payments"

    id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), primary_key=True, default=new_uuid)
    hotel_id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), nullable=False)
    reservation_id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), nullable=False)
    amount: Mapped[Decimal] = mapped_column(Numeric(12, 2), nullable=False)
    provider: Mapped[str | None] = mapped_column(String(50))
    provider_reference: Mapped[str | None] = mapped_column(String(150), unique=True)
    provider_payment_id: Mapped[str | None] = mapped_column(String(150), unique=True)
    refunded_amount: Mapped[Decimal] = mapped_column(Numeric(12, 2), default=0, nullable=False)
    status: Mapped[str] = mapped_column(String(20), default="pending", nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())

    __table_args__ = (
        ForeignKeyConstraint(
            ["hotel_id", "reservation_id"],
            ["reservations.hotel_id", "reservations.id"],
            name="fk_payment_reservation_same_hotel",
        ),
        CheckConstraint("amount >= 0", name="ck_payment_amount"),
        CheckConstraint(
            "status IN ('pending', 'success', 'failed', 'refunded')",
            name="ck_payment_status",
        ),
    )


class WebhookEvent(Base):
    __tablename__ = "webhook_events"
    id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), primary_key=True, default=new_uuid)
    provider: Mapped[str] = mapped_column(String(40), nullable=False)
    event_id: Mapped[str] = mapped_column(String(180), nullable=False)
    event_type: Mapped[str] = mapped_column(String(120), nullable=False)
    processed_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())
    __table_args__ = (UniqueConstraint("provider", "event_id", name="uq_webhook_provider_event"),)


class AuditLog(Base):
    __tablename__ = "audit_logs"
    id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), primary_key=True, default=new_uuid)
    hotel_id: Mapped[uuid.UUID | None] = mapped_column(UUID(as_uuid=True), ForeignKey("hotels.id"))
    actor_user_id: Mapped[uuid.UUID | None] = mapped_column(UUID(as_uuid=True), ForeignKey("users.id"))
    action: Mapped[str] = mapped_column(String(100), nullable=False)
    entity_type: Mapped[str] = mapped_column(String(80), nullable=False)
    entity_id: Mapped[str | None] = mapped_column(String(80))
    details: Mapped[str | None] = mapped_column(Text)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())
    __table_args__ = (Index("ix_audit_logs_hotel_created", "hotel_id", "created_at"),)


class WhatsAppInboundMessage(Base):
    __tablename__ = "whatsapp_inbound_messages"
    id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), primary_key=True, default=new_uuid)
    message_id: Mapped[str] = mapped_column(String(180), unique=True, nullable=False)
    phone_number_id: Mapped[str | None] = mapped_column(String(80))
    from_phone: Mapped[str] = mapped_column(String(30), nullable=False)
    message_type: Mapped[str] = mapped_column(String(30), nullable=False)
    message_text: Mapped[str | None] = mapped_column(Text)
    received_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())
    processing_status: Mapped[str] = mapped_column(String(20), default="received", nullable=False)
    __table_args__ = (
        Index("ix_whatsapp_inbound_from_received", "from_phone", "received_at"),
        CheckConstraint("processing_status IN ('received', 'replied', 'ignored', 'failed')", name="ck_whatsapp_inbound_status"),
    )


class HotelIntegration(Base):
    __tablename__ = "hotel_integrations"
    id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), primary_key=True, default=new_uuid)
    hotel_id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), ForeignKey("hotels.id"), unique=True, nullable=False)
    whatsapp_phone_number_id: Mapped[str | None] = mapped_column(String(100), unique=True)
    whatsapp_business_account_id: Mapped[str | None] = mapped_column(String(100))
    whatsapp_booking_template_name: Mapped[str | None] = mapped_column(String(120))
    whatsapp_notification_template_name: Mapped[str | None] = mapped_column(String(120))
    whatsapp_marketing_template_name: Mapped[str | None] = mapped_column(String(120))
    whatsapp_template_language: Mapped[str] = mapped_column(String(20), default="en", nullable=False)
    whatsapp_access_token_encrypted: Mapped[str | None] = mapped_column(Text)
    whatsapp_verify_token_encrypted: Mapped[str | None] = mapped_column(Text)
    razorpay_key_id: Mapped[str | None] = mapped_column(String(120))
    razorpay_key_secret_encrypted: Mapped[str | None] = mapped_column(Text)
    razorpay_webhook_secret_encrypted: Mapped[str | None] = mapped_column(Text)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now(), onupdate=func.now())


class WhatsAppConversation(Base):
    __tablename__ = "whatsapp_conversations"
    id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), primary_key=True, default=new_uuid)
    hotel_id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), ForeignKey("hotels.id"), nullable=False)
    customer_phone: Mapped[str] = mapped_column(String(30), nullable=False)
    customer_name: Mapped[str | None] = mapped_column(String(150))
    status: Mapped[str] = mapped_column(String(20), default="open", nullable=False)
    assigned_user_id: Mapped[uuid.UUID | None] = mapped_column(UUID(as_uuid=True), ForeignKey("users.id"))
    last_message_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())
    __table_args__ = (
        UniqueConstraint("hotel_id", "customer_phone", name="uq_whatsapp_conversation_hotel_phone"),
        CheckConstraint("status IN ('open', 'pending', 'closed')", name="ck_whatsapp_conversation_status"),
        Index("ix_whatsapp_conversation_hotel_last", "hotel_id", "last_message_at"),
    )


class NotificationOutbox(Base):
    __tablename__ = "notification_outbox"
    id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), primary_key=True, default=new_uuid)
    hotel_id: Mapped[uuid.UUID | None] = mapped_column(UUID(as_uuid=True), ForeignKey("hotels.id"))
    event_type: Mapped[str] = mapped_column(String(100), nullable=False)
    channel: Mapped[str] = mapped_column(String(30), nullable=False)
    recipient: Mapped[str | None] = mapped_column(String(255))
    payload: Mapped[dict] = mapped_column(JSONB, nullable=False)
    status: Mapped[str] = mapped_column(String(20), default="pending", nullable=False)
    attempts: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    next_attempt_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now(), nullable=False)
    last_error: Mapped[str | None] = mapped_column(Text)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())
    sent_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    __table_args__ = (
        CheckConstraint("channel IN ('email', 'whatsapp', 'n8n')", name="ck_outbox_channel"),
        CheckConstraint("status IN ('pending', 'processing', 'sent', 'failed')", name="ck_outbox_status"),
        Index("ix_outbox_due", "status", "next_attempt_at"),
    )


class HotelInvitation(Base):
    __tablename__ = "hotel_invitations"
    id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), primary_key=True, default=new_uuid)
    hotel_id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), ForeignKey("hotels.id"), nullable=False)
    email: Mapped[str] = mapped_column(String(255), nullable=False)
    phone: Mapped[str | None] = mapped_column(String(25))
    role: Mapped[str] = mapped_column(String(30), nullable=False)
    token_hash: Mapped[str] = mapped_column(String(64), unique=True, nullable=False)
    invited_by_user_id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), ForeignKey("users.id"), nullable=False)
    expires_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    accepted_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())
    __table_args__ = (
        CheckConstraint("role IN ('admin', 'manager', 'staff')", name="ck_hotel_invitation_role"),
        Index("ix_hotel_invitation_hotel_email", "hotel_id", "email"),
    )


class PaymentRefund(Base):
    __tablename__ = "payment_refunds"
    id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), primary_key=True, default=new_uuid)
    payment_id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), ForeignKey("payments.id"), nullable=False)
    provider_refund_id: Mapped[str] = mapped_column(String(150), unique=True, nullable=False)
    amount: Mapped[Decimal] = mapped_column(Numeric(12, 2), nullable=False)
    status: Mapped[str] = mapped_column(String(20), default="pending", nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())
    processed_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    __table_args__ = (
        CheckConstraint("amount > 0", name="ck_payment_refund_amount"),
        CheckConstraint("status IN ('pending', 'processed', 'failed')", name="ck_payment_refund_status"),
        Index("ix_payment_refunds_payment", "payment_id", "created_at"),
    )


class RoomRate(Base):
    __tablename__ = "room_rates"
    id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), primary_key=True, default=new_uuid)
    hotel_id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), ForeignKey("hotels.id"), nullable=False)
    room_type_id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), nullable=False)
    rate_date: Mapped[date] = mapped_column(Date, nullable=False)
    nightly_rate: Mapped[Decimal] = mapped_column(Numeric(12, 2), nullable=False)
    stop_sell: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    min_stay: Mapped[int] = mapped_column(Integer, default=1, nullable=False)
    __table_args__ = (
        ForeignKeyConstraint(
            ["hotel_id", "room_type_id"],
            ["room_types.hotel_id", "room_types.id"],
            name="fk_room_rates_type_same_hotel",
        ),
        UniqueConstraint("hotel_id", "room_type_id", "rate_date", name="uq_room_rate_day"),
        CheckConstraint("nightly_rate >= 0", name="ck_room_rate_nonnegative"),
        CheckConstraint("min_stay >= 1", name="ck_room_rate_min_stay"),
        Index("ix_room_rates_hotel_type_date", "hotel_id", "room_type_id", "rate_date"),
    )


class HousekeepingTask(Base):
    __tablename__ = "housekeeping_tasks"

    id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), primary_key=True, default=new_uuid)
    hotel_id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), ForeignKey("hotels.id"), nullable=False)
    room_id: Mapped[uuid.UUID | None] = mapped_column(UUID(as_uuid=True), ForeignKey("rooms.id"))
    title: Mapped[str] = mapped_column(String(180), nullable=False)
    description: Mapped[str | None] = mapped_column(Text)
    priority: Mapped[str] = mapped_column(String(20), default="normal", nullable=False)
    status: Mapped[str] = mapped_column(String(20), default="pending", nullable=False)
    assigned_user_id: Mapped[uuid.UUID | None] = mapped_column(UUID(as_uuid=True), ForeignKey("users.id"))
    due_date: Mapped[date | None] = mapped_column(Date)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now(), nullable=False)
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now(), onupdate=func.now(), nullable=False)

    __table_args__ = (
        CheckConstraint("priority IN ('low', 'normal', 'high', 'urgent')", name="ck_housekeeping_priority"),
        CheckConstraint("status IN ('pending', 'in_progress', 'completed', 'cancelled')", name="ck_housekeeping_status"),
        Index("ix_housekeeping_hotel_status_due", "hotel_id", "status", "due_date"),
    )


class Coupon(Base):
    __tablename__ = "coupons"
    id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), primary_key=True, default=new_uuid)
    hotel_id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), ForeignKey("hotels.id"), nullable=False)
    code: Mapped[str] = mapped_column(String(40), nullable=False)
    discount_type: Mapped[str] = mapped_column(String(20), nullable=False)
    discount_value: Mapped[Decimal] = mapped_column(Numeric(12, 2), nullable=False)
    min_booking_amount: Mapped[Decimal] = mapped_column(Numeric(12, 2), default=0, nullable=False)
    max_discount: Mapped[Decimal | None] = mapped_column(Numeric(12, 2))
    starts_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    ends_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    usage_limit: Mapped[int | None] = mapped_column(Integer)
    usage_count: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    is_active: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())
    __table_args__ = (
        UniqueConstraint("hotel_id", "code", name="uq_coupon_hotel_code"),
        CheckConstraint("discount_type IN ('percent', 'fixed')", name="ck_coupon_discount_type"),
        CheckConstraint("discount_value > 0", name="ck_coupon_discount_value"),
        CheckConstraint("usage_count >= 0", name="ck_coupon_usage_count"),
    )


class CancellationRequest(Base):
    __tablename__ = "cancellation_requests"
    id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), primary_key=True, default=new_uuid)
    hotel_id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), ForeignKey("hotels.id"), nullable=False)
    reservation_id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), ForeignKey("reservations.id"), nullable=False)
    reason: Mapped[str | None] = mapped_column(Text)
    status: Mapped[str] = mapped_column(String(20), default="pending", nullable=False)
    resolution_note: Mapped[str | None] = mapped_column(Text)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())
    resolved_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    __table_args__ = (
        CheckConstraint("status IN ('pending', 'approved', 'rejected')", name="ck_cancellation_request_status"),
        Index("ix_cancellation_requests_hotel_status", "hotel_id", "status", "created_at"),
    )


class DiningMenuItem(Base):
    __tablename__ = "dining_menu_items"
    id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), primary_key=True, default=new_uuid)
    hotel_id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), ForeignKey("hotels.id"), nullable=False)
    name: Mapped[str] = mapped_column(String(140), nullable=False)
    description: Mapped[str | None] = mapped_column(Text)
    category: Mapped[str] = mapped_column(String(80), default="Main course", nullable=False)
    price: Mapped[Decimal] = mapped_column(Numeric(10, 2), nullable=False)
    image_url: Mapped[str | None] = mapped_column(Text)
    is_vegetarian: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    is_available: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())
    __table_args__ = (CheckConstraint("price >= 0", name="ck_dining_menu_price"), Index("ix_dining_menu_hotel_available", "hotel_id", "is_available"))


class DiningTableReservation(Base):
    __tablename__ = "dining_table_reservations"
    id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), primary_key=True, default=new_uuid)
    hotel_id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), ForeignKey("hotels.id"), nullable=False)
    guest_name: Mapped[str] = mapped_column(String(150), nullable=False)
    guest_phone: Mapped[str] = mapped_column(String(25), nullable=False)
    guest_email: Mapped[str | None] = mapped_column(String(255))
    reservation_date: Mapped[date] = mapped_column(Date, nullable=False)
    reservation_time: Mapped[str] = mapped_column(String(10), nullable=False)
    party_size: Mapped[int] = mapped_column(Integer, nullable=False)
    special_request: Mapped[str | None] = mapped_column(Text)
    whatsapp_opt_in: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    whatsapp_opt_in_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    status: Mapped[str] = mapped_column(String(20), default="pending", nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())
    __table_args__ = (CheckConstraint("party_size > 0 AND party_size <= 30", name="ck_dining_party_size"), CheckConstraint("status IN ('pending', 'confirmed', 'cancelled')", name="ck_dining_table_status"), Index("ix_dining_table_hotel_date", "hotel_id", "reservation_date"))


class AutomationRun(Base):
    __tablename__ = "automation_runs"
    id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), primary_key=True, default=new_uuid)
    hotel_id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), ForeignKey("hotels.id"), nullable=False)
    reservation_id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), ForeignKey("reservations.id"), nullable=False)
    event_type: Mapped[str] = mapped_column(String(80), nullable=False)
    scheduled_for: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    processed_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())
    __table_args__ = (UniqueConstraint("reservation_id", "event_type", name="uq_automation_reservation_event"), Index("ix_automation_runs_schedule", "scheduled_for", "processed_at"))
