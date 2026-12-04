"""Sprint 02: historico imutavel de reprogramacao e simulacao de apuracao."""
from uuid import uuid4
from sqlalchemy import CheckConstraint, Column, DateTime, ForeignKey, Integer, String, Text, UniqueConstraint
from app.core.database import Base
from app.model.base_model import AuditModel
from app.model.resultado_model import ExtracaoModel, RifaPremioModel  # noqa: F401


class RifaExtracaoHistoricoModel(Base, AuditModel):
    __tablename__ = "rifa_extracao_historico"
    __table_args__ = (
        UniqueConstraint("id_rifa", "id_extracao_anterior", name="uq_rifa_extracao_evento"),
    )
    id = Column(String(36), primary_key=True, default=lambda: str(uuid4()))
    id_rifa = Column(String(36), ForeignKey("rifa.id"), nullable=False, index=True)
    id_extracao_anterior = Column(String(36), ForeignKey("extracao.id"), nullable=False)
    id_extracao_nova = Column(String(36), ForeignKey("extracao.id"), nullable=True)
    instante_corte = Column(DateTime, nullable=False)
    data_operacao = Column(DateTime, nullable=False)
    motivo = Column(String(48), nullable=False)


class ApuracaoSimuladaModel(Base, AuditModel):
    __tablename__ = "apuracao_simulada"
    __table_args__ = (
        UniqueConstraint("id_rifa", "id_extracao", name="uq_simulacao_rifa_extracao"),
        CheckConstraint("status = 'SIMULADO'", name="ck_apuracao_simulada_status"),
    )
    id = Column(String(36), primary_key=True, default=lambda: str(uuid4()))
    id_rifa = Column(String(36), ForeignKey("rifa.id"), nullable=False, index=True)
    id_extracao = Column(String(36), ForeignKey("extracao.id"), nullable=False)
    status = Column(String(16), nullable=False, default="SIMULADO")
    milhares_json = Column(Text, nullable=False)
    simulada_em = Column(DateTime, nullable=False)
    usuario_responsavel = Column(String(3), ForeignKey("usuario.id"), nullable=False)


class ApuracaoSimuladaPosicaoModel(Base, AuditModel):
    __tablename__ = "apuracao_simulada_posicao"
    __table_args__ = (
        UniqueConstraint("id_apuracao", "posicao", name="uq_simulacao_posicao"),
        CheckConstraint("posicao BETWEEN 1 AND 5", name="ck_simulacao_posicao"),
    )
    id = Column(String(36), primary_key=True, default=lambda: str(uuid4()))
    id_apuracao = Column(String(36), ForeignKey("apuracao_simulada.id"), nullable=False, index=True)
    posicao = Column(Integer, nullable=False)
    milhar = Column(String(4), nullable=False)
    numero_bilhete = Column(Integer, nullable=False)
    id_bilhete = Column(String(36), ForeignKey("bilhete.id"), nullable=False)
    id_comprador = Column(String(3), ForeignKey("usuario.id"), nullable=False)
    id_rifa_premio = Column(String(36), ForeignKey("rifa_premio.id"), nullable=False)
