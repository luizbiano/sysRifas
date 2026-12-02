from app.data.base_data import BaseData
from app.model.produto_model import ProdutoModel


class ProdutoData(BaseData):
    model = ProdutoModel

    @classmethod
    def list_by_owner(cls, db, owner_id):
        query = db.query(cls.model).filter(cls.model.fl_delete == "F")
        if owner_id is not None:
            query = query.filter(cls.model.id_vendedor == owner_id)
        return query.order_by(cls.model.dt_inclusao.desc()).all()

    @classmethod
    def list_page_by_owner(cls, db, owner_id, offset, limit):
        query = db.query(cls.model).filter(cls.model.fl_delete == "F")
        if owner_id is not None:
            query = query.filter(cls.model.id_vendedor == owner_id)
        total = query.count()
        rows = query.order_by(cls.model.dt_inclusao.desc(), cls.model.id.asc()).offset(offset).limit(limit).all()
        return rows, total

    @classmethod
    def get_locked(cls, db, id):
        """Lock de linha ate commit/rollback; evita consumir o ultimo saldo duas vezes."""
        return db.query(cls.model).filter(
            cls.model.id == id,
            cls.model.fl_delete == "F",
        ).with_for_update().first()
