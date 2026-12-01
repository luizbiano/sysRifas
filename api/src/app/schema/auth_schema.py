from pydantic import BaseModel, EmailStr


class UsuarioLogado(BaseModel):
    id: str
    email: str
    id_perfil: str


class LoginSchema(BaseModel):
    email: EmailStr
    senha: str


class TokenResponse(BaseModel):
    access_token: str
    token_type: str = "bearer"
