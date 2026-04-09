"""Add court_surfaces and surface_blocks tables

Revision ID: 004_court_surfaces
Revises: 003_board
Create Date: 2026-04-07
"""

from alembic import op
import sqlalchemy as sa

revision     = '004_court_surfaces'
down_revision = '003_board'
branch_labels = None
depends_on    = None


def upgrade() -> None:

    op.create_table('court_surfaces',
        sa.Column('id',               sa.String(),      nullable=False),
        sa.Column('facility_id',      sa.String(),      nullable=False),
        sa.Column('name',             sa.String(100),   nullable=False),
        sa.Column('display_order',    sa.Integer(),     nullable=False, server_default='0'),
        sa.Column('surface_type',     sa.Enum(
            'artificial_turf','hardcourt','outdoor_grass','outdoor_turf',
            'ice','cushion_court','multi_sport', name='surfacetype'
        ), nullable=False),
        sa.Column('status',           sa.Enum(
            'open','maintenance','reserved','closed','weather_hold',
            name='surfacestatus'
        ), nullable=False, server_default='open'),
        sa.Column('sqft',             sa.Integer(),     nullable=True),
        sa.Column('dimensions',       sa.String(100),   nullable=True),
        sa.Column('compatible_sports',sa.String(500),   nullable=True),
        sa.Column('concurrent_capacity', sa.Integer(),  nullable=False, server_default='1'),
        sa.Column('hourly_rate_override', sa.Numeric(8, 2), nullable=True),
        sa.Column('last_maintenance', sa.Date(),        nullable=True),
        sa.Column('maintenance_interval_days', sa.Integer(), nullable=False, server_default='30'),
        sa.Column('notes',            sa.Text(),        nullable=True),
        sa.Column('is_active',        sa.Boolean(),     nullable=False, server_default='true'),
        sa.Column('created_at',       sa.DateTime(timezone=True), server_default=sa.text('now()')),
        sa.ForeignKeyConstraint(['facility_id'], ['facilities.id'], ondelete='CASCADE'),
        sa.PrimaryKeyConstraint('id'),
    )
    op.create_index('ix_court_surfaces_facility', 'court_surfaces', ['facility_id'])
    op.create_index('ix_court_surfaces_status',   'court_surfaces', ['status'])

    op.create_table('surface_blocks',
        sa.Column('id',            sa.String(),      nullable=False),
        sa.Column('surface_id',    sa.String(),      nullable=False),
        sa.Column('block_type',    sa.Enum(
            'maintenance','private_rent','tournament','league','camp','weather','other',
            name='blocktype'
        ), nullable=False),
        sa.Column('title',         sa.String(255),   nullable=False),
        sa.Column('start_dt',      sa.DateTime(timezone=True), nullable=False),
        sa.Column('end_dt',        sa.DateTime(timezone=True), nullable=False),
        sa.Column('block_revenue', sa.Numeric(10, 2), nullable=True),
        sa.Column('notes',         sa.Text(),        nullable=True),
        sa.Column('created_by',    sa.String(255),   nullable=True),
        sa.Column('created_at',    sa.DateTime(timezone=True), server_default=sa.text('now()')),
        sa.ForeignKeyConstraint(['surface_id'], ['court_surfaces.id'], ondelete='CASCADE'),
        sa.PrimaryKeyConstraint('id'),
    )
    op.create_index('ix_surface_blocks_surface',  'surface_blocks', ['surface_id'])
    op.create_index('ix_surface_blocks_start',    'surface_blocks', ['start_dt'])


def downgrade() -> None:
    op.drop_table('surface_blocks')
    op.drop_table('court_surfaces')
    op.execute("DROP TYPE IF EXISTS blocktype")
    op.execute("DROP TYPE IF EXISTS surfacestatus")
    op.execute("DROP TYPE IF EXISTS surfacetype")
