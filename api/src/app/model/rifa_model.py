from uuid import uuid4

from sqlalchemy import CheckConstraint, Column, DateTime, ForeignKey, Integer, Numeric, String, Text, UniqueConstraint

from app.core.database import Base
from app.model.base_model import AuditModel
from app.model.premio_model import PremioModel  # noqa: F401


class RifaModel(Base, AuditModel):
    __tablename__ = "rifa"
    __table_args__ = (
        CheckConstraint("quantidade_bilhetes > 0", name="ck_rifa_quantidade"),
        CheckConstraint("valor_bilhete > 0", name="ck_rifa_valor"),
        CheckConstraint("reserva_minutos > 0", name="ck_rifa_reserva_minutos"),
        CheckConstraint("quantidade_premiacoes BETWEEN 1 AND 5", name="ck_rifa_quantidade_premiacoes"),
        CheckConstraint("apuracao_status IS NULL OR apuracao_status IN (\'AGUARDANDO_CORTE\',\'AGUARDANDO_RESULTADO\',\'AGUARDANDO_CALENDARIO\')", name="ck_rifa_apuracao_status"),
        CheckConstraint("status IN ('RASCUNHO','ATIVA','ENCERRADA','FINALIZADA')", name="ck_rifa_status"),
    )

    id = Column(String(36), primary_key=True, default=lambda: str(uuid4()))
    codigo = Column(String(24), nullable=False, unique=True)
    id_vendedor = Column(String(3), ForeignKey("usuario.id"), nullable=False, index=True)
    id_premio = Column(String(36), ForeignKey("premio.id"), nullable=False, index=True)
    titulo = Column(String(120), nullable=False)
    descricao = Column(Text, nullable=True)
    quantidade_bilhetes = Column(Integer, nullable=False)
    valor_bilhete = Column(Numeric(12, 2), nullable=False)
    status = Column(String(20), nullable=False, default="RASCUNHO")
    data_inicio = Column(DateTime, nullable=True)
    data_encerramento = Column(DateTime, nullable=True)
    data_publicacao = Column(DateTime, nullable=True)
    primeira_venda_em = Column(DateTime, nullable=True)
    reserva_minutos = Column(Integer, nullable=False, default=15)
    id_extracao = Column(String(36), ForeignKey('extracao.id'), nullable=True, index=True)
    quantidade_premiacoes = Column(Integer, nullable=False, default=1)
    apuracao_status = Column(String(32), nullable=True)


class ReservaModel(Base, AuditModel):
    __tablename__ = "reserva"
    __table_args__ = (
        CheckConstraint("status IN ('ATIVA','EXPIRADA','CANCELADA','CONFIRMADA')", name="ck_reserva_status"),
    )

    id = Column(String(36), primary_key=True, default=lambda: str(uuid4()))
    id_rifa = Column(String(36), ForeignKey("rifa.id"), nullable=False, index=True)
    id_comprador = Column(String(3), ForeignKey("usuario.id"), nullable=False, index=True)
    status = Column(String(16), nullable=False, default="ATIVA")
    criado_em = Column(DateTime, nullable=False)
    expira_em = Column(DateTime, nullable=False)
    numeros_json = Column(Text, nullable=False, default="[]")


class BilheteModel(Base, AuditModel):
    __tablename__ = "bilhete"
    __table_args__ = (
        UniqueConstraint("id_rifa", "numero", name="uq_bilhete_rifa_numero"),
        CheckConstraint("numero > 0", name="ck_bilhete_numero"),
        CheckConstraint("status IN ('DISPONIVEL','RESERVADO','VENDIDO')", name="ck_bilhete_status"),
    )

    id = Column(String(36), primary_key=True, default=lambda: str(uuid4()))
    id_rifa = Column(String(36), ForeignKey("rifa.id"), nullable=False, index=True)
    numero = Column(Integer, nullable=False)
    status = Column(String(16), nullable=False, default="DISPONIVEL")
    id_comprador = Column(String(3), ForeignKey("usuario.id"), nullable=True, index=True)
    id_reserva = Column(String(36), ForeignKey("reserva.id"), nullable=True, index=True)
    reservado_em = Column(DateTime, nullable=True)
    reserva_expira_em = Column(DateTime, nullable=True)
    vendido_em = Column(DateTime, nullable=True)
    venda_origem = Column(String(16), nullable=True)
    id_vendedor_confirmacao = Column(String(3), ForeignKey("usuario.id"), nullable=True)


class RifaProrrogacaoModel(Base, AuditModel):
    __tablename__ = "rifa_prorrogacao"

    id = Column(String(36), primary_key=True, default=lambda: str(uuid4()))
    id_rifa = Column(String(36), ForeignKey("rifa.id"), nullable=False, index=True)
    data_encerramento_anterior = Column(DateTime, nullable=False)
    data_encerramento_nova = Column(DateTime, nullable=False)
    usuario_responsavel = Column(String(3), ForeignKey("usuario.id"), nullable=False)
    data_operacao = Column(DateTime, nullable=False)
    motivo = Column(Text, nullable=True)
