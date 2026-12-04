"""Add editable customer-facing hotel website content.

Revision ID: 0012_hotel_website_content
Revises: 0011_housekeeping_tasks
"""
from alembic import op
import sqlalchemy as sa
from sqlalchemy.dialects import postgresql

revision = "0012_hotel_website_content"
down_revision = "0011_housekeeping_tasks"
branch_labels = None
depends_on = None


def upgrade():
    op.add_column("hotels", sa.Column("tagline", sa.String(220), nullable=True))
    op.add_column("hotels", sa.Column("description", sa.Text(), nullable=True))
    op.add_column("hotels", sa.Column("hero_image_url", sa.Text(), nullable=True))
    op.add_column("hotels", sa.Column("about_text", sa.Text(), nullable=True))
    op.add_column("hotels", sa.Column("dining_description", sa.Text(), nullable=True))
    op.add_column("hotels", sa.Column("amenities", postgresql.JSONB(astext_type=sa.Text()), server_default=sa.text("'[]'::jsonb"), nullable=False))
    op.add_column("hotels", sa.Column("gallery_images", postgresql.JSONB(astext_type=sa.Text()), server_default=sa.text("'[]'::jsonb"), nullable=False))
    op.add_column("hotels", sa.Column("offers", postgresql.JSONB(astext_type=sa.Text()), server_default=sa.text("'[]'::jsonb"), nullable=False))
    op.add_column("hotels", sa.Column("testimonials", postgresql.JSONB(astext_type=sa.Text()), server_default=sa.text("'[]'::jsonb"), nullable=False))
    op.add_column("hotels", sa.Column("faq_items", postgresql.JSONB(astext_type=sa.Text()), server_default=sa.text("'[]'::jsonb"), nullable=False))
    op.add_column("hotels", sa.Column("nearby_attractions", postgresql.JSONB(astext_type=sa.Text()), server_default=sa.text("'[]'::jsonb"), nullable=False))
    op.add_column("hotels", sa.Column("map_url", sa.Text(), nullable=True))


def downgrade():
    for column in ("map_url", "nearby_attractions", "faq_items", "testimonials", "offers", "gallery_images", "amenities", "dining_description", "about_text", "hero_image_url", "description", "tagline"):
        op.drop_column("hotels", column)
