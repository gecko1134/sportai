"""Add onboarding wizard tables

Revision ID: 010_onboarding
Revises: 009_revenue_ai
Create Date: 2026-04-08
"""

from alembic import op
import sqlalchemy as sa

revision = "010_onboarding"
down_revision = "009_revenue_ai"
branch_labels = None
depends_on = None


def upgrade():
    op.create_table(
        "onboarding_sessions",
        sa.Column("id",                  sa.String, primary_key=True),
        sa.Column("tenant_id",           sa.String, unique=True, nullable=False, index=True),
        sa.Column("current_step",        sa.String(20), server_default="organization"),
        sa.Column("org_complete",        sa.Boolean, server_default="false"),
        sa.Column("facilities_complete", sa.Boolean, server_default="false"),
        sa.Column("staff_complete",      sa.Boolean, server_default="false"),
        sa.Column("modules_complete",    sa.Boolean, server_default="false"),
        sa.Column("billing_complete",    sa.Boolean, server_default="false"),
        sa.Column("completed",           sa.Boolean, server_default="false"),
        sa.Column("facility_name",       sa.String(200), nullable=True),
        sa.Column("facility_type",       sa.String(50),  nullable=True),
        sa.Column("address",             sa.String(300), nullable=True),
        sa.Column("city",                sa.String(100), nullable=True),
        sa.Column("state",               sa.String(50),  nullable=True),
        sa.Column("zip_code",            sa.String(20),  nullable=True),
        sa.Column("phone",               sa.String(30),  nullable=True),
        sa.Column("website",             sa.String(200), nullable=True),
        sa.Column("primary_sport",       sa.String(100), nullable=True),
        sa.Column("annual_visitors_est", sa.Integer, nullable=True),
        sa.Column("surface_count",       sa.Integer, server_default="0"),
        sa.Column("total_sqft",          sa.Integer, nullable=True),
        sa.Column("amenities",           sa.String(500), nullable=True),
        sa.Column("staff_invited",       sa.Integer, server_default="0"),
        sa.Column("modules_enabled",     sa.Text, nullable=True),
        sa.Column("plan_tier",           sa.String(50), nullable=True),
        sa.Column("tos_accepted",        sa.Boolean, server_default="false"),
        sa.Column("go_live_date",        sa.Date, nullable=True),
        sa.Column("completed_at",        sa.DateTime(timezone=True), nullable=True),
        sa.Column("created_at",          sa.DateTime(timezone=True), server_default=sa.func.now()),
        sa.Column("updated_at",          sa.DateTime(timezone=True), server_default=sa.func.now()),
    )
    op.create_table(
        "onboarding_surfaces",
        sa.Column("id",           sa.String, primary_key=True),
        sa.Column("session_id",   sa.String, nullable=False, index=True),
        sa.Column("name",         sa.String(200), nullable=False),
        sa.Column("surface_type", sa.String(50),  nullable=False),
        sa.Column("dimensions",   sa.String(100), nullable=True),
        sa.Column("capacity",     sa.Integer, nullable=True),
        sa.Column("hourly_rate",  sa.Numeric(8, 2), nullable=True),
        sa.Column("prime_rate",   sa.Numeric(8, 2), nullable=True),
        sa.Column("is_indoor",    sa.Boolean, server_default="true"),
        sa.Column("created_at",   sa.DateTime(timezone=True), server_default=sa.func.now()),
    )
    op.create_table(
        "onboarding_invites",
        sa.Column("id",           sa.String, primary_key=True),
        sa.Column("session_id",   sa.String, nullable=False, index=True),
        sa.Column("email",        sa.String(200), nullable=False),
        sa.Column("first_name",   sa.String(100), nullable=False),
        sa.Column("last_name",    sa.String(100), nullable=False),
        sa.Column("role",         sa.String(30),  nullable=False),
        sa.Column("invite_token", sa.String(80),  unique=True, nullable=False),
        sa.Column("accepted",     sa.Boolean, server_default="false"),
        sa.Column("accepted_at",  sa.DateTime(timezone=True), nullable=True),
        sa.Column("expires_at",   sa.DateTime(timezone=True), nullable=True),
        sa.Column("created_at",   sa.DateTime(timezone=True), server_default=sa.func.now()),
    )


def downgrade():
    op.drop_table("onboarding_invites")
    op.drop_table("onboarding_surfaces")
    op.drop_table("onboarding_sessions")
