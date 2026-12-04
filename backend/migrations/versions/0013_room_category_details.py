"""Add room category media and amenity details.

Revision ID: 0013_room_category_details
Revises: 0012_hotel_website_content
"""
from alembic import op
import sqlalchemy as sa
from sqlalchemy.dialects import postgresql

revision = "0013_room_category_details"
down_revision = "0012_hotel_website_content"
branch_labels = None
depends_on = None


def upgrade():
    op.add_column("room_types", sa.Column("image_url", sa.Text(), nullable=True))
    op.add_column("room_types", sa.Column("bed_type", sa.String(80), nullable=True))
    op.add_column("room_types", sa.Column("room_size_sqft", sa.Integer(), nullable=True))
    op.add_column("room_types", sa.Column("amenities", postgresql.JSONB(astext_type=sa.Text()), server_default=sa.text("'[]'::jsonb"), nullable=False))


def downgrade():
    op.drop_column("room_types", "amenities")
    op.drop_column("room_types", "room_size_sqft")
    op.drop_column("room_types", "bed_type")
    op.drop_column("room_types", "image_url")
