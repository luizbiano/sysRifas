from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.core.constants import SeedConstants
from app.core.database import get_db
from app.core.dependencies import require_active_session
from app.data.base_data import utc_now
from app.model.resultado_model import ExtracaoModel
from app.model.rifa_model import RifaModel
from app.schema.auth_schema import UsuarioLogado
from app.schema.extracao_schema import ExtracaoCreate, ExtracaoResponse

router = APIRouter(prefix="/extracao", tags=["Catalogo de Extracoes"])


@router.get("/", response_model=list[ExtracaoResponse])
def listar(
    db: Session = Depends(get_db),
    actor: UsuarioLogado = Depends(require_active_session),
):
    return db.query(ExtracaoModel).filter(
        ExtracaoModel.fl_delete == "F",
        ExtracaoModel.status == "PROGRAMADA",
        ExtracaoModel.data_extracao > utc_now(),
    ).order_by(ExtracaoModel.data_extracao, ExtracaoModel.modalidade).limit(200).all()


@router.get("/admin", response_model=list[ExtracaoResponse])
def listar_admin(
    db: Session = Depends(get_db),
    actor: UsuarioLogado = Depends(require_active_session),
):
    if actor.id_perfil != SeedConstants.ADMIN.PERFIL_ID:
        raise HTTPException(403, "Somente administrador pode consultar historico de extracoes")
    return db.query(ExtracaoModel).filter(
        ExtracaoModel.fl_delete == "F",
    ).order_by(ExtracaoModel.data_extracao.desc(), ExtracaoModel.modalidade).limit(500).all()


@router.get("/referencias", response_model=list[ExtracaoResponse])
def consultar_referencias(
    ids: str = Query(min_length=1, max_length=4000),
    db: Session = Depends(get_db),
    actor: UsuarioLogado = Depends(require_active_session),
):
    """Busca historica em lote das extracoes vinculadas a Rifas visiveis.

    Diferentemente de GET /extracao/, inclui extracoes encerradas. Nao
    permite consultar referencias de Rifas de outros vendedores.
    """
    import re
    requested = list(dict.fromkeys(ids.split(",")))
    if not 1 <= len(requested) <= 100 or any(not re.fullmatch(
        r"[0-9a-fA-F]{8}-[0-9a-fA-F]{4}-[0-9a-fA-F]{4}-[0-9a-fA-F]{4}-[0-9a-fA-F]{12}", value
    ) for value in requested):
        raise HTTPException(422, "Informe entre 1 e 100 IDs de extracoes validos")

    query = db.query(RifaModel.id_extracao).filter(
        RifaModel.fl_delete == "F", RifaModel.id_extracao.in_(requested),
    )
    if actor.id_perfil == SeedConstants.VENDEDOR.PERFIL_ID:
        query = query.filter(RifaModel.id_vendedor == actor.id)
    elif actor.id_perfil == SeedConstants.COMPRADOR.PERFIL_ID:
        query = query.filter(RifaModel.status.in_(("ATIVA", "ENCERRADA")))
    elif actor.id_perfil != SeedConstants.ADMIN.PERFIL_ID:
        raise HTTPException(403, "Perfil sem permissao para consultar extracoes")
    visible_ids = [row[0] for row in query.distinct().all()]
    if not visible_ids:
        return []
    return db.query(ExtracaoModel).filter(
        ExtracaoModel.id.in_(visible_ids), ExtracaoModel.fl_delete == "F",
    ).order_by(ExtracaoModel.data_extracao).all()


@router.post("/", response_model=ExtracaoResponse, status_code=201)
def criar(
    dados: ExtracaoCreate,
    db: Session = Depends(get_db),
    actor: UsuarioLogado = Depends(require_active_session),
):
    if actor.id_perfil != SeedConstants.ADMIN.PERFIL_ID:
        raise HTTPException(403, "Somente administrador pode cadastrar extracoes")
    if dados.data_extracao <= utc_now():
        raise HTTPException(409, "Extracao deve ser futura")
    row = ExtracaoModel(**dados.model_dump(), status="PROGRAMADA",
                        usr_inclusao=actor.id, usr_modificacao=actor.id)
    try:
        db.add(row)
        db.commit()
        db.refresh(row)
        return row
    except IntegrityError:
        db.rollback()
        raise HTTPException(409, "Extracao desta modalidade e data ja cadastrada")
