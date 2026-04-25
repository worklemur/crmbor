"""traffic_channels, user attribution, meeting slots, bookings, bot scenarios, lead_sessions, scheduled actions

Revision ID: 20260419_0005
Revises: 20260418_0004
Create Date: 2026-04-19

"""

from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa
from sqlalchemy.dialects.postgresql import JSONB

revision: str = "20260419_0005"
down_revision: Union[str, None] = "20260418_0004"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.create_table(
        "traffic_channels",
        sa.Column("id", sa.Integer(), autoincrement=True, nullable=False),
        sa.Column("code", sa.String(length=64), nullable=False),
        sa.Column("name", sa.String(length=255), nullable=False),
        sa.Column("description", sa.Text(), nullable=True),
        sa.Column("is_active", sa.Boolean(), nullable=False, server_default="true"),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("code", name="uq_traffic_channels_code"),
    )

    op.add_column("users", sa.Column("first_start_payload", sa.String(length=64), nullable=True))
    op.add_column("users", sa.Column("first_channel_id", sa.Integer(), nullable=True))
    op.add_column("users", sa.Column("first_started_at", sa.DateTime(timezone=True), nullable=True))
    op.create_foreign_key(
        "fk_users_first_channel",
        "users",
        "traffic_channels",
        ["first_channel_id"],
        ["id"],
        ondelete="SET NULL",
    )

    op.create_table(
        "bot_scenarios",
        sa.Column("id", sa.Integer(), autoincrement=True, nullable=False),
        sa.Column("name", sa.String(length=255), nullable=False),
        sa.Column("is_default", sa.Boolean(), nullable=False, server_default="false"),
        sa.Column("version", sa.Integer(), nullable=False, server_default="1"),
        sa.Column("is_active", sa.Boolean(), nullable=False, server_default="true"),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False),
        sa.PrimaryKeyConstraint("id"),
    )

    op.create_table(
        "bot_scenario_nodes",
        sa.Column("id", sa.Integer(), autoincrement=True, nullable=False),
        sa.Column("scenario_id", sa.Integer(), nullable=False),
        sa.Column("node_key", sa.String(length=64), nullable=False),
        sa.Column("type", sa.String(length=32), nullable=False),
        sa.Column("payload", JSONB(), nullable=False, server_default=sa.text("'{}'::jsonb")),
        sa.Column("sort_order", sa.Integer(), nullable=False, server_default="0"),
        sa.ForeignKeyConstraint(["scenario_id"], ["bot_scenarios.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("scenario_id", "node_key", name="uq_bot_scenario_nodes_key"),
    )

    op.create_table(
        "lead_sessions",
        sa.Column("id", sa.Integer(), autoincrement=True, nullable=False),
        sa.Column("user_id", sa.Integer(), nullable=False),
        sa.Column("scenario_id", sa.Integer(), nullable=False),
        sa.Column("current_node_key", sa.String(length=64), nullable=False),
        sa.Column("context", JSONB(), nullable=False, server_default=sa.text("'{}'::jsonb")),
        sa.Column("channel_id", sa.Integer(), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False),
        sa.Column("completed_at", sa.DateTime(timezone=True), nullable=True),
        sa.ForeignKeyConstraint(["user_id"], ["users.id"], ondelete="CASCADE"),
        sa.ForeignKeyConstraint(["scenario_id"], ["bot_scenarios.id"], ondelete="CASCADE"),
        sa.ForeignKeyConstraint(["channel_id"], ["traffic_channels.id"], ondelete="SET NULL"),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index("ix_lead_sessions_user_id", "lead_sessions", ["user_id"], unique=False)
    op.create_index("ix_lead_sessions_completed", "lead_sessions", ["completed_at"], unique=False)

    op.create_table(
        "meeting_slots",
        sa.Column("id", sa.Integer(), autoincrement=True, nullable=False),
        sa.Column("starts_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("ends_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("capacity", sa.Integer(), nullable=False, server_default="1"),
        sa.Column("staff_user_id", sa.Integer(), nullable=True),
        sa.Column("status", sa.String(length=16), nullable=False, server_default="open"),
        sa.Column("external_id", sa.String(length=128), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False),
        sa.ForeignKeyConstraint(["staff_user_id"], ["users.id"], ondelete="SET NULL"),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index("ix_meeting_slots_starts", "meeting_slots", ["starts_at"], unique=False)

    op.create_table(
        "bookings",
        sa.Column("id", sa.Integer(), autoincrement=True, nullable=False),
        sa.Column("slot_id", sa.Integer(), nullable=False),
        sa.Column("user_id", sa.Integer(), nullable=False),
        sa.Column("lead_session_id", sa.Integer(), nullable=True),
        sa.Column("status", sa.String(length=16), nullable=False, server_default="confirmed"),
        sa.Column("note", sa.Text(), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False),
        sa.ForeignKeyConstraint(["slot_id"], ["meeting_slots.id"], ondelete="CASCADE"),
        sa.ForeignKeyConstraint(["user_id"], ["users.id"], ondelete="CASCADE"),
        sa.ForeignKeyConstraint(["lead_session_id"], ["lead_sessions.id"], ondelete="SET NULL"),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index("ix_bookings_slot", "bookings", ["slot_id"], unique=False)

    op.create_table(
        "scheduled_bot_actions",
        sa.Column("id", sa.Integer(), autoincrement=True, nullable=False),
        sa.Column("lead_session_id", sa.Integer(), nullable=False),
        sa.Column("run_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("action_kind", sa.String(length=32), nullable=False, server_default="followup"),
        sa.Column("payload", JSONB(), nullable=False, server_default=sa.text("'{}'::jsonb")),
        sa.Column("status", sa.String(length=16), nullable=False, server_default="pending"),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False),
        sa.Column("sent_at", sa.DateTime(timezone=True), nullable=True),
        sa.ForeignKeyConstraint(["lead_session_id"], ["lead_sessions.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index("ix_scheduled_bot_actions_run", "scheduled_bot_actions", ["run_at", "status"], unique=False)

    op.execute(
        """
        INSERT INTO traffic_channels (code, name, description, is_active)
        VALUES ('direct', 'Прямой заход', 'Без реферального кода', true)
        """
    )
    op.execute(
        """
        INSERT INTO bot_scenarios (name, is_default, version, is_active)
        VALUES ('Демо воронка', true, 1, true)
        """
    )
    op.execute(
        """
        INSERT INTO bot_scenario_nodes (scenario_id, node_key, type, payload, sort_order) VALUES
        (1, 'welcome', 'message', '{"text": "Здравствуйте! Кто вы?", "next": "persona"}'::jsonb, 0),
        (1, 'persona', 'question', '{"text": "Выберите вариант:", "choices": [{"id": "investor", "label": "Инвестор", "next": "mat_inv"}, {"id": "self", "label": "Для себя", "next": "mat_self"}, {"id": "business", "label": "Бизнес", "next": "mat_bus"}]}'::jsonb, 1),
        (1, 'mat_inv', 'show_links', '{"text": "Материалы для инвесторов:", "links": [{"text": "Сайт", "url": "https://example.com"}], "next": "extra"}'::jsonb, 2),
        (1, 'mat_self', 'show_links', '{"text": "Материалы «для себя»:", "links": [{"text": "Сайт", "url": "https://example.com"}], "next": "extra"}'::jsonb, 3),
        (1, 'mat_bus', 'show_links', '{"text": "Материалы для бизнеса:", "links": [{"text": "Кейсы", "url": "https://example.com/cases"}], "next": "extra"}'::jsonb, 4),
        (1, 'extra', 'question', '{"text": "Какой у вас ориентировочный бюджет?", "choices": [{"id": "b1", "label": "До 1 млн", "next": "interest"}, {"id": "b2", "label": "1–5 млн", "next": "interest"}, {"id": "b3", "label": "5+ млн", "next": "interest"}]}'::jsonb, 5),
        (1, 'interest', 'question', '{"text": "Что интересует больше всего?", "choices": [{"id": "i1", "label": "Консультация", "next": "followups"}, {"id": "i2", "label": "Готовое решение", "next": "followups"}]}'::jsonb, 6),
        (1, 'followups', 'schedule_followups', '{"delays_days": [1, 3, 7], "messages": ["Напоминание: день 1 — есть вопросы?", "Напоминание: день 3 — готовы обсудить?", "Напоминание: день 7 — последний пинг по воронке."], "next": "booking"}'::jsonb, 7),
        (1, 'booking', 'offer_booking', '{"text": "Запишитесь на звонок — выберите слот ниже.", "next": "end"}'::jsonb, 8),
        (1, 'end', 'end', '{"text": "Спасибо! Мы на связи. Команды: /my — заявки, текст — новая заявка."}'::jsonb, 9)
        """
    )


def downgrade() -> None:
    op.drop_index("ix_scheduled_bot_actions_run", table_name="scheduled_bot_actions")
    op.drop_table("scheduled_bot_actions")
    op.drop_index("ix_bookings_slot", table_name="bookings")
    op.drop_table("bookings")
    op.drop_index("ix_meeting_slots_starts", table_name="meeting_slots")
    op.drop_table("meeting_slots")
    op.drop_index("ix_lead_sessions_completed", table_name="lead_sessions")
    op.drop_index("ix_lead_sessions_user_id", table_name="lead_sessions")
    op.drop_table("lead_sessions")
    op.drop_table("bot_scenario_nodes")
    op.drop_table("bot_scenarios")
    op.drop_constraint("fk_users_first_channel", "users", type_="foreignkey")
    op.drop_column("users", "first_started_at")
    op.drop_column("users", "first_channel_id")
    op.drop_column("users", "first_start_payload")
    op.drop_table("traffic_channels")
