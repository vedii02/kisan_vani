"""Add confirmation flow columns to farmers table

Revision ID: 003
Revises: 002
Create Date: 2026-02-04 00:00:00.000000

"""
from alembic import op
import sqlalchemy as sa


# revision identifiers, used by Alembic.
revision = '003'
down_revision = '002'
branch_labels = None
depends_on = None


def upgrade() -> None:
    # Add new columns to farmers table
    op.add_column('farmers', sa.Column('current_question_id', sa.Integer(), nullable=False, server_default='0'))
    op.add_column('farmers', sa.Column('rag_answer', sa.Text(), nullable=True))


def downgrade() -> None:
    # Remove columns
    op.drop_column('farmers', 'rag_answer')
    op.drop_column('farmers', 'current_question_id')
