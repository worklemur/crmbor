"""ticket_comments: thread direction, delivery, telegram_message_id; NOTIFY payload direction

Revision ID: 20260418_0004
Revises: 20260417_0003
Create Date: 2026-04-18

"""

from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa

revision: str = "20260418_0004"
down_revision: Union[str, None] = "20260417_0003"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.add_column(
        "ticket_comments",
        sa.Column("direction", sa.String(length=32), nullable=True),
    )
    op.add_column(
        "ticket_comments",
        sa.Column("delivery_status", sa.String(length=16), nullable=True),
    )
    op.add_column(
        "ticket_comments",
        sa.Column("delivery_error", sa.Text(), nullable=True),
    )
    op.add_column(
        "ticket_comments",
        sa.Column("telegram_message_id", sa.BigInteger(), nullable=True),
    )

    op.execute(
        """
        CREATE OR REPLACE FUNCTION trg_ticket_comments_ai_fn()
        RETURNS TRIGGER AS $$
        DECLARE
          payload text;
        BEGIN
          payload := json_build_object(
            'op', 'COMMENT',
            'ticket_id', NEW.ticket_id,
            'comment_id', NEW.id,
            'internal', NEW.internal,
            'author_type', NEW.author_type,
            'direction', NEW.direction
          )::text;
          PERFORM pg_notify('comment_events', payload);
          RETURN NEW;
        END;
        $$ LANGUAGE plpgsql;
        """
    )


def downgrade() -> None:
    op.execute(
        """
        CREATE OR REPLACE FUNCTION trg_ticket_comments_ai_fn()
        RETURNS TRIGGER AS $$
        DECLARE
          payload text;
        BEGIN
          payload := json_build_object(
            'op', 'COMMENT',
            'ticket_id', NEW.ticket_id,
            'comment_id', NEW.id,
            'internal', NEW.internal,
            'author_type', NEW.author_type
          )::text;
          PERFORM pg_notify('comment_events', payload);
          RETURN NEW;
        END;
        $$ LANGUAGE plpgsql;
        """
    )
    op.drop_column("ticket_comments", "telegram_message_id")
    op.drop_column("ticket_comments", "delivery_error")
    op.drop_column("ticket_comments", "delivery_status")
    op.drop_column("ticket_comments", "direction")
