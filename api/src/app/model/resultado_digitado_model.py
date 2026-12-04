"""Resultados de teste digitados pelo Admin; sem efeito de apuracao oficial."""
from uuid import uuid4
from sqlalchemy import Column, Date, DateTime, ForeignKey, String, Text, UniqueConstraint
from app.core.database import Base
from app.model.base_model import AuditModel
from app.model.resultado_model import ExtracaoModel  # noqa: F401


class ResultadoDigitadoModel(Base, AuditModel):
    __tablename__ = "resultado_digitado"
    __table_args__ = (
        UniqueConstraint("id_extracao", name="uq_resultado_digitado_extracao"),
        UniqueConstraint("chave_amostra", name="uq_resultado_digitado_amostra"),
    )
    id = Column(String(36), primary_key=True, default=lambda: str(uuid4()))
    id_extracao = Column(String(36), ForeignKey("extracao.id"), nullable=True, index=True)
    chave_amostra = Column(String(64), nullable=True)
    modalidade = Column(String(4), nullable=False)
    data_referencia = Column(Date, nullable=False)
    data_extracao = Column(DateTime, nullable=True)
    linhas_json = Column(Text, nullable=False)
    origem = Column(String(20), nullable=False, default="MANUAL_TESTE")
    estado = Column(String(20), nullable=False, default="TESTE")
    cadastrado_por = Column(String(3), ForeignKey("usuario.id"), nullable=False)
