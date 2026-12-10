"""Add animal parent links."""

import sqlalchemy as sa
from alembic import op

revision = "9d46b8f13c20"
down_revision = "3f5c8d0a2b71"
branch_labels = None
depends_on = None


def upgrade() -> None:
    for role in ("mother", "father"):
        column = f"{role}_id"
        op.add_column("animal", sa.Column(column, sa.Integer(), nullable=True))
        op.create_index(f"ix_animal_{column}", "animal", [column])
        op.create_foreign_key(
            f"fk_animal_{role}",
            "animal",
            "animal",
            [column],
            ["id"],
            ondelete="SET NULL",
        )


def downgrade() -> None:
    for role in ("father", "mother"):
        column = f"{role}_id"
        op.drop_constraint(f"fk_animal_{role}", "animal", type_="foreignkey")
        op.drop_index(f"ix_animal_{column}", table_name="animal")
        op.drop_column("animal", column)
