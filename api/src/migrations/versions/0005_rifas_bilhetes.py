"""Rifas, bilhetes, reservas e historico de prorrogacao.

Revision ID: 0005_rifas_bilhetes
Revises: 0004_produtos_premios
"""
from alembic import op
import sqlalchemy as sa

revision = "0005_rifas_bilhetes"
down_revision = "0004_produtos_premios"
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
    op.create_table(
        "rifa",
        sa.Column("id", sa.String(36), primary_key=True),
        sa.Column("codigo", sa.String(24), nullable=False, unique=True),
        sa.Column("id_vendedor", sa.String(3), sa.ForeignKey("usuario.id"), nullable=False),
        sa.Column("id_premio", sa.String(36), sa.ForeignKey("premio.id"), nullable=False),
        sa.Column("titulo", sa.String(120), nullable=False),
        sa.Column("descricao", sa.Text()),
        sa.Column("quantidade_bilhetes", sa.Integer(), nullable=False),
        sa.Column("valor_bilhete", sa.Numeric(12, 2), nullable=False),
        sa.Column("status", sa.String(20), nullable=False, server_default="RASCUNHO"),
        sa.Column("data_inicio", sa.DateTime()),
        sa.Column("data_encerramento", sa.DateTime()),
        sa.Column("data_publicacao", sa.DateTime()),
        sa.Column("primeira_venda_em", sa.DateTime()),
        sa.Column("reserva_minutos", sa.Integer(), nullable=False, server_default="15"),
        *audit(),
        sa.CheckConstraint("quantidade_bilhetes > 0", name="ck_rifa_quantidade"),
        sa.CheckConstraint("valor_bilhete > 0", name="ck_rifa_valor"),
        sa.CheckConstraint("reserva_minutos > 0", name="ck_rifa_reserva_minutos"),
        sa.CheckConstraint("status IN ('RASCUNHO','ATIVA','ENCERRADA','FINALIZADA')", name="ck_rifa_status"),
    )
    op.create_index("ix_rifa_id_vendedor", "rifa", ["id_vendedor"])
    op.create_index("ix_rifa_id_premio", "rifa", ["id_premio"])
    op.create_table(
        "reserva",
        sa.Column("id", sa.String(36), primary_key=True),
        sa.Column("id_rifa", sa.String(36), sa.ForeignKey("rifa.id"), nullable=False),
        sa.Column("id_comprador", sa.String(3), sa.ForeignKey("usuario.id"), nullable=False),
        sa.Column("status", sa.String(16), nullable=False, server_default="ATIVA"),
        sa.Column("criado_em", sa.DateTime(), nullable=False),
        sa.Column("expira_em", sa.DateTime(), nullable=False),
        sa.Column("numeros_json", sa.Text(), nullable=False, server_default="[]"),
        *audit(),
        sa.CheckConstraint("status IN ('ATIVA','EXPIRADA','CANCELADA','CONFIRMADA')", name="ck_reserva_status"),
    )
    op.create_index("ix_reserva_id_rifa", "reserva", ["id_rifa"])
    op.create_index("ix_reserva_id_comprador", "reserva", ["id_comprador"])
    op.create_table(
        "bilhete",
        sa.Column("id", sa.String(36), primary_key=True),
        sa.Column("id_rifa", sa.String(36), sa.ForeignKey("rifa.id"), nullable=False),
        sa.Column("numero", sa.Integer(), nullable=False),
        sa.Column("status", sa.String(16), nullable=False, server_default="DISPONIVEL"),
        sa.Column("id_comprador", sa.String(3), sa.ForeignKey("usuario.id")),
        sa.Column("id_reserva", sa.String(36), sa.ForeignKey("reserva.id")),
        sa.Column("reservado_em", sa.DateTime()),
        sa.Column("reserva_expira_em", sa.DateTime()),
        sa.Column("vendido_em", sa.DateTime()),
        sa.Column("venda_origem", sa.String(16)),
        sa.Column("id_vendedor_confirmacao", sa.String(3), sa.ForeignKey("usuario.id")),
        *audit(),
        sa.UniqueConstraint("id_rifa", "numero", name="uq_bilhete_rifa_numero"),
        sa.CheckConstraint("numero > 0", name="ck_bilhete_numero"),
        sa.CheckConstraint("status IN ('DISPONIVEL','RESERVADO','VENDIDO')", name="ck_bilhete_status"),
    )
    op.create_index("ix_bilhete_id_rifa", "bilhete", ["id_rifa"])
    op.create_index("ix_bilhete_id_comprador", "bilhete", ["id_comprador"])
    op.create_index("ix_bilhete_id_reserva", "bilhete", ["id_reserva"])
    op.create_index("ix_bilhete_rifa_status", "bilhete", ["id_rifa", "status"])
    op.create_table(
        "rifa_prorrogacao",
        sa.Column("id", sa.String(36), primary_key=True),
        sa.Column("id_rifa", sa.String(36), sa.ForeignKey("rifa.id"), nullable=False),
        sa.Column("data_encerramento_anterior", sa.DateTime(), nullable=False),
        sa.Column("data_encerramento_nova", sa.DateTime(), nullable=False),
        sa.Column("usuario_responsavel", sa.String(3), sa.ForeignKey("usuario.id"), nullable=False),
        sa.Column("data_operacao", sa.DateTime(), nullable=False),
        sa.Column("motivo", sa.Text()),
        *audit(),
    )
    op.create_index("ix_rifa_prorrogacao_id_rifa", "rifa_prorrogacao", ["id_rifa"])


def downgrade():
    op.drop_index("ix_rifa_prorrogacao_id_rifa", table_name="rifa_prorrogacao")
    op.drop_table("rifa_prorrogacao")
    op.drop_index("ix_bilhete_rifa_status", table_name="bilhete")
    op.drop_index("ix_bilhete_id_reserva", table_name="bilhete")
    op.drop_index("ix_bilhete_id_comprador", table_name="bilhete")
    op.drop_index("ix_bilhete_id_rifa", table_name="bilhete")
    op.drop_table("bilhete")
    op.drop_index("ix_reserva_id_comprador", table_name="reserva")
    op.drop_index("ix_reserva_id_rifa", table_name="reserva")
    op.drop_table("reserva")
    op.drop_index("ix_rifa_id_premio", table_name="rifa")
    op.drop_index("ix_rifa_id_vendedor", table_name="rifa")
    op.drop_table("rifa")
