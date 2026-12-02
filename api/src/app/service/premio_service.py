from fastapi import HTTPException

from app.data.base_data import utc_now
from app.data.premio_data import PremioData
from app.data.produto_data import ProdutoData
from app.model.premio_model import PremioModel
from app.service.catalogo_access import owner_filter, require_owner, resolve_owner


class PremioService:
    @staticmethod
    def get_all(db, actor):
        return PremioData.list_by_owner(db, owner_filter(actor))

    @staticmethod
    def get_by_id(db, actor, id):
        premio = PremioData.get_by_id(db, id)
        if premio is None:
            raise HTTPException(404, "Premio nao encontrado")
        require_owner(actor, premio)
        return premio

    @staticmethod
    def create(db, actor, dados):
        owner = resolve_owner(db, actor, dados.id_vendedor)
        produto = ProdutoData.get_by_id(db, dados.id_produto)
        if produto is None or produto.id_vendedor != owner:
            raise HTTPException(404, "Produto nao encontrado para este vendedor")
        premio = PremioModel(
            **dados.model_dump(exclude={"id_vendedor"}),
            id_vendedor=owner,
            status="DISPONIVEL",
            usr_inclusao=actor.id,
            usr_modificacao=actor.id,
        )
        return PremioData.create(db, premio)

    @staticmethod
    def update(db, actor, id, dados):
        premio = PremioService.get_by_id(db, actor, id)
        if premio.status != "DISPONIVEL":
            raise HTTPException(409, "Premio ja vinculado/utilizado e nao pode ser alterado")
        patch = dados.model_dump(exclude_unset=True, exclude_none=True)
        if not PremioData.update_fields(premio, patch):
            raise HTTPException(400, "Nenhuma alteracao realizada")
        premio.dt_modificacao = utc_now()
        premio.usr_modificacao = actor.id
        try:
            db.commit()
            db.refresh(premio)
        except Exception:
            db.rollback()
            raise
        return premio

    @staticmethod
    def delete(db, actor, id):
        premio = PremioService.get_by_id(db, actor, id)
        if premio.status != "DISPONIVEL":
            raise HTTPException(409, "Premio ja vinculado/utilizado e nao pode ser excluido")
        PremioData.soft_delete(db, premio, actor.id)
