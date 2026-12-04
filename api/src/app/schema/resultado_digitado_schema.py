"""Somente homologacao: resultados digitados nunca liberam prêmios."""
from datetime import date, datetime
from pydantic import BaseModel, ConfigDict, Field, model_validator


class LinhaResultado(BaseModel):
    model_config = ConfigDict(extra="forbid")
    posicao: int = Field(ge=1, le=7)
    milhar: str = Field(pattern=r"^[0-9]{4}$")
    grupo: int | None = Field(default=None, ge=0, le=25)
    texto_origem: str | None = Field(default=None, max_length=24)


class ResultadoDigitadoCreate(BaseModel):
    model_config = ConfigDict(extra="forbid")
    id_extracao: str = Field(min_length=36, max_length=36)
    linhas: list[LinhaResultado] = Field(min_length=5, max_length=7)

    @model_validator(mode="after")
    def validar_posicoes(self):
        if [x.posicao for x in self.linhas] != list(range(1, len(self.linhas) + 1)):
            raise ValueError("As posicoes devem ser sequenciais e iniciar em 1")
        return self


class ResultadoDigitadoResponse(BaseModel):
    id: str
    id_extracao: str | None
    modalidade: str
    data_referencia: date
    data_extracao: datetime | None
    origem: str
    estado: str
    linhas: list[LinhaResultado]
