from datetime import datetime, timezone

from sqlalchemy import text
from app.core.constants import DeleteConstants


def utc_now():
    return datetime.now(timezone.utc).replace(tzinfo=None)


class BaseData:
    model = None

    @classmethod
    def get_all(cls, db):
        return db.query(cls.model).filter(cls.model.fl_delete == DeleteConstants.ATIVO).all()

    @classmethod
    def get_page(cls, db, offset, limit):
        """Lista uma pagina e devolve o total de registros ativos."""
        query = db.query(cls.model).filter(cls.model.fl_delete == DeleteConstants.ATIVO)
        total = query.count()
        rows = query.order_by(cls.model.id.asc()).offset(offset).limit(limit).all()
        return rows, total

    @classmethod
    def get_by_id(cls, db, id):
        return db.query(cls.model).filter(
            cls.model.id == id, cls.model.fl_delete == DeleteConstants.ATIVO
        ).first()

    @classmethod
    def get_next_id(cls, db):
        # Mantem IDs legados VARCHAR(3) sem colisao entre transacoes PostgreSQL.
        # Lock transacional, liberado ao finalizar o commit/rollback.
        db.execute(text("SELECT pg_advisory_xact_lock(hashtext(:name))"), {"name": cls.model.__tablename__})
        ids = db.query(cls.model.id).all()
        maior = max((int(row[0]) for row in ids if str(row[0]).isdigit()), default=0)
        if maior >= 999:
            raise ValueError("Limite de identificadores VARCHAR(3) atingido")
        return str(maior + 1).zfill(3)

    @classmethod
    def create(cls, db, obj):
        db.add(obj)
        try:
            db.commit()
            db.refresh(obj)
            return obj
        except Exception:
            db.rollback()
            raise

    @classmethod
    def soft_delete(cls, db, obj, actor_id):
        obj.fl_delete = DeleteConstants.DELETADO
        obj.dt_delete = utc_now()
        obj.usr_delete = actor_id
        obj.dt_modificacao = utc_now()
        obj.usr_modificacao = actor_id
        try:
            db.commit()
            db.refresh(obj)
            return obj
        except Exception:
            db.rollback()
            raise

    @staticmethod
    def update_fields(obj, dados):
        changed = False
        for campo, valor in dados.items():
            if valor is None or valor == "":
                continue
            if getattr(obj, campo) != valor:
                setattr(obj, campo, valor)
                changed = True
        return changed
