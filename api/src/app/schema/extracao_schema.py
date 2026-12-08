from datetime import datetime, timezone
from zoneinfo import ZoneInfo
from pydantic import BaseModel, ConfigDict, Field, field_validator, model_validator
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

    @model_validator(mode="after")
    def validar_calendario_federal(self):
        if self.modalidade == "FED":
            if self.timezone != "America/Sao_Paulo":
                raise ValueError("A Loteria Federal exige horario de Brasilia")
            local = self.data_extracao.replace(tzinfo=timezone.utc).astimezone(
                ZoneInfo("America/Sao_Paulo")
            )
            if local.weekday() == 2:
                valido = (local.hour, local.minute) >= (20, 0)
            elif local.weekday() == 6:
                valido = (local.hour, local.minute) >= (11, 0)
            else:
                valido = False
            if not valido:
                raise ValueError("FED: quartas a partir das 20h e domingos a partir das 11h (Brasilia)")
        return self


class ExtracaoResponse(ExtracaoCreate):
    model_config = ConfigDict(from_attributes=True)
    id: str
    status: str
