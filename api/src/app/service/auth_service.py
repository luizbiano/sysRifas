from datetime import datetime, timezone
from fastapi import HTTPException, status

from app.core.security import create_access_token, verify_password, hash_password
from app.data.usuario_data import UsuarioData
from app.schema.auth_schema import TokenResponse


class AuthService:
    @staticmethod
    def login(db, login_data) -> TokenResponse:
        usuario = UsuarioData.get_by_email(db, login_data.email)
        if not usuario or not verify_password(login_data.senha, usuario.senha):
            raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Credenciais invalidas")
        return TokenResponse(
            access_token=create_access_token(usuario.id),
            must_change_password=usuario.alterar_senha == "T",
        )

    @staticmethod
    def change_password(db, actor, senha_atual, nova_senha):
        usuario = UsuarioData.get_by_id(db, actor.id)
        if not usuario or not verify_password(senha_atual, usuario.senha):
            raise HTTPException(status_code=401, detail="Senha atual incorreta")
        if senha_atual == nova_senha:
            raise HTTPException(status_code=400, detail="A nova senha deve ser diferente da senha temporaria")
        usuario.senha = hash_password(nova_senha)
        usuario.alterar_senha = "F"
        usuario.dt_modificacao = datetime.now(timezone.utc).replace(tzinfo=None)
        usuario.usr_modificacao = actor.id
        try:
            db.commit()
        except Exception:
            db.rollback()
            raise
        return {"message": "Senha alterada com sucesso"}
