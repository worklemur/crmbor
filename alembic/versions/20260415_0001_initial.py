"""initial schema with triggers and audit

Revision ID: 20260415_0001
Revises:
Create Date: 2026-04-15

"""

from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa

revision: str = "20260415_0001"
down_revision: Union[str, None] = None
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.create_table(
        "users",
        sa.Column("id", sa.Integer(), autoincrement=True, nullable=False),
        sa.Column("telegram_id", sa.BigInteger(), nullable=False),
        sa.Column("username", sa.String(length=255), nullable=True),
        sa.Column("open_tickets_count", sa.Integer(), nullable=False, server_default="0"),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("telegram_id"),
    )
    op.create_index("ix_users_telegram_id", "users", ["telegram_id"], unique=False)

    op.create_table(
        "tickets",
        sa.Column("id", sa.Integer(), autoincrement=True, nullable=False),
        sa.Column("user_id", sa.Integer(), nullable=False),
        sa.Column("title", sa.String(length=500), nullable=False),
        sa.Column("body", sa.Text(), nullable=False),
        sa.Column("status", sa.String(length=32), nullable=False, server_default="open"),
        sa.Column("assignee_telegram_id", sa.BigInteger(), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False),
        sa.ForeignKeyConstraint(["user_id"], ["users.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index("ix_tickets_user_id", "tickets", ["user_id"], unique=False)

    op.create_table(
        "ticket_status_audit",
        sa.Column("id", sa.Integer(), autoincrement=True, nullable=False),
        sa.Column("ticket_id", sa.Integer(), nullable=False),
        sa.Column("old_status", sa.String(length=32), nullable=True),
        sa.Column("new_status", sa.String(length=32), nullable=False),
        sa.Column("changed_at", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False),
        sa.ForeignKeyConstraint(["ticket_id"], ["tickets.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index("ix_ticket_status_audit_ticket_id", "ticket_status_audit", ["ticket_id"], unique=False)

    op.execute(
        """
        CREATE OR REPLACE FUNCTION refresh_user_open_ticket_count(p_user_id BIGINT)
        RETURNS VOID AS $$
        BEGIN
          UPDATE users AS u
          SET open_tickets_count = (
            SELECT COUNT(*)::INTEGER
            FROM tickets AS t
            WHERE t.user_id = p_user_id
              AND t.status IN ('open', 'in_progress')
          )
          WHERE u.id = p_user_id;
        END;
        $$ LANGUAGE plpgsql;
        """
    )
    op.execute(
        """
        CREATE OR REPLACE FUNCTION trg_tickets_row_fn()
        RETURNS TRIGGER AS $$
        BEGIN
          IF TG_OP = 'INSERT' THEN
            INSERT INTO ticket_status_audit (ticket_id, old_status, new_status, changed_at)
            VALUES (NEW.id, NULL, NEW.status, now());
            PERFORM refresh_user_open_ticket_count(NEW.user_id);
            RETURN NEW;
          ELSIF TG_OP = 'UPDATE' THEN
            IF OLD.status IS DISTINCT FROM NEW.status THEN
              INSERT INTO ticket_status_audit (ticket_id, old_status, new_status, changed_at)
              VALUES (NEW.id, OLD.status, NEW.status, now());
            END IF;
            PERFORM refresh_user_open_ticket_count(NEW.user_id);
            IF OLD.user_id IS DISTINCT FROM NEW.user_id THEN
              PERFORM refresh_user_open_ticket_count(OLD.user_id);
            END IF;
            RETURN NEW;
          ELSIF TG_OP = 'DELETE' THEN
            PERFORM refresh_user_open_ticket_count(OLD.user_id);
            RETURN OLD;
          END IF;
          RETURN NULL;
        END;
        $$ LANGUAGE plpgsql;
        """
    )
    op.execute(
        """
        CREATE TRIGGER trg_tickets_row
        AFTER INSERT OR UPDATE OR DELETE ON tickets
        FOR EACH ROW
        EXECUTE FUNCTION trg_tickets_row_fn();
        """
    )


def downgrade() -> None:
    op.execute("DROP TRIGGER IF EXISTS trg_tickets_row ON tickets;")
    op.execute("DROP FUNCTION IF EXISTS trg_tickets_row_fn();")
    op.execute("DROP FUNCTION IF EXISTS refresh_user_open_ticket_count;")
    op.drop_index("ix_ticket_status_audit_ticket_id", table_name="ticket_status_audit")
    op.drop_table("ticket_status_audit")
    op.drop_index("ix_tickets_user_id", table_name="tickets")
    op.drop_table("tickets")
    op.drop_index("ix_users_telegram_id", table_name="users")
    op.drop_table("users")
