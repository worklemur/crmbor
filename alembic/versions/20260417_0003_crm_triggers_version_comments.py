"""CRM: version, status rules trigger, dashboard view, comments + notify, dedup table, set_ticket_status

Revision ID: 20260417_0003
Revises: 20260416_0002
Create Date: 2026-04-17

"""

from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa

revision: str = "20260417_0003"
down_revision: Union[str, None] = "20260416_0002"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.add_column(
        "tickets",
        sa.Column("version", sa.Integer(), nullable=False, server_default="1"),
    )
    op.create_check_constraint(
        "ck_tickets_status_values",
        "tickets",
        "status IN ('open', 'in_progress', 'closed')",
    )

    op.execute(
        """
        CREATE OR REPLACE FUNCTION ticket_status_transition_allowed(old_status text, new_status text)
        RETURNS boolean AS $$
        BEGIN
          IF old_status IS NOT DISTINCT FROM new_status THEN
            RETURN TRUE;
          END IF;
          IF old_status = 'open' AND new_status IN ('in_progress', 'closed') THEN
            RETURN TRUE;
          END IF;
          IF old_status = 'in_progress' AND new_status IN ('open', 'closed') THEN
            RETURN TRUE;
          END IF;
          IF old_status = 'closed' AND new_status = 'open' THEN
            RETURN TRUE;
          END IF;
          RETURN FALSE;
        END;
        $$ LANGUAGE plpgsql IMMUTABLE;
        """
    )

    op.execute(
        """
        CREATE OR REPLACE FUNCTION trg_tickets_before_update_fn()
        RETURNS TRIGGER AS $$
        BEGIN
          NEW.updated_at := clock_timestamp();
          NEW.version := OLD.version + 1;
          IF OLD.status IS DISTINCT FROM NEW.status THEN
            IF NOT ticket_status_transition_allowed(OLD.status::text, NEW.status::text) THEN
              RAISE EXCEPTION 'invalid_status_transition: % -> %', OLD.status, NEW.status
                USING ERRCODE = 'check_violation';
            END IF;
          END IF;
          RETURN NEW;
        END;
        $$ LANGUAGE plpgsql;
        """
    )
    op.execute("DROP TRIGGER IF EXISTS trg_tickets_before_update ON tickets;")
    op.execute(
        """
        CREATE TRIGGER trg_tickets_before_update
        BEFORE UPDATE ON tickets
        FOR EACH ROW
        EXECUTE FUNCTION trg_tickets_before_update_fn();
        """
    )

    op.execute(
        """
        CREATE OR REPLACE FUNCTION set_ticket_status(p_ticket_id integer, p_new_status text)
        RETURNS void AS $$
        BEGIN
          UPDATE tickets SET status = p_new_status WHERE id = p_ticket_id;
        END;
        $$ LANGUAGE plpgsql;
        """
    )

    op.execute(
        """
        CREATE OR REPLACE VIEW v_ticket_dashboard AS
        SELECT status, COUNT(*)::bigint AS ticket_count
        FROM tickets
        GROUP BY status;
        """
    )

    op.create_table(
        "processed_ticket_events",
        sa.Column("dedupe_key", sa.String(length=512), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False),
        sa.PrimaryKeyConstraint("dedupe_key"),
    )

    op.create_table(
        "ticket_comments",
        sa.Column("id", sa.Integer(), autoincrement=True, nullable=False),
        sa.Column("ticket_id", sa.Integer(), nullable=False),
        sa.Column("author_type", sa.String(length=16), nullable=False),
        sa.Column("body", sa.Text(), nullable=False),
        sa.Column("internal", sa.Boolean(), nullable=False, server_default=sa.text("false")),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False),
        sa.ForeignKeyConstraint(["ticket_id"], ["tickets.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index("ix_ticket_comments_ticket_id", "ticket_comments", ["ticket_id"], unique=False)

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
    op.execute("DROP TRIGGER IF EXISTS trg_ticket_comments_ai ON ticket_comments;")
    op.execute(
        """
        CREATE TRIGGER trg_ticket_comments_ai
        AFTER INSERT ON ticket_comments
        FOR EACH ROW
        EXECUTE FUNCTION trg_ticket_comments_ai_fn();
        """
    )


def downgrade() -> None:
    op.execute("DROP TRIGGER IF EXISTS trg_ticket_comments_ai ON ticket_comments;")
    op.execute("DROP FUNCTION IF EXISTS trg_ticket_comments_ai_fn();")
    op.drop_index("ix_ticket_comments_ticket_id", table_name="ticket_comments")
    op.drop_table("ticket_comments")

    op.drop_table("processed_ticket_events")

    op.execute("DROP VIEW IF EXISTS v_ticket_dashboard;")
    op.execute("DROP FUNCTION IF EXISTS set_ticket_status(integer, text);")

    op.execute("DROP TRIGGER IF EXISTS trg_tickets_before_update ON tickets;")
    op.execute("DROP FUNCTION IF EXISTS trg_tickets_before_update_fn();")
    op.execute("DROP FUNCTION IF EXISTS ticket_status_transition_allowed(text, text);")

    op.drop_constraint("ck_tickets_status_values", "tickets", type_="check")
    op.drop_column("tickets", "version")
