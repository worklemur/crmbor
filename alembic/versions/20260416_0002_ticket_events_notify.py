"""pg_notify on ticket changes for background workers

Revision ID: 20260416_0002
Revises: 20260415_0001
Create Date: 2026-04-16

"""

from typing import Sequence, Union

from alembic import op

revision: str = "20260416_0002"
down_revision: Union[str, None] = "20260415_0001"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.execute(
        """
        CREATE OR REPLACE FUNCTION trg_tickets_row_fn()
        RETURNS TRIGGER AS $$
        DECLARE
          payload TEXT;
        BEGIN
          IF TG_OP = 'INSERT' THEN
            INSERT INTO ticket_status_audit (ticket_id, old_status, new_status, changed_at)
            VALUES (NEW.id, NULL, NEW.status, now());
            PERFORM refresh_user_open_ticket_count(NEW.user_id);
            payload := json_build_object(
              'op', 'INSERT',
              'ticket_id', NEW.id,
              'old_status', NULL::text,
              'new_status', NEW.status,
              'user_id', NEW.user_id
            )::text;
            PERFORM pg_notify('ticket_events', payload);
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
            IF OLD.status IS DISTINCT FROM NEW.status THEN
              payload := json_build_object(
                'op', 'UPDATE',
                'ticket_id', NEW.id,
                'old_status', OLD.status,
                'new_status', NEW.status,
                'user_id', NEW.user_id
              )::text;
              PERFORM pg_notify('ticket_events', payload);
            END IF;
            RETURN NEW;
          ELSIF TG_OP = 'DELETE' THEN
            PERFORM refresh_user_open_ticket_count(OLD.user_id);
            payload := json_build_object(
              'op', 'DELETE',
              'ticket_id', OLD.id,
              'old_status', OLD.status,
              'new_status', NULL::text,
              'user_id', OLD.user_id
            )::text;
            PERFORM pg_notify('ticket_events', payload);
            RETURN OLD;
          END IF;
          RETURN NULL;
        END;
        $$ LANGUAGE plpgsql;
        """
    )


def downgrade() -> None:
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
