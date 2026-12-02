"""Endpoints de carga massiva Excel. Somente Administradores."""
from fastapi import APIRouter, Depends, File, HTTPException, UploadFile
from fastapi.responses import StreamingResponse
from sqlalchemy.orm import Session

from app.core.database import get_db
from app.core.dependencies import require_admin
from app.schema.auth_schema import UsuarioLogado
from app.service.carga_excel_service import (
    MAX_BYTES, build_template, check_entity, import_rows, parse_upload
)

router = APIRouter(prefix="/carga", tags=["Carga massiva Excel"])


@router.get("/{entity}/template")
def download_template(entity: str, actor: UsuarioLogado = Depends(require_admin)):
    check_entity(entity)
    book = build_template(entity)
    return StreamingResponse(
        book,
        media_type="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
        headers={"Content-Disposition": f'attachment; filename="sysRifas_template_{entity}.xlsx"'},
    )


@router.post("/{entity}/import")
async def upload_excel(
    entity: str,
    file: UploadFile = File(...),
    db: Session = Depends(get_db),
    actor: UsuarioLogado = Depends(require_admin),
):
    check_entity(entity)
    if not file.filename or not file.filename.lower().endswith(".xlsx"):
        raise HTTPException(422, "Somente arquivos .xlsx sao aceitos")
    content = await file.read(MAX_BYTES + 1)
    await file.close()
    parsed = parse_upload(entity, content)
    return import_rows(db, actor, entity, parsed)
