from datetime import datetime
from decimal import Decimal

from pydantic import BaseModel, ConfigDict, Field


class ProdutoCreate(BaseModel):
    model_config = ConfigDict(extra="forbid")
    id_vendedor: str | None = Field(default=None, min_length=3, max_length=3)
    nome: str = Field(min_length=2, max_length=120)
    descricao: str | None = None
    categoria: str | None = Field(default=None, max_length=80)
    valor_referencia: Decimal | None = Field(default=None, ge=0, max_digits=12, decimal_places=2)
    imagem_url: str | None = Field(default=None, max_length=500)
    estoque_inicial: int = Field(default=0, ge=0)


class ProdutoUpdate(BaseModel):
    model_config = ConfigDict(extra="forbid")
    nome: str | None = Field(default=None, min_length=2, max_length=120)
    descricao: str | None = None
    categoria: str | None = Field(default=None, max_length=80)
    valor_referencia: Decimal | None = Field(default=None, ge=0, max_digits=12, decimal_places=2)
    imagem_url: str | None = Field(default=None, max_length=500)


class ProdutoEstoqueEntrada(BaseModel):
    model_config = ConfigDict(extra="forbid")
    quantidade: int = Field(gt=0)


class ProdutoResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: str
    id_vendedor: str
    nome: str
    descricao: str | None
    categoria: str | None
    valor_referencia: Decimal | None
    imagem_url: str | None
    estoque_total: int
    estoque_disponivel: int
    dt_inclusao: datetime
    usr_inclusao: str
    dt_modificacao: datetime
    usr_modificacao: str
