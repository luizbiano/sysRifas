"""Cortes, reprogramacao e simulacoes da Sprint 02.

Revision ID: 0007_resultado_sprint02
Revises: 0006_resultado_sprint01
"""
from alembic import op
import sqlalchemy as sa

revision = "0007_resultado_sprint02"
down_revision = "0006_resultado_sprint01"
branch_labels = None
depends_on = None


def audit():
    return [
        sa.Column("dt_inclusao", sa.DateTime(), nullable=False),
        sa.Column("dt_modificacao", sa.DateTime(), nullable=False),
        sa.Column("usr_inclusao", sa.String(), nullable=False),
        sa.Column("usr_modificacao", sa.String(), nullable=False),
        sa.Column("fl_delete", sa.String(1), nullable=False, server_default="F"),
        sa.Column("dt_delete", sa.DateTime()),
        sa.Column("usr_delete", sa.String()),
    ]


def upgrade():
    op.add_column("rifa", sa.Column("apuracao_status", sa.String(32), nullable=True))
    op.create_check_constraint(
        "ck_rifa_apuracao_status", "rifa",
        "apuracao_status IS NULL OR apuracao_status IN "
        "('AGUARDANDO_CORTE','AGUARDANDO_RESULTADO','AGUARDANDO_CALENDARIO')"
    )
    # Backfill das Rifas ja publicadas na Sprint 01. Legadas continuam NULL.
    op.execute("""
        UPDATE rifa
        SET apuracao_status = 'AGUARDANDO_CORTE'
        WHERE id_extracao IS NOT NULL AND fl_delete = 'F'
          AND status IN ('ATIVA', 'ENCERRADA')
    """)
    op.create_table(
        "rifa_extracao_historico",
        sa.Column("id", sa.String(36), primary_key=True),
        sa.Column("id_rifa", sa.String(36), sa.ForeignKey("rifa.id"), nullable=False),
        sa.Column("id_extracao_anterior", sa.String(36), sa.ForeignKey("extracao.id"), nullable=False),
        sa.Column("id_extracao_nova", sa.String(36), sa.ForeignKey("extracao.id")),
        sa.Column("instante_corte", sa.DateTime(), nullable=False),
        sa.Column("data_operacao", sa.DateTime(), nullable=False),
        sa.Column("motivo", sa.String(48), nullable=False),
        *audit(),
        sa.UniqueConstraint("id_rifa", "id_extracao_anterior", name="uq_rifa_extracao_evento"),
    )
    op.create_index("ix_rifa_extracao_historico_id_rifa", "rifa_extracao_historico", ["id_rifa"])
    op.create_table(
        "apuracao_simulada",
        sa.Column("id", sa.String(36), primary_key=True),
        sa.Column("id_rifa", sa.String(36), sa.ForeignKey("rifa.id"), nullable=False),
        sa.Column("id_extracao", sa.String(36), sa.ForeignKey("extracao.id"), nullable=False),
        sa.Column("status", sa.String(16), nullable=False, server_default="SIMULADO"),
        sa.Column("milhares_json", sa.Text(), nullable=False),
        sa.Column("simulada_em", sa.DateTime(), nullable=False),
        sa.Column("usuario_responsavel", sa.String(3), sa.ForeignKey("usuario.id"), nullable=False),
        *audit(),
        sa.UniqueConstraint("id_rifa", "id_extracao", name="uq_simulacao_rifa_extracao"),
        sa.CheckConstraint("status = 'SIMULADO'", name="ck_apuracao_simulada_status"),
    )
    op.create_index("ix_apuracao_simulada_id_rifa", "apuracao_simulada", ["id_rifa"])
    op.create_table(
        "apuracao_simulada_posicao",
        sa.Column("id", sa.String(36), primary_key=True),
        sa.Column("id_apuracao", sa.String(36), sa.ForeignKey("apuracao_simulada.id"), nullable=False),
        sa.Column("posicao", sa.Integer(), nullable=False),
        sa.Column("milhar", sa.String(4), nullable=False),
        sa.Column("numero_bilhete", sa.Integer(), nullable=False),
        sa.Column("id_bilhete", sa.String(36), sa.ForeignKey("bilhete.id"), nullable=False),
        sa.Column("id_comprador", sa.String(3), sa.ForeignKey("usuario.id"), nullable=False),
        sa.Column("id_rifa_premio", sa.String(36), sa.ForeignKey("rifa_premio.id"), nullable=False),
        *audit(),
        sa.UniqueConstraint("id_apuracao", "posicao", name="uq_simulacao_posicao"),
        sa.CheckConstraint("posicao BETWEEN 1 AND 5", name="ck_simulacao_posicao"),
    )
    op.create_index("ix_apuracao_simulada_posicao_id_apuracao", "apuracao_simulada_posicao", ["id_apuracao"])


def downgrade():
    op.drop_index("ix_apuracao_simulada_posicao_id_apuracao", table_name="apuracao_simulada_posicao")
    op.drop_table("apuracao_simulada_posicao")
    op.drop_index("ix_apuracao_simulada_id_rifa", table_name="apuracao_simulada")
    op.drop_table("apuracao_simulada")
    op.drop_index("ix_rifa_extracao_historico_id_rifa", table_name="rifa_extracao_historico")
    op.drop_table("rifa_extracao_historico")
    op.drop_constraint("ck_rifa_apuracao_status", "rifa", type_="check")
    op.drop_column("rifa", "apuracao_status")
