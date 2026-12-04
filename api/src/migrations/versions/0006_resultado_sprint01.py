"""Sprint 01: catalogo de extracoes e premios por posicao.

Revision ID: 0006_resultado_sprint01
Revises: 0005_rifas_bilhetes
"""
from alembic import op
import sqlalchemy as sa

revision = "0006_resultado_sprint01"
down_revision = "0005_rifas_bilhetes"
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
        "extracao",
        sa.Column("id", sa.String(36), primary_key=True),
        sa.Column("modalidade", sa.String(4), nullable=False),
        sa.Column("data_extracao", sa.DateTime(), nullable=False),
        sa.Column("timezone", sa.String(64), nullable=False, server_default="America/Sao_Paulo"),
        sa.Column("status", sa.String(16), nullable=False, server_default="PROGRAMADA"),
        *audit(),
        sa.UniqueConstraint("modalidade", "data_extracao", name="uq_extracao_modalidade_data"),
        sa.CheckConstraint("modalidade IN ('PPT','PTM','PT','PTV','PTN','COR')", name="ck_extracao_modalidade"),
        sa.CheckConstraint("status IN ('PROGRAMADA','CANCELADA','CONCLUIDA')", name="ck_extracao_status"),
    )
    op.add_column("rifa", sa.Column("id_extracao", sa.String(36), sa.ForeignKey("extracao.id"), nullable=True))
    op.add_column("rifa", sa.Column("quantidade_premiacoes", sa.Integer(), nullable=False, server_default="1"))
    op.create_index("ix_rifa_id_extracao", "rifa", ["id_extracao"])
    op.create_check_constraint("ck_rifa_quantidade_premiacoes", "rifa", "quantidade_premiacoes BETWEEN 1 AND 5")
    op.add_column("premio", sa.Column("quantidade_reservada_rifas", sa.Integer(), nullable=False, server_default="0"))
    op.create_check_constraint("ck_premio_reservas", "premio", "quantidade_reservada_rifas >= 0 AND quantidade_reservada_rifas <= quantidade")
    op.create_table(
        "rifa_premio",
        sa.Column("id", sa.String(36), primary_key=True),
        sa.Column("id_rifa", sa.String(36), sa.ForeignKey("rifa.id"), nullable=False),
        sa.Column("posicao", sa.Integer(), nullable=False),
        sa.Column("id_premio", sa.String(36), sa.ForeignKey("premio.id"), nullable=False),
        sa.Column("quantidade_reservada", sa.Integer(), nullable=False, server_default="0"),
        *audit(),
        sa.UniqueConstraint("id_rifa", "posicao", name="uq_rifa_premio_posicao"),
        sa.CheckConstraint("posicao BETWEEN 1 AND 5", name="ck_rifa_premio_posicao"),
        sa.CheckConstraint("quantidade_reservada IN (0,1)", name="ck_rifa_premio_reserva"),
    )
    op.create_index("ix_rifa_premio_id_rifa", "rifa_premio", ["id_rifa"])
    op.create_index("ix_rifa_premio_id_premio", "rifa_premio", ["id_premio"])
    # Compatibilidade: rifas legadas continuam sem extracao; o premio previamente
    # vinculado passa a ocupar a posicao 1, sem exigir recadastramento.
    op.execute("""
        INSERT INTO rifa_premio
          (id, id_rifa, posicao, id_premio, quantidade_reservada,
           dt_inclusao, dt_modificacao, usr_inclusao, usr_modificacao, fl_delete)
        SELECT r.id, r.id, 1, r.id_premio,
               CASE WHEN r.fl_delete = 'F' AND r.status != 'RASCUNHO' THEN 1 ELSE 0 END,
               r.dt_inclusao, r.dt_modificacao, r.usr_inclusao, r.usr_modificacao, r.fl_delete
        FROM rifa r
    """)
    op.execute("""
        UPDATE premio p SET quantidade_reservada_rifas = COALESCE((
          SELECT COUNT(*) FROM rifa_premio rp
          WHERE rp.id_premio = p.id AND rp.fl_delete = 'F'
            AND rp.quantidade_reservada = 1
        ), 0)
    """)


def downgrade():
    # Nao remover a estrutura sem antes tratar rifas com multiplos premios.
    op.drop_index("ix_rifa_premio_id_premio", table_name="rifa_premio")
    op.drop_index("ix_rifa_premio_id_rifa", table_name="rifa_premio")
    op.drop_table("rifa_premio")
    op.drop_constraint("ck_premio_reservas", "premio", type_="check")
    op.drop_column("premio", "quantidade_reservada_rifas")
    op.drop_constraint("ck_rifa_quantidade_premiacoes", "rifa", type_="check")
    op.drop_index("ix_rifa_id_extracao", table_name="rifa")
    op.drop_column("rifa", "quantidade_premiacoes")
    op.drop_column("rifa", "id_extracao")
    op.drop_table("extracao")
