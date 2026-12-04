"""Store inbound WhatsApp messages for deduplication and support inbox.

Revision ID: 0003_whatsapp_inbound
Revises: 0002_audit_webhooks
"""
from alembic import op
import sqlalchemy as sa
from sqlalchemy.dialects import postgresql

revision = "0003_whatsapp_inbound"
down_revision = "0002_audit_webhooks"
branch_labels = None
depends_on = None


def upgrade():
    op.create_table(
        "whatsapp_inbound_messages",
        sa.Column("id", postgresql.UUID(as_uuid=True), primary_key=True, nullable=False),
        sa.Column("message_id", sa.String(180), nullable=False),
        sa.Column("phone_number_id", sa.String(80), nullable=True),
        sa.Column("from_phone", sa.String(30), nullable=False),
        sa.Column("message_type", sa.String(30), nullable=False),
        sa.Column("message_text", sa.Text(), nullable=True),
        sa.Column("received_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
        sa.Column("processing_status", sa.String(20), server_default="received", nullable=False),
        sa.UniqueConstraint("message_id", name="uq_whatsapp_inbound_message_id"),
        sa.CheckConstraint("processing_status IN ('received', 'replied', 'ignored', 'failed')", name="ck_whatsapp_inbound_status"),
    )
    op.create_index("ix_whatsapp_inbound_from_received", "whatsapp_inbound_messages", ["from_phone", "received_at"])


def downgrade():
    op.drop_index("ix_whatsapp_inbound_from_received", table_name="whatsapp_inbound_messages")
    op.drop_table("whatsapp_inbound_messages")
