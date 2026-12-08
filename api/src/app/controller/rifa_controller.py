from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy.orm import Session

from app.core.database import get_db
from app.core.dependencies import require_active_session
from app.schema.auth_schema import UsuarioLogado
from app.schema.pagination_schema import Page, page_response
from app.schema.rifa_schema import (
    BilheteAdminResponse, BilheteResponse, BilheteSelecao, ProrrogacaoCreate,
    ReservaResponse, RifaCreate, RifaIndicadores, RifaResponse, RifaUpdate, RifaPremioResponse,
    VendaManualCreate,
)
from app.service.rifa_service import RifaService

router = APIRouter(prefix="/rifa", tags=["Rifa e Bilhete"])


@router.get("/page", response_model=Page[RifaResponse])
def get_page(
    offset: int = Query(0, ge=0),
    limit: int = Query(50, ge=1, le=100),
    db: Session = Depends(get_db),
    actor: UsuarioLogado = Depends(require_active_session),
):
    rows, total = RifaService.page(db, actor, offset, limit)
    return page_response(rows, total, offset, limit)


@router.get("/", response_model=list[RifaResponse])
def get_all(
    db: Session = Depends(get_db),
    actor: UsuarioLogado = Depends(require_active_session),
):
    rows, _ = RifaService.page(db, actor, 0, 100)
    return rows


@router.post("/", response_model=RifaResponse, status_code=201)
def create(
    dados: RifaCreate,
    db: Session = Depends(get_db),
    actor: UsuarioLogado = Depends(require_active_session),
):
    # Novos cadastros sempre exigem extracao futura e posicoes de premiacao.
    # Compatibilidade de modelos sem extracao fica restrita a registros legados.
    if dados.id_extracao is None:
        raise HTTPException(422, "Informe uma extracao futura e os premios por posicao")
    return RifaService.create(db, actor, dados)


@router.get("/compradores", response_model=list[dict])
def search_buyers(
    search: str = Query(min_length=2, max_length=100),
    db: Session = Depends(get_db),
    actor: UsuarioLogado = Depends(require_active_session),
):
    from sqlalchemy import or_
    from app.model.usuario_model import UsuarioModel
    from app.service.catalogo_access import assert_catalog_permission
    assert_catalog_permission(actor)
    term = "%" + search.replace("%", r"\\%").replace("_", r"\\_") + "%"
    rows = db.query(UsuarioModel).filter(
        UsuarioModel.id_perfil == "003", UsuarioModel.fl_delete == "F",
        or_(UsuarioModel.nome.ilike(term, escape="\\"), UsuarioModel.email.ilike(term, escape="\\")),
    ).order_by(UsuarioModel.nome).limit(20).all()
    return [{"id": u.id, "nome": u.nome, "email": u.email} for u in rows]



@router.get("/{id}/imagem-premio", response_model=dict)
def imagem_premio(
    id: str,
    db: Session = Depends(get_db),
    actor: UsuarioLogado = Depends(require_active_session),
):
    """Imagem publica do produto vinculado ao premio principal de uma Rifa visivel."""
    from app.model.premio_model import PremioModel
    from app.model.produto_model import ProdutoModel

    rifa = RifaService.get(db, actor, id)
    image = db.query(ProdutoModel.imagem_url).join(
        PremioModel, PremioModel.id_produto == ProdutoModel.id,
    ).filter(
        PremioModel.id == rifa.id_premio,
        PremioModel.fl_delete == "F",
        ProdutoModel.fl_delete == "F",
    ).scalar()
    return {"imagem_url": image if image and image.startswith(("https://", "http://")) else None}


@router.get("/{id}", response_model=RifaResponse)
def get_by_id(
    id: str,
    db: Session = Depends(get_db),
    actor: UsuarioLogado = Depends(require_active_session),
):
    return RifaService.get(db, actor, id)


@router.put("/{id}", response_model=RifaResponse)
def update(
    id: str,
    dados: RifaUpdate,
    db: Session = Depends(get_db),
    actor: UsuarioLogado = Depends(require_active_session),
):
    return RifaService.update(db, actor, id, dados)


@router.post("/{id}/publicar", response_model=RifaResponse)
def publish(
    id: str,
    db: Session = Depends(get_db),
    actor: UsuarioLogado = Depends(require_active_session),
):
    return RifaService.publish(db, actor, id)


@router.post("/{id}/prorrogar", response_model=RifaResponse)
def extend(
    id: str,
    dados: ProrrogacaoCreate,
    db: Session = Depends(get_db),
    actor: UsuarioLogado = Depends(require_active_session),
):
    return RifaService.extend(db, actor, id, dados)


@router.delete("/{id}", status_code=204)
def delete(
    id: str,
    db: Session = Depends(get_db),
    actor: UsuarioLogado = Depends(require_active_session),
):
    RifaService.delete(db, actor, id)


@router.get("/{id}/premiacoes", response_model=list[RifaPremioResponse])
def listar_premiacoes(
    id: str,
    db: Session = Depends(get_db),
    actor: UsuarioLogado = Depends(require_active_session),
):
    from app.model.resultado_model import RifaPremioModel
    RifaService.get(db, actor, id)
    return db.query(RifaPremioModel).filter(
        RifaPremioModel.id_rifa == id, RifaPremioModel.fl_delete == "F",
    ).order_by(RifaPremioModel.posicao).all()


@router.get("/{id}/indicadores", response_model=RifaIndicadores)
def indicadores(
    id: str,
    db: Session = Depends(get_db),
    actor: UsuarioLogado = Depends(require_active_session),
):
    return RifaService.indicadores(db, actor, id)


@router.get("/{id}/bilhetes", response_model=Page[BilheteResponse])
def ticket_page(
    id: str,
    offset: int = Query(0, ge=0),
    limit: int = Query(100, ge=1, le=500),
    db: Session = Depends(get_db),
    actor: UsuarioLogado = Depends(require_active_session),
):
    rows, total = RifaService.ticket_page(db, actor, id, offset, limit)
    return page_response(rows, total, offset, limit)


@router.post("/{id}/bilhetes/reservar", response_model=ReservaResponse, status_code=201)
def reserve(
    id: str,
    dados: BilheteSelecao,
    db: Session = Depends(get_db),
    actor: UsuarioLogado = Depends(require_active_session),
):
    return RifaService.reserve(db, actor, id, dados.numeros)


@router.post("/{id}/bilhetes/venda-manual", response_model=list[BilheteAdminResponse])
def manual_sale(
    id: str,
    dados: VendaManualCreate,
    db: Session = Depends(get_db),
    actor: UsuarioLogado = Depends(require_active_session),
):
    return RifaService.sell_manual(db, actor, id, dados)


@router.post("/{id}/reservas/{reserva_id}/cancelar", response_model=ReservaResponse)
def cancel_reservation(
    id: str,
    reserva_id: str,
    db: Session = Depends(get_db),
    actor: UsuarioLogado = Depends(require_active_session),
):
    return RifaService.cancel_reservation(db, actor, id, reserva_id)


@router.get("/{id}/bilhetes/{numero}", response_model=BilheteResponse)
def ticket_detail(
    id: str,
    numero: int,
    db: Session = Depends(get_db),
    actor: UsuarioLogado = Depends(require_active_session),
):
    from fastapi import HTTPException
    from app.data.rifa_data import RifaData
    RifaService.get(db, actor, id)
    tickets = RifaData.tickets(db, id, [numero])
    if not tickets:
        raise HTTPException(404, "Bilhete nao encontrado")
    return tickets[0]
