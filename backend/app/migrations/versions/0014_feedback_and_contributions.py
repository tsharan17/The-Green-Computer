"""Public beta: feedback from the site, verified "buy me a coffee" payments and handled webhook events.

Only new tables: nothing existing is changed or dropped.

Revision ID: 0014_feedback_and_contributions
Revises: 0013_token_scope
Create Date: 2026-12-07
"""

from __future__ import annotations

import sqlalchemy as sa
from alembic import op

revision = "0014_feedback_and_contributions"
down_revision = "0013_token_scope"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.create_table(
        "feedback",
        sa.Column("id", sa.Integer, primary_key=True, autoincrement=True),
        sa.Column("public_id", sa.String(24), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("kind", sa.String(20), nullable=False),
        sa.Column("message", sa.String(4000), nullable=False),
        sa.Column("rating", sa.Integer, nullable=True),
        sa.Column("name", sa.String(80), nullable=False, server_default=""),
        sa.Column("email", sa.String(254), nullable=False, server_default=""),
        sa.Column("page", sa.String(200), nullable=False, server_default=""),
        sa.Column("user_id", sa.Integer, sa.ForeignKey("users.id", ondelete="SET NULL"), nullable=True),
    )
    op.create_index("ix_feedback_public_id", "feedback", ["public_id"], unique=True)
    op.create_index("ix_feedback_created_at", "feedback", ["created_at"])
    op.create_table(
        "contributions",
        sa.Column("id", sa.Integer, primary_key=True, autoincrement=True),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("payment_id", sa.String(40), nullable=False),
        sa.Column("order_id", sa.String(40), nullable=False),
        sa.Column("amount_paise", sa.Integer, nullable=False),
        sa.Column("currency", sa.String(3), nullable=False),
        sa.Column("status", sa.String(20), nullable=False),
        sa.Column("source", sa.String(10), nullable=False),
        sa.Column("livemode", sa.Boolean, nullable=False, server_default=sa.false()),
        sa.Column("user_id", sa.Integer, sa.ForeignKey("users.id", ondelete="SET NULL"), nullable=True),
    )
    op.create_index("ix_contributions_payment_id", "contributions", ["payment_id"], unique=True)
    op.create_index("ix_contributions_order_id", "contributions", ["order_id"])
    op.create_index("ix_contributions_created_at", "contributions", ["created_at"])
    op.create_table(
        "payment_events",
        sa.Column("event_id", sa.String(64), primary_key=True),
        sa.Column("received_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("event", sa.String(60), nullable=False),
    )


def downgrade() -> None:
    op.drop_table("payment_events")
    op.drop_index("ix_contributions_created_at", "contributions")
    op.drop_index("ix_contributions_order_id", "contributions")
    op.drop_index("ix_contributions_payment_id", "contributions")
    op.drop_table("contributions")
    op.drop_index("ix_feedback_created_at", "feedback")
    op.drop_index("ix_feedback_public_id", "feedback")
    op.drop_table("feedback")
