from datetime import date, datetime
from pydantic import BaseModel, ConfigDict, EmailStr, Field


class UsuarioCreate(BaseModel):
    nome: str = Field(min_length=2, max_length=100)
    dt_nascimento: date
    email: EmailStr
    telefone: str = Field(min_length=8, max_length=20)
    senha: str = Field(min_length=8, max_length=128)
    alterar_senha: str = "F"
    id_perfil: str


class UsuarioResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: str
    nome: str
    dt_nascimento: date | None
    email: EmailStr
    telefone: str
    alterar_senha: str
    id_perfil: str
    dt_inclusao: datetime
    usr_inclusao: str
    dt_modificacao: datetime
    usr_modificacao: str


class UsuarioUpdateSchema(BaseModel):
    nome: str | None = None
    dt_nascimento: date | None = None
    email: EmailStr | None = None
    telefone: str | None = None
    senha: str | None = Field(default=None, min_length=8, max_length=128)
    alterar_senha: str | None = None
    id_perfil: str | None = None
