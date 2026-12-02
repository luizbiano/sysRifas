"""Catalogo e estoque de produtos, premios vinculados a produto.

Revision ID: 0004_produtos_premios
Revises: 0003_default_user_roles
"""
from alembic import op
import sqlalchemy as sa

revision = "0004_produtos_premios"
down_revision = "0003_default_user_roles"
branch_labels = None
depends_on = None


def audit_columns():
    return [
        sa.Column("dt_inclusao", sa.DateTime(), nullable=False),
        sa.Column("dt_modificacao", sa.DateTime(), nullable=False),
        sa.Column("usr_inclusao", sa.String(), nullable=False),
        sa.Column("usr_modificacao", sa.String(), nullable=False),
        sa.Column("fl_delete", sa.String(1), nullable=False, server_default="F"),
        sa.Column("dt_delete", sa.DateTime(), nullable=True),
        sa.Column("usr_delete", sa.String(), nullable=True),
    ]


def upgrade():
    op.create_table(
        "produto",
        sa.Column("id", sa.String(36), primary_key=True),
        sa.Column("id_vendedor", sa.String(3), sa.ForeignKey("usuario.id"), nullable=False),
        sa.Column("nome", sa.String(120), nullable=False),
        sa.Column("descricao", sa.Text(), nullable=True),
        sa.Column("categoria", sa.String(80), nullable=True),
        sa.Column("valor_referencia", sa.Numeric(12, 2), nullable=True),
        sa.Column("imagem_url", sa.String(500), nullable=True),
        sa.Column("estoque_total", sa.Integer(), nullable=False, server_default="0"),
        sa.Column("estoque_disponivel", sa.Integer(), nullable=False, server_default="0"),
        *audit_columns(),
        sa.CheckConstraint("estoque_total >= 0", name="ck_produto_estoque_total"),
        sa.CheckConstraint("estoque_disponivel >= 0", name="ck_produto_estoque_disponivel"),
        sa.CheckConstraint("estoque_disponivel <= estoque_total", name="ck_produto_estoque_limite"),
    )
    op.create_index("ix_produto_id_vendedor", "produto", ["id_vendedor"])

    op.create_table(
        "premio",
        sa.Column("id", sa.String(36), primary_key=True),
        sa.Column("id_vendedor", sa.String(3), sa.ForeignKey("usuario.id"), nullable=False),
        sa.Column("id_produto", sa.String(36), sa.ForeignKey("produto.id"), nullable=False),
        sa.Column("titulo", sa.String(120), nullable=False),
        sa.Column("descricao", sa.Text(), nullable=True),
        sa.Column("valor_estimado", sa.Numeric(12, 2), nullable=True),
        sa.Column("quantidade", sa.Integer(), nullable=False, server_default="1"),
        sa.Column("status", sa.String(16), nullable=False, server_default="DISPONIVEL"),
        *audit_columns(),
        sa.CheckConstraint("quantidade > 0", name="ck_premio_quantidade"),
        sa.CheckConstraint("status IN ('DISPONIVEL', 'VINCULADO', 'UTILIZADO')", name="ck_premio_status"),
    )
    op.create_index("ix_premio_id_vendedor", "premio", ["id_vendedor"])
    op.create_index("ix_premio_id_produto", "premio", ["id_produto"])


def downgrade():
    op.drop_index("ix_premio_id_produto", table_name="premio")
    op.drop_index("ix_premio_id_vendedor", table_name="premio")
    op.drop_table("premio")
    op.drop_index("ix_produto_id_vendedor", table_name="produto")
    op.drop_table("produto")
