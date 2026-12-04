"""Hotel staff invitations.

Revision ID: 0006_team_invitations
Revises: 0005_payment_refunds
"""
from alembic import op
import sqlalchemy as sa
from sqlalchemy.dialects import postgresql

revision = "0006_team_invitations"
down_revision = "0005_payment_refunds"
branch_labels = None
depends_on = None


def upgrade():
    op.create_table(
        "hotel_invitations",
        sa.Column("id", postgresql.UUID(as_uuid=True), primary_key=True, nullable=False),
        sa.Column("hotel_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("email", sa.String(255), nullable=False),
        sa.Column("role", sa.String(30), nullable=False),
        sa.Column("token_hash", sa.String(64), nullable=False),
        sa.Column("invited_by_user_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("expires_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("accepted_at", sa.DateTime(timezone=True)),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
        sa.ForeignKeyConstraint(["hotel_id"], ["hotels.id"], name="fk_hotel_invitation_hotel"),
        sa.ForeignKeyConstraint(["invited_by_user_id"], ["users.id"], name="fk_hotel_invitation_inviter"),
        sa.UniqueConstraint("token_hash", name="uq_hotel_invitation_token_hash"),
        sa.CheckConstraint("role IN ('admin', 'manager', 'staff')", name="ck_hotel_invitation_role"),
    )
    op.create_index("ix_hotel_invitation_hotel_email", "hotel_invitations", ["hotel_id", "email"])


def downgrade():
    op.drop_index("ix_hotel_invitation_hotel_email", table_name="hotel_invitations")
    op.drop_table("hotel_invitations")
