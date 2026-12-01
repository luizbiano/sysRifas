"""Bootstrap idempotente do administrador no startup, apos executar Alembic.

Senha temporaria: gerada com secrets; persistimos somente hash Argon2.
Transacao: insere usuario e envia e-mail antes de confirmar; se SMTP falhar,
faz rollback e uma nova inicializacao podera tentar novamente.
"""
import logging
import secrets
import string

from sqlalchemy import inspect, text
from sqlalchemy.orm import Session

from app.core.config import SYS_USER_ADMIN
from app.core.database import SessionLocal, engine
from app.core.email_sender import send_initial_password
from app.core.security import hash_password
from app.model.perfil_model import PerfilModel
from app.model.usuario_model import UsuarioModel

logger = logging.getLogger(__name__)


def random_password(length: int = 24) -> str:
    alphabet = string.ascii_letters + string.digits + "!@#%*"
    return "".join(secrets.choice(alphabet) for _ in range(length))


def create_initial_data(db: Session) -> bool:
    """True quando administrador criado; False quando ja existia/nao configurado."""
    if not SYS_USER_ADMIN:
        logger.warning("SYS_USER_ADMIN nao configurado; bootstrap do administrador ignorado.")
        return False
    if "@" not in SYS_USER_ADMIN:
        raise RuntimeError("SYS_USER_ADMIN deve conter um endereco de e-mail valido")
    # Um lock de transacao evita que duas instancias inicializem o admin ao mesmo tempo.
    db.execute(text("SELECT pg_advisory_xact_lock(845712389)"))
    try:
        existing = db.get(UsuarioModel, "001")
        if existing is not None:
            if existing.email.lower() != SYS_USER_ADMIN:
                raise RuntimeError("Administrador 001 ja existe com e-mail diferente de SYS_USER_ADMIN")
            db.commit()
            return False

        perfil = db.get(PerfilModel, "001")
        if perfil is None:
            db.add(PerfilModel(id="001", descricao="Admin", usr_inclusao="System", usr_modificacao="System"))

        password = random_password()
        db.add(UsuarioModel(
            id="001", nome="Administrador", dt_nascimento=None,
            email=SYS_USER_ADMIN, telefone="Nao informado",
            senha=hash_password(password), alterar_senha="T",
            id_perfil="001", usr_inclusao="System", usr_modificacao="System"
        ))
        db.flush()
        send_initial_password(SYS_USER_ADMIN, password)
        db.commit()
        logger.info("Administrador inicial criado e credenciais enviadas por e-mail.")
        return True
    except Exception:
        db.rollback()
        raise


def bootstrap_admin_on_startup():
    if not SYS_USER_ADMIN:
        logger.warning("SYS_USER_ADMIN vazio; administrador nao sera criado automaticamente.")
        return
    # Alembic pode ainda nao ter sido executado no primeiro start.
    inspection = inspect(engine)
    if not inspection.has_table("perfil") or not inspection.has_table("usuario"):
        logger.warning("Tabelas ainda nao foram criadas. Execute alembic upgrade head e reinicie a API.")
        return
    db = SessionLocal()
    try:
        create_initial_data(db)
    finally:
        db.close()


if __name__ == "__main__":
    bootstrap_admin_on_startup()
