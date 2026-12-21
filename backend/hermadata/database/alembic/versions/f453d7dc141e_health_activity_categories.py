"""Categorize health register events and attach documents to them.

Every health event gets a category (VAC vaccine, VIS vet visit, ALT
other), an optional vet, and the vaccine batch and booster date. Events
recorded before this migration become ALT. Documents attached to an
event live in animal_health_activity_document.

Revision ID: f453d7dc141e
Revises: d28625d91c46
"""

import sqlalchemy as sa
from alembic import op

revision = "f453d7dc141e"
down_revision = "d28625d91c46"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.add_column(
        "animal_health_activity",
        sa.Column(
            "category", sa.String(3), nullable=False, server_default="ALT"
        ),
    )
    op.add_column(
        "animal_health_activity",
        sa.Column("vet_id", sa.Integer(), nullable=True),
    )
    op.create_foreign_key(
        "fk_animal_health_activity_vet",
        "animal_health_activity",
        "vet",
        ["vet_id"],
        ["id"],
    )
    op.add_column(
        "animal_health_activity",
        sa.Column("vaccine_batch", sa.String(50), nullable=True),
    )
    op.add_column(
        "animal_health_activity",
        sa.Column("next_due_date", sa.Date(), nullable=True),
    )
    op.create_table(
        "animal_health_activity_document",
        sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column(
            "health_activity_id",
            sa.Integer(),
            sa.ForeignKey("animal_health_activity.id"),
            nullable=False,
        ),
        sa.Column(
            "document_id",
            sa.Integer(),
            sa.ForeignKey("document.id"),
            nullable=False,
        ),
        sa.Column(
            "created_at",
            sa.DateTime(),
            nullable=False,
            server_default=sa.func.now(),
        ),
    )
    op.create_index(
        "ix_animal_health_activity_document_health_activity_id",
        "animal_health_activity_document",
        ["health_activity_id"],
    )


def downgrade() -> None:
    # Dropping the table drops its index too (MySQL refuses to drop an
    # index that backs a foreign key)
    op.drop_table("animal_health_activity_document")
    op.drop_column("animal_health_activity", "next_due_date")
    op.drop_column("animal_health_activity", "vaccine_batch")
    op.drop_constraint(
        "fk_animal_health_activity_vet",
        "animal_health_activity",
        type_="foreignkey",
    )
    op.drop_column("animal_health_activity", "vet_id")
    op.drop_column("animal_health_activity", "category")
