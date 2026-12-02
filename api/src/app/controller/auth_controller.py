from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session

from app.core.database import get_db
from app.core.dependencies import get_current_user
from app.schema.auth_schema import ChangePasswordSchema, LoginSchema, TokenResponse, UsuarioLogado
from app.service.auth_service import AuthService

router = APIRouter(prefix="/auth", tags=["Autenticacao"])


@router.post("/login", response_model=TokenResponse)
def login(data: LoginSchema, db: Session = Depends(get_db)):
    return AuthService.login(db, data)


@router.get("/me", response_model=UsuarioLogado)
def me(usuario: UsuarioLogado = Depends(get_current_user)):
    return usuario


@router.post("/change-password")
def change_password(
    dados: ChangePasswordSchema,
    db: Session = Depends(get_db),
    usuario: UsuarioLogado = Depends(get_current_user),
):
    return AuthService.change_password(db, usuario, dados.senha_atual, dados.nova_senha)
