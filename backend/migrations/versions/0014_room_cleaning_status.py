"""Track room housekeeping condition.

Revision ID: 0014_room_cleaning_status
Revises: 0013_room_category_details
"""
from alembic import op
import sqlalchemy as sa

revision = "0014_room_cleaning_status"
down_revision = "0013_room_category_details"
branch_labels = None
depends_on = None


def upgrade():
    op.add_column("rooms", sa.Column("cleaning_status", sa.String(20), server_default="clean", nullable=False))
    op.create_check_constraint("ck_room_cleaning_status", "rooms", "cleaning_status IN ('clean', 'dirty', 'inspected')")


def downgrade():
    op.drop_constraint("ck_room_cleaning_status", "rooms", type_="check")
    op.drop_column("rooms", "cleaning_status")
