from datetime import datetime
from pydantic import BaseModel, ConfigDict, Field, field_validator


class VincularExtracaoCreate(BaseModel):
    model_config = ConfigDict(extra="forbid")
    id_extracao: str = Field(min_length=36, max_length=36)


class SimulacaoCreate(BaseModel):
    model_config = ConfigDict(extra="forbid")
    milhares: list[str] = Field(min_length=5, max_length=5)

    @field_validator("milhares")
    @classmethod
    def validar_milhares(cls, values):
        if any(len(value) != 4 or not value.isascii() or not value.isdigit() for value in values):
            raise ValueError("Cada milhar deve conter quatro algarismos")
        return values


class PosicaoSimulada(BaseModel):
    posicao: int
    milhar: str
    numero_bilhete: int
    id_comprador: str
    id_rifa_premio: str


class SimulacaoResponse(BaseModel):
    id: str
    id_rifa: str
    id_extracao: str
    status: str
    simulada_em: datetime
    posicoes: list[PosicaoSimulada]


class HistoricoExtracaoResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: str
    id_rifa: str
    id_extracao_anterior: str
    id_extracao_nova: str | None
    instante_corte: datetime
    data_operacao: datetime
    motivo: str
