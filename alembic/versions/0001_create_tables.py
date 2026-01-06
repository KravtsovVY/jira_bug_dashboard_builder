"""create schemas and core tables

Revision ID: 0001_create_tables
Revises: 
Create Date: 2025-11-21
"""
from alembic import op
import sqlalchemy as sa
from sqlalchemy.dialects import postgresql
from sqlalchemy.dialects.postgresql import ARRAY

# revision identifiers, used by Alembic.
revision = '0001_create_tables'
down_revision = None
branch_labels = None
depends_on = None


def upgrade():
    # create schemas
    op.execute('CREATE SCHEMA IF NOT EXISTS raw')
    op.execute('CREATE SCHEMA IF NOT EXISTS report')
    op.execute('CREATE SCHEMA IF NOT EXISTS technical')

    # raw.jira_issues
    op.create_table(
        'jira_issues',
        sa.Column('id', sa.Integer, primary_key=True),
        sa.Column('jira_key', sa.Text, nullable=True),
        sa.Column('raw_payload', postgresql.JSONB(astext_type=sa.Text()), nullable=True),
        sa.Column('created', sa.DateTime(timezone=True), nullable=True),
        sa.Column('updated', sa.DateTime(timezone=True), nullable=True),
        sa.Column('ingested_at', sa.DateTime(timezone=True), server_default=sa.text('now()')),
        sa.Column('is_closed', sa.Boolean()),
        schema='raw'
    )

    op.create_index('idx_raw_jira_id', 'jira_issues', ['id'], unique=True, schema='raw')
    op.create_index('idx_raw_jira_key', 'jira_issues', ['jira_key'], unique=False, schema='raw')
    op.create_index('idx_raw_updated', 'jira_issues', ['updated'], schema='raw')
    op.create_index('idx_raw_created', 'jira_issues', ['created'], schema='raw')
    op.create_index('idx_is_closed', 'jira_issues', ['is_closed'], schema='raw')

    # report.bugs
    op.create_table(
        'bugs',
        sa.Column('id', sa.Integer, primary_key=True),
        sa.Column('jira_key', sa.Text, nullable=True),
        sa.Column('assignee', sa.Text, nullable=True),
        sa.Column('creator', sa.Text, nullable=True),
        sa.Column('status', sa.Text, nullable=True),
        sa.Column('affected_area', sa.Text, nullable=True),
        sa.Column('priority', sa.Text, nullable=True),
        sa.Column('time_tracking', sa.Text, nullable=True),
        sa.Column('label', ARRAY(sa.Text), nullable=True),
        sa.Column('created_at', sa.DateTime(timezone=True), nullable=True),
        sa.Column('ticket_link', sa.Text, nullable=True),
        sa.Column('sprint', ARRAY(sa.Text), nullable=True),
        sa.Column('qa_performer', sa.Text, nullable=True),
        sa.Column('updated', sa.Text, nullable=True),
        sa.Column('summary', sa.Text, nullable=True),
        schema='report'
    )
    op.create_index('idx_jira_key', 'bugs', ['jira_key'], schema='report')
    op.create_index('idx_affected_area', 'bugs', ['affected_area'], schema='report')
    op.create_index('idx_priority', 'bugs', ['priority'], schema='report')
    op.create_index('idx_status', 'bugs', ['status'], schema='report')

    # technical.sync_state
    op.create_table(
        'sync_state',
        sa.Column('project_key', sa.Text, nullable=False),
        sa.Column('issue_type', sa.Text, nullable=False),
        sa.Column('last_sync_ts', sa.DateTime(timezone=True), nullable=True),
        sa.PrimaryKeyConstraint('project_key', 'issue_type'),
        schema='technical'
    )

def downgrade():
    op.drop_table('sync_state', schema='technical')
    op.drop_table('bugs', schema='report')
    op.drop_table('jira_issues', schema='raw')
    op.execute('DROP SCHEMA IF EXISTS technical CASCADE')
    op.execute('DROP SCHEMA IF EXISTS report CASCADE')
    op.execute('DROP SCHEMA IF EXISTS raw CASCADE')
