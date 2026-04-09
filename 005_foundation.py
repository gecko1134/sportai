"""Add Level Playing Field Foundation tables

Revision ID: 005_foundation
Revises: 004_court_surfaces
Create Date: 2026-04-07

NXS Foundation Inc. (501c3) — Level Playing Field Initiative
"""

from alembic import op
import sqlalchemy as sa

revision     = '005_foundation'
down_revision = '004_court_surfaces'
branch_labels = None
depends_on    = None


def upgrade() -> None:

    op.create_table('scholarship_applications',
        sa.Column('id',               sa.String(),     nullable=False),
        sa.Column('applicant_name',   sa.String(255),  nullable=False),
        sa.Column('applicant_age',    sa.Integer(),    nullable=True),
        sa.Column('guardian_name',    sa.String(255),  nullable=True),
        sa.Column('guardian_email',   sa.String(255),  nullable=True),
        sa.Column('guardian_phone',   sa.String(30),   nullable=True),
        sa.Column('school',           sa.String(255),  nullable=True),
        sa.Column('grade',            sa.String(20),   nullable=True),
        sa.Column('sport',            sa.String(100),  nullable=False),
        sa.Column('scholarship_type', sa.Enum(
            'full_membership','partial_membership','camp_clinic','league_season',
            'training','equipment','transportation','multi_year',
            name='scholarshiptype'
        ), nullable=False),
        sa.Column('amount_requested', sa.Numeric(8, 2),  nullable=True),
        sa.Column('household_size',   sa.Integer(),    nullable=True),
        sa.Column('annual_income',    sa.Integer(),    nullable=True),
        sa.Column('free_lunch',       sa.Boolean(),    nullable=True),
        sa.Column('essay',            sa.Text(),       nullable=True),
        sa.Column('status',           sa.Enum(
            'applied','under_review','approved','awarded','declined','waitlisted','expired',
            name='scholarshipstatus'
        ), nullable=False, server_default='applied'),
        sa.Column('ai_score',         sa.Numeric(4, 3), nullable=True),
        sa.Column('ai_notes',         sa.Text(),       nullable=True),
        sa.Column('reviewer_notes',   sa.Text(),       nullable=True),
        sa.Column('applied_at',       sa.DateTime(timezone=True), server_default=sa.text('now()')),
        sa.Column('reviewed_at',      sa.DateTime(timezone=True), nullable=True),
        sa.PrimaryKeyConstraint('id'),
    )
    op.create_index('ix_scholarship_apps_status', 'scholarship_applications', ['status'])
    op.create_index('ix_scholarship_apps_sport',  'scholarship_applications', ['sport'])

    op.create_table('scholarship_awards',
        sa.Column('id',               sa.String(),    nullable=False),
        sa.Column('application_id',   sa.String(),    nullable=False),
        sa.Column('amount_awarded',   sa.Numeric(8, 2), nullable=False),
        sa.Column('scholarship_type', sa.Enum(
            'full_membership','partial_membership','camp_clinic','league_season',
            'training','equipment','transportation','multi_year',
            name='scholarshiptype'
        ), nullable=False),
        sa.Column('sport',            sa.String(100), nullable=False),
        sa.Column('award_date',       sa.Date(),      nullable=False),
        sa.Column('valid_through',    sa.Date(),      nullable=False),
        sa.Column('funding_source',   sa.String(255), nullable=True),
        sa.Column('is_active',        sa.Boolean(),   nullable=False, server_default='true'),
        sa.Column('renewal_count',    sa.Integer(),   nullable=False, server_default='0'),
        sa.Column('notes',            sa.Text(),      nullable=True),
        sa.Column('created_at',       sa.DateTime(timezone=True), server_default=sa.text('now()')),
        sa.ForeignKeyConstraint(['application_id'], ['scholarship_applications.id'], ondelete='CASCADE'),
        sa.PrimaryKeyConstraint('id'),
        sa.UniqueConstraint('application_id'),
    )

    op.create_table('foundation_programs',
        sa.Column('id',               sa.String(),    nullable=False),
        sa.Column('name',             sa.String(255), nullable=False),
        sa.Column('category',         sa.Enum(
            'youth_league','free_play','community_clinic','adaptive_sports',
            'senior_wellness','after_school','summer_camp','elite_pathway',
            'academic_sports','health_wellness', name='programcategory'
        ), nullable=False),
        sa.Column('sport',            sa.String(100), nullable=True),
        sa.Column('description',      sa.Text(),      nullable=True),
        sa.Column('target_age_min',   sa.Integer(),   nullable=True),
        sa.Column('target_age_max',   sa.Integer(),   nullable=True),
        sa.Column('capacity',         sa.Integer(),   nullable=True),
        sa.Column('enrolled',         sa.Integer(),   nullable=False, server_default='0'),
        sa.Column('cost_per_participant', sa.Numeric(8,2), nullable=False, server_default='0'),
        sa.Column('participant_fee',  sa.Numeric(8,2), nullable=False, server_default='0'),
        sa.Column('subsidy_per_head', sa.Numeric(8,2), nullable=False, server_default='0'),
        sa.Column('facility_id',      sa.String(),    nullable=True),
        sa.Column('start_date',       sa.Date(),      nullable=False),
        sa.Column('end_date',         sa.Date(),      nullable=False),
        sa.Column('sessions_per_week',sa.Integer(),   nullable=False, server_default='1'),
        sa.Column('total_sessions',   sa.Integer(),   nullable=True),
        sa.Column('youth_served',     sa.Integer(),   nullable=False, server_default='0'),
        sa.Column('scholarships_used',sa.Integer(),   nullable=False, server_default='0'),
        sa.Column('grant_funded',     sa.Boolean(),   nullable=False, server_default='false'),
        sa.Column('grant_id',         sa.String(),    nullable=True),
        sa.Column('is_active',        sa.Boolean(),   nullable=False, server_default='true'),
        sa.Column('notes',            sa.Text(),      nullable=True),
        sa.Column('created_at',       sa.DateTime(timezone=True), server_default=sa.text('now()')),
        sa.ForeignKeyConstraint(['facility_id'], ['facilities.id'], ondelete='SET NULL'),
        sa.ForeignKeyConstraint(['grant_id'],    ['grants.id'],     ondelete='SET NULL'),
        sa.PrimaryKeyConstraint('id'),
    )
    op.create_index('ix_foundation_programs_category', 'foundation_programs', ['category'])
    op.create_index('ix_foundation_programs_dates',    'foundation_programs', ['start_date', 'end_date'])

    op.create_table('foundation_donors',
        sa.Column('id',               sa.String(),    nullable=False),
        sa.Column('name',             sa.String(255), nullable=False),
        sa.Column('donor_type',       sa.String(50),  nullable=False, server_default='individual'),
        sa.Column('email',            sa.String(255), nullable=True),
        sa.Column('phone',            sa.String(30),  nullable=True),
        sa.Column('address',          sa.Text(),      nullable=True),
        sa.Column('tier',             sa.Enum(
            'founding_patron','champion','ambassador','advocate','supporter','friend',
            name='donortier'
        ), nullable=False, server_default='friend'),
        sa.Column('total_given',      sa.Numeric(12,2), nullable=False, server_default='0'),
        sa.Column('first_gift_date',  sa.Date(),      nullable=True),
        sa.Column('last_gift_date',   sa.Date(),      nullable=True),
        sa.Column('is_recurring',     sa.Boolean(),   nullable=False, server_default='false'),
        sa.Column('giving_interests', sa.String(500), nullable=True),
        sa.Column('recognition_name', sa.String(255), nullable=True),
        sa.Column('anonymous',        sa.Boolean(),   nullable=False, server_default='false'),
        sa.Column('notes',            sa.Text(),      nullable=True),
        sa.Column('is_active',        sa.Boolean(),   nullable=False, server_default='true'),
        sa.Column('churn_risk',       sa.Numeric(4,3), nullable=True),
        sa.Column('created_at',       sa.DateTime(timezone=True), server_default=sa.text('now()')),
        sa.PrimaryKeyConstraint('id'),
    )
    op.create_index('ix_foundation_donors_tier', 'foundation_donors', ['tier'])

    op.create_table('donor_contributions',
        sa.Column('id',               sa.String(),    nullable=False),
        sa.Column('donor_id',         sa.String(),    nullable=False),
        sa.Column('amount',           sa.Numeric(10,2), nullable=False),
        sa.Column('gift_date',        sa.Date(),      nullable=False),
        sa.Column('campaign',         sa.String(255), nullable=True),
        sa.Column('designation',      sa.String(255), nullable=True),
        sa.Column('payment_method',   sa.String(50),  nullable=True),
        sa.Column('is_recurring',     sa.Boolean(),   nullable=False, server_default='false'),
        sa.Column('acknowledgment_sent', sa.Boolean(), nullable=False, server_default='false'),
        sa.Column('notes',            sa.Text(),      nullable=True),
        sa.Column('created_at',       sa.DateTime(timezone=True), server_default=sa.text('now()')),
        sa.ForeignKeyConstraint(['donor_id'], ['foundation_donors.id'], ondelete='CASCADE'),
        sa.PrimaryKeyConstraint('id'),
    )
    op.create_index('ix_donor_contributions_donor',    'donor_contributions', ['donor_id'])
    op.create_index('ix_donor_contributions_gift_date','donor_contributions', ['gift_date'])


def downgrade() -> None:
    op.drop_table('donor_contributions')
    op.drop_table('foundation_donors')
    op.drop_table('foundation_programs')
    op.drop_table('scholarship_awards')
    op.drop_table('scholarship_applications')
    for t in ['donortier','programcategory','scholarshipstatus','scholarshiptype']:
        op.execute(f"DROP TYPE IF EXISTS {t}")
