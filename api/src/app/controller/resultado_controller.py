"""Operacoes de simulacao e cortes. Nenhum resultado desta API e oficial."""
from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session

from app.core.constants import SeedConstants
from app.core.database import get_db
from app.core.dependencies import require_active_session
from app.schema.auth_schema import UsuarioLogado
from app.schema.apuracao_schema import SimulacaoCreate, SimulacaoResponse, HistoricoExtracaoResponse, VincularExtracaoCreate
from app.schema.rifa_schema import RifaResponse
from app.service.resultado_service import ResultadoService

router = APIRouter(prefix="/resultado", tags=["Resultado e Sorteio - Homologacao"])


@router.post("/processar-cortes", response_model=dict)
def processar_cortes(
    db: Session = Depends(get_db),
    actor: UsuarioLogado = Depends(require_active_session),
):
    if actor.id_perfil != SeedConstants.ADMIN.PERFIL_ID:
        raise HTTPException(403, "Somente Admin pode executar processamento de cortes")
    return ResultadoService.processar_cortes(db)


@router.post("/rifa/{rifa_id}/vincular-extracao", response_model=RifaResponse)
def vincular_extracao(
    rifa_id: str,
    payload: VincularExtracaoCreate,
    db: Session = Depends(get_db),
    actor: UsuarioLogado = Depends(require_active_session),
):
    return ResultadoService.vincular_proxima_extracao(db, actor, rifa_id, payload.id_extracao)


@router.get("/rifa/{rifa_id}/historico", response_model=list[HistoricoExtracaoResponse])
def historico(
    rifa_id: str,
    db: Session = Depends(get_db),
    actor: UsuarioLogado = Depends(require_active_session),
):
    return ResultadoService.historico(db, actor, rifa_id)


@router.post("/rifa/{rifa_id}/simular", response_model=SimulacaoResponse, status_code=201)
def simular(
    rifa_id: str,
    payload: SimulacaoCreate,
    db: Session = Depends(get_db),
    actor: UsuarioLogado = Depends(require_active_session),
):
    return ResultadoService.simular(db, actor, rifa_id, payload.milhares)


@router.get("/rifa/{rifa_id}/simulacao", response_model=SimulacaoResponse | None)
def consultar_simulacao(
    rifa_id: str,
    db: Session = Depends(get_db),
    actor: UsuarioLogado = Depends(require_active_session),
):
    if actor.id_perfil != SeedConstants.ADMIN.PERFIL_ID:
        raise HTTPException(403, "Simulacoes sao exclusivas da homologacao administrativa")
    return ResultadoService.detalhe_simulacao(db, actor, rifa_id)
