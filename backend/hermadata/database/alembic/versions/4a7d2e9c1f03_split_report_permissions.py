"""split download_summary into one permission per report

DS (download_summary) used to gate every report of the "Estrazioni"
page. It now gates only the overview report (riepilogativo), and the
days, entries and exits reports get their own permission. Every role
that had DS gets the new permissions, and per-user DS overrides are
copied onto them, so nobody gains or loses access.

Permissions live in the JWT, so every user's token_version is bumped:
this logs everyone out, and the next login carries the new codes.

Revision ID: 4a7d2e9c1f03
Revises: 3f5c8d0a2b71
Create Date: 2026-12-17 10:00:00.000000

"""

from typing import Sequence, Union

import sqlalchemy as sa
from alembic import op

revision: str = "4a7d2e9c1f03"
down_revision: Union[str, None] = "3f5c8d0a2b71"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None

OLD_CODE = "DS"
OLD_DESCRIPTION = "Scarica report riepilogativi"
NEW_DS_DESCRIPTION = "Scarica report riepilogativo"

NEW_PERMISSIONS: list[tuple[str, str]] = [
    ("DDR", "Scarica report giorni animale"),
    ("DER", "Scarica report ingressi"),
    ("DXR", "Scarica report uscite"),
]


def upgrade() -> None:
    conn = op.get_bind()

    conn.execute(
        sa.text("UPDATE permissions SET description = :d WHERE code = :c"),
        {"d": NEW_DS_DESCRIPTION, "c": OLD_CODE},
    )

    for code, description in NEW_PERMISSIONS:
        conn.execute(
            sa.text(
                "INSERT INTO permissions (code, description)"
                " VALUES (:code, :description)"
                " ON DUPLICATE KEY UPDATE description = VALUES(description)"
            ),
            {"code": code, "description": description},
        )

        # Grant to every role that has DS (and not the new one yet)
        conn.execute(
            sa.text(
                "INSERT INTO user_role_permissions (role_id, permission_code)"
                " SELECT rp.role_id, :code FROM user_role_permissions rp"
                " WHERE rp.permission_code = :old"
                " AND NOT EXISTS ("
                "  SELECT 1 FROM user_role_permissions x"
                "  WHERE x.role_id = rp.role_id"
                "  AND x.permission_code = :code)"
            ),
            {"code": code, "old": OLD_CODE},
        )

        # Mirror per-user DS overrides (grants and revocations)
        conn.execute(
            sa.text(
                "INSERT INTO user_permissions"
                " (user_id, permission_code, granted)"
                " SELECT up.user_id, :code, up.granted"
                " FROM user_permissions up"
                " WHERE up.permission_code = :old"
                " ON DUPLICATE KEY UPDATE granted = VALUES(granted)"
            ),
            {"code": code, "old": OLD_CODE},
        )

    # Permissions are stored in the JWT: invalidate every session so
    # users log in again and get the new permissions in their token
    conn.execute(sa.text("UPDATE users SET token_version = token_version + 1"))


def downgrade() -> None:
    conn = op.get_bind()

    for code, _ in NEW_PERMISSIONS:
        conn.execute(
            sa.text("DELETE FROM user_permissions WHERE permission_code = :c"),
            {"c": code},
        )
        conn.execute(
            sa.text(
                "DELETE FROM user_role_permissions WHERE permission_code = :c"
            ),
            {"c": code},
        )
        conn.execute(
            sa.text("DELETE FROM permissions WHERE code = :c"), {"c": code}
        )

    conn.execute(
        sa.text("UPDATE permissions SET description = :d WHERE code = :c"),
        {"d": OLD_DESCRIPTION, "c": OLD_CODE},
    )
