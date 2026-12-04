"""Hotel integrations, WhatsApp inbox conversations and durable notification outbox.

Revision ID: 0004_saas_operations
Revises: 0003_whatsapp_inbound
"""
from alembic import op
import sqlalchemy as sa
from sqlalchemy.dialects import postgresql

revision = "0004_saas_operations"
down_revision = "0003_whatsapp_inbound"
branch_labels = None
depends_on = None


def upgrade():
    op.create_table(
        "hotel_integrations",
        sa.Column("id", postgresql.UUID(as_uuid=True), primary_key=True, nullable=False),
        sa.Column("hotel_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("whatsapp_phone_number_id", sa.String(100)),
        sa.Column("whatsapp_business_account_id", sa.String(100)),
        sa.Column("whatsapp_access_token_encrypted", sa.Text()),
        sa.Column("whatsapp_verify_token_encrypted", sa.Text()),
        sa.Column("razorpay_key_id", sa.String(120)),
        sa.Column("razorpay_key_secret_encrypted", sa.Text()),
        sa.Column("razorpay_webhook_secret_encrypted", sa.Text()),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
        sa.ForeignKeyConstraint(["hotel_id"], ["hotels.id"], name="fk_hotel_integrations_hotel"),
        sa.UniqueConstraint("hotel_id", name="uq_hotel_integrations_hotel"),
        sa.UniqueConstraint("whatsapp_phone_number_id", name="uq_hotel_integrations_phone_number"),
    )
    op.create_table(
        "whatsapp_conversations",
        sa.Column("id", postgresql.UUID(as_uuid=True), primary_key=True, nullable=False),
        sa.Column("hotel_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("customer_phone", sa.String(30), nullable=False),
        sa.Column("customer_name", sa.String(150)),
        sa.Column("status", sa.String(20), server_default="open", nullable=False),
        sa.Column("assigned_user_id", postgresql.UUID(as_uuid=True)),
        sa.Column("last_message_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
        sa.ForeignKeyConstraint(["hotel_id"], ["hotels.id"], name="fk_whatsapp_conversation_hotel"),
        sa.ForeignKeyConstraint(["assigned_user_id"], ["users.id"], name="fk_whatsapp_conversation_assignee"),
        sa.UniqueConstraint("hotel_id", "customer_phone", name="uq_whatsapp_conversation_hotel_phone"),
        sa.CheckConstraint("status IN ('open', 'pending', 'closed')", name="ck_whatsapp_conversation_status"),
    )
    op.create_index("ix_whatsapp_conversation_hotel_last", "whatsapp_conversations", ["hotel_id", "last_message_at"])
    op.create_table(
        "notification_outbox",
        sa.Column("id", postgresql.UUID(as_uuid=True), primary_key=True, nullable=False),
        sa.Column("hotel_id", postgresql.UUID(as_uuid=True), nullable=True),
        sa.Column("event_type", sa.String(100), nullable=False),
        sa.Column("channel", sa.String(30), nullable=False),
        sa.Column("recipient", sa.String(255)),
        sa.Column("payload", postgresql.JSONB(astext_type=sa.Text()), nullable=False),
        sa.Column("status", sa.String(20), server_default="pending", nullable=False),
        sa.Column("attempts", sa.Integer(), server_default="0", nullable=False),
        sa.Column("next_attempt_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
        sa.Column("last_error", sa.Text()),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
        sa.Column("sent_at", sa.DateTime(timezone=True)),
        sa.ForeignKeyConstraint(["hotel_id"], ["hotels.id"], name="fk_outbox_hotel"),
        sa.CheckConstraint("channel IN ('email', 'whatsapp', 'n8n')", name="ck_outbox_channel"),
        sa.CheckConstraint("status IN ('pending', 'processing', 'sent', 'failed')", name="ck_outbox_status"),
    )
    op.create_index("ix_outbox_due", "notification_outbox", ["status", "next_attempt_at"])
    op.add_column("whatsapp_inbound_messages", sa.Column("hotel_id", postgresql.UUID(as_uuid=True), nullable=True))
    op.add_column("whatsapp_inbound_messages", sa.Column("conversation_id", postgresql.UUID(as_uuid=True), nullable=True))
    op.add_column("whatsapp_inbound_messages", sa.Column("direction", sa.String(10), server_default="inbound", nullable=False))
    op.create_foreign_key("fk_whatsapp_message_hotel", "whatsapp_inbound_messages", "hotels", ["hotel_id"], ["id"])
    op.create_foreign_key("fk_whatsapp_message_conversation", "whatsapp_inbound_messages", "whatsapp_conversations", ["conversation_id"], ["id"])
    op.create_check_constraint("ck_whatsapp_message_direction", "whatsapp_inbound_messages", "direction IN ('inbound', 'outbound')")


def downgrade():
    op.drop_constraint("ck_whatsapp_message_direction", "whatsapp_inbound_messages", type_="check")
    op.drop_constraint("fk_whatsapp_message_conversation", "whatsapp_inbound_messages", type_="foreignkey")
    op.drop_constraint("fk_whatsapp_message_hotel", "whatsapp_inbound_messages", type_="foreignkey")
    op.drop_column("whatsapp_inbound_messages", "direction")
    op.drop_column("whatsapp_inbound_messages", "conversation_id")
    op.drop_column("whatsapp_inbound_messages", "hotel_id")
    op.drop_index("ix_outbox_due", table_name="notification_outbox")
    op.drop_table("notification_outbox")
    op.drop_index("ix_whatsapp_conversation_hotel_last", table_name="whatsapp_conversations")
    op.drop_table("whatsapp_conversations")
    op.drop_table("hotel_integrations")
