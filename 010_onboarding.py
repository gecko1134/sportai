"""Add tournament tables — tournaments, tournament_teams, tournament_games

Revision ID: 002_tournaments
Revises: 001_initial
Create Date: 2026-04-07

AI Tournament Scheduler — NXS National Complex
"""

from alembic import op
import sqlalchemy as sa
from sqlalchemy.dialects import postgresql

revision = '002_tournaments'
down_revision = '001_initial'
branch_labels = None
depends_on = None


def upgrade() -> None:

    # ── tournaments ───────────────────────────────────────────────────────────
    op.create_table('tournaments',
        sa.Column('id',                  sa.String(),         nullable=False),
        sa.Column('name',                sa.String(255),      nullable=False),
        sa.Column('sport',               sa.String(100),      nullable=False),
        sa.Column('format',              sa.Enum(
            'single_elimination', 'double_elimination',
            'round_robin', 'pool_play_bracket', 'pool_play_only',
            name='tournamentformat'
        ), nullable=False),
        sa.Column('status',              sa.Enum(
            'draft', 'registration_open', 'scheduled',
            'in_progress', 'completed', 'cancelled',
            name='tournamentstatus'
        ), nullable=False, server_default='draft'),
        sa.Column('facility_id',         sa.String(),         nullable=True),
        sa.Column('start_date',          sa.Date(),           nullable=False),
        sa.Column('end_date',            sa.Date(),           nullable=False),
        sa.Column('max_teams',           sa.Integer(),        nullable=False, server_default='16'),
        sa.Column('pool_count',          sa.Integer(),        nullable=True),
        sa.Column('courts_available',    sa.Integer(),        nullable=False, server_default='4'),
        sa.Column('game_duration_mins',  sa.Integer(),        nullable=False, server_default='60'),
        sa.Column('break_mins',          sa.Integer(),        nullable=False, server_default='15'),
        sa.Column('start_hour',          sa.Integer(),        nullable=False, server_default='8'),
        sa.Column('end_hour',            sa.Integer(),        nullable=False, server_default='20'),
        sa.Column('entry_fee',           sa.Numeric(8, 2),    nullable=False, server_default='0'),
        sa.Column('revenue_projected',   sa.Numeric(12, 2),   nullable=True),
        sa.Column('revenue_actual',      sa.Numeric(12, 2),   nullable=True),
        sa.Column('ai_schedule',         postgresql.JSON(astext_type=sa.Text()), nullable=True),
        sa.Column('ai_optimization_notes', sa.Text(),         nullable=True),
        sa.Column('ai_generated_at',     sa.DateTime(timezone=True), nullable=True),
        sa.Column('organizer_name',      sa.String(255),      nullable=True),
        sa.Column('organizer_email',     sa.String(255),      nullable=True),
        sa.Column('notes',               sa.Text(),           nullable=True),
        sa.Column('created_at',          sa.DateTime(timezone=True), server_default=sa.text('now()')),
        sa.ForeignKeyConstraint(['facility_id'], ['facilities.id'], ondelete='SET NULL'),
        sa.PrimaryKeyConstraint('id'),
    )
    op.create_index('ix_tournaments_start_date', 'tournaments', ['start_date'])
    op.create_index('ix_tournaments_status',     'tournaments', ['status'])

    # ── tournament_teams ──────────────────────────────────────────────────────
    op.create_table('tournament_teams',
        sa.Column('id',             sa.String(),     nullable=False),
        sa.Column('tournament_id',  sa.String(),     nullable=False),
        sa.Column('name',           sa.String(255),  nullable=False),
        sa.Column('contact_name',   sa.String(255),  nullable=True),
        sa.Column('contact_email',  sa.String(255),  nullable=True),
        sa.Column('pool_number',    sa.Integer(),    nullable=True),
        sa.Column('seed',           sa.Integer(),    nullable=True),
        sa.Column('wins',           sa.Integer(),    nullable=False, server_default='0'),
        sa.Column('losses',         sa.Integer(),    nullable=False, server_default='0'),
        sa.Column('ties',           sa.Integer(),    nullable=False, server_default='0'),
        sa.Column('points_for',     sa.Integer(),    nullable=False, server_default='0'),
        sa.Column('points_against', sa.Integer(),    nullable=False, server_default='0'),
        sa.Column('eliminated',     sa.Boolean(),    nullable=False, server_default='false'),
        sa.Column('created_at',     sa.DateTime(timezone=True), server_default=sa.text('now()')),
        sa.ForeignKeyConstraint(['tournament_id'], ['tournaments.id'], ondelete='CASCADE'),
        sa.PrimaryKeyConstraint('id'),
    )
    op.create_index('ix_tournament_teams_tid', 'tournament_teams', ['tournament_id'])

    # ── tournament_games ──────────────────────────────────────────────────────
    op.create_table('tournament_games',
        sa.Column('id',               sa.String(),     nullable=False),
        sa.Column('tournament_id',    sa.String(),     nullable=False),
        sa.Column('round_name',       sa.String(100),  nullable=False),
        sa.Column('round_number',     sa.Integer(),    nullable=False),
        sa.Column('game_number',      sa.Integer(),    nullable=False),
        sa.Column('bracket_position', sa.String(50),   nullable=True),
        sa.Column('court_number',     sa.Integer(),    nullable=False),
        sa.Column('team_a_id',        sa.String(),     nullable=True),
        sa.Column('team_b_id',        sa.String(),     nullable=True),
        sa.Column('scheduled_start',  sa.DateTime(timezone=True), nullable=False),
        sa.Column('scheduled_end',    sa.DateTime(timezone=True), nullable=False),
        sa.Column('score_a',          sa.Integer(),    nullable=True),
        sa.Column('score_b',          sa.Integer(),    nullable=True),
        sa.Column('winner_id',        sa.String(),     nullable=True),
        sa.Column('status',           sa.Enum(
            'scheduled', 'in_progress', 'completed', 'cancelled', 'bye',
            name='gamestatus'
        ), nullable=False, server_default='scheduled'),
        sa.Column('notes',            sa.Text(),       nullable=True),
        sa.ForeignKeyConstraint(['tournament_id'], ['tournaments.id'], ondelete='CASCADE'),
        sa.ForeignKeyConstraint(['team_a_id'],     ['tournament_teams.id'], ondelete='SET NULL'),
        sa.ForeignKeyConstraint(['team_b_id'],     ['tournament_teams.id'], ondelete='SET NULL'),
        sa.PrimaryKeyConstraint('id'),
    )
    op.create_index('ix_tournament_games_tid',    'tournament_games', ['tournament_id'])
    op.create_index('ix_tournament_games_court',  'tournament_games', ['court_number'])
    op.create_index('ix_tournament_games_start',  'tournament_games', ['scheduled_start'])


def downgrade() -> None:
    op.drop_table('tournament_games')
    op.drop_table('tournament_teams')
    op.drop_table('tournaments')
    op.execute("DROP TYPE IF EXISTS gamestatus")
    op.execute("DROP TYPE IF EXISTS tournamentstatus")
    op.execute("DROP TYPE IF EXISTS tournamentformat")
