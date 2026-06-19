"""Add staffed flag to event invitations

Revision ID: 20260619_07
Revises: 20260619_05
Create Date: 2026-06-19 22:00:00.000000
"""

from collections.abc import Sequence
from typing import Union

from alembic import op
import sqlalchemy as sa

# revision identifiers, used by Alembic.
revision: str = "20260619_07"
down_revision: Union[str, None] = "20260619_06"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.add_column(
        "event_invitations",
        sa.Column(
            "is_staffed", sa.Boolean(), nullable=False, server_default=sa.false()
        ),
    )

    # Drop the server-side default now that all rows have a value.
    op.alter_column("event_invitations", "is_staffed", server_default=None)


def downgrade() -> None:
    op.drop_column("event_invitations", "is_staffed")
