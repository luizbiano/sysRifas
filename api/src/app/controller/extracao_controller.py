from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.core.constants import SeedConstants
from app.core.database import get_db
from app.core.dependencies import require_active_session
from app.data.base_data import utc_now
from app.model.resultado_model import ExtracaoModel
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
