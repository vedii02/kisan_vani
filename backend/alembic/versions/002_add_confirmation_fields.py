"""Add confirmation fields to farmers table

Revision ID: 002
Revises: 001
Create Date: 2024-01-20 12:00:00.000000

"""
from alembic import op
import sqlalchemy as sa


# revision identifiers, used by Alembic.
revision = '002'
down_revision = '001'
branch_labels = None
depends_on = None


def upgrade() -> None:
    # Add boolean columns for confirmation flow
    op.add_column('farmers', sa.Column('confirmation', sa.Boolean(), nullable=False, server_default='0'))
    op.add_column('farmers', sa.Column('waiting_for_confirmation', sa.Boolean(), nullable=False, server_default='0'))


def downgrade() -> None:
    # Remove the added columns
    op.drop_column('farmers', 'waiting_for_confirmation')
    op.drop_column('farmers', 'confirmation')
