"""Add AI interruption handling fields

Revision ID: 006_add_interruption_fields
Revises: 005_add_question_repetition_fields
Create Date: 2026-02-17 14:30:00.000000

"""
from alembic import op
import sqlalchemy as sa


# revision identifiers, used by Alembic.
revision = '006'
down_revision = '005'
branch_labels = None
depends_on = None


def upgrade():
    # Add AI interruption handling fields to farmers table
    op.add_column('farmers', sa.Column('ai_speaking', sa.Boolean(), nullable=False, server_default=sa.text('FALSE')))
    op.add_column('farmers', sa.Column('interrupted_response', sa.Text(), nullable=True))
    op.add_column('farmers', sa.Column('ai_response_position', sa.Integer(), nullable=False, server_default=sa.text('0')))


def downgrade():
    # Remove AI interruption handling fields
    op.drop_column('farmers', 'ai_response_position')
    op.drop_column('farmers', 'interrupted_response')
    op.drop_column('farmers', 'ai_speaking')
