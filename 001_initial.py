"""Initial schema — all NXS National Complex tables

Revision ID: 001_initial
Revises: 
Create Date: 2026-04-07

ISG Engineering Project #24688001 — April 2026
"""

from alembic import op
import sqlalchemy as sa
from sqlalchemy.dialects import postgresql

revision = '001_initial'
down_revision = None
branch_labels = None
depends_on = None


def upgrade() -> None:

    # ── users ─────────────────────────────────────────────────────────────────
    op.create_table('users',
        sa.Column('id',           sa.String(),     nullable=False),
        sa.Column('email',        sa.String(255),  nullable=False),
        sa.Column('display_name', sa.String(255),  nullable=False),
        sa.Column('hashed_pw',    sa.String(255),  nullable=False),
        sa.Column('role',         sa.Enum('public','member','sponsor','investor','staff','admin', name='userrole'), nullable=False),
        sa.Column('is_active',    sa.Boolean(),    nullable=False, server_default='true'),
        sa.Column('created_at',   sa.DateTime(timezone=True), server_default=sa.text('now()')),
        sa.Column('last_login',   sa.DateTime(timezone=True), nullable=True),
        sa.PrimaryKeyConstraint('id'),
    )
    op.create_index('ix_users_email', 'users', ['email'], unique=True)

    # ── facilities ────────────────────────────────────────────────────────────
    op.create_table('facilities',
        sa.Column('id',             sa.String(),    nullable=False),
        sa.Column('name',           sa.String(255), nullable=False),
        sa.Column('type',           sa.Enum('large_dome','smaller_dome','health_center','outdoor_soccer','hockey_rink','campground', name='facilitytype'), nullable=False),
        sa.Column('sqft',           sa.Integer(),   nullable=True),
        sa.Column('capacity',       sa.Integer(),   nullable=True),
        sa.Column('is_active',      sa.Boolean(),   nullable=False, server_default='true'),
        sa.Column('metadata',       postgresql.JSON(astext_type=sa.Text()), nullable=True),
        sa.Column('ffe_elevation',  sa.Integer(),   nullable=True),
        sa.Column('dimensions',     sa.String(100), nullable=True),
        sa.PrimaryKeyConstraint('id'),
    )

    # ── members ───────────────────────────────────────────────────────────────
    op.create_table('members',
        sa.Column('id',             sa.String(),    nullable=False),
        sa.Column('user_id',        sa.String(),    nullable=False),
        sa.Column('first_name',     sa.String(100), nullable=False),
        sa.Column('last_name',      sa.String(100), nullable=False),
        sa.Column('email',          sa.String(255), nullable=False),
        sa.Column('phone',          sa.String(20),  nullable=True),
        sa.Column('tier',           sa.Enum('youth_senior','community','premier','championship','elite_performance', name='membershiptier'), nullable=False),
        sa.Column('join_date',      sa.Date(),      nullable=False),
        sa.Column('last_visit',     sa.DateTime(timezone=True), nullable=True),
        sa.Column('is_active',      sa.Boolean(),   nullable=False, server_default='true'),
        sa.Column('churn_score',    sa.Numeric(4,3), nullable=True),
        sa.Column('lifetime_value', sa.Numeric(10,2), nullable=False, server_default='0'),
        sa.Column('health_consent', sa.Boolean(),   nullable=False, server_default='false'),
        sa.Column('created_at',     sa.DateTime(timezone=True), server_default=sa.text('now()')),
        sa.ForeignKeyConstraint(['user_id'], ['users.id']),
        sa.PrimaryKeyConstraint('id'),
    )

    # ── bookings ──────────────────────────────────────────────────────────────
    op.create_table('bookings',
        sa.Column('id',               sa.String(),     nullable=False),
        sa.Column('member_id',        sa.String(),     nullable=False),
        sa.Column('facility_id',      sa.String(),     nullable=False),
        sa.Column('sport_type',       sa.String(100),  nullable=False),
        sa.Column('booking_date',     sa.Date(),       nullable=False),
        sa.Column('start_time',       sa.Time(),       nullable=False),
        sa.Column('duration_mins',    sa.Integer(),    nullable=False),
        sa.Column('status',           sa.Enum('pending','confirmed','waitlist','cancelled','no_show','completed', name='bookingstatus'), nullable=False),
        sa.Column('base_rate',        sa.Numeric(8,2), nullable=False),
        sa.Column('final_price',      sa.Numeric(8,2), nullable=False),
        sa.Column('demand_score',     sa.Numeric(4,3), nullable=True),
        sa.Column('stripe_payment_id',sa.String(255),  nullable=True),
        sa.Column('waitlist_position',sa.Integer(),    nullable=True),
        sa.Column('created_at',       sa.DateTime(timezone=True), server_default=sa.text('now()')),
        sa.ForeignKeyConstraint(['member_id'],   ['members.id']),
        sa.ForeignKeyConstraint(['facility_id'], ['facilities.id']),
        sa.PrimaryKeyConstraint('id'),
    )
    op.create_index('ix_bookings_date_facility', 'bookings', ['booking_date', 'facility_id'])

    # ── events ────────────────────────────────────────────────────────────────
    op.create_table('events',
        sa.Column('id',                  sa.String(),     nullable=False),
        sa.Column('name',                sa.String(255),  nullable=False),
        sa.Column('category',            sa.Enum('national_championship','regional_tournament','local_league','corporate_event','camp','clinic','community', name='eventcategory'), nullable=False),
        sa.Column('sport',               sa.String(100),  nullable=False),
        sa.Column('facility_id',         sa.String(),     nullable=True),
        sa.Column('start_date',          sa.Date(),       nullable=False),
        sa.Column('end_date',            sa.Date(),       nullable=False),
        sa.Column('expected_attendance', sa.Integer(),    nullable=True),
        sa.Column('actual_attendance',   sa.Integer(),    nullable=True),
        sa.Column('organizer',           sa.String(255),  nullable=True),
        sa.Column('revenue',             sa.Numeric(12,2),nullable=False, server_default='0'),
        sa.Column('status',              sa.String(50),   nullable=False, server_default='upcoming'),
        sa.Column('notes',               sa.Text(),       nullable=True),
        sa.Column('created_at',          sa.DateTime(timezone=True), server_default=sa.text('now()')),
        sa.ForeignKeyConstraint(['facility_id'], ['facilities.id']),
        sa.PrimaryKeyConstraint('id'),
    )

    # ── sponsors ──────────────────────────────────────────────────────────────
    op.create_table('sponsors',
        sa.Column('id',               sa.String(),     nullable=False),
        sa.Column('company_name',     sa.String(255),  nullable=False),
        sa.Column('contact_name',     sa.String(255),  nullable=True),
        sa.Column('contact_email',    sa.String(255),  nullable=True),
        sa.Column('tier',             sa.Enum('title','founding','premium','champion','associate','community', name='sponsortier'), nullable=False),
        sa.Column('sector',           sa.String(100),  nullable=True),
        sa.Column('annual_spend',     sa.Numeric(12,2),nullable=False),
        sa.Column('contract_start',   sa.Date(),       nullable=False),
        sa.Column('contract_end',     sa.Date(),       nullable=False),
        sa.Column('engagement_score', sa.Numeric(4,3), nullable=True),
        sa.Column('renewal_risk',     sa.Numeric(4,3), nullable=True),
        sa.Column('naming_rights',    sa.String(255),  nullable=True),
        sa.Column('is_active',        sa.Boolean(),    nullable=False, server_default='true'),
        sa.Column('created_at',       sa.DateTime(timezone=True), server_default=sa.text('now()')),
        sa.PrimaryKeyConstraint('id'),
    )

    # ── revenue ───────────────────────────────────────────────────────────────
    op.create_table('revenue',
        sa.Column('id',         sa.String(),     nullable=False),
        sa.Column('date',       sa.Date(),       nullable=False),
        sa.Column('category',   sa.Enum('membership','tournament','sponsorship','rental','sportai_license','elite_training','food_beverage','retail','health_wellness','youth_camps','hotel','parking','grant','donation', name='revenuecategory'), nullable=False),
        sa.Column('amount',     sa.Numeric(12,2),nullable=False),
        sa.Column('source',     sa.String(255),  nullable=True),
        sa.Column('entity',     sa.String(50),   nullable=False, server_default='NXS Development LLC'),
        sa.Column('notes',      sa.Text(),        nullable=True),
        sa.Column('created_at', sa.DateTime(timezone=True), server_default=sa.text('now()')),
        sa.PrimaryKeyConstraint('id'),
    )
    op.create_index('ix_revenue_date', 'revenue', ['date'])

    # ── grants ────────────────────────────────────────────────────────────────
    op.create_table('grants',
        sa.Column('id',                 sa.String(),     nullable=False),
        sa.Column('name',               sa.String(255),  nullable=False),
        sa.Column('funder',             sa.String(255),  nullable=False),
        sa.Column('requires_nonprofit', sa.Boolean(),    nullable=False, server_default='true'),
        sa.Column('amount_requested',   sa.Numeric(12,2),nullable=True),
        sa.Column('amount_awarded',     sa.Numeric(12,2),nullable=True),
        sa.Column('deadline',           sa.Date(),       nullable=True),
        sa.Column('status',             sa.Enum('identified','drafting','submitted','under_review','awarded','declined','renewed', name='grantstatus'), nullable=False),
        sa.Column('ai_match_score',     sa.Numeric(4,3), nullable=True),
        sa.Column('notes',              sa.Text(),       nullable=True),
        sa.Column('created_at',         sa.DateTime(timezone=True), server_default=sa.text('now()')),
        sa.PrimaryKeyConstraint('id'),
    )


def downgrade() -> None:
    op.drop_table('grants')
    op.drop_table('revenue')
    op.drop_table('sponsors')
    op.drop_table('events')
    op.drop_table('bookings')
    op.drop_table('members')
    op.drop_table('facilities')
    op.drop_table('users')
    # Drop enums
    for enum in ['userrole','facilitytype','membershiptier','bookingstatus',
                 'eventcategory','sponsortier','revenuecategory','grantstatus']:
        op.execute(f'DROP TYPE IF EXISTS {enum}')
