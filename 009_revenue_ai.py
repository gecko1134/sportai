"""Add multi-tenant SaaS tables

Revision ID: 007_saas_multitenant
Revises: 006_org_structure
Create Date: 2026-04-08

Tenants, TenantUsers, APIKeys, UsageEvents
Adds tenant_id to users table for tenant scoping.
"""

from alembic import op
import sqlalchemy as sa

revision     = '007_saas_multitenant'
down_revision = '006_org_structure'
branch_labels = None
depends_on    = None


def upgrade() -> None:

    op.create_table('tenants',
        sa.Column('id',                   sa.String(),    nullable=False),
        sa.Column('org_name',             sa.String(255), nullable=False),
        sa.Column('slug',                 sa.String(100), nullable=False),
        sa.Column('domain',               sa.String(255), nullable=True),
        sa.Column('admin_email',          sa.String(255), nullable=False),
        sa.Column('admin_name',           sa.String(255), nullable=True),
        sa.Column('phone',                sa.String(30),  nullable=True),
        sa.Column('plan',                 sa.Enum('starter','professional','enterprise','nxs_original','custom', name='plantier'), nullable=False, server_default='trial'),
        sa.Column('status',               sa.Enum('trial','active','past_due','paused','cancelled','suspended', name='tenantstatus'), nullable=False, server_default='trial'),
        sa.Column('stripe_customer_id',   sa.String(255), nullable=True),
        sa.Column('stripe_subscription_id',sa.String(255),nullable=True),
        sa.Column('stripe_price_id',      sa.String(255), nullable=True),
        sa.Column('monthly_price_cents',  sa.Integer(),   nullable=True),
        sa.Column('trial_ends_at',        sa.DateTime(timezone=True), nullable=True),
        sa.Column('max_users',            sa.Integer(),   nullable=False, server_default='5'),
        sa.Column('max_facilities',       sa.Integer(),   nullable=False, server_default='1'),
        sa.Column('max_ai_calls_month',   sa.Integer(),   nullable=False, server_default='500'),
        sa.Column('ai_calls_this_month',  sa.Integer(),   nullable=False, server_default='0'),
        sa.Column('logo_url',             sa.String(500), nullable=True),
        sa.Column('primary_color',        sa.String(20),  nullable=True),
        sa.Column('white_label',          sa.Boolean(),   nullable=False, server_default='false'),
        sa.Column('facility_name',        sa.String(255), nullable=True),
        sa.Column('facility_address',     sa.Text(),      nullable=True),
        sa.Column('facility_sqft',        sa.Integer(),   nullable=True),
        sa.Column('notes',                sa.Text(),      nullable=True),
        sa.Column('is_active',            sa.Boolean(),   nullable=False, server_default='true'),
        sa.Column('created_at',           sa.DateTime(timezone=True), server_default=sa.text('now()')),
        sa.Column('current_period_end',   sa.DateTime(timezone=True), nullable=True),
        sa.PrimaryKeyConstraint('id'),
        sa.UniqueConstraint('slug'),
    )
    op.create_index('ix_tenants_slug',         'tenants', ['slug'])
    op.create_index('ix_tenants_stripe_cid',   'tenants', ['stripe_customer_id'])
    op.create_index('ix_tenants_stripe_sub',   'tenants', ['stripe_subscription_id'])

    op.create_table('tenant_users',
        sa.Column('id',         sa.String(),    nullable=False),
        sa.Column('tenant_id',  sa.String(),    nullable=False),
        sa.Column('user_id',    sa.String(),    nullable=False),
        sa.Column('role',       sa.Enum('public','member','sponsor','investor','staff','admin', name='userrole'), nullable=False, server_default='member'),
        sa.Column('is_owner',   sa.Boolean(),   nullable=False, server_default='false'),
        sa.Column('invited_by', sa.String(255), nullable=True),
        sa.Column('joined_at',  sa.DateTime(timezone=True), server_default=sa.text('now()')),
        sa.ForeignKeyConstraint(['tenant_id'], ['tenants.id'], ondelete='CASCADE'),
        sa.ForeignKeyConstraint(['user_id'],   ['users.id'],   ondelete='CASCADE'),
        sa.PrimaryKeyConstraint('id'),
        sa.UniqueConstraint('tenant_id', 'user_id', name='uq_tenant_user'),
    )
    op.create_index('ix_tenant_users_tenant', 'tenant_users', ['tenant_id'])
    op.create_index('ix_tenant_users_user',   'tenant_users', ['user_id'])

    op.create_table('api_keys',
        sa.Column('id',           sa.String(),    nullable=False),
        sa.Column('tenant_id',    sa.String(),    nullable=False),
        sa.Column('name',         sa.String(255), nullable=False),
        sa.Column('key_hash',     sa.String(255), nullable=False),
        sa.Column('key_prefix',   sa.String(20),  nullable=False),
        sa.Column('scope',        sa.Enum('read_only','full','webhooks','analytics', name='apikeyscope'), nullable=False, server_default='full'),
        sa.Column('is_active',    sa.Boolean(),   nullable=False, server_default='true'),
        sa.Column('last_used_at', sa.DateTime(timezone=True), nullable=True),
        sa.Column('calls_total',  sa.Integer(),   nullable=False, server_default='0'),
        sa.Column('calls_today',  sa.Integer(),   nullable=False, server_default='0'),
        sa.Column('expires_at',   sa.DateTime(timezone=True), nullable=True),
        sa.Column('created_by',   sa.String(255), nullable=True),
        sa.Column('notes',        sa.Text(),      nullable=True),
        sa.Column('created_at',   sa.DateTime(timezone=True), server_default=sa.text('now()')),
        sa.ForeignKeyConstraint(['tenant_id'], ['tenants.id'], ondelete='CASCADE'),
        sa.PrimaryKeyConstraint('id'),
        sa.UniqueConstraint('key_hash'),
    )
    op.create_index('ix_api_keys_tenant',   'api_keys', ['tenant_id'])
    op.create_index('ix_api_keys_hash',     'api_keys', ['key_hash'])

    op.create_table('usage_events',
        sa.Column('id',          sa.String(),    nullable=False),
        sa.Column('tenant_id',   sa.String(),    nullable=False),
        sa.Column('user_id',     sa.String(255), nullable=True),
        sa.Column('endpoint',    sa.String(255), nullable=False),
        sa.Column('model',       sa.String(100), nullable=True),
        sa.Column('tokens_used', sa.Integer(),   nullable=True),
        sa.Column('latency_ms',  sa.Integer(),   nullable=True),
        sa.Column('via_api_key', sa.Boolean(),   nullable=False, server_default='false'),
        sa.Column('created_at',  sa.DateTime(timezone=True), server_default=sa.text('now()')),
        sa.ForeignKeyConstraint(['tenant_id'], ['tenants.id'], ondelete='CASCADE'),
        sa.PrimaryKeyConstraint('id'),
    )
    op.create_index('ix_usage_events_tenant', 'usage_events', ['tenant_id'])
    op.create_index('ix_usage_events_date',   'usage_events', ['created_at'])

    # Add tenant_id to users (nullable — superadmin has no tenant)
    op.add_column('users', sa.Column('tenant_id', sa.String(), nullable=True))
    op.add_column('users', sa.Column('is_superadmin', sa.Boolean(), nullable=False, server_default='false'))


def downgrade() -> None:
    op.drop_column('users', 'is_superadmin')
    op.drop_column('users', 'tenant_id')
    op.drop_table('usage_events')
    op.drop_table('api_keys')
    op.drop_table('tenant_users')
    op.drop_table('tenants')
    for t in ['apikeyscope','tenantstatus','plantier']:
        op.execute(f"DROP TYPE IF EXISTS {t}")
