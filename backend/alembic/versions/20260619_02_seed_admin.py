"""Seed admin user

Revision ID: 20260619_02
Revises: 20260619_01
Create Date: 2026-06-19 18:30:00.000000
"""

from collections.abc import Sequence
from typing import Union
import uuid

from alembic import op
import sqlalchemy as sa

# revision identifiers, used by Alembic.
revision: str = "20260619_02"
down_revision: Union[str, None] = "20260619_01"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    admin_id = uuid.uuid4()
    admin_email = "admin"
    admin_password_hash = "$2b$12$M1dSh1fJvTZfPh7zCg2JO.rQvMtNofIrAmoGWiZgufIOvs/v6Hh5S"
    
    op.execute(
        sa.insert(sa.table(
            "staff_users",
            sa.column("id"),
            sa.column("email"),
            sa.column("password_hash"),
            sa.column("is_active"),
        )).values(
            id=admin_id,
            email=admin_email,
            password_hash=admin_password_hash,
            is_active=True,
        )
    )


def downgrade() -> None:
    op.execute(
        sa.delete(sa.table("staff_users")).where(
            sa.column("email") == "admin"
        )
    )
