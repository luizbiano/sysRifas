from uuid import uuid4

from sqlalchemy import Column, ForeignKey, Numeric, String, Text

from app.core.database import Base
from app.model.base_model import AuditModel
from app.model.usuario_model import UsuarioModel  # noqa: F401


class ProdutoModel(Base, AuditModel):
    __tablename__ = "produto"

    id = Column(String(36), primary_key=True, default=lambda: str(uuid4()))
    id_vendedor = Column(String(3), ForeignKey("usuario.id"), nullable=False, index=True)
    nome = Column(String(120), nullable=False)
    descricao = Column(Text, nullable=True)
    categoria = Column(String(80), nullable=True)
    valor_referencia = Column(Numeric(12, 2), nullable=True)
    imagem_url = Column(String(500), nullable=True)
