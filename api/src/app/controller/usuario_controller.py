from app.schema.pagination_schema import Page, page_response
from fastapi import APIRouter, Depends, Query
from sqlalchemy.orm import Session

from app.core.database import get_db
from app.core.dependencies import require_active_session, require_admin
from app.schema.auth_schema import UsuarioLogado
from app.schema.usuario_schema import (
    CompradorRegister, UsuarioCreate, UsuarioMeUpdate, UsuarioResponse,
    UsuarioUpdateSchema,
)
from app.service.usuario_service import UsuarioService

router = APIRouter(prefix="/usuario", tags=["Usuario"])


@router.post("/register", response_model=UsuarioResponse, status_code=201)
def register_comprador(dados: CompradorRegister, db: Session = Depends(get_db)):
    """Autocadastro publico, sempre com perfil Comprador (003)."""
    return UsuarioService.register_comprador(db, dados)


@router.get("/me", response_model=UsuarioResponse)
def get_me(db: Session = Depends(get_db), usuario: UsuarioLogado = Depends(require_active_session)):
    return UsuarioService.get_by_id(db, usuario.id)


@router.put("/me", response_model=UsuarioResponse)
def update_me(
    dados: UsuarioMeUpdate,
    db: Session = Depends(get_db),
    usuario: UsuarioLogado = Depends(require_active_session),
):
    return UsuarioService.update_me(db, usuario, dados)


@router.get("/", response_model=list[UsuarioResponse])
def get_all(db: Session = Depends(get_db), usuario: UsuarioLogado = Depends(require_admin)):
    return UsuarioService.get_all(db)


@router.post("/", response_model=UsuarioResponse, status_code=201)
def create_usuario(dados: UsuarioCreate, db: Session = Depends(get_db), usuario: UsuarioLogado = Depends(require_admin)):
    return UsuarioService.create(db, usuario, dados)



@router.get("/page", response_model=Page[UsuarioResponse])
def get_page(
    offset: int = Query(default=0, ge=0),
    limit: int = Query(default=50, ge=1, le=100),
    db: Session = Depends(get_db),
    usuario: UsuarioLogado = Depends(require_admin),
):
    rows, total = UsuarioService.get_page(db, offset, limit)
    return page_response(rows, total, offset, limit)


@router.get("/{id}", response_model=UsuarioResponse)
def get_by_id(id: str, db: Session = Depends(get_db), usuario: UsuarioLogado = Depends(require_admin)):
    return UsuarioService.get_by_id(db, id)


@router.put("/{id}", response_model=UsuarioResponse)
def update_usuario(id: str, dados: UsuarioUpdateSchema, db: Session = Depends(get_db), usuario: UsuarioLogado = Depends(require_admin)):
    return UsuarioService.update(db, id, dados, usuario)


@router.delete("/{id}", status_code=204)
def delete_usuario(id: str, db: Session = Depends(get_db), usuario: UsuarioLogado = Depends(require_admin)):
    UsuarioService.delete(db, id, usuario)
