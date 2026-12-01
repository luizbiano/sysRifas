from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session

from app.core.database import get_db
from app.core.dependencies import require_admin
from app.schema.auth_schema import UsuarioLogado
from app.schema.usuario_schema import UsuarioCreate, UsuarioResponse, UsuarioUpdateSchema
from app.service.usuario_service import UsuarioService

router = APIRouter(prefix="/usuario", tags=["Usuario"])


@router.get("/", response_model=list[UsuarioResponse])
def get_all(db: Session = Depends(get_db), usuario: UsuarioLogado = Depends(require_admin)):
    return UsuarioService.get_all(db)


@router.post("/", response_model=UsuarioResponse, status_code=201)
def create_usuario(dados: UsuarioCreate, db: Session = Depends(get_db), usuario: UsuarioLogado = Depends(require_admin)):
    return UsuarioService.create(db, usuario, dados)


@router.get("/{id}", response_model=UsuarioResponse)
def get_by_id(id: str, db: Session = Depends(get_db), usuario: UsuarioLogado = Depends(require_admin)):
    return UsuarioService.get_by_id(db, id)


@router.put("/{id}", response_model=UsuarioResponse)
def update_usuario(id: str, dados: UsuarioUpdateSchema, db: Session = Depends(get_db), usuario: UsuarioLogado = Depends(require_admin)):
    return UsuarioService.update(db, id, dados, usuario)


@router.delete("/{id}", status_code=204)
def delete_usuario(id: str, db: Session = Depends(get_db), usuario: UsuarioLogado = Depends(require_admin)):
    UsuarioService.delete(db, id, usuario)
