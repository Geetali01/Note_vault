
"""increase deleted_at precision

Revision ID: 55a37165df58
Revises: d9536838b67b
Create Date: 2026-12-05 21:34:03.429681
"""

from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa
from sqlalchemy.dialects import mysql


# revision identifiers, used by Alembic.
revision: str = "55a37165df58"
down_revision: Union[str, Sequence[str], None] = "d9536838b67b"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    """Upgrade deleted_at to microsecond precision."""

    op.alter_column(
        "notes",
        "deleted_at",
        existing_type=sa.DateTime(),
        type_=mysql.DATETIME(fsp=6),
        existing_nullable=True,
    )


def downgrade() -> None:
    """Restore deleted_at to standard DATETIME precision."""

    op.alter_column(
        "notes",
        "deleted_at",
        existing_type=mysql.DATETIME(fsp=6),
        type_=sa.DateTime(),
        existing_nullable=True,
    )
