"""Persist guest WhatsApp notification consent.

Revision ID: 0010_guest_whatsapp_consent
Revises: 0009_whatsapp_templates
"""
from alembic import op
import sqlalchemy as sa

revision = "0010_guest_whatsapp_consent"
down_revision = "0009_whatsapp_templates"
branch_labels = None
depends_on = None


def upgrade():
    op.add_column("guests", sa.Column("whatsapp_opt_in", sa.Boolean(), server_default=sa.false(), nullable=False))
    op.add_column("guests", sa.Column("whatsapp_opt_in_at", sa.DateTime(timezone=True), nullable=True))


def downgrade():
    op.drop_column("guests", "whatsapp_opt_in_at")
    op.drop_column("guests", "whatsapp_opt_in")
