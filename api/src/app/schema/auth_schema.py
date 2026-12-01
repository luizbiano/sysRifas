from pydantic import BaseModel, EmailStr, Field


class UsuarioLogado(BaseModel):
    id: str
    email: str
    id_perfil: str
    must_change_password: bool = False


class LoginSchema(BaseModel):
    email: EmailStr
    senha: str


class TokenResponse(BaseModel):
    access_token: str
    token_type: str = "bearer"
    must_change_password: bool = False


class ChangePasswordSchema(BaseModel):
    senha_atual: str
    nova_senha: str = Field(min_length=12, max_length=128)
