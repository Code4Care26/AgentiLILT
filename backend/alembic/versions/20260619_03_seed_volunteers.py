"""Seed demo volunteers

Revision ID: 20260619_03
Revises: 20260619_02
Create Date: 2026-06-19 20:00:00.000000
"""

from collections.abc import Sequence
from typing import Union
import uuid

from alembic import op
import sqlalchemy as sa

# revision identifiers, used by Alembic.
revision: str = "20260619_03"
down_revision: Union[str, None] = "20260619_02"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


VOLUNTEERS = [
    {
        "id": str(uuid.uuid4()),
        "full_name": "Giulia Rinaldi",
        "phone_e164": "+393331112233",
        "email": "giulia@example.com",
        "whatsapp_opt_in": True,
    },
    {
        "id": str(uuid.uuid4()),
        "full_name": "Marco Conti",
        "phone_e164": "+393339998887",
        "email": "marco@example.com",
        "whatsapp_opt_in": True,
    },
]


def upgrade() -> None:
    connection = op.get_bind()
    connection.execute(
        sa.text(
            """
            INSERT INTO volunteers (id, full_name, phone_e164, email, whatsapp_opt_in)
            VALUES (:id, :full_name, :phone_e164, :email, :whatsapp_opt_in)
            ON CONFLICT (phone_e164) DO NOTHING
            """
        ),
        VOLUNTEERS,
    )


def downgrade() -> None:
    connection = op.get_bind()
    connection.execute(
        sa.text(
            """
            DELETE FROM volunteers
            WHERE phone_e164 IN (:giulia_phone, :marco_phone)
            """
        ),
        {
            "giulia_phone": "+393331112233",
            "marco_phone": "+393339998887",
        },
    )
