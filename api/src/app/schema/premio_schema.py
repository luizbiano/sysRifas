from datetime import datetime
from decimal import Decimal

from pydantic import BaseModel, ConfigDict, Field


class PremioCreate(BaseModel):
    model_config = ConfigDict(extra="forbid")
    id_vendedor: str | None = Field(default=None, min_length=3, max_length=3)
    id_produto: str = Field(min_length=36, max_length=36)
    titulo: str = Field(min_length=2, max_length=120)
    descricao: str | None = None
    valor_estimado: Decimal | None = Field(default=None, ge=0, max_digits=12, decimal_places=2)
    quantidade: int = Field(default=1, gt=0)


class PremioUpdate(BaseModel):
    model_config = ConfigDict(extra="forbid")
    titulo: str | None = Field(default=None, min_length=2, max_length=120)
    descricao: str | None = None
    valor_estimado: Decimal | None = Field(default=None, ge=0, max_digits=12, decimal_places=2)


class PremioResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: str
    id_vendedor: str
    id_produto: str
    titulo: str
    descricao: str | None
    valor_estimado: Decimal | None
    quantidade: int
    quantidade_reservada_rifas: int = 0
    status: str
    dt_inclusao: datetime
    usr_inclusao: str
    dt_modificacao: datetime
    usr_modificacao: str
