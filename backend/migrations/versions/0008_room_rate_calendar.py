"""Daily room rate calendar and stop-sell controls.

Revision ID: 0008_room_rate_calendar
Revises: 0007_payment_refund_records
"""
from alembic import op
import sqlalchemy as sa
from sqlalchemy.dialects import postgresql

revision = "0008_room_rate_calendar"
down_revision = "0007_payment_refund_records"
branch_labels = None
depends_on = None


def upgrade():
    op.create_table(
        "room_rates",
        sa.Column("id", postgresql.UUID(as_uuid=True), primary_key=True, nullable=False),
        sa.Column("hotel_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("room_type_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("rate_date", sa.Date(), nullable=False),
        sa.Column("nightly_rate", sa.Numeric(12, 2), nullable=False),
        sa.Column("stop_sell", sa.Boolean(), server_default=sa.false(), nullable=False),
        sa.Column("min_stay", sa.Integer(), server_default="1", nullable=False),
        sa.ForeignKeyConstraint(["hotel_id"], ["hotels.id"], name="fk_room_rates_hotel"),
        sa.ForeignKeyConstraint(["hotel_id", "room_type_id"], ["room_types.hotel_id", "room_types.id"], name="fk_room_rates_type_same_hotel"),
        sa.UniqueConstraint("hotel_id", "room_type_id", "rate_date", name="uq_room_rate_day"),
        sa.CheckConstraint("nightly_rate >= 0", name="ck_room_rate_nonnegative"),
        sa.CheckConstraint("min_stay >= 1", name="ck_room_rate_min_stay"),
    )
    op.create_index("ix_room_rates_hotel_type_date", "room_rates", ["hotel_id", "room_type_id", "rate_date"])


def downgrade():
    op.drop_index("ix_room_rates_hotel_type_date", table_name="room_rates")
    op.drop_table("room_rates")
