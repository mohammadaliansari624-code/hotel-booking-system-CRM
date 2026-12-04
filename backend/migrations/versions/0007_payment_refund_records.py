"""Idempotent payment refund records.

Revision ID: 0007_payment_refund_records
Revises: 0006_team_invitations
"""
from alembic import op
import sqlalchemy as sa
from sqlalchemy.dialects import postgresql

revision = "0007_payment_refund_records"
down_revision = "0006_team_invitations"
branch_labels = None
depends_on = None


def upgrade():
    op.create_table(
        "payment_refunds",
        sa.Column("id", postgresql.UUID(as_uuid=True), primary_key=True, nullable=False),
        sa.Column("payment_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("provider_refund_id", sa.String(150), nullable=False),
        sa.Column("amount", sa.Numeric(12, 2), nullable=False),
        sa.Column("status", sa.String(20), server_default="pending", nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
        sa.Column("processed_at", sa.DateTime(timezone=True)),
        sa.ForeignKeyConstraint(["payment_id"], ["payments.id"], name="fk_payment_refund_payment"),
        sa.UniqueConstraint("provider_refund_id", name="uq_payment_refund_provider_id"),
        sa.CheckConstraint("amount > 0", name="ck_payment_refund_amount"),
        sa.CheckConstraint("status IN ('pending', 'processed', 'failed')", name="ck_payment_refund_status"),
    )
    op.create_index("ix_payment_refunds_payment", "payment_refunds", ["payment_id", "created_at"])


def downgrade():
    op.drop_index("ix_payment_refunds_payment", table_name="payment_refunds")
    op.drop_table("payment_refunds")
