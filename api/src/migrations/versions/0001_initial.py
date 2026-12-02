"""Baseline: Perfil e Usuario com auditoria, para banco novo.

Revision ID: 0001_initial
Revises:
"""
from alembic import op
import sqlalchemy as sa

revision = "0001_initial"
down_revision = None
branch_labels = None
depends_on = None


def audit_columns():
    return [
        sa.Column("dt_inclusao", sa.DateTime(), nullable=False),
        sa.Column("dt_modificacao", sa.DateTime(), nullable=False),
        sa.Column("usr_inclusao", sa.String(), nullable=False),
        sa.Column("usr_modificacao", sa.String(), nullable=False),
        sa.Column("fl_delete", sa.String(length=1), nullable=False, server_default="F"),
        sa.Column("dt_delete", sa.DateTime(), nullable=True),
        sa.Column("usr_delete", sa.String(), nullable=True),
    ]


def upgrade():
    op.create_table("perfil",
        sa.Column("id", sa.String(length=3), primary_key=True),
        sa.Column("descricao", sa.String(length=50), nullable=False),
        *audit_columns(),
    )
    op.create_table("usuario",
        sa.Column("id", sa.String(length=3), primary_key=True),
        sa.Column("nome", sa.String(length=100), nullable=False),
        sa.Column("dt_nascimento", sa.Date(), nullable=False),
        sa.Column("email", sa.String(length=100), nullable=False),
        sa.Column("telefone", sa.String(length=20), nullable=False),
        sa.Column("senha", sa.String(length=256), nullable=False),
        sa.Column("alterar_senha", sa.String(length=1), nullable=False),
        sa.Column("id_perfil", sa.String(length=3), sa.ForeignKey("perfil.id"), nullable=False),
        *audit_columns(),
        sa.UniqueConstraint("email", name="usuario_email_key"),
    )


def downgrade():
    op.drop_table("usuario")
    op.drop_table("perfil")
