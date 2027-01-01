"""Allow a therapy to reference a vet."""

import sqlalchemy as sa
from alembic import op

revision = "d71e4b98c602"
down_revision = "4a7d2e9c1f03"
branch_labels = None
depends_on = None


def upgrade():
    with op.batch_alter_table("therapy") as batch:
        batch.add_column(sa.Column("vet_id", sa.Integer(), nullable=True))
        batch.create_foreign_key("fk_therapy_vet", "vet", ["vet_id"], ["id"])


def downgrade():
    with op.batch_alter_table("therapy") as batch:
        batch.drop_constraint("fk_therapy_vet", type_="foreignkey")
        batch.drop_column("vet_id")
