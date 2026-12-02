from fastapi import HTTPException
from app.data.perfil_data import PerfilData
from app.model.perfil_model import PerfilModel


class PerfilService:
    @staticmethod
    def get_all(db):
        return PerfilData.get_all(db)

    @staticmethod
    def get_page(db, offset, limit):
        return PerfilData.get_page(db, offset, limit)

    @staticmethod
    def get_by_id(db, id):
        perfil = PerfilData.get_by_id(db, id)
        if not perfil:
            raise HTTPException(404, "Perfil nao encontrado")
        return perfil

    @staticmethod
    def create(db, actor, dados):
        perfil = PerfilModel(
            id=PerfilData.get_next_id(db),
            descricao=dados.descricao,
            usr_inclusao=actor.id,
            usr_modificacao=actor.id,
        )
        return PerfilData.create(db, perfil)

    @staticmethod
    def update(db, id, dados, actor):
        if id == "001":
            raise HTTPException(403, "Perfil padrao protegido")
        perfil = PerfilData.get_by_id(db, id)
        if not perfil:
            raise HTTPException(404, "Perfil nao encontrado")
        patch = dados.model_dump(exclude_unset=True)
        if not PerfilData.update_fields(perfil, patch):
            raise HTTPException(400, "Nenhuma alteracao realizada")
        from datetime import datetime, timezone
        perfil.dt_modificacao = datetime.now(timezone.utc).replace(tzinfo=None)
        perfil.usr_modificacao = actor.id
        db.commit()
        db.refresh(perfil)
        return perfil

    @staticmethod
    def delete(db, id, actor):
        if id == "001":
            raise HTTPException(403, "Perfil padrao protegido")
        perfil = PerfilData.get_by_id(db, id)
        if not perfil:
            raise HTTPException(404, "Perfil nao encontrado")
        PerfilData.soft_delete(db, perfil, actor.id)
