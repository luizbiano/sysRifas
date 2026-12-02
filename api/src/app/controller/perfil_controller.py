from app.schema.pagination_schema import Page, page_response
from fastapi import APIRouter, Depends, Query
from sqlalchemy.orm import Session

from app.core.database import get_db
from app.core.dependencies import require_admin
from app.schema.auth_schema import UsuarioLogado
from app.schema.perfil_schema import PerfilCreate, PerfilResponse, PerfilUpdateSchema
from app.service.perfil_service import PerfilService

router = APIRouter(prefix="/perfil", tags=["Perfil"])


@router.get("/", response_model=list[PerfilResponse])
def get_all(db: Session = Depends(get_db), usuario: UsuarioLogado = Depends(require_admin)):
    return PerfilService.get_all(db)


@router.post("/", response_model=PerfilResponse, status_code=201)
def create_perfil(dados: PerfilCreate, db: Session = Depends(get_db), usuario: UsuarioLogado = Depends(require_admin)):
    return PerfilService.create(db, usuario, dados)



@router.get("/page", response_model=Page[PerfilResponse])
def get_page(
    offset: int = Query(default=0, ge=0),
    limit: int = Query(default=50, ge=1, le=100),
    db: Session = Depends(get_db),
    usuario: UsuarioLogado = Depends(require_admin),
):
    rows, total = PerfilService.get_page(db, offset, limit)
    return page_response(rows, total, offset, limit)


@router.get("/{id}", response_model=PerfilResponse)
def get_by_id(id: str, db: Session = Depends(get_db), usuario: UsuarioLogado = Depends(require_admin)):
    return PerfilService.get_by_id(db, id)


@router.put("/{id}", response_model=PerfilResponse)
def update_perfil(id: str, dados: PerfilUpdateSchema, db: Session = Depends(get_db), usuario: UsuarioLogado = Depends(require_admin)):
    return PerfilService.update(db, id, dados, usuario)


@router.delete("/{id}", status_code=204)
def delete_perfil(id: str, db: Session = Depends(get_db), usuario: UsuarioLogado = Depends(require_admin)):
    PerfilService.delete(db, id, usuario)
