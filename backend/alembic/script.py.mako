"""Generic Alembic migration template"""

from alembic import op
import sqlalchemy as sa


# revision identifiers
revision = "${rev_id}"
down_revision = "${down_revision}"
branch_labels = ${branch_labels}
depends_on = ${depends_on}


def upgrade() -> None:
    ${upgrades}


def downgrade() -> None:
    ${downgrades}
