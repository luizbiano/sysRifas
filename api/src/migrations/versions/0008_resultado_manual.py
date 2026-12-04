"""Resultados manuais/teste com vinculo opcional a extracao.

Revision ID: 0008_resultado_manual
Revises: 0007_resultado_sprint02
"""
from alembic import op
import sqlalchemy as sa

revision = "0008_resultado_manual"
down_revision = "0007_resultado_sprint02"
branch_labels = None
depends_on = None


def upgrade():
    op.create_table(
        "resultado_digitado",
        sa.Column("id", sa.String(36), primary_key=True),
        sa.Column("id_extracao", sa.String(36), sa.ForeignKey("extracao.id"), nullable=True),
        sa.Column("chave_amostra", sa.String(64), nullable=True),
        sa.Column("modalidade", sa.String(4), nullable=False),
        sa.Column("data_referencia", sa.Date(), nullable=False),
        sa.Column("data_extracao", sa.DateTime(), nullable=True),
        sa.Column("linhas_json", sa.Text(), nullable=False),
        sa.Column("origem", sa.String(20), nullable=False, server_default="MANUAL_TESTE"),
        sa.Column("estado", sa.String(20), nullable=False, server_default="TESTE"),
        sa.Column("cadastrado_por", sa.String(3), sa.ForeignKey("usuario.id"), nullable=False),
        sa.Column("dt_inclusao", sa.DateTime(), nullable=False),
        sa.Column("dt_modificacao", sa.DateTime(), nullable=False),
        sa.Column("usr_inclusao", sa.String(), nullable=False),
        sa.Column("usr_modificacao", sa.String(), nullable=False),
        sa.Column("fl_delete", sa.String(1), nullable=False, server_default="F"),
        sa.Column("dt_delete", sa.DateTime()),
        sa.Column("usr_delete", sa.String()),
        sa.UniqueConstraint("id_extracao", name="uq_resultado_digitado_extracao"),
        sa.UniqueConstraint("chave_amostra", name="uq_resultado_digitado_amostra"),
        sa.CheckConstraint("origem IN ('AMOSTRA','MANUAL_TESTE')", name="ck_resultado_origem"),
        sa.CheckConstraint("estado = 'TESTE'", name="ck_resultado_estado"),
    )
    op.create_index("ix_resultado_digitado_id_extracao", "resultado_digitado", ["id_extracao"])


def downgrade():
    op.drop_index("ix_resultado_digitado_id_extracao", table_name="resultado_digitado")
    op.drop_table("resultado_digitado")
