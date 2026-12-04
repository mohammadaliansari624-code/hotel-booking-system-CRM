"""Track provider payment IDs and refunds.

Revision ID: 0005_payment_refunds
Revises: 0004_saas_operations
"""
from alembic import op
import sqlalchemy as sa

revision = "0005_payment_refunds"
down_revision = "0004_saas_operations"
branch_labels = None
depends_on = None


def upgrade():
    op.add_column("payments", sa.Column("provider_payment_id", sa.String(150), nullable=True))
    op.add_column("payments", sa.Column("refunded_amount", sa.Numeric(12, 2), server_default="0", nullable=False))
    op.create_unique_constraint("uq_payments_provider_payment_id", "payments", ["provider_payment_id"])
    op.create_check_constraint("ck_payment_refunded_amount", "payments", "refunded_amount >= 0 AND refunded_amount <= amount")


def downgrade():
    op.drop_constraint("ck_payment_refunded_amount", "payments", type_="check")
    op.drop_constraint("uq_payments_provider_payment_id", "payments", type_="unique")
    op.drop_column("payments", "refunded_amount")
    op.drop_column("payments", "provider_payment_id")
