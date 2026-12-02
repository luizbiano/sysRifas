from app.data.base_data import BaseData
from app.model.premio_model import PremioModel


class PremioData(BaseData):
    model = PremioModel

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
    def has_active_for_product(cls, db, produto_id):
        return db.query(cls.model.id).filter(
            cls.model.id_produto == produto_id,
            cls.model.fl_delete == "F",
        ).first() is not None
