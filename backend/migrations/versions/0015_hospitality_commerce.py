"""Dining, coupons, GST, cancellation requests and lifecycle automation.

Revision ID: 0015_hospitality_commerce
Revises: 0014_room_cleaning_status
"""
from alembic import op
import sqlalchemy as sa
from sqlalchemy.dialects import postgresql

revision = "0015_hospitality_commerce"
down_revision = "0014_room_cleaning_status"
branch_labels = None
depends_on = None


def upgrade():
    op.add_column("hotels", sa.Column("gst_rate", sa.Numeric(5, 2), server_default="0", nullable=False))
    op.add_column("hotels", sa.Column("gstin", sa.String(20), nullable=True))
    op.add_column("guests", sa.Column("marketing_opt_in", sa.Boolean(), server_default=sa.false(), nullable=False))
    op.add_column("guests", sa.Column("marketing_opt_in_at", sa.DateTime(timezone=True), nullable=True))
    op.add_column("users", sa.Column("phone", sa.String(25), nullable=True))
    op.add_column("hotel_invitations", sa.Column("phone", sa.String(25), nullable=True))
    op.add_column("reservations", sa.Column("subtotal_amount", sa.Numeric(12, 2), server_default="0", nullable=False))
    op.add_column("reservations", sa.Column("tax_amount", sa.Numeric(12, 2), server_default="0", nullable=False))
    op.add_column("reservations", sa.Column("discount_amount", sa.Numeric(12, 2), server_default="0", nullable=False))
    op.add_column("reservations", sa.Column("coupon_code", sa.String(40), nullable=True))

    op.create_table(
        "coupons",
        sa.Column("id", postgresql.UUID(as_uuid=True), primary_key=True),
        sa.Column("hotel_id", postgresql.UUID(as_uuid=True), sa.ForeignKey("hotels.id"), nullable=False),
        sa.Column("code", sa.String(40), nullable=False),
        sa.Column("discount_type", sa.String(20), nullable=False),
        sa.Column("discount_value", sa.Numeric(12, 2), nullable=False),
        sa.Column("min_booking_amount", sa.Numeric(12, 2), server_default="0", nullable=False),
        sa.Column("max_discount", sa.Numeric(12, 2), nullable=True),
        sa.Column("starts_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("ends_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("usage_limit", sa.Integer(), nullable=True),
        sa.Column("usage_count", sa.Integer(), server_default="0", nullable=False),
        sa.Column("is_active", sa.Boolean(), server_default=sa.true(), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.func.now()),
        sa.UniqueConstraint("hotel_id", "code", name="uq_coupon_hotel_code"),
        sa.CheckConstraint("discount_type IN ('percent', 'fixed')", name="ck_coupon_discount_type"),
        sa.CheckConstraint("discount_value > 0", name="ck_coupon_discount_value"),
        sa.CheckConstraint("usage_count >= 0", name="ck_coupon_usage_count"),
    )
    op.create_table(
        "cancellation_requests",
        sa.Column("id", postgresql.UUID(as_uuid=True), primary_key=True),
        sa.Column("hotel_id", postgresql.UUID(as_uuid=True), sa.ForeignKey("hotels.id"), nullable=False),
        sa.Column("reservation_id", postgresql.UUID(as_uuid=True), sa.ForeignKey("reservations.id"), nullable=False),
        sa.Column("reason", sa.Text(), nullable=True),
        sa.Column("status", sa.String(20), server_default="pending", nullable=False),
        sa.Column("resolution_note", sa.Text(), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.func.now()),
        sa.Column("resolved_at", sa.DateTime(timezone=True), nullable=True),
        sa.CheckConstraint("status IN ('pending', 'approved', 'rejected')", name="ck_cancellation_request_status"),
    )
    op.create_index("ix_cancellation_requests_hotel_status", "cancellation_requests", ["hotel_id", "status", "created_at"])
    op.create_table(
        "dining_menu_items",
        sa.Column("id", postgresql.UUID(as_uuid=True), primary_key=True),
        sa.Column("hotel_id", postgresql.UUID(as_uuid=True), sa.ForeignKey("hotels.id"), nullable=False),
        sa.Column("name", sa.String(140), nullable=False),
        sa.Column("description", sa.Text(), nullable=True),
        sa.Column("category", sa.String(80), server_default="Main course", nullable=False),
        sa.Column("price", sa.Numeric(10, 2), nullable=False),
        sa.Column("image_url", sa.Text(), nullable=True),
        sa.Column("is_vegetarian", sa.Boolean(), server_default=sa.false(), nullable=False),
        sa.Column("is_available", sa.Boolean(), server_default=sa.true(), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.func.now()),
        sa.CheckConstraint("price >= 0", name="ck_dining_menu_price"),
    )
    op.create_index("ix_dining_menu_hotel_available", "dining_menu_items", ["hotel_id", "is_available"])
    op.create_table(
        "dining_table_reservations",
        sa.Column("id", postgresql.UUID(as_uuid=True), primary_key=True),
        sa.Column("hotel_id", postgresql.UUID(as_uuid=True), sa.ForeignKey("hotels.id"), nullable=False),
        sa.Column("guest_name", sa.String(150), nullable=False),
        sa.Column("guest_phone", sa.String(25), nullable=False),
        sa.Column("guest_email", sa.String(255), nullable=True),
        sa.Column("reservation_date", sa.Date(), nullable=False),
        sa.Column("reservation_time", sa.String(10), nullable=False),
        sa.Column("party_size", sa.Integer(), nullable=False),
        sa.Column("special_request", sa.Text(), nullable=True),
        sa.Column("status", sa.String(20), server_default="pending", nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.func.now()),
        sa.CheckConstraint("party_size > 0 AND party_size <= 30", name="ck_dining_party_size"),
        sa.CheckConstraint("status IN ('pending', 'confirmed', 'cancelled')", name="ck_dining_table_status"),
    )
    op.create_index("ix_dining_table_hotel_date", "dining_table_reservations", ["hotel_id", "reservation_date"])
    op.create_table(
        "automation_runs",
        sa.Column("id", postgresql.UUID(as_uuid=True), primary_key=True),
        sa.Column("hotel_id", postgresql.UUID(as_uuid=True), sa.ForeignKey("hotels.id"), nullable=False),
        sa.Column("reservation_id", postgresql.UUID(as_uuid=True), sa.ForeignKey("reservations.id"), nullable=False),
        sa.Column("event_type", sa.String(80), nullable=False),
        sa.Column("scheduled_for", sa.DateTime(timezone=True), nullable=False),
        sa.Column("processed_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.func.now()),
        sa.UniqueConstraint("reservation_id", "event_type", name="uq_automation_reservation_event"),
    )
    op.create_index("ix_automation_runs_schedule", "automation_runs", ["scheduled_for", "processed_at"])
    op.add_column("hotel_integrations", sa.Column("whatsapp_notification_template_name", sa.String(120), nullable=True))
    op.add_column("hotel_integrations", sa.Column("whatsapp_marketing_template_name", sa.String(120), nullable=True))
    op.add_column("dining_table_reservations", sa.Column("whatsapp_opt_in", sa.Boolean(), server_default=sa.false(), nullable=False))
    op.add_column("dining_table_reservations", sa.Column("whatsapp_opt_in_at", sa.DateTime(timezone=True), nullable=True))


def downgrade():
    op.drop_column("hotel_invitations", "phone")
    op.drop_column("users", "phone")
    op.drop_column("dining_table_reservations", "whatsapp_opt_in_at")
    op.drop_column("dining_table_reservations", "whatsapp_opt_in")
    op.drop_column("hotel_integrations", "whatsapp_marketing_template_name")
    op.drop_column("hotel_integrations", "whatsapp_notification_template_name")
    op.drop_index("ix_automation_runs_schedule", table_name="automation_runs")
    op.drop_table("automation_runs")
    op.drop_index("ix_dining_table_hotel_date", table_name="dining_table_reservations")
    op.drop_table("dining_table_reservations")
    op.drop_index("ix_dining_menu_hotel_available", table_name="dining_menu_items")
    op.drop_table("dining_menu_items")
    op.drop_index("ix_cancellation_requests_hotel_status", table_name="cancellation_requests")
    op.drop_table("cancellation_requests")
    op.drop_table("coupons")
    for column in ("coupon_code", "discount_amount", "tax_amount", "subtotal_amount"):
        op.drop_column("reservations", column)
    op.drop_column("guests", "marketing_opt_in_at")
    op.drop_column("guests", "marketing_opt_in")
    op.drop_column("hotels", "gstin")
    op.drop_column("hotels", "gst_rate")
