"""Add waitlist AI engine tables

Revision ID: 008_waitlist_engine
Revises: 007_saas_multitenant
Create Date: 2026-04-08
"""

from alembic import op
import sqlalchemy as sa

revision = "008_waitlist_engine"
down_revision = "007_saas_multitenant"
branch_labels = None
depends_on = None


def upgrade():
    # ── waitlist_queue ────────────────────────────────────────────────────────
    op.create_table(
        "waitlist_queue",
        sa.Column("id",               sa.String,  primary_key=True),
        sa.Column("queue_ref",        sa.String(16),  unique=True, nullable=False),
        sa.Column("member_id",        sa.String(50),  nullable=False, index=True),
        sa.Column("member_name",      sa.String(100), nullable=False),
        sa.Column("member_tier",      sa.String(20),  server_default="Standard"),
        sa.Column("waitlist_type",    sa.String(20),  nullable=False, index=True),
        sa.Column("resource_id",      sa.String(50),  nullable=True),
        sa.Column("slot_label",       sa.String(200), nullable=False),
        sa.Column("requested_date",   sa.DateTime(timezone=True), nullable=True),
        sa.Column("priority_score",   sa.Numeric(6, 2),  server_default="0", index=True),
        sa.Column("tier_weight",      sa.Numeric(6, 2),  server_default="0"),
        sa.Column("wait_time_bonus",  sa.Numeric(6, 2),  server_default="0"),
        sa.Column("fairness_penalty", sa.Numeric(6, 2),  server_default="0"),
        sa.Column("ai_random_factor", sa.Numeric(6, 2),  server_default="0"),
        sa.Column("recent_wins",      sa.Integer,        server_default="0"),
        sa.Column("status",           sa.String(20),     server_default="waiting", index=True),
        sa.Column("offer_method",     sa.String(10),     server_default="all"),
        sa.Column("joined_at",        sa.DateTime(timezone=True), server_default=sa.func.now()),
        sa.Column("offered_at",       sa.DateTime(timezone=True), nullable=True),
        sa.Column("resolved_at",      sa.DateTime(timezone=True), nullable=True),
        sa.Column("offer_expires_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("notes",            sa.Text, nullable=True),
        sa.Column("created_at",       sa.DateTime(timezone=True), server_default=sa.func.now()),
        sa.Column("updated_at",       sa.DateTime(timezone=True), server_default=sa.func.now()),
    )

    # ── waitlist_offers ───────────────────────────────────────────────────────
    op.create_table(
        "waitlist_offers",
        sa.Column("id",             sa.String, primary_key=True),
        sa.Column("queue_entry_id", sa.String, sa.ForeignKey("waitlist_queue.id", ondelete="CASCADE"), nullable=False, index=True),
        sa.Column("offer_token",    sa.String(80), unique=True, nullable=False, index=True),
        sa.Column("slot_label",     sa.String(200), nullable=False),
        sa.Column("resource_id",    sa.String(50),  nullable=True),
        sa.Column("offer_method",   sa.String(10),  nullable=False),
        sa.Column("offered_at",     sa.DateTime(timezone=True), server_default=sa.func.now()),
        sa.Column("expires_at",     sa.DateTime(timezone=True), nullable=False),
        sa.Column("accepted_at",    sa.DateTime(timezone=True), nullable=True),
        sa.Column("declined_at",    sa.DateTime(timezone=True), nullable=True),
        sa.Column("expired",        sa.Boolean, server_default="false"),
        sa.Column("accepted",       sa.Boolean, server_default="false"),
        sa.Column("booking_id",     sa.String(50), nullable=True),
    )

    # ── waitlist_events ───────────────────────────────────────────────────────
    op.create_table(
        "waitlist_events",
        sa.Column("id",             sa.String, primary_key=True),
        sa.Column("queue_entry_id", sa.String, sa.ForeignKey("waitlist_queue.id", ondelete="CASCADE"), nullable=False, index=True),
        sa.Column("event_type",     sa.String(50), nullable=False),
        sa.Column("event_detail",   sa.Text,       nullable=True),
        sa.Column("triggered_by",   sa.String(100), nullable=True),
        sa.Column("created_at",     sa.DateTime(timezone=True), server_default=sa.func.now()),
    )

    # ── no_show_records ───────────────────────────────────────────────────────
    op.create_table(
        "no_show_records",
        sa.Column("id",              sa.String, primary_key=True),
        sa.Column("member_id",       sa.String(50),  nullable=False, index=True),
        sa.Column("booking_ref",     sa.String(50),  nullable=False),
        sa.Column("resource_id",     sa.String(50),  nullable=True),
        sa.Column("slot_label",      sa.String(200), nullable=False),
        sa.Column("scheduled_at",    sa.DateTime(timezone=True), nullable=False),
        sa.Column("released_at",     sa.DateTime(timezone=True), server_default=sa.func.now()),
        sa.Column("checkin_window",  sa.Integer, server_default="15"),
        sa.Column("auto_released",   sa.Boolean, server_default="true"),
        sa.Column("penalty_applied", sa.Boolean, server_default="false"),
        sa.Column("penalty_points",  sa.Integer, server_default="0"),
    )

    # ── waitlist_config ───────────────────────────────────────────────────────
    op.create_table(
        "waitlist_config",
        sa.Column("id",                        sa.String, primary_key=True),
        sa.Column("waitlist_type",             sa.String(20), unique=True, nullable=False),
        sa.Column("offer_window_minutes",      sa.Integer, server_default="15"),
        sa.Column("checkin_window_minutes",    sa.Integer, server_default="15"),
        sa.Column("max_queue_size",            sa.Integer, server_default="50"),
        sa.Column("allow_overbooking",         sa.Boolean, server_default="false"),
        sa.Column("overbooking_pct",           sa.Numeric(4, 2), server_default="0.10"),
        sa.Column("charter_weight",            sa.Numeric(5, 1), server_default="40.0"),
        sa.Column("vip_weight",                sa.Numeric(5, 1), server_default="30.0"),
        sa.Column("active_weight",             sa.Numeric(5, 1), server_default="20.0"),
        sa.Column("standard_weight",           sa.Numeric(5, 1), server_default="10.0"),
        sa.Column("wait_time_bonus_per_hr",    sa.Numeric(4, 1), server_default="3.0"),
        sa.Column("fairness_penalty_per_win",  sa.Numeric(4, 1), server_default="8.0"),
        sa.Column("ai_random_max",             sa.Numeric(4, 1), server_default="8.0"),
        sa.Column("is_active",                 sa.Boolean, server_default="true"),
        sa.Column("updated_at",                sa.DateTime(timezone=True), server_default=sa.func.now()),
    )


def downgrade():
    op.drop_table("waitlist_config")
    op.drop_table("no_show_records")
    op.drop_table("waitlist_events")
    op.drop_table("waitlist_offers")
    op.drop_table("waitlist_queue")
