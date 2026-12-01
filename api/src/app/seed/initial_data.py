"""Execucao explicita: python -m app.seed.initial_data (apos migrar tabelas)."""
from datetime import date
from sqlalchemy.orm import Session

from app.core.config import BOOTSTRAP_ADMIN_EMAIL, BOOTSTRAP_ADMIN_PASSWORD
from app.core.constants import SeedConstants
from app.core.database import SessionLocal
from app.core.security import hash_password
from app.model.perfil_model import PerfilModel
from app.model.usuario_model import UsuarioModel


def create_initial_data(db: Session):
    if not BOOTSTRAP_ADMIN_EMAIL or len(BOOTSTRAP_ADMIN_PASSWORD) < 12:
        raise RuntimeError("Configure BOOTSTRAP_ADMIN_EMAIL e BOOTSTRAP_ADMIN_PASSWORD (minimo 12 caracteres)")
    perfil = db.get(PerfilModel, SeedConstants.ADMIN.PERFIL_ID)
    if not perfil:
        db.add(PerfilModel(
            id="001", descricao="Admin",
            usr_inclusao="System", usr_modificacao="System",
        ))
    usuario = db.get(UsuarioModel, "001")
    if usuario:
        # Nunca redefinir senha administrativa automaticamente em start/redeploy.
        return
    db.add(UsuarioModel(
        id="001", nome="Admin", dt_nascimento=date(1986, 10, 4),
        email=BOOTSTRAP_ADMIN_EMAIL, telefone="00000000000",
        senha=hash_password(BOOTSTRAP_ADMIN_PASSWORD), alterar_senha="T",
        id_perfil="001", usr_inclusao="System", usr_modificacao="System",
    ))
    db.commit()


if __name__ == "__main__":
    db = SessionLocal()
    try:
        create_initial_data(db)
    except Exception:
        db.rollback()
        raise
    finally:
        db.close()
