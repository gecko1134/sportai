"""Add Revenue AI tables (snapshots, optimization log, pricing alerts)

Revision ID: 009_revenue_ai
Revises: 008_waitlist_engine
Create Date: 2026-04-08
"""

from alembic import op
import sqlalchemy as sa

revision = "009_revenue_ai"
down_revision = "008_waitlist_engine"
branch_labels = None
depends_on = None


def upgrade():
    op.create_table(
        "revenue_snapshots",
        sa.Column("id",              sa.String, primary_key=True),
        sa.Column("snapshot_date",   sa.Date,   nullable=False, index=True),
        sa.Column("booking_mtd",     sa.Numeric(12, 2), server_default="0"),
        sa.Column("booking_ytd",     sa.Numeric(12, 2), server_default="0"),
        sa.Column("membership_mrr",  sa.Numeric(12, 2), server_default="0"),
        sa.Column("tournament_ytd",  sa.Numeric(12, 2), server_default="0"),
        sa.Column("sponsorship_ytd", sa.Numeric(12, 2), server_default="0"),
        sa.Column("foundation_ytd",  sa.Numeric(12, 2), server_default="0"),
        sa.Column("replay_ytd",      sa.Numeric(12, 2), server_default="0"),
        sa.Column("grant_ytd",       sa.Numeric(12, 2), server_default="0"),
        sa.Column("total_ytd",       sa.Numeric(14, 2), server_default="0"),
        sa.Column("annual_target",   sa.Numeric(14, 2), server_default="0"),
        sa.Column("ai_uplift_est",   sa.Numeric(12, 2), server_default="0"),
        sa.Column("notes",           sa.Text, nullable=True),
        sa.Column("created_at",      sa.DateTime(timezone=True), server_default=sa.func.now()),
    )

    op.create_table(
        "revenue_optimization_log",
        sa.Column("id",                sa.String, primary_key=True),
        sa.Column("module",            sa.String(50), nullable=False, index=True),
        sa.Column("action_type",       sa.String(50), nullable=False),
        sa.Column("resource_id",       sa.String(50), nullable=True),
        sa.Column("slot_label",        sa.String(200), nullable=True),
        sa.Column("original_price",    sa.Numeric(10, 2), nullable=True),
        sa.Column("optimized_price",   sa.Numeric(10, 2), nullable=True),
        sa.Column("revenue_impact",    sa.Numeric(10, 2), nullable=True),
        sa.Column("ai_recommendation", sa.Text, nullable=True),
        sa.Column("applied",           sa.Boolean, server_default="false"),
        sa.Column("applied_at",        sa.DateTime(timezone=True), nullable=True),
        sa.Column("created_at",        sa.DateTime(timezone=True), server_default=sa.func.now()),
    )

    op.create_table(
        "pricing_alerts",
        sa.Column("id",          sa.String, primary_key=True),
        sa.Column("alert_type",  sa.String(30), nullable=False, index=True),
        sa.Column("severity",    sa.String(10), server_default="warning"),
        sa.Column("title",       sa.String(200), nullable=False),
        sa.Column("detail",      sa.Text, nullable=True),
        sa.Column("resource_id", sa.String(50), nullable=True),
        sa.Column("resolved",    sa.Boolean, server_default="false"),
        sa.Column("resolved_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("created_at",  sa.DateTime(timezone=True), server_default=sa.func.now()),
    )


def downgrade():
    op.drop_table("pricing_alerts")
    op.drop_table("revenue_optimization_log")
    op.drop_table("revenue_snapshots")
