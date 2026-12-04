from datetime import datetime
from decimal import Decimal

from pydantic import BaseModel, ConfigDict, Field, field_validator, model_validator


def naive_utc(value):
    if value is not None and value.tzinfo is not None:
        from datetime import timezone
        return value.astimezone(timezone.utc).replace(tzinfo=None)
    return value


class RifaPremioInput(BaseModel):
    model_config = ConfigDict(extra="forbid")
    posicao: int = Field(ge=1, le=5)
    id_premio: str = Field(min_length=36, max_length=36)


class RifaPremioResponse(RifaPremioInput):
    model_config = ConfigDict(from_attributes=True)
    quantidade_reservada: int


class RifaCreate(BaseModel):
    model_config = ConfigDict(extra="forbid")
    id_vendedor: str | None = Field(default=None, min_length=3, max_length=3)
    id_premio: str = Field(min_length=36, max_length=36)
    titulo: str = Field(min_length=2, max_length=120)
    descricao: str | None = None
    quantidade_bilhetes: int = Field(gt=0, le=100000)
    valor_bilhete: Decimal = Field(gt=0, max_digits=12, decimal_places=2)
    data_inicio: datetime | None = None
    data_encerramento: datetime | None = None
    reserva_minutos: int = Field(default=15, ge=1, le=1440)
    id_extracao: str | None = Field(default=None, min_length=36, max_length=36)
    quantidade_premiacoes: int = Field(default=1, ge=1, le=5)
    premiacoes: list[RifaPremioInput] | None = None

    @model_validator(mode="after")
    def validar_premiacoes(self):
        # Rifas legadas permanecem validas; novos cadastros com extracao
        # obedecem estritamente as regras da Sprint 01.
        if self.id_extracao is not None:
            if self.quantidade_bilhetes not in (10, 20, 25, 100, 1000, 10000):
                raise ValueError("Quantidade de bilhetes invalida para rifa com extracao")
            if not self.premiacoes or len(self.premiacoes) != self.quantidade_premiacoes:
                raise ValueError("Informe uma premiacao por posicao")
            if sorted(item.posicao for item in self.premiacoes) != list(range(1, self.quantidade_premiacoes + 1)):
                raise ValueError("Posicoes de premiacao devem ser consecutivas de 1 ate N")
            if self.premiacoes[0].id_premio != self.id_premio:
                raise ValueError("id_premio deve coincidir com a primeira premiacao")
        elif self.premiacoes is not None or self.quantidade_premiacoes != 1:
            raise ValueError("Informe a extracao para cadastrar varias premiacoes")
        return self

    _dates = field_validator("data_inicio", "data_encerramento")(naive_utc)


class RifaUpdate(BaseModel):
    model_config = ConfigDict(extra="forbid")
    titulo: str | None = Field(default=None, min_length=2, max_length=120)
    descricao: str | None = None
    quantidade_bilhetes: int | None = Field(default=None, gt=0, le=100000)
    valor_bilhete: Decimal | None = Field(default=None, gt=0, max_digits=12, decimal_places=2)
    data_inicio: datetime | None = None
    data_encerramento: datetime | None = None
    reserva_minutos: int | None = Field(default=None, ge=1, le=1440)
    _dates = field_validator("data_inicio", "data_encerramento")(naive_utc)


class ProrrogacaoCreate(BaseModel):
    model_config = ConfigDict(extra="forbid")
    nova_data_encerramento: datetime
    motivo: str | None = Field(default=None, max_length=1000)
    _date = field_validator("nova_data_encerramento")(naive_utc)


class RifaResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: str
    codigo: str
    id_vendedor: str
    id_premio: str
    titulo: str
    descricao: str | None
    quantidade_bilhetes: int
    valor_bilhete: Decimal
    status: str
    data_inicio: datetime | None
    data_encerramento: datetime | None
    data_publicacao: datetime | None
    primeira_venda_em: datetime | None
    reserva_minutos: int
    id_extracao: str | None = None
    quantidade_premiacoes: int = 1
    apuracao_status: str | None = None
    dt_inclusao: datetime
    usr_inclusao: str


class BilheteResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    numero: int
    status: str


class BilheteAdminResponse(BilheteResponse):
    id: str
    id_comprador: str | None
    reservado_em: datetime | None
    reserva_expira_em: datetime | None
    vendido_em: datetime | None
    venda_origem: str | None
    id_vendedor_confirmacao: str | None


class BilheteSelecao(BaseModel):
    model_config = ConfigDict(extra="forbid")
    numeros: list[int] = Field(min_length=1, max_length=100)

    @field_validator("numeros")
    @classmethod
    def unique_positive(cls, values):
        if any(n <= 0 for n in values) or len(set(values)) != len(values):
            raise ValueError("Numeros invalidos ou repetidos")
        return values


class VendaManualCreate(BilheteSelecao):
    id_comprador: str = Field(min_length=3, max_length=3)
    recebimento_confirmado: bool


class ReservaResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: str
    id_rifa: str
    id_comprador: str
    status: str
    criado_em: datetime
    expira_em: datetime
    numeros_json: str


class RifaIndicadores(BaseModel):
    quantidade_total: int
    disponiveis: int
    reservados: int
    vendidos: int
    arrecadacao_confirmada: Decimal
    prazo_vencido: bool
