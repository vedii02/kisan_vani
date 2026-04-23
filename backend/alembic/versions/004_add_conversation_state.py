"""Add conversation_state column to farmers table

Revision ID: 004
Revises: 003
Create Date: 2026-02-13 00:00:00.000000

"""
from alembic import op
import sqlalchemy as sa


# revision identifiers, used by Alembic.
revision = '004'
down_revision = '003'
branch_labels = None
depends_on = None


def upgrade() -> None:
    # Add conversation_state column to farmers table
    op.add_column('farmers', sa.Column('conversation_state', sa.String(50), nullable=False, server_default='asking_questions'))


def downgrade() -> None:
    # Remove conversation_state column
    op.drop_column('farmers', 'conversation_state')
