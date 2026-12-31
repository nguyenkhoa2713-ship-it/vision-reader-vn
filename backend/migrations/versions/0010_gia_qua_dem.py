"""Phu thu qua dem va muc tran moi 24 gio.

Revision ID: 0010
Revises: 0009
"""
from alembic import op
import sqlalchemy as sa

revision = "0010"
down_revision = "0009"
branch_labels = None
depends_on = None


def upgrade() -> None:
    for name in ("overnight_fee", "daily_max"):
        op.add_column("parking_config", sa.Column(name, sa.Integer(), server_default="0", nullable=False))


def downgrade() -> None:
    for name in ("daily_max", "overnight_fee"):
        op.drop_column("parking_config", name)
