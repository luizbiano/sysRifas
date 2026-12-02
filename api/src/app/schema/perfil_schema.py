from datetime import datetime
from pydantic import BaseModel, ConfigDict, Field


class PerfilCreate(BaseModel):
    descricao: str = Field(min_length=2, max_length=50)


class PerfilResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: str
    descricao: str
    dt_inclusao: datetime
    usr_inclusao: str
    dt_modificacao: datetime
    usr_modificacao: str


class PerfilUpdateSchema(BaseModel):
    descricao: str | None = Field(default=None, min_length=2, max_length=50)
