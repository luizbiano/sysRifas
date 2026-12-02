from fastapi import HTTPException

from app.data.base_data import utc_now
from app.data.premio_data import PremioData
from app.data.produto_data import ProdutoData
from app.model.premio_model import PremioModel  # noqa: F401 - registra FK no metadata
from app.model.produto_model import ProdutoModel
from app.service.catalogo_access import owner_filter, require_owner, resolve_owner


class ProdutoService:
    @staticmethod
    def get_all(db, actor):
        return ProdutoData.list_by_owner(db, owner_filter(actor))

    @staticmethod
    def get_page(db, actor, offset, limit):
        return ProdutoData.list_page_by_owner(db, owner_filter(actor), offset, limit)

    @staticmethod
    def lookup_available(db, actor, search, offset, limit, requested_owner=None):
        owner = owner_filter(actor)
        # Admin pode consultar por vendedor; vendedores consultam apenas dados proprios.
        if owner is None:
            owner = requested_owner
            if owner:
                resolve_owner(db, actor, owner)
        return ProdutoData.lookup_available(db, owner, search, offset, limit)

    @staticmethod
    def get_by_id(db, actor, id):
        produto = ProdutoData.get_by_id(db, id)
        if produto is None:
            raise HTTPException(404, "Produto nao encontrado")
        require_owner(actor, produto)
        return produto

    @staticmethod
    def create(db, actor, dados):
        owner = resolve_owner(db, actor, dados.id_vendedor)
        produto = ProdutoModel(
            **dados.model_dump(exclude={"id_vendedor", "estoque_inicial"}),
            id_vendedor=owner,
            estoque_total=dados.estoque_inicial,
            estoque_disponivel=dados.estoque_inicial,
            usr_inclusao=actor.id,
            usr_modificacao=actor.id,
        )
        return ProdutoData.create(db, produto)

    @staticmethod
    def update(db, actor, id, dados):
        produto = ProdutoService.get_by_id(db, actor, id)
        patch = dados.model_dump(exclude_unset=True, exclude_none=True)
        if not ProdutoData.update_fields(produto, patch):
            raise HTTPException(400, "Nenhuma alteracao realizada")
        produto.dt_modificacao = utc_now()
        produto.usr_modificacao = actor.id
        try:
            db.commit()
            db.refresh(produto)
        except Exception:
            db.rollback()
            raise
        return produto

    @staticmethod
    def add_stock(db, actor, id, quantidade):
        try:
            produto = ProdutoData.get_locked(db, id)
            if produto is None:
                raise HTTPException(404, "Produto nao encontrado")
            require_owner(actor, produto)
            produto.estoque_total += quantidade
            produto.estoque_disponivel += quantidade
            produto.dt_modificacao = utc_now()
            produto.usr_modificacao = actor.id
            db.commit()
            db.refresh(produto)
            return produto
        except Exception:
            db.rollback()
            raise

    @staticmethod
    def delete(db, actor, id):
        produto = ProdutoService.get_by_id(db, actor, id)
        if PremioData.has_active_for_product(db, id):
            raise HTTPException(409, "Produto possui premios ativos vinculados")
        ProdutoData.soft_delete(db, produto, actor.id)
