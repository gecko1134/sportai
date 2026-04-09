"""Add board of directors tables

Revision ID: 003_board
Revises: 002_tournaments
Create Date: 2026-04-07
"""

from alembic import op
import sqlalchemy as sa

revision     = '003_board'
down_revision = '002_tournaments'
branch_labels = None
depends_on    = None


def upgrade() -> None:

    op.create_table('directors',
        sa.Column('id',         sa.String(),    nullable=False),
        sa.Column('name',       sa.String(255), nullable=False),
        sa.Column('role',       sa.Enum('chair','vice_chair','secretary','treasurer','director','advisory','executive_director', name='directorrole'), nullable=False),
        sa.Column('entity',     sa.Enum('NXS Development LLC','NXS Foundation Inc.','Both Entities', name='entitytype'), nullable=False, server_default='Both Entities'),
        sa.Column('email',      sa.String(255), nullable=True),
        sa.Column('phone',      sa.String(30),  nullable=True),
        sa.Column('bio',        sa.Text(),      nullable=True),
        sa.Column('expertise',  sa.String(500), nullable=True),
        sa.Column('term_start', sa.Date(),      nullable=True),
        sa.Column('term_end',   sa.Date(),      nullable=True),
        sa.Column('is_active',  sa.Boolean(),   nullable=False, server_default='true'),
        sa.Column('created_at', sa.DateTime(timezone=True), server_default=sa.text('now()')),
        sa.PrimaryKeyConstraint('id'),
    )

    op.create_table('committees',
        sa.Column('id',        sa.String(),    nullable=False),
        sa.Column('name',      sa.String(255), nullable=False),
        sa.Column('type',      sa.Enum('executive','finance_audit','development_fundraising','programs_impact','governance_nominations','marketing_communications','facilities_operations','ad_hoc', name='committeetype'), nullable=False),
        sa.Column('entity',    sa.Enum('NXS Development LLC','NXS Foundation Inc.','Both Entities', name='entitytype'), nullable=False, server_default='Both Entities'),
        sa.Column('charter',   sa.Text(),      nullable=True),
        sa.Column('is_active', sa.Boolean(),   nullable=False, server_default='true'),
        sa.Column('created_at', sa.DateTime(timezone=True), server_default=sa.text('now()')),
        sa.PrimaryKeyConstraint('id'),
    )

    op.create_table('committee_memberships',
        sa.Column('id',           sa.String(), nullable=False),
        sa.Column('director_id',  sa.String(), nullable=False),
        sa.Column('committee_id', sa.String(), nullable=False),
        sa.Column('is_chair',     sa.Boolean(), nullable=False, server_default='false'),
        sa.Column('joined_at',    sa.Date(),   nullable=True),
        sa.ForeignKeyConstraint(['director_id'],  ['directors.id'],  ondelete='CASCADE'),
        sa.ForeignKeyConstraint(['committee_id'], ['committees.id'], ondelete='CASCADE'),
        sa.PrimaryKeyConstraint('id'),
    )

    op.create_table('board_meetings',
        sa.Column('id',              sa.String(),    nullable=False),
        sa.Column('title',           sa.String(255), nullable=False),
        sa.Column('entity',          sa.Enum('NXS Development LLC','NXS Foundation Inc.','Both Entities', name='entitytype'), nullable=False),
        sa.Column('committee_id',    sa.String(),    nullable=True),
        sa.Column('meeting_type',    sa.Enum('regular','special','annual','emergency','committee', name='meetingtype'), nullable=False, server_default='regular'),
        sa.Column('status',          sa.Enum('scheduled','in_progress','completed','cancelled', name='meetingstatus'), nullable=False, server_default='scheduled'),
        sa.Column('scheduled_date',  sa.DateTime(timezone=True), nullable=False),
        sa.Column('location',        sa.String(255), nullable=True),
        sa.Column('quorum_met',      sa.Boolean(),   nullable=True),
        sa.Column('attendees_count', sa.Integer(),   nullable=True),
        sa.Column('ai_agenda',       sa.JSON(),      nullable=True),
        sa.Column('ai_minutes',      sa.Text(),      nullable=True),
        sa.Column('ai_briefing',     sa.JSON(),      nullable=True),
        sa.Column('notes',           sa.Text(),      nullable=True),
        sa.Column('created_at',      sa.DateTime(timezone=True), server_default=sa.text('now()')),
        sa.ForeignKeyConstraint(['committee_id'], ['committees.id'], ondelete='SET NULL'),
        sa.PrimaryKeyConstraint('id'),
    )
    op.create_index('ix_board_meetings_date',   'board_meetings', ['scheduled_date'])
    op.create_index('ix_board_meetings_entity', 'board_meetings', ['entity'])

    op.create_table('resolutions',
        sa.Column('id',             sa.String(),    nullable=False),
        sa.Column('meeting_id',     sa.String(),    nullable=True),
        sa.Column('resolution_no',  sa.String(50),  nullable=False),
        sa.Column('title',          sa.String(255), nullable=False),
        sa.Column('body',           sa.Text(),      nullable=False),
        sa.Column('status',         sa.Enum('draft','proposed','passed','failed','tabled','withdrawn', name='resolutionstatus'), nullable=False, server_default='draft'),
        sa.Column('votes_for',      sa.Integer(),   nullable=True),
        sa.Column('votes_against',  sa.Integer(),   nullable=True),
        sa.Column('votes_abstain',  sa.Integer(),   nullable=True),
        sa.Column('effective_date', sa.Date(),      nullable=True),
        sa.Column('notes',          sa.Text(),      nullable=True),
        sa.Column('created_at',     sa.DateTime(timezone=True), server_default=sa.text('now()')),
        sa.ForeignKeyConstraint(['meeting_id'], ['board_meetings.id'], ondelete='SET NULL'),
        sa.PrimaryKeyConstraint('id'),
    )
    op.create_index('ix_resolutions_no',     'resolutions', ['resolution_no'])
    op.create_index('ix_resolutions_status', 'resolutions', ['status'])


def downgrade() -> None:
    op.drop_table('resolutions')
    op.drop_table('board_meetings')
    op.drop_table('committee_memberships')
    op.drop_table('committees')
    op.drop_table('directors')
    for t in ['resolutionstatus','meetingstatus','meetingtype','committeetype','entitytype','directorrole']:
        op.execute(f"DROP TYPE IF EXISTS {t}")
