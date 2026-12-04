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
    def get_page(db, actor, offset, limit):
        return PremioData.list_page_by_owner(db, owner_filter(actor), offset, limit)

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
        try:
            # Lock pessimista serializa consumo de estoque no mesmo produto.
            produto = ProdutoData.get_locked(db, dados.id_produto)
            if produto is None or produto.id_vendedor != owner:
                raise HTTPException(404, "Produto nao encontrado para este vendedor")
            if produto.estoque_disponivel < dados.quantidade:
                raise HTTPException(409, "Saldo insuficiente para cadastrar o premio")

            produto.estoque_disponivel -= dados.quantidade
            produto.dt_modificacao = utc_now()
            produto.usr_modificacao = actor.id

            premio = PremioModel(
                **dados.model_dump(exclude={"id_vendedor"}),
                id_vendedor=owner,
                status="DISPONIVEL",
                usr_inclusao=actor.id,
                usr_modificacao=actor.id,
            )
            db.add(premio)
            db.commit()
            db.refresh(premio)
            return premio
        except Exception:
            db.rollback()
            raise

    @staticmethod
    def update(db, actor, id, dados):
        premio = PremioService.get_by_id(db, actor, id)
        if premio.status != "DISPONIVEL" or premio.quantidade_reservada_rifas > 0:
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
        try:
            # Produto primeiro, premio depois: mesma ordem da criacao de premios.
            premio_snapshot = PremioService.get_by_id(db, actor, id)
            produto = ProdutoData.get_locked(db, premio_snapshot.id_produto)
            premio = db.query(PremioModel).filter(
                PremioModel.id == id, PremioModel.fl_delete == "F",
            ).with_for_update().first()
            if premio is None:
                raise HTTPException(404, "Premio nao encontrado")
            require_owner(actor, premio)
            if premio.status != "DISPONIVEL":
                raise HTTPException(409, "Premio ja vinculado/utilizado e nao pode ser excluido")
            if produto is None:
                raise HTTPException(409, "Produto nao encontrado para devolver saldo")

            produto.estoque_disponivel += premio.quantidade
            produto.dt_modificacao = utc_now()
            produto.usr_modificacao = actor.id
            premio.fl_delete = "T"
            premio.dt_delete = utc_now()
            premio.usr_delete = actor.id
            premio.dt_modificacao = utc_now()
            premio.usr_modificacao = actor.id
            db.commit()
        except Exception:
            db.rollback()
            raise
