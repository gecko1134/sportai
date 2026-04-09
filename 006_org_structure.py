"""Add organizational structure tables

Revision ID: 006_org_structure
Revises: 005_foundation
Create Date: 2026-04-07

Four entities: Nexus Domes Inc., NXS National Complex, LPF Foundation, NGP Development
"""

from alembic import op
import sqlalchemy as sa

revision     = '006_org_structure'
down_revision = '005_foundation'
branch_labels = None
depends_on    = None


def upgrade() -> None:

    op.create_table('org_entities',
        sa.Column('id',               sa.String(),     nullable=False),
        sa.Column('entity_type',      sa.Enum('nexus_domes_inc','nxs_national_complex','lpf_foundation_inc','ngp_development', name='legalentity'), nullable=False),
        sa.Column('legal_name',       sa.String(255),  nullable=False),
        sa.Column('dba',              sa.String(255),  nullable=True),
        sa.Column('entity_structure', sa.String(100),  nullable=True),
        sa.Column('ein',              sa.String(20),   nullable=True),
        sa.Column('stage',            sa.Enum('concept','planning','pre_launch','operational','expansion','mature', name='entitystage'), nullable=False, server_default='operational'),
        sa.Column('parent_entity',    sa.String(255),  nullable=True),
        sa.Column('address',          sa.Text(),       nullable=True),
        sa.Column('description',      sa.Text(),       nullable=True),
        sa.Column('mission',          sa.Text(),       nullable=True),
        sa.Column('vision',           sa.Text(),       nullable=True),
        sa.Column('year_founded',     sa.Integer(),    nullable=True),
        sa.Column('headcount',        sa.Integer(),    nullable=True),
        sa.Column('annual_revenue',   sa.Numeric(14,2),nullable=True),
        sa.Column('total_assets',     sa.Numeric(14,2),nullable=True),
        sa.Column('website',          sa.String(255),  nullable=True),
        sa.Column('primary_contact',  sa.String(255),  nullable=True),
        sa.Column('primary_email',    sa.String(255),  nullable=True),
        sa.Column('notes',            sa.Text(),       nullable=True),
        sa.Column('is_active',        sa.Boolean(),    nullable=False, server_default='true'),
        sa.Column('created_at',       sa.DateTime(timezone=True), server_default=sa.text('now()')),
        sa.PrimaryKeyConstraint('id'),
        sa.UniqueConstraint('entity_type'),
    )
    op.create_index('ix_org_entities_type',  'org_entities', ['entity_type'])

    op.create_table('business_plans',
        sa.Column('id',            sa.String(),    nullable=False),
        sa.Column('entity_type',   sa.Enum('nexus_domes_inc','nxs_national_complex','lpf_foundation_inc','ngp_development', name='legalentity'), nullable=False),
        sa.Column('section',       sa.Enum('executive_summary','company_overview','market_analysis','competitive_analysis','products_services','marketing_strategy','operations','management_team','financial_projections','funding_request','exit_strategy','risk_analysis','appendix', name='businessplansection'), nullable=False),
        sa.Column('version',       sa.Integer(),   nullable=False, server_default='1'),
        sa.Column('title',         sa.String(255), nullable=False),
        sa.Column('content',       sa.Text(),      nullable=False),
        sa.Column('ai_generated',  sa.Boolean(),   nullable=False, server_default='false'),
        sa.Column('word_count',    sa.Integer(),   nullable=True),
        sa.Column('last_reviewed', sa.Date(),      nullable=True),
        sa.Column('reviewer',      sa.String(255), nullable=True),
        sa.Column('is_approved',   sa.Boolean(),   nullable=False, server_default='false'),
        sa.Column('notes',         sa.Text(),      nullable=True),
        sa.Column('created_at',    sa.DateTime(timezone=True), server_default=sa.text('now()')),
        sa.Column('updated_at',    sa.DateTime(timezone=True), server_default=sa.text('now()')),
        sa.PrimaryKeyConstraint('id'),
    )
    op.create_index('ix_business_plans_entity',  'business_plans', ['entity_type'])
    op.create_index('ix_business_plans_section', 'business_plans', ['section'])

    op.create_table('strategic_initiatives',
        sa.Column('id',                sa.String(),    nullable=False),
        sa.Column('title',             sa.String(255), nullable=False),
        sa.Column('description',       sa.Text(),      nullable=True),
        sa.Column('owner_entity',      sa.Enum('nexus_domes_inc','nxs_national_complex','lpf_foundation_inc','ngp_development', name='legalentity'), nullable=False),
        sa.Column('entities_involved', sa.String(500), nullable=True),
        sa.Column('status',            sa.Enum('identified','planning','active','on_hold','complete','cancelled', name='initiativestatus'), nullable=False, server_default='identified'),
        sa.Column('priority',          sa.Enum('critical','high','medium','low', name='initiativepriority'), nullable=False, server_default='medium'),
        sa.Column('target_date',       sa.Date(),      nullable=True),
        sa.Column('completion_date',   sa.Date(),      nullable=True),
        sa.Column('budget_required',   sa.Numeric(12,2), nullable=True),
        sa.Column('budget_approved',   sa.Numeric(12,2), nullable=True),
        sa.Column('kpi_target',        sa.String(500), nullable=True),
        sa.Column('kpi_actual',        sa.String(500), nullable=True),
        sa.Column('progress_pct',      sa.Integer(),   nullable=False, server_default='0'),
        sa.Column('notes',             sa.Text(),      nullable=True),
        sa.Column('created_at',        sa.DateTime(timezone=True), server_default=sa.text('now()')),
        sa.PrimaryKeyConstraint('id'),
    )
    op.create_index('ix_strategic_initiatives_status',   'strategic_initiatives', ['status'])
    op.create_index('ix_strategic_initiatives_priority', 'strategic_initiatives', ['priority'])

    op.create_table('development_projects',
        sa.Column('id',                sa.String(),    nullable=False),
        sa.Column('project_name',      sa.String(255), nullable=False),
        sa.Column('entity_type',       sa.Enum('nexus_domes_inc','nxs_national_complex','lpf_foundation_inc','ngp_development', name='legalentity'), nullable=False, server_default='ngp_development'),
        sa.Column('phase',             sa.Enum('feasibility','design','permitting','construction','commissioning','operational', name='developmentphase'), nullable=False, server_default='feasibility'),
        sa.Column('status',            sa.Enum('pipeline','active','on_hold','complete','cancelled', name='developmentprojectstatus'), nullable=False, server_default='pipeline'),
        sa.Column('description',       sa.Text(),      nullable=True),
        sa.Column('sqft',              sa.Integer(),   nullable=True),
        sa.Column('total_investment',  sa.Numeric(14,2), nullable=True),
        sa.Column('spent_to_date',     sa.Numeric(14,2), nullable=True, server_default='0'),
        sa.Column('projected_revenue', sa.Numeric(14,2), nullable=True),
        sa.Column('expected_roi_pct',  sa.Numeric(6,2),  nullable=True),
        sa.Column('payback_years',     sa.Numeric(4,1),  nullable=True),
        sa.Column('start_date',        sa.Date(),      nullable=True),
        sa.Column('target_completion', sa.Date(),      nullable=True),
        sa.Column('actual_completion', sa.Date(),      nullable=True),
        sa.Column('financing_sources', sa.Text(),      nullable=True),
        sa.Column('engineer',          sa.String(255), nullable=True),
        sa.Column('project_number',    sa.String(100), nullable=True),
        sa.Column('permits',           sa.String(500), nullable=True),
        sa.Column('jobs_created',      sa.Integer(),   nullable=True),
        sa.Column('community_impact',  sa.Text(),      nullable=True),
        sa.Column('notes',             sa.Text(),      nullable=True),
        sa.Column('is_active',         sa.Boolean(),   nullable=False, server_default='true'),
        sa.Column('created_at',        sa.DateTime(timezone=True), server_default=sa.text('now()')),
        sa.PrimaryKeyConstraint('id'),
    )
    op.create_index('ix_dev_projects_status',  'development_projects', ['status'])
    op.create_index('ix_dev_projects_entity',  'development_projects', ['entity_type'])


def downgrade() -> None:
    op.drop_table('development_projects')
    op.drop_table('strategic_initiatives')
    op.drop_table('business_plans')
    op.drop_table('org_entities')
    for t in ['developmentprojectstatus','developmentphase','initiativepriority','initiativestatus','businessplansection','entitystage','legalentity']:
        op.execute(f"DROP TYPE IF EXISTS {t}")
