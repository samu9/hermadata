"""Add entry_types to users, to bind a user to some entry types.

Revision ID: b4e1c7d2f9a3
Revises: 3f5c8d0a2b71
"""

import sqlalchemy as sa
from alembic import op

revision = "b4e1c7d2f9a3"
down_revision = "3f5c8d0a2b71"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.add_column("users", sa.Column("entry_types", sa.JSON(), nullable=True))


def downgrade() -> None:
    op.drop_column("users", "entry_types")
