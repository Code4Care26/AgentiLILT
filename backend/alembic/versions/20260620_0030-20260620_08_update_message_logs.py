"""Update message logs recipient shape

Revision ID: 20260620_08
Revises: 20260619_07
Create Date: 2026-06-20 00:30:00.000000
"""

from collections.abc import Sequence
from typing import Union

from alembic import op
import sqlalchemy as sa
from sqlalchemy.dialects import postgresql

# revision identifiers, used by Alembic.
revision: str = "20260620_08"
down_revision: Union[str, None] = "20260619_07"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.drop_constraint(
        "message_logs_volunteer_id_fkey", "message_logs", type_="foreignkey"
    )
    op.alter_column(
        "message_logs",
        "volunteer_id",
        new_column_name="recipient_id",
        existing_type=postgresql.UUID(as_uuid=True),
        existing_nullable=True,
    )
    op.add_column(
        "message_logs",
        sa.Column(
            "recipient_type",
            sa.String(length=32),
            nullable=False,
            server_default="volunteer",
        ),
    )
    op.alter_column("message_logs", "recipient_type", server_default=None)
    op.execute("""
        UPDATE message_logs
        SET recipient_id = event_id,
            recipient_type = 'event'
        WHERE event_id IS NOT NULL
        """)
    op.execute("""
        UPDATE message_logs AS message_log
        SET recipient_id = volunteer.id
        FROM volunteers AS volunteer
        WHERE message_log.recipient_id IS NULL
          AND message_log.recipient_type = 'volunteer'
          AND message_log.to_phone = volunteer.phone_e164
        """)
    op.alter_column(
        "message_logs",
        "recipient_id",
        existing_type=postgresql.UUID(as_uuid=True),
        nullable=False,
    )
    op.alter_column(
        "message_logs",
        "to_phone",
        existing_type=sa.String(length=32),
        type_=postgresql.JSONB(astext_type=sa.Text()),
        existing_nullable=False,
        nullable=True,
        postgresql_using="jsonb_build_array(to_phone)",
    )
    op.drop_index(op.f("ix_message_logs_event_id"), table_name="message_logs")
    op.drop_constraint("message_logs_event_id_fkey", "message_logs", type_="foreignkey")
    op.drop_column("message_logs", "event_id")


def downgrade() -> None:
    op.add_column(
        "message_logs",
        sa.Column("event_id", postgresql.UUID(as_uuid=True), nullable=True),
    )
    op.execute("""
        UPDATE message_logs
        SET event_id = recipient_id
        WHERE recipient_type = 'event'
        """)
    op.create_foreign_key(
        "message_logs_event_id_fkey",
        "message_logs",
        "events",
        ["event_id"],
        ["id"],
        ondelete="CASCADE",
    )
    op.create_index(
        op.f("ix_message_logs_event_id"), "message_logs", ["event_id"], unique=False
    )
    op.execute("""
        UPDATE message_logs
        SET recipient_id = NULL
        WHERE recipient_type <> 'volunteer'
        """)
    op.alter_column(
        "message_logs",
        "to_phone",
        existing_type=postgresql.JSONB(astext_type=sa.Text()),
        type_=sa.String(length=32),
        existing_nullable=True,
        nullable=False,
        postgresql_using="COALESCE(to_phone->>0, '')",
    )
    op.alter_column(
        "message_logs",
        "recipient_id",
        existing_type=postgresql.UUID(as_uuid=True),
        nullable=True,
    )
    op.drop_column("message_logs", "recipient_type")
    op.alter_column(
        "message_logs",
        "recipient_id",
        new_column_name="volunteer_id",
        existing_type=postgresql.UUID(as_uuid=True),
        existing_nullable=True,
    )
    op.create_foreign_key(
        "message_logs_volunteer_id_fkey",
        "message_logs",
        "volunteers",
        ["volunteer_id"],
        ["id"],
        ondelete="SET NULL",
    )
