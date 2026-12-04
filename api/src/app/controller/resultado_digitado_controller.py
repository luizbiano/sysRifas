"""Cadastro manual de resultados para homologacao, sem efeito oficial."""
from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session

from app.core.database import get_db
from app.core.dependencies import require_active_session
from app.schema.auth_schema import UsuarioLogado
from app.schema.resultado_digitado_schema import ResultadoDigitadoCreate, ResultadoDigitadoResponse
from app.service.resultado_digitado_service import ResultadoDigitadoService

router = APIRouter(prefix="/resultado-manual", tags=["Resultados Manuais - Teste"])


@router.get("/", response_model=list[ResultadoDigitadoResponse])
def listar(
    db: Session = Depends(get_db),
    actor: UsuarioLogado = Depends(require_active_session),
):
    return ResultadoDigitadoService.listar(db, actor)


@router.post("/", response_model=ResultadoDigitadoResponse, status_code=201)
def cadastrar(
    payload: ResultadoDigitadoCreate,
    db: Session = Depends(get_db),
    actor: UsuarioLogado = Depends(require_active_session),
):
    return ResultadoDigitadoService.registrar(db, actor, payload)


@router.post("/importar-amostra-2026-12-04", response_model=list[ResultadoDigitadoResponse])
def importar(
    db: Session = Depends(get_db),
    actor: UsuarioLogado = Depends(require_active_session),
):
    return ResultadoDigitadoService.importar_amostra(db, actor)
