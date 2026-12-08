"""Adiciona modalidade FED (Loteria Federal) ao catalogo de extracoes.

Revision ID: 0009_modalidade_federal
Revises: 0008_resultado_manual
"""
from alembic import op
import sqlalchemy as sa

revision = "0009_modalidade_federal"
down_revision = "0008_resultado_manual"
branch_labels = None
depends_on = None


def upgrade():
    op.drop_constraint("ck_extracao_modalidade", "extracao", type_="check")
    op.create_check_constraint(
        "ck_extracao_modalidade", "extracao",
        "modalidade IN ('PPT','PTM','PT','PTV','PTN','COR','FED')",
    )


def downgrade():
    op.execute("DELETE FROM extracao WHERE modalidade = 'FED' AND id NOT IN (SELECT id_extracao FROM rifa WHERE id_extracao IS NOT NULL)")
    op.drop_constraint("ck_extracao_modalidade", "extracao", type_="check")
    op.create_check_constraint(
        "ck_extracao_modalidade", "extracao",
        "modalidade IN ('PPT','PTM','PT','PTV','PTN','COR')",
    )
