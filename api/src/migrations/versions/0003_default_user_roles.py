"""Seed reserved seller and buyer roles.

Revision ID: 0003_default_user_roles
Revises: 0002_admin_bootstrap
"""
from datetime import datetime, timezone

from alembic import op
import sqlalchemy as sa

revision = "0003_default_user_roles"
down_revision = "0002_admin_bootstrap"
branch_labels = None
depends_on = None


def upgrade():
    roles = sa.table(
        "perfil",
        sa.column("id", sa.String(3)),
        sa.column("descricao", sa.String(50)),
        sa.column("dt_inclusao", sa.DateTime()),
        sa.column("dt_modificacao", sa.DateTime()),
        sa.column("usr_inclusao", sa.String()),
        sa.column("usr_modificacao", sa.String()),
        sa.column("fl_delete", sa.String(1)),
    )
    now = datetime.now(timezone.utc).replace(tzinfo=None)
    op.bulk_insert(roles, [
        dict(id="002", descricao="Vendedor", dt_inclusao=now, dt_modificacao=now,
             usr_inclusao="System", usr_modificacao="System", fl_delete="F"),
        dict(id="003", descricao="Comprador", dt_inclusao=now, dt_modificacao=now,
             usr_inclusao="System", usr_modificacao="System", fl_delete="F"),
    ])


def downgrade():
    # A remocao falha por FK caso exista usuario vinculado; evita perda de dados.
    op.execute("DELETE FROM perfil WHERE id IN ('002','003')")
