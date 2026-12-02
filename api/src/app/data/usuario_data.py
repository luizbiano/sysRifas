from app.core.constants import DeleteConstants
from app.data.base_data import BaseData
from app.model.usuario_model import UsuarioModel


class UsuarioData(BaseData):
    model = UsuarioModel

    @staticmethod
    def get_by_email(db, email):
        return db.query(UsuarioModel).filter(
            UsuarioModel.email == email, UsuarioModel.fl_delete == DeleteConstants.ATIVO
        ).first()
