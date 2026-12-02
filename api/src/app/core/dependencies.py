from fastapi import Depends, HTTPException, status
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from sqlalchemy.orm import Session

from app.core.constants import SeedConstants
from app.core.database import get_db
from app.core.security import decode_access_token
from app.data.usuario_data import UsuarioData
from app.schema.auth_schema import UsuarioLogado

bearer = HTTPBearer(auto_error=False)


def get_current_user(
    credentials: HTTPAuthorizationCredentials | None = Depends(bearer),
    db: Session = Depends(get_db),
) -> UsuarioLogado:
    if credentials is None or credentials.scheme.lower() != "bearer":
        raise HTTPException(status_code=401, detail="Autenticacao obrigatoria", headers={"WWW-Authenticate": "Bearer"})
    user_id = decode_access_token(credentials.credentials)
    usuario = UsuarioData.get_by_id(db, user_id)
    if usuario is None:
        raise HTTPException(status_code=401, detail="Usuario inativo ou inexistente")
    return UsuarioLogado(
        id=usuario.id, email=usuario.email, id_perfil=usuario.id_perfil,
        must_change_password=usuario.alterar_senha == "T",
    )


def require_active_session(current_user: UsuarioLogado = Depends(get_current_user)) -> UsuarioLogado:
    if current_user.must_change_password:
        raise HTTPException(status_code=403, detail="Troca de senha obrigatoria: POST /api/v1/auth/change-password")
    return current_user


def require_admin(current_user: UsuarioLogado = Depends(require_active_session)) -> UsuarioLogado:
    if current_user.id_perfil != SeedConstants.ADMIN.PERFIL_ID:
        raise HTTPException(status_code=403, detail="Usuario sem permissao")
    return current_user
