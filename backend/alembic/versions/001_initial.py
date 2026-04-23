"""Create initial tables"""

from alembic import op
import sqlalchemy as sa


revision = "001"
down_revision = None
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.create_table(
        "farmers",
        sa.Column("id", sa.Integer(), nullable=False),
        sa.Column("phone_number", sa.String(20), unique=True, nullable=False),
        sa.Column("name", sa.String(255), nullable=True),
        sa.Column("village", sa.String(255), nullable=True),
        sa.Column("district", sa.String(255), nullable=True),
        sa.Column("state", sa.String(255), nullable=True),
        sa.Column("land_in_acres", sa.String(100), nullable=True),
        sa.Column("crop_type", sa.String(255), nullable=True),
        sa.Column("problem", sa.String(255), nullable=True),
        sa.Column("confirmation", sa.String(255), nullable=True),
        sa.Column("created_at", sa.DateTime(), nullable=False),
        sa.Column("updated_at", sa.DateTime(), nullable=False),
        sa.PrimaryKeyConstraint("id"),
        sa.Index("ix_farmers_id", "id"),
        sa.Index("ix_farmers_phone_number", "phone_number"),
    )

    op.create_table(
        "call_history",
        sa.Column("id", sa.Integer(), nullable=False),
        sa.Column("farmer_id", sa.Integer(), nullable=False),
        sa.Column("call_sid", sa.String(255), unique=True, nullable=False),
        sa.Column("date", sa.DateTime(), nullable=False),
        sa.Column("started_at", sa.DateTime(), nullable=False),
        sa.Column("ended_at", sa.DateTime(), nullable=True),
        sa.ForeignKeyConstraint(["farmer_id"], ["farmers.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("id"),
        sa.Index("ix_call_history_id", "id"),
        sa.Index("ix_call_history_farmer_id", "farmer_id"),
        sa.Index("ix_call_history_call_sid", "call_sid"),
    )

    op.create_table(
        "chat_history",
        sa.Column("id", sa.Integer(), nullable=False),
        sa.Column("farmer_id", sa.Integer(), nullable=False),
        sa.Column("call_id", sa.Integer(), nullable=True),
        sa.Column("call_sid", sa.String(255), nullable=False),
        sa.Column("sender", sa.String(50), nullable=False),
        sa.Column("message_text", sa.String(2000), nullable=False),
        sa.Column("message_type", sa.String(50), nullable=False),
        sa.Column("timestamp", sa.DateTime(), nullable=False),
        sa.ForeignKeyConstraint(["farmer_id"], ["farmers.id"], ondelete="CASCADE"),
        sa.ForeignKeyConstraint(["call_id"], ["call_history.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("id"),
        sa.Index("ix_chat_history_id", "id"),
        sa.Index("ix_chat_history_farmer_id", "farmer_id"),
        sa.Index("ix_chat_history_call_sid", "call_sid"),
    )


def downgrade() -> None:
    op.drop_table("chat_history")
    op.drop_table("call_history")
    op.drop_table("farmers")
