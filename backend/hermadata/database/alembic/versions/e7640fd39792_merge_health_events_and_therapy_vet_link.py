"""merge health events and therapy vet link

Revision ID: e7640fd39792
Revises: f453d7dc141e, d71e4b98c602
Create Date: 2027-01-01 09:23:04.409260

"""
from typing import Sequence, Union



# revision identifiers, used by Alembic.
revision: str = 'e7640fd39792'
down_revision: tuple[str, str] = ('f453d7dc141e', 'd71e4b98c602')
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    pass


def downgrade() -> None:
    pass
