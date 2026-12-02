"""Allow admin account without fictional birth date.

Revision ID: 0002_admin_bootstrap
Revises: 0001_initial
"""
from alembic import op
import sqlalchemy as sa

revision = "0002_admin_bootstrap"
down_revision = "0001_initial"
branch_labels = None
depends_on = None


def upgrade():
    op.alter_column("usuario", "dt_nascimento",
                    existing_type=sa.Date(), nullable=True)


def downgrade():
    # Backfill is not automatic: admin may legitimately have no birthdate.
    op.alter_column("usuario", "dt_nascimento",
                    existing_type=sa.Date(), nullable=False)
