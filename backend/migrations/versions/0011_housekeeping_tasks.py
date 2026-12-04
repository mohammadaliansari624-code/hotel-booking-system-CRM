"""Add hotel housekeeping task management.

Revision ID: 0011_housekeeping_tasks
Revises: 0010_guest_whatsapp_consent
"""
from alembic import op
import sqlalchemy as sa
from sqlalchemy.dialects import postgresql

revision = "0011_housekeeping_tasks"
down_revision = "0010_guest_whatsapp_consent"
branch_labels = None
depends_on = None


def upgrade():
    op.create_table(
        "housekeeping_tasks",
        sa.Column("id", postgresql.UUID(as_uuid=True), primary_key=True, nullable=False),
        sa.Column("hotel_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("room_id", postgresql.UUID(as_uuid=True), nullable=True),
        sa.Column("title", sa.String(180), nullable=False),
        sa.Column("description", sa.Text(), nullable=True),
        sa.Column("priority", sa.String(20), server_default="normal", nullable=False),
        sa.Column("status", sa.String(20), server_default="pending", nullable=False),
        sa.Column("assigned_user_id", postgresql.UUID(as_uuid=True), nullable=True),
        sa.Column("due_date", sa.Date(), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
        sa.ForeignKeyConstraint(["hotel_id"], ["hotels.id"], name="fk_housekeeping_hotel"),
        sa.ForeignKeyConstraint(["room_id"], ["rooms.id"], name="fk_housekeeping_room"),
        sa.ForeignKeyConstraint(["assigned_user_id"], ["users.id"], name="fk_housekeeping_assignee"),
        sa.CheckConstraint("priority IN ('low', 'normal', 'high', 'urgent')", name="ck_housekeeping_priority"),
        sa.CheckConstraint("status IN ('pending', 'in_progress', 'completed', 'cancelled')", name="ck_housekeeping_status"),
    )
    op.create_index("ix_housekeeping_hotel_status_due", "housekeeping_tasks", ["hotel_id", "status", "due_date"])


def downgrade():
    op.drop_index("ix_housekeeping_hotel_status_due", table_name="housekeeping_tasks")
    op.drop_table("housekeeping_tasks")
