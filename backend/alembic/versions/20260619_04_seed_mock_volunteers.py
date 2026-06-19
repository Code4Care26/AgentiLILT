"""Seed mock volunteers

Revision ID: 20260619_04
Revises: 20260619_03
Create Date: 2026-06-19 20:30:00.000000
"""

from collections.abc import Sequence
from typing import Union
import uuid

from alembic import op
import sqlalchemy as sa

# revision identifiers, used by Alembic.
revision: str = "20260619_04"
down_revision: Union[str, None] = "20260619_03"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


MOCK_VOLUNTEERS = [
    ("Giulia Rossi", "+393401234501", "giulia.rossi@example.it", True),
    ("Marco Bianchi", "+393401234502", "marco.bianchi@example.it", True),
    ("Francesca Esposito", "+393401234503", "francesca.esposito@example.it", True),
    ("Alessandro Russo", "+393401234504", "alessandro.russo@example.it", False),
    ("Chiara Ferrari", "+393401234505", "chiara.ferrari@example.it", True),
    ("Lorenzo Romano", "+393401234506", "lorenzo.romano@example.it", True),
    ("Sofia Colombo", "+393401234507", "sofia.colombo@example.it", True),
    ("Matteo Ricci", "+393401234508", "matteo.ricci@example.it", False),
    ("Martina Marino", "+393401234509", "martina.marino@example.it", True),
    ("Davide Greco", "+393401234510", "davide.greco@example.it", True),
    ("Elena Bruno", "+393401234511", "elena.bruno@example.it", True),
    ("Simone Gallo", "+393401234512", "simone.gallo@example.it", True),
    ("Valentina Conti", "+393401234513", "valentina.conti@example.it", True),
    ("Andrea De Luca", "+393401234514", "andrea.deluca@example.it", False),
    ("Sara Mancini", "+393401234515", "sara.mancini@example.it", True),
    ("Luca Costa", "+393401234516", "luca.costa@example.it", True),
    ("Federica Giordano", "+393401234517", "federica.giordano@example.it", True),
    ("Riccardo Rizzo", "+393401234518", "riccardo.rizzo@example.it", True),
    ("Alice Lombardi", "+393401234519", "alice.lombardi@example.it", True),
    ("Tommaso Moretti", "+393401234520", "tommaso.moretti@example.it", True),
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
        [
            {
                "id": str(uuid.uuid4()),
                "full_name": full_name,
                "phone_e164": phone_e164,
                "email": email,
                "whatsapp_opt_in": whatsapp_opt_in,
            }
            for full_name, phone_e164, email, whatsapp_opt_in in MOCK_VOLUNTEERS
        ],
    )


def downgrade() -> None:
    connection = op.get_bind()
    phone_numbers = [phone for _, phone, _, _ in MOCK_VOLUNTEERS]
    connection.execute(
        sa.text("DELETE FROM volunteers WHERE phone_e164 = ANY(:phones)"),
        {"phones": phone_numbers},
    )
