from app.schema.pagination_schema import Page, page_response
from fastapi import APIRouter, Depends, Query
from sqlalchemy.orm import Session

from app.core.database import get_db
from app.core.dependencies import require_active_session
from app.schema.auth_schema import UsuarioLogado
from app.schema.premio_schema import PremioCreate, PremioResponse, PremioUpdate
from app.service.premio_service import PremioService

router = APIRouter(prefix="/premio", tags=["Premio"])


@router.get("/", response_model=list[PremioResponse])
def get_all(db: Session = Depends(get_db), actor: UsuarioLogado = Depends(require_active_session)):
    return PremioService.get_all(db, actor)



@router.get("/page", response_model=Page[PremioResponse])
def get_page(
    offset: int = Query(default=0, ge=0),
    limit: int = Query(default=50, ge=1, le=100),
    db: Session = Depends(get_db),
    actor: UsuarioLogado = Depends(require_active_session),
):
    rows, total = PremioService.get_page(db, actor, offset, limit)
    return page_response(rows, total, offset, limit)


@router.get("/{id}", response_model=PremioResponse)
def get_by_id(id: str, db: Session = Depends(get_db), actor: UsuarioLogado = Depends(require_active_session)):
    return PremioService.get_by_id(db, actor, id)


@router.post("/", response_model=PremioResponse, status_code=201)
def create(dados: PremioCreate, db: Session = Depends(get_db), actor: UsuarioLogado = Depends(require_active_session)):
    return PremioService.create(db, actor, dados)


@router.put("/{id}", response_model=PremioResponse)
def update(id: str, dados: PremioUpdate, db: Session = Depends(get_db), actor: UsuarioLogado = Depends(require_active_session)):
    return PremioService.update(db, actor, id, dados)


@router.delete("/{id}", status_code=204)
def delete(id: str, db: Session = Depends(get_db), actor: UsuarioLogado = Depends(require_active_session)):
    PremioService.delete(db, actor, id)
