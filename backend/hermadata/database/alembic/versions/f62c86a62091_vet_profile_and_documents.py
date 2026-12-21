"""Vet contact details, vet documents and vet permissions.

Adds phone, email, address, city and notes to the vet registry, the
vet_document table (invoices and other documents uploaded on a vet's
profile) and the EV / UVD permissions, granted to every role that can
already browse vets.

Revision ID: f62c86a62091
Revises: 4a7d2e9c1f03
"""

import sqlalchemy as sa
from alembic import op

revision = "f62c86a62091"
down_revision = "4a7d2e9c1f03"
branch_labels = None
depends_on = None

NEW_PERMISSIONS = {
    "EV": "Modifica dati veterinari",
    "UVD": "Carica documenti dei veterinari",
}


def upgrade() -> None:
    op.add_column("vet", sa.Column("phone", sa.String(20), nullable=True))
    op.add_column("vet", sa.Column("email", sa.String(255), nullable=True))
    op.add_column("vet", sa.Column("address", sa.String(255), nullable=True))
    op.add_column(
        "vet",
        sa.Column(
            "city_code",
            sa.String(4),
            sa.ForeignKey("comune.id", name="fk_vet_city_code"),
            nullable=True,
        ),
    )
    op.add_column("vet", sa.Column("notes", sa.Text(), nullable=True))

    op.create_table(
        "vet_document",
        sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column(
            "vet_id", sa.Integer(), sa.ForeignKey("vet.id"), nullable=False
        ),
        sa.Column(
            "document_id",
            sa.Integer(),
            sa.ForeignKey("document.id"),
            nullable=False,
        ),
        sa.Column("kind", sa.String(1), nullable=False),
        sa.Column("document_date", sa.Date(), nullable=False),
        sa.Column("amount", sa.DECIMAL(15, 2), nullable=True),
        sa.Column("causal", sa.String(255), nullable=True),
        sa.Column("description", sa.String(255), nullable=True),
        sa.Column(
            "created_at",
            sa.DateTime(),
            server_default=sa.func.now(),
            nullable=False,
        ),
        sa.Column("updated_at", sa.DateTime(), nullable=True),
        sa.Column("deleted_at", sa.DateTime(), nullable=True),
    )

    conn = op.get_bind()
    for code, description in NEW_PERMISSIONS.items():
        conn.execute(
            sa.text(
                "INSERT INTO permissions (code, description)"
                " VALUES (:code, :description)"
                " ON DUPLICATE KEY UPDATE code = code"
            ),
            {"code": code, "description": description},
        )
        conn.execute(
            sa.text(
                "INSERT INTO user_role_permissions"
                " (role_id, permission_code)"
                " SELECT DISTINCT rp.role_id, :code"
                " FROM user_role_permissions rp"
                " WHERE rp.permission_code = 'BAV'"
                " AND NOT EXISTS (SELECT 1 FROM user_role_permissions x"
                " WHERE x.role_id = rp.role_id"
                " AND x.permission_code = :code)"
            ),
            {"code": code},
        )


def downgrade() -> None:
    conn = op.get_bind()
    for code in NEW_PERMISSIONS:
        conn.execute(
            sa.text(
                "DELETE FROM user_permissions WHERE permission_code = :code"
            ),
            {"code": code},
        )
        conn.execute(
            sa.text(
                "DELETE FROM user_role_permissions"
                " WHERE permission_code = :code"
            ),
            {"code": code},
        )
        conn.execute(
            sa.text("DELETE FROM permissions WHERE code = :code"),
            {"code": code},
        )

    op.drop_table("vet_document")
    op.drop_constraint("fk_vet_city_code", "vet", type_="foreignkey")
    for column in ("notes", "city_code", "address", "email", "phone"):
        op.drop_column("vet", column)
