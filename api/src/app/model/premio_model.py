from uuid import uuid4

from sqlalchemy import CheckConstraint, Column, ForeignKey, Integer, Numeric, String, Text

from app.core.database import Base
from app.model.base_model import AuditModel
from app.model.produto_model import ProdutoModel  # noqa: F401


class PremioModel(Base, AuditModel):
    __tablename__ = "premio"
    __table_args__ = (
        CheckConstraint("status IN ('DISPONIVEL', 'VINCULADO', 'UTILIZADO')", name="ck_premio_status"),
        CheckConstraint("quantidade > 0", name="ck_premio_quantidade"),
        CheckConstraint("quantidade_reservada_rifas >= 0 AND quantidade_reservada_rifas <= quantidade", name="ck_premio_reservas"),
    )

    id = Column(String(36), primary_key=True, default=lambda: str(uuid4()))
    id_vendedor = Column(String(3), ForeignKey("usuario.id"), nullable=False, index=True)
    id_produto = Column(String(36), ForeignKey("produto.id"), nullable=False, index=True)
    titulo = Column(String(120), nullable=False)
    descricao = Column(Text, nullable=True)
    valor_estimado = Column(Numeric(12, 2), nullable=True)
    quantidade = Column(Integer, nullable=False, default=1)
    status = Column(String(16), nullable=False, default="DISPONIVEL")
    quantidade_reservada_rifas = Column(Integer, nullable=False, default=0)
