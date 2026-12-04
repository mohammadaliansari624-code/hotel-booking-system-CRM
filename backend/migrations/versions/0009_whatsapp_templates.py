"""Per-hotel WhatsApp approved booking template settings.

Revision ID: 0009_whatsapp_templates
Revises: 0008_room_rate_calendar
"""
from alembic import op
import sqlalchemy as sa

revision = "0009_whatsapp_templates"
down_revision = "0008_room_rate_calendar"
branch_labels = None
depends_on = None


def upgrade():
    op.add_column("hotel_integrations", sa.Column("whatsapp_booking_template_name", sa.String(120)))
    op.add_column("hotel_integrations", sa.Column("whatsapp_template_language", sa.String(20), server_default="en", nullable=False))


def downgrade():
    op.drop_column("hotel_integrations", "whatsapp_template_language")
    op.drop_column("hotel_integrations", "whatsapp_booking_template_name")
