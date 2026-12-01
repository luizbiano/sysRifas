from fastapi import HTTPException, status

from app.core.security import create_access_token, verify_password
from app.data.usuario_data import UsuarioData
from app.schema.auth_schema import TokenResponse


class AuthService:
    @staticmethod
    def login(db, login_data) -> TokenResponse:
        usuario = UsuarioData.get_by_email(db, login_data.email)
        # Senhas antigas em texto puro nao sao aceitas: redefina-as antes do login.
        if not usuario or not verify_password(login_data.senha, usuario.senha):
            raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Credenciais invalidas")
        return TokenResponse(access_token=create_access_token(usuario.id))
