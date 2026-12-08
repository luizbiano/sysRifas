from datetime import datetime
from pydantic import BaseModel, ConfigDict, Field, field_validator
from app.schema.rifa_schema import naive_utc

MODALIDADES = ("PPT", "PTM", "PT", "PTV", "PTN", "COR", "FED")


class ExtracaoCreate(BaseModel):
    model_config = ConfigDict(extra="forbid")
    modalidade: str
    data_extracao: datetime
    timezone: str = Field(default="America/Sao_Paulo", min_length=1, max_length=64)

    @field_validator("modalidade")
    @classmethod
    def modalidade_valida(cls, value):
        if value not in MODALIDADES:
            raise ValueError("Modalidade de extracao nao suportada")
        return value

    _date = field_validator("data_extracao")(naive_utc)


class ExtracaoResponse(ExtracaoCreate):
    model_config = ConfigDict(from_attributes=True)
    id: str
    status: str
