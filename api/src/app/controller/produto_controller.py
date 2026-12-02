from app.schema.pagination_schema import Page, page_response
from fastapi import APIRouter, Depends, Query
from sqlalchemy.orm import Session

from app.core.database import get_db
from app.core.dependencies import require_active_session
from app.schema.auth_schema import UsuarioLogado
from app.schema.produto_schema import ProdutoCreate, ProdutoEstoqueEntrada, ProdutoResponse, ProdutoUpdate
from app.service.produto_service import ProdutoService

router = APIRouter(prefix="/produto", tags=["Produto"])


@router.get("/", response_model=list[ProdutoResponse])
def get_all(db: Session = Depends(get_db), actor: UsuarioLogado = Depends(require_active_session)):
    return ProdutoService.get_all(db, actor)



@router.get("/page", response_model=Page[ProdutoResponse])
def get_page(
    offset: int = Query(default=0, ge=0),
    limit: int = Query(default=50, ge=1, le=100),
    db: Session = Depends(get_db),
    actor: UsuarioLogado = Depends(require_active_session),
):
    rows, total = ProdutoService.get_page(db, actor, offset, limit)
    return page_response(rows, total, offset, limit)


@router.get("/lookup", response_model=Page[ProdutoResponse])
def lookup_available(
    search: str = Query(default="", max_length=120),
    offset: int = Query(default=0, ge=0),
    limit: int = Query(default=20, ge=1, le=50),
    id_vendedor: str | None = Query(default=None, min_length=3, max_length=3),
    db: Session = Depends(get_db),
    actor: UsuarioLogado = Depends(require_active_session),
):
    rows, total = ProdutoService.lookup_available(
        db, actor, search, offset, limit, id_vendedor
    )
    return page_response(rows, total, offset, limit)


@router.get("/{id}", response_model=ProdutoResponse)
def get_by_id(id: str, db: Session = Depends(get_db), actor: UsuarioLogado = Depends(require_active_session)):
    return ProdutoService.get_by_id(db, actor, id)


@router.post("/", response_model=ProdutoResponse, status_code=201)
def create(dados: ProdutoCreate, db: Session = Depends(get_db), actor: UsuarioLogado = Depends(require_active_session)):
    return ProdutoService.create(db, actor, dados)


@router.put("/{id}", response_model=ProdutoResponse)
def update(id: str, dados: ProdutoUpdate, db: Session = Depends(get_db), actor: UsuarioLogado = Depends(require_active_session)):
    return ProdutoService.update(db, actor, id, dados)


@router.post("/{id}/estoque/entrada", response_model=ProdutoResponse)
def add_stock(id: str, dados: ProdutoEstoqueEntrada, db: Session = Depends(get_db), actor: UsuarioLogado = Depends(require_active_session)):
    return ProdutoService.add_stock(db, actor, id, dados.quantidade)


@router.delete("/{id}", status_code=204)
def delete(id: str, db: Session = Depends(get_db), actor: UsuarioLogado = Depends(require_active_session)):
    ProdutoService.delete(db, actor, id)
