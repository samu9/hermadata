"""Add the issuing authority to adopter identity documents.

Revision ID: 3f5c8d0a2b71
Revises: a7b8c9d0e1f2
"""

import sqlalchemy as sa
from alembic import op

revision = "3f5c8d0a2b71"
down_revision = "a7b8c9d0e1f2"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.add_column(
        "adopter", sa.Column("document_issuer", sa.String(255), nullable=True)
    )


def downgrade() -> None:
    op.drop_column("adopter", "document_issuer")
