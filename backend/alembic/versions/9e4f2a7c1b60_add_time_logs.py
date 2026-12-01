"""add time logs

Revision ID: 9e4f2a7c1b60
Revises: 6d9ccdaa6bc7
Create Date: 2026-11-25 11:15:00.000000
"""

from alembic import op
import sqlalchemy as sa


revision = '9e4f2a7c1b60'
down_revision = '6d9ccdaa6bc7'
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.create_table(
        'wb_time_logs',
        sa.Column('log_date', sa.Date(), nullable=False),
        sa.Column('category', sa.String(length=20), nullable=False),
        sa.Column('hours', sa.Float(), nullable=False),
        sa.Column('note', sa.String(length=200), nullable=False),
        sa.Column('id', sa.Integer(), autoincrement=True, nullable=False),
        sa.Column('created_at', sa.DateTime(), nullable=False),
        sa.Column('updated_at', sa.DateTime(), nullable=False),
        sa.PrimaryKeyConstraint('id'),
    )


def downgrade() -> None:
    op.drop_table('wb_time_logs')
