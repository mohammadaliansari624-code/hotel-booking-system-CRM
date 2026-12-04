"""Initial BookFlow AI hotel schema.

Revision ID: 0001_initial
Revises:
"""
from alembic import op
import sqlalchemy as sa
from sqlalchemy.dialects import postgresql
from sqlalchemy.dialects.postgresql import ExcludeConstraint

revision = "0001_initial"
down_revision = None
branch_labels = None
depends_on = None


def upgrade():
    op.execute("CREATE EXTENSION IF NOT EXISTS btree_gist")

    op.create_table(
        "hotels",
        sa.Column("id", postgresql.UUID(as_uuid=True), primary_key=True, nullable=False),
        sa.Column("name", sa.String(180), nullable=False),
        sa.Column("slug", sa.String(120), nullable=False),
        sa.Column("email", sa.String(255)),
        sa.Column("phone", sa.String(25)),
        sa.Column("address", sa.Text()),
        sa.Column("timezone", sa.String(60), server_default="Asia/Kolkata", nullable=False),
        sa.Column("status", sa.String(20), server_default="active", nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.func.now()),
        sa.UniqueConstraint("slug", name="uq_hotels_slug"),
        sa.CheckConstraint("status IN ('active', 'suspended', 'inactive')", name="ck_hotel_status"),
    )
    op.create_index("ix_hotels_slug", "hotels", ["slug"], unique=True)

    op.create_table(
        "users",
        sa.Column("id", postgresql.UUID(as_uuid=True), primary_key=True, nullable=False),
        sa.Column("name", sa.String(150), nullable=False),
        sa.Column("email", sa.String(255), nullable=False),
        sa.Column("password_hash", sa.Text(), nullable=False),
        sa.Column("is_active", sa.Boolean(), server_default=sa.true(), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.func.now()),
        sa.UniqueConstraint("email", name="uq_users_email"),
    )
    op.create_index("ix_users_email", "users", ["email"], unique=True)

    op.create_table(
        "hotel_memberships",
        sa.Column("id", postgresql.UUID(as_uuid=True), primary_key=True, nullable=False),
        sa.Column("hotel_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("user_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("role", sa.String(30), server_default="staff", nullable=False),
        sa.ForeignKeyConstraint(["hotel_id"], ["hotels.id"], name="fk_membership_hotel"),
        sa.ForeignKeyConstraint(["user_id"], ["users.id"], name="fk_membership_user"),
        sa.UniqueConstraint("hotel_id", "user_id", name="uq_hotel_membership_user"),
        sa.CheckConstraint("role IN ('owner', 'admin', 'manager', 'staff')", name="ck_membership_role"),
    )

    op.create_table(
        "room_types",
        sa.Column("id", postgresql.UUID(as_uuid=True), primary_key=True, nullable=False),
        sa.Column("hotel_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("name", sa.String(120), nullable=False),
        sa.Column("description", sa.Text()),
        sa.Column("max_adults", sa.Integer(), server_default="2", nullable=False),
        sa.Column("max_children", sa.Integer(), server_default="0", nullable=False),
        sa.Column("base_price", sa.Numeric(12, 2), nullable=False),
        sa.Column("is_active", sa.Boolean(), server_default=sa.true(), nullable=False),
        sa.ForeignKeyConstraint(["hotel_id"], ["hotels.id"], name="fk_room_types_hotel"),
        sa.UniqueConstraint("hotel_id", "id", name="uq_room_types_hotel_id"),
        sa.CheckConstraint("max_adults > 0", name="ck_room_type_max_adults"),
        sa.CheckConstraint("max_children >= 0", name="ck_room_type_max_children"),
        sa.CheckConstraint("base_price >= 0", name="ck_room_type_base_price"),
    )

    op.create_table(
        "rooms",
        sa.Column("id", postgresql.UUID(as_uuid=True), primary_key=True, nullable=False),
        sa.Column("hotel_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("room_type_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("room_number", sa.String(30), nullable=False),
        sa.Column("floor", sa.String(30)),
        sa.Column("status", sa.String(20), server_default="available", nullable=False),
        sa.ForeignKeyConstraint(["hotel_id"], ["hotels.id"], name="fk_rooms_hotel"),
        sa.ForeignKeyConstraint(
            ["hotel_id", "room_type_id"], ["room_types.hotel_id", "room_types.id"],
            name="fk_rooms_room_type_same_hotel",
        ),
        sa.UniqueConstraint("hotel_id", "room_number", name="uq_room_number_per_hotel"),
        sa.UniqueConstraint("hotel_id", "id", name="uq_rooms_hotel_id"),
        sa.CheckConstraint("status IN ('available', 'maintenance', 'inactive')", name="ck_room_status"),
    )

    op.create_table(
        "guests",
        sa.Column("id", postgresql.UUID(as_uuid=True), primary_key=True, nullable=False),
        sa.Column("hotel_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("name", sa.String(150), nullable=False),
        sa.Column("email", sa.String(255)),
        sa.Column("phone", sa.String(25), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.func.now()),
        sa.ForeignKeyConstraint(["hotel_id"], ["hotels.id"], name="fk_guests_hotel"),
        sa.UniqueConstraint("hotel_id", "id", name="uq_guests_hotel_id"),
    )
    op.create_index("ix_guests_hotel_phone", "guests", ["hotel_id", "phone"])

    op.create_table(
        "reservations",
        sa.Column("id", postgresql.UUID(as_uuid=True), primary_key=True, nullable=False),
        sa.Column("hotel_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("guest_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("booking_reference", sa.String(30), nullable=False),
        sa.Column("check_in", sa.Date(), nullable=False),
        sa.Column("check_out", sa.Date(), nullable=False),
        sa.Column("adults", sa.Integer(), server_default="1", nullable=False),
        sa.Column("children", sa.Integer(), server_default="0", nullable=False),
        sa.Column("status", sa.String(30), server_default="pending_payment", nullable=False),
        sa.Column("payment_method", sa.String(30), nullable=False),
        sa.Column("total_amount", sa.Numeric(12, 2), nullable=False),
        sa.Column("hold_expires_at", sa.DateTime(timezone=True)),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.func.now()),
        sa.ForeignKeyConstraint(["hotel_id", "guest_id"], ["guests.hotel_id", "guests.id"], name="fk_reservation_guest_same_hotel"),
        sa.UniqueConstraint("booking_reference", name="uq_reservations_booking_reference"),
        sa.UniqueConstraint("hotel_id", "id", name="uq_reservations_hotel_id"),
        sa.CheckConstraint("check_out > check_in", name="ck_reservation_dates"),
        sa.CheckConstraint("adults > 0", name="ck_reservation_adults"),
        sa.CheckConstraint("children >= 0", name="ck_reservation_children"),
        sa.CheckConstraint("total_amount >= 0", name="ck_reservation_total"),
        sa.CheckConstraint("status IN ('pending_payment', 'confirmed', 'cancelled', 'checked_in', 'checked_out', 'no_show')", name="ck_reservation_status"),
        sa.CheckConstraint("payment_method IN ('online', 'pay_at_hotel')", name="ck_reservation_payment_method"),
    )
    op.create_index("ix_reservations_hotel_checkin", "reservations", ["hotel_id", "check_in"])

    op.create_table(
        "reservation_rooms",
        sa.Column("id", postgresql.UUID(as_uuid=True), primary_key=True, nullable=False),
        sa.Column("hotel_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("reservation_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("room_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("check_in", sa.Date(), nullable=False),
        sa.Column("check_out", sa.Date(), nullable=False),
        sa.Column("allocation_status", sa.String(20), server_default="held", nullable=False),
        sa.ForeignKeyConstraint(["hotel_id", "reservation_id"], ["reservations.hotel_id", "reservations.id"], name="fk_allocation_reservation_same_hotel"),
        sa.ForeignKeyConstraint(["hotel_id", "room_id"], ["rooms.hotel_id", "rooms.id"], name="fk_allocation_room_same_hotel"),
        sa.CheckConstraint("check_out > check_in", name="ck_allocation_dates"),
        sa.CheckConstraint("allocation_status IN ('held', 'confirmed', 'checked_in', 'released')", name="ck_allocation_status"),
        ExcludeConstraint(
            ("room_id", "="),
            (sa.func.daterange(sa.column("check_in"), sa.column("check_out"), "[)"), "&&"),
            where=sa.text("allocation_status IN ('held', 'confirmed', 'checked_in')"),
            using="gist",
            name="ex_room_allocation_overlap",
        ),
    )
    op.create_index("ix_allocations_hotel_dates", "reservation_rooms", ["hotel_id", "check_in", "check_out"])

    op.create_table(
        "payments",
        sa.Column("id", postgresql.UUID(as_uuid=True), primary_key=True, nullable=False),
        sa.Column("hotel_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("reservation_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("amount", sa.Numeric(12, 2), nullable=False),
        sa.Column("provider", sa.String(50)),
        sa.Column("provider_reference", sa.String(150)),
        sa.Column("status", sa.String(20), server_default="pending", nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.func.now()),
        sa.ForeignKeyConstraint(["hotel_id", "reservation_id"], ["reservations.hotel_id", "reservations.id"], name="fk_payment_reservation_same_hotel"),
        sa.UniqueConstraint("provider_reference", name="uq_payments_provider_reference"),
        sa.CheckConstraint("amount >= 0", name="ck_payment_amount"),
        sa.CheckConstraint("status IN ('pending', 'success', 'failed', 'refunded')", name="ck_payment_status"),
    )


def downgrade():
    op.drop_table("payments")
    op.drop_index("ix_allocations_hotel_dates", table_name="reservation_rooms")
    op.drop_table("reservation_rooms")
    op.drop_index("ix_reservations_hotel_checkin", table_name="reservations")
    op.drop_table("reservations")
    op.drop_index("ix_guests_hotel_phone", table_name="guests")
    op.drop_table("guests")
    op.drop_table("rooms")
    op.drop_table("room_types")
    op.drop_table("hotel_memberships")
    op.drop_index("ix_users_email", table_name="users")
    op.drop_table("users")
    op.drop_index("ix_hotels_slug", table_name="hotels")
    op.drop_table("hotels")
