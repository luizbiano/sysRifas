"""Catalogo de extracoes e premios por posicao (Sprint 01)."""
from uuid import uuid4

from sqlalchemy import CheckConstraint, Column, DateTime, ForeignKey, Integer, String, UniqueConstraint
from app.core.database import Base
from app.model.base_model import AuditModel
from app.model.rifa_model import RifaModel  # noqa: F401


class ExtracaoModel(Base, AuditModel):
    __tablename__ = "extracao"
    __table_args__ = (
        UniqueConstraint("modalidade", "data_extracao", name="uq_extracao_modalidade_data"),
        CheckConstraint("modalidade IN ('PPT','PTM','PT','PTV','PTN','COR','FED')", name="ck_extracao_modalidade"),
        CheckConstraint("status IN ('PROGRAMADA','CANCELADA','CONCLUIDA')", name="ck_extracao_status"),
    )
    id = Column(String(36), primary_key=True, default=lambda: str(uuid4()))
    modalidade = Column(String(4), nullable=False)
    data_extracao = Column(DateTime, nullable=False)  # horario UTC, naive, pronto para comparacao
    timezone = Column(String(64), nullable=False, default="America/Sao_Paulo")
    status = Column(String(16), nullable=False, default="PROGRAMADA")


class RifaPremioModel(Base, AuditModel):
    __tablename__ = "rifa_premio"
    __table_args__ = (
        UniqueConstraint("id_rifa", "posicao", name="uq_rifa_premio_posicao"),
        CheckConstraint("posicao BETWEEN 1 AND 5", name="ck_rifa_premio_posicao"),
        CheckConstraint("quantidade_reservada IN (0,1)", name="ck_rifa_premio_reserva"),
    )
    id = Column(String(36), primary_key=True, default=lambda: str(uuid4()))
    id_rifa = Column(String(36), ForeignKey("rifa.id"), nullable=False, index=True)
    posicao = Column(Integer, nullable=False)
    id_premio = Column(String(36), ForeignKey("premio.id"), nullable=False, index=True)
    quantidade_reservada = Column(Integer, nullable=False, default=0)
